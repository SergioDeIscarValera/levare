"""How a mix was left, so that a change in the piece moves only what it changes.

With `heard` and `arc`, where each fader stands comes from what the whole band sounds like, and so
does the master. A cello in place of a horn moved all of them a little: the strings came up, the
introduction with them, and whoever had asked for a cello and nothing else got another mix. A run
leaves its faders beside the piece, and the next one may hold them: what plays as it did stays
where it was, to the sample, and only what is new looks for its place among the rest."""

import itertools
import json
from collections.abc import Mapping, Sequence
from contextlib import suppress
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path
from typing import TYPE_CHECKING, Any

import numpy as np

from levare import files
from levare.again import UntoldError, told
from levare.aim import bands
from levare.balance import MOST, STEP, Balance, Wish, wished
from levare.dsp import Audio
from levare.engine import RATE
from levare.loudness import energies
from levare.score import Song
from levare.tape import between
from levare.taste import key

if TYPE_CHECKING:
    from levare.mix import Channel, Desk, Master

NOTE = "mix.json"  # beside the piece
SAME = 0.001  # of how loud a bar is, that it may be off and still be the same: -60 dB
# LU, and dB on the whole of its tone, that a bar may be off and be taken for the same: what comes
# and goes when each note is by another of its recordings. A soft part that changed goes over it.
CLOSE, TONE = 0.4, 1.5
KEYED = 3.0  # times those two, for a bar in another key, that has other recordings all along
MOVED = 0.3  # dB that a part may come out of the desk louder or softer, before it is told
SLIPS = 1.0  # dB that a part may come out louder or softer of its own effects, before it is told
EARLY = 0.12  # seconds before a bar that what is new in it may already be heard
SAME_PACE = 0.002  # of a tempo, that a section may be off for its steps and be at the same one
UNDER = 20  # dB under the loudest part of some bars: who is lower did not make them otherwise
MANY = 8  # bars of a stretch that are enough to know who changed in it
DEEP = 30  # dB under the loudest third of an octave: what is lower says nothing of the tone


@dataclass
class Fader:
    """Where a channel stood."""

    kind: str  # what plays and through what
    loud: float  # LUFS, out of its effects
    wish: Wish | None = None
    level: float = 0.0
    rides: list[float] = field(default_factory=list)  # by section
    sounds: list[float | None] = field(default_factory=list)  # and how loud it was before both
    bare: str = ""  # its kind without its filters
    toned: list[float | None] = field(default_factory=list)  # what the master's tone adds to it


@dataclass
class Press:
    """What a master came to."""

    kind: str = ""
    tone: list[Any] = field(default_factory=list)
    peak: float = 1.0
    gain: float = 0.0
    bare: str = ""  # its kind without its filters


@dataclass
class Left:
    sections: list[str]
    starts: list[float] = field(default_factory=list)  # seconds, and where the last one ends
    beats: list[float] = field(default_factory=list)  # the same, in beats
    key: str = ""
    channels: dict[str, Fader] = field(default_factory=dict)
    returns: dict[str, tuple[str, float]] = field(default_factory=dict)  # what it is, its level
    blows: dict[str, float] = field(default_factory=dict)  # of who pushes others down
    arc: list[tuple[float, float]] = field(default_factory=list)  # as it was asked
    moves: list[tuple[float, float]] = field(default_factory=list)  # as it came to be
    rounds: list[list[float]] = field(default_factory=list)  # what the master took back
    press: Press = field(default_factory=Press)
    turns: dict[str, str] = field(default_factory=dict)  # which recording each note was
    stands: dict[str, float] = field(default_factory=dict)  # the snare over the rest, in dB
    pushed: dict[str, str] | None = None  # who steps back for whom, and how far

    def write(self, folder: Path) -> None:
        (folder / NOTE).write_text(json.dumps(asdict(self), indent=1) + "\n")

    def balance(
        self,
        new: Balance,
        wishes: Mapping[str, Wish],
        sounds: Mapping[str, list[float | None]],
        toned: Mapping[str, list[float | None]] | None = None,
    ) -> Balance:
        """The faders as they were, and who is new, or wants another digit, where it is to stand
        among them: as loud as who went silent there, or as far over the rest as it would be with
        nobody held. `sounds` says how loud each one is now, before its fader, and `toned` what
        the tone of the master adds to it."""
        tones = toned if toned and any(one.toned for one in self.channels.values()) else {}
        stay = [name for name in new.levels if self.stays(name, wishes[name])]
        if not stay:
            return new
        many = len(self.sections) or 1
        before = np.array([self._all(name, many) for name in stay])
        now = np.array([_all(new.levels[name], new.rides[name]) for name in stay])
        moved = np.array([new.rides[name] for name in stay]) != 0
        # A part that rests in a section says nothing there, but where all of them do. Of a section
        # that was not there nobody says anything: it moves as the others do.
        known = ~np.isnan(before)
        counts = np.where(moved.any(0), moved, True) & known
        apart = np.where(known, before - now, 0.0) * counts
        shift = apart.sum(0) / np.maximum(counts.sum(0), 1)
        shift[~counts.any(0)] = shift[counts.any(0)].mean()
        levels, rides = dict(new.levels), dict(new.rides)
        free = [self._silent(i, sounds) for i in range(many)]
        for name in new.levels:
            at = np.array(_all(new.levels[name], new.rides[name])) + shift
            if name not in stay:
                here = [i for i, loud in enumerate(sounds[name]) if loud is not None]
                for i in here:
                    loud = self._replaced(name, i, wishes[name], free[i])
                    if loud is not None:
                        more = (tones[name][i] or 0.0) if tones else 0.0
                        at[i] = min(loud - (sounds[name][i] or 0.0) - more, MOST)
                levels[name] = float(at[here].mean()) if here else float(at.mean())
                # Where it rests, what rings of it goes by the fader that was there, and so does a
                # stroke or two that are too few to say how loud it is, up or down with its digit.
                rest = self._rested(name, wishes[name], many)
                rides[name] = [
                    float(at[i] if i in here else np.nan_to_num(rest[i], nan=levels[name]))
                    - levels[name]
                    for i in range(many)
                ]
                continue
            was = self.channels[name]
            levels[name] = was.level
            # Where it rested and now plays, it has no place yet, and in a new section nobody has.
            rides[name] = [
                (float(there - was.level) if ride else 0.0) if not old or np.isnan(old) else old
                for there, old, ride in zip(at, was.rides, new.rides[name], strict=True)
            ]
        return Balance(levels, rides, new.over, new.front)

    def played(self, name: str, instrument: object) -> bool:
        """Whether a part was there, and with that sound."""
        was = self.channels.get(name)
        return was is not None and was.kind.startswith(f"{instrument!r} ")

    def formed(self, names: Sequence[str]) -> "Left | None":
        """The same for a piece of another form: each section as the one of its name was, and
        nothing known, NaN, of one that was not there. None if no section is left."""
        if list(names) == self.sections:
            return self
        at = [self.sections.index(name) if name in self.sections else -1 for name in names]
        if max(at, default=-1) < 0:
            return None

        def picked(some: Sequence[Any], new: Any) -> list[Any]:
            return [some[i] if i >= 0 else new for i in at] if some else []

        return replace(
            self,
            sections=list(names),
            starts=[],
            beats=[],
            channels={
                name: replace(
                    one,
                    rides=picked(one.rides, np.nan),
                    sounds=picked(one.sounds, None),
                    toned=picked(one.toned, None),
                )
                for name, one in self.channels.items()
            },
            arc=picked(self.arc, (np.nan, np.nan)),
            moves=picked(self.moves, (np.nan, np.nan)),
            rounds=[picked(miss, float(np.mean(miss))) for miss in self.rounds],
        )

    def then(self, song: Song, beat: float) -> tuple[float | None, float]:
        """At which second of the file that it left was what is now on that beat, and how many
        times as long it was. None if it is in a section that was not there, or was shorter."""
        now = song.seconds(beat)
        if not self.starts:
            return now, 1.0
        edges = [*song.sections, ("", song.end)] if song.sections else [("", 0.0), ("", song.end)]
        i = max((i for i, one in enumerate(edges[:-1]) if one[1] <= beat + 1e-6), default=0)
        name, start = edges[i]
        if name not in (self.sections or [""]):
            return None, 1.0
        at = self.sections.index(name) if name else 0
        slower, moved = 1.0, 0.0
        if self.beats and (long := self.beats[at + 1] - self.beats[at]) > 0:
            was = (self.starts[at + 1] - self.starts[at]) / long
            slower = (
                was
                * (edges[i + 1][1] - start)
                / (song.seconds(edges[i + 1][1]) - song.seconds(start))
            )
            slower = 1.0 if abs(slower - 1) < SAME_PACE else slower
            # Of a section that lost its first bars, or some in its middle.
            if abs(song.end - sum(by for _, by in song.sewn) - self.beats[-1]) < 0.01:
                if (old := song.before(beat)) is None:
                    return None, 1.0
                moved = (old - self.beats[at] - (beat - start)) * was
        found = self.starts[at] + (now - song.seconds(start)) * slower + moved
        return (found if found < self.starts[at + 1] - 0.01 else None), slower

    def _stood(self, name: str, i: int, sounds: Sequence[float | None]) -> float | None:
        """How loud a part was in a section, by what it `sounds` like before its fader, and out of
        the tone of the master."""
        one = self.channels[name]
        loud = sounds[i] if sounds else None
        if one.wish is None or loud is None:
            return None
        more = (one.toned[i] or 0.0) if one.toned else 0.0
        return loud + more + one.level + (one.rides[i] if one.rides else 0.0)

    def _silent(self, i: int, sounds: Mapping[str, list[float | None]]) -> dict[str, float]:
        """Who played in a section and no longer does, and how loud it was there."""
        return {
            name: stood
            for name, one in self.channels.items()
            if (stood := self._stood(name, i, one.sounds)) is not None
            and (name not in sounds or sounds[name][i] is None)
        }

    def _replaced(self, name: str, i: int, wish: Wish, free: dict[str, float]) -> float | None:
        """How loud a part goes in a section: as the one of its name was, or as the one that went
        silent there, and a step up or down for each digit between the two."""
        section = self.sections[i] if self.sections else ""

        def far(one: str) -> float:
            return wished(wish, section) - wished(self.channels[one].wish or 0.0, section)

        who, stood = name, None
        if name in self.channels:
            stood = self._stood(name, i, self.channels[name].sounds)
        if stood is None and free:
            who = min(free, key=lambda one: abs(far(one)))
            stood = free.pop(who)
        return None if stood is None else stood + STEP * far(who)

    def _rested(self, name: str, wish: Wish, many: int) -> list[float]:
        """The fader of a part where it was, a step up or down for each digit that it was given."""
        if name not in self.channels:
            return [np.nan] * many
        was = self.channels[name].wish
        some = self.sections or [""] * many
        steps = [0.0 if was is None else wished(wish, at) - wished(was, at) for at in some]
        return [one + STEP * by for one, by in zip(self._all(name, many), steps, strict=True)]

    def _all(self, name: str, many: int) -> list[float]:
        was = self.channels[name]
        return _all(was.level, was.rides or [0.0] * many)

    def stays(self, name: str, wish: Wish | None) -> bool:
        return name in self.channels and self.channels[name].wish == wish

    def as_loud(self, name: str, kind: str, bare: str) -> bool:
        """Whether a part has the loudness that it had: it sounds the same, or through other
        filters. Who takes the bottom out of a part wants it out, and not the rest of it louder."""
        was = self.channels.get(name)
        return was is not None and (was.kind == kind or was.bare == bare != "")

    def _slip(self, name: str, now: "Left") -> float:
        """How much louder a part that sounds the same comes out of its own effects, in dB. With
        fewer notes, or others, a compressor and an amplifier find another top to go by. Who was
        told to step back further did not lose anything."""
        old, one = self.channels.get(name), now.channels[name]
        if old is None or old.kind != one.kind or not (old.sounds and one.sounds):
            return 0.0
        if self.ducked(name, now.pushed):
            return 0.0
        before = dict(zip(self.sections or [""], old.sounds, strict=True))
        by = [
            loud - then
            for section, loud in zip(now.sections or [""], one.sounds, strict=True)
            if loud is not None and (then := before.get(section)) is not None
        ]
        much = float(np.median(by)) if by else 0.0
        return much if abs(much) >= SLIPS else 0.0

    def ducked(self, name: str, pushed: Mapping[str, str] | None) -> bool:
        """Whether a part steps back otherwise than it did, if that is known."""
        both = self.pushed is not None and pushed is not None
        return both and (self.pushed or {}).get(name) != (pushed or {}).get(name)

    def moves_by(self, now: "Left") -> dict[str, dict[str, float]]:
        """How much louder each part that was there leaves the desk, in dB, in each section that was
        there."""
        here, there = now.sections or [""], self.sections or [""]
        out = dict[str, dict[str, float]]()
        for name in now.channels:
            if name not in self.channels:
                continue
            by = {
                section: loud - then
                for i, section in enumerate(here)
                if section in there
                and (loud := now._out(name, i)) is not None
                and (then := self._out(name, there.index(section))) is not None
            }
            if by:
                out[name] = by
        return out

    def moved(self, now: "Left") -> str:
        """The parts that come out of the desk louder or softer than they did, and how many do not:
        whoever asked for harder drums wants to know what else that moved."""
        some, still = dict[str, tuple[float, list[str]]](), 0
        for name, by in self.moves_by(now).items():
            much = float(np.median(list(by.values())))
            far = max(by, key=lambda section: abs(by[section]))
            said = [f"{much:+.1f}"] if abs(much) >= MOVED else []
            if abs(by[far] - much) >= SLIPS:
                said.append(f"({by[far]:+.1f} in {far})")
            if said:
                top = max(abs(much), abs(by[far]))
                was, names = some.get(" ".join(said), (0.0, list[str]()))
                some[" ".join(said)] = max(was, top), [*names, name]
            else:
                still += 1
        if not some:
            return ""
        each = [
            f"{', '.join(names)} {said}"
            for said, (_, names) in sorted(some.items(), key=lambda one: -one[1][0])
        ]
        rest = f"; the other {still} as loud as they were" if still else ""
        return f"out of the desk, in dB: {'; '.join(each)}{rest}"

    def _out(self, name: str, i: int) -> float | None:
        """How loud a part leaves the desk in a section, before the arc and the master."""
        one = self.channels[name]
        loud = one.sounds[i] if one.sounds else None
        return None if loud is None else loud + one.level + (one.rides[i] if one.rides else 0.0)

    def put_back(self, now: "Left") -> None:
        """In a piece that was made shorter or longer, who came out louder or softer for that goes
        back to where it was heard. In one of the same form it may be what was asked for."""
        if self.beats == now.beats:
            return
        for name, one in now.channels.items():
            if self.stays(name, one.wish):
                one.level -= self._slip(name, now)

    def slipped(self, now: "Left") -> str:
        """The parts whose fader stood and that reach it louder, or softer, and the ones that were
        put back for it."""
        still, back = list[str](), list[str]()
        for name, one in now.channels.items():
            if much := self._slip(name, now):
                moved = one.level - self.channels[name].level
                some = back if abs(moved + much) < 0.1 else still
                some.append(f"{name} {moved if some is back else much:+.1f} dB")
        said = {
            "out of their own effects some come otherwise": still,
            "up or down to be as loud as they were, for the cut moved them": back,
        }
        return "; ".join(f"{what}: {', '.join(names)}" for what, names in said.items() if names)

    def told(self, song: Song, desk: "Desk") -> str:
        """Who is held and who is not, in a line."""
        kinds = {name: of_channel(song, name, one) for name, one in desk.channels.items()}
        names = [name for name, _ in song.sections]
        new = [name for name in kinds if name not in self.channels]
        gone = [name for name in self.channels if name not in kinds]
        both = [name for name in kinds if name in self.channels]
        moved = [name for name in both if not self.stays(name, desk.channels[name].heard)]
        filtered = [
            name
            for name in both
            if name not in moved
            and kinds[name] != self.channels[name].kind
            and self.as_loud(name, kinds[name], of_channel(song, name, desk.channels[name], True))
        ]
        sound = [name for name in both if not self.played(name, _plays(song, name))]
        effects = [
            name
            for name in both
            if name not in sound + filtered and kinds[name] != self.channels[name].kind
        ]
        some = {
            "new": new, "gone": gone, "another digit": moved, "another sound": sound,
            "other effects or pan": effects,
            "other filters, and the fader where it was": filtered,
            "step back otherwise": [name for name in both if self.ducked(name, pushes_of(desk))],
            "new sections": [name for name in names if name not in self.sections],
            "sections gone": [name for name in self.sections if name not in names],
        }  # fmt: skip
        said = "; ".join(f"{what}: {', '.join(names)}" for what, names in some.items() if names)
        if self.press.kind != of_master(desk.master):
            same = self.press.bare == of_master(desk.master, True) != ""
            master = (
                "other filters on the master, and its tone and its gain as they were"
                if same
                else ("another master, that finds its tone and its gain again")
            )
            said = "; ".join(filter(None, (said, master)))
        held = len({*both} - {*moved, *sound, *effects})
        return f"{held} parts stand where they were" + (f"; {said}" if said else "")


def pushes_of(desk: "Desk") -> dict[str, str]:
    """Who steps back in a desk, for whom and how far."""
    return {name: repr(some) for name, some in desk.pushed.items()}


def _all(level: float, rides: Sequence[float]) -> list[float]:
    return [level + ride for ride in rides]


def inside(folder: Path) -> list[Path]:
    """The pieces that a folder holds, each in its own."""
    return [note.parent for note in sorted(folder.glob(f"*/{NOTE}"))]


def where(folder: Path, name: str) -> Path:
    """The folder of the piece, for whoever says the one that holds it: the one of that name there,
    or the only one that a run has left."""
    if (folder / NOTE).is_file():
        return folder
    there = inside(folder)
    same = [one for one in there if one.name == name] or there
    return same[0] if len(same) == 1 else folder


def read(folder: Path) -> Left | None:
    """What the last run left there, if it left it."""
    with suppress(OSError, ValueError, KeyError, TypeError):
        said = json.loads((folder / NOTE).read_text())
        said["channels"] = {name: Fader(**one) for name, one in said["channels"].items()}
        for pairs in ("arc", "moves"):
            said[pairs] = [(first, last) for first, last in said[pairs]]
        said["returns"] = {name: (kind, level) for name, (kind, level) in said["returns"].items()}
        said["press"] = Press(**said["press"])
        return Left(**said)
    return None


def _kind(*what: Any) -> str:
    try:
        return told(what).hex()[:16]
    except UntoldError:  # an effect of theirs that nobody can tell by what it is: by its name
        return repr([getattr(one, "__qualname__", type(one).__name__) for one in what])


def of_channel(song: Song, name: str, channel: "Channel", bare: bool = False) -> str:
    """What plays in a channel and through what, whatever it plays and wherever its fader is. When
    `bare`, without its filters."""
    return f"{_plays(song, name)!r} {channel.pan:g} {_kind(*_through(channel.fx, bare))}"


def _plays(song: Song, name: str) -> object:
    return song.tracks[name].instrument if name in song.tracks else None


def _through(chain: Sequence[Any], bare: bool) -> list[Any]:
    from levare.fx import Filter

    return [effect for effect in chain if not (bare and isinstance(effect, Filter))]


def of_chain(chain: Sequence[Any]) -> str:
    return _kind(*chain)


def of_master(how: "Master", bare: bool = False) -> str:
    chain = _kind(*_through(how.fx, bare))
    return repr((how.lufs, how.ceiling, how.genre, how.match, how.drive, how.like, chain))


def changed(
    song: Song,
    old: Path,
    new: Audio,
    left: Left | None = None,
    stems: Mapping[str, Audio] | None = None,
    moved: Mapping[str, float] | None = None,
) -> str:
    """Which bars of the piece are not as they were in the file that it had, how much louder or
    quieter they came out, and by whom, if its `stems` are there. What was `left` with that file
    says where each section was in it, and who `moved` as much all along is not told in each bar."""
    if not old.is_file():
        return ""
    last = max(1, int(np.ceil(song.end / song.beats_per_bar)))
    edges = [song.seconds(song.bar(bar)) for bar in range(1, last + 2)]
    runs: list[list[int]] = []
    before: dict[int, Audio | None] = {}
    lay: dict[int, tuple[float, float]] = {}  # where each bar was, and how many times as long
    alike, paced, begun = 0, False, set[int]()
    keys = _keys_apart(left.key, song.key) if left else 0
    # Who was not there, or plays another sound, is new wherever it plays, however little it adds
    # to what is heard.
    fresh = {
        int((note.start + 0.02) // song.beats_per_bar) + 1
        for name, track in song.tracks.items()
        if left and left.channels and not left.played(name, track.instrument)
        for note in track.notes
    }
    for bar, (a, b) in enumerate(itertools.pairwise(edges), 1):
        at, slower = left.then(song, song.bar(bar)) if left else (a, 1.0)
        paced |= slower != 1
        was = None if at is None else files.stretch(old, at, (b - a) * slower)
        if at is not None:
            lay[bar] = at, slower
        before[bar], now = was, _part(new, a, b)
        if (
            was is not None
            and slower == 1
            and not keys
            and np.sqrt(np.mean((now - was) ** 2)) <= SAME * np.sqrt(np.mean(was**2)) + 1e-5
        ):
            continue
        if was is not None and bar not in fresh and _alike(was, now, keys, slower):
            alike += 1
            continue
        if runs and runs[-1][1] == bar - 1:
            runs[-1][1] = bar
        else:
            runs.append([bar, bar])
            some = max(1, now.shape[1] - round(EARLY * RATE))
            if was is not None and bar not in fresh:
                its = was[:, : round(some * was.shape[1] / now.shape[1])]
                if _alike(its, now[:, :some], keys, slower):
                    begun.add(bar)
    # What changes in a bar is asked for a moment before it.
    for run in runs:
        if run[0] in begun and run[1] > run[0]:
            run[0] += 1
            alike += 1
    if not runs and not alike:
        return "All of it sounds as it did"
    said, whose = [], []
    for first, final in runs:
        name = f"{first}" if first == final else f"{first}-{final}"
        there_are = range(first, final + 1)
        there = [some for bar in there_are if (some := before[bar]) is not None]
        if len(there) <= final - first:  # some of it was nowhere
            said.append(name)
            whose.append("")
            continue
        by = _level(_part(new, edges[first - 1], edges[final])) - _level(np.hstack(there))
        places = [(edges[bar - 1], edges[bar], *lay[bar]) for bar in there_are]
        who = _who(stems, old, places, moved or {})
        loud = f"{by:+.1f} LU" if np.isfinite(by) and abs(by) >= 0.05 else ""
        said.append(f"{name} ({loud})" if loud else name)
        whose.append(who)
    same = last - alike - sum(final - first + 1 for first, final in runs)
    rest = f"the other {same + alike} of {last}" if runs else f"all {last}"
    if not same + alike:
        rest = ""
    elif paced or keys:  # and then no bar that sounds can be the same wave
        which = " and ".join(["tempo"] * paced + ["key"] * bool(keys))
        rest += f" sound as they did, at the other {which}"
    elif not alike:
        rest += " are as they were, to the sample"
    elif not same:
        rest += " sound as they did"
    else:
        rest += f" sound as they did, {same} of them to the sample"
    if len(set(whose)) > 1:  # who is the same in all of them is said once
        each = [f"{one} by {who}" if who else one for one, who in zip(said, whose, strict=True)]
        those = f"Bars that changed: {'; '.join(each)}"
    else:
        those = f"Bars {', '.join(said)} changed" if runs else "No bar changed"
        those += f" ({whose[0]})" if any(whose) else ""
    return ", and ".join(filter(None, (those, rest)))


def _who(
    stems: Mapping[str, Audio] | None,
    old: Path,
    places: list[tuple[float, float, float, float]],
    moved: Mapping[str, float],
) -> str:
    """The parts that made some bars other than they were, the ones that count most first, but for
    what they `moved` in all of the piece. Each place is where a bar begins and ends, where it did,
    and how many times as long it was."""
    folder = old.parent / "stems"
    if not stems or not folder.is_dir():
        return ""
    some = places[:: -(-len(places) // MANY)]
    was, now = dict[str, float](), dict[str, float]()
    for name in {*stems, *(file.stem for file in folder.glob("*.flac"))}:
        if name.startswith("return-"):
            continue
        file = folder / f"{name}.flac"
        was[name] = now[name] = 0.0
        for a, b, at, slower in some:
            if file.is_file():
                was[name] += _power(files.stretch(file, at, (b - a) * slower)) * slower
            if name in stems:
                now[name] += _power(_part(stems[name], a, b) / 32767)
    top = max([*was.values(), *now.values()], default=0.0) * 10 ** (-UNDER / 10)
    told = []
    for name in was:
        one, other = was[name], now[name]
        if max(one, other) <= top:
            continue
        by = 10 * np.log10(max(other, 1e-12) / max(one, 1e-12))
        if abs(by - moved.get(name, 0.0)) >= SLIPS:
            how = "in" if one <= top / 100 else "out" if other <= top / 100 else f"{by:+.1f} LU"
            told.append((abs(other - one), f"{name} {how}"))
    names = [said for _, said in sorted(told, reverse=True)]
    return ", ".join(names[:3] + [f"and {len(names) - 3} more"] * (len(names) > 3))


def _power(audio: Audio) -> float:
    return float(10 ** (_level(audio) / 10))


def _level(audio: Audio) -> float:
    """How loud all of it is, with its silences: a bar that stops halfway is not a loud one."""
    with np.errstate(divide="ignore"):
        return float(10 * np.log10(energies(audio).mean()) - 0.691)


def _keys_apart(old: str, new: str) -> int:
    """The semitones from one key to another, the shorter way. None if one of them is not said."""
    if not (old and new):
        return 0
    return (key(new).tonic - key(old).tonic + 6) % 12 - 6


def _alike(was: Audio, now: Audio, keys: int = 0, slower: float = 1) -> bool:
    """Whether a bar is the same to who hears it, as loud and of the same tone, that goes up or
    down with the key. A sampler plays each note by another of its recordings when what comes
    before is not the same. A bar that was `slower` had the same strokes in more time, and what
    is denser is louder."""
    wide = KEYED if keys else 1.0
    if not abs(_level(now) - _level(was) - 10 * np.log10(slower)) <= CLOSE * wide:
        return False
    one, other = (bands(some)[1] for some in (was, now))
    if keys:  # a partial falls into the band beside: what several of them have is what is compared
        places = np.arange(len(one))
        one = np.interp(places - keys / 4, places, one)  # four semitones to a third of an octave
        one, other = (np.convolve(np.pad(some, 2, "edge"), np.ones(5) / 5, "valid")
                      for some in (one, other))  # fmt: skip
    heard = np.maximum(one, other) > max(one.max(), other.max()) - DEEP
    return bool(np.sqrt(np.mean((one - other)[heard] ** 2)) <= TONE * wide)


def _part(audio: Audio, a: float, b: float) -> Audio:
    """Those seconds of it, and silence where it has ended."""
    out = np.zeros((2, round((b - a) * RATE)), np.float32)
    some = between(audio, round(a * RATE), min(round(a * RATE) + out.shape[1], audio.shape[1]))
    out[:, : some.shape[1]] = some
    return out
