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
from levare.loudness import loudness
from levare.score import Song
from levare.tape import between

if TYPE_CHECKING:
    from levare.mix import Channel, Desk, Master

NOTE = "mix.json"  # beside the piece
SAME = 0.001  # of how loud a bar is, that it may be off and still be the same: -60 dB
# LU, and dB on the whole of its tone, that a bar may be off and be taken for the same: what comes
# and goes when each note is by another of its recordings. A soft part that changed goes over it.
CLOSE, TONE = 0.4, 1.5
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


@dataclass
class Press:
    """What a master came to."""

    kind: str = ""
    tone: list[Any] = field(default_factory=list)
    peak: float = 1.0
    gain: float = 0.0


@dataclass
class Left:
    sections: list[str]
    starts: list[float] = field(default_factory=list)  # seconds, and where the last one ends
    channels: dict[str, Fader] = field(default_factory=dict)
    returns: dict[str, tuple[str, float]] = field(default_factory=dict)  # what it is, its level
    blows: dict[str, float] = field(default_factory=dict)  # of who pushes others down
    arc: list[tuple[float, float]] = field(default_factory=list)  # as it was asked
    moves: list[tuple[float, float]] = field(default_factory=list)  # as it came to be
    rounds: list[list[float]] = field(default_factory=list)  # what the master took back
    press: Press = field(default_factory=Press)

    def write(self, folder: Path) -> None:
        (folder / NOTE).write_text(json.dumps(asdict(self), indent=1) + "\n")

    def balance(
        self, new: Balance, wishes: Mapping[str, Wish], sounds: Mapping[str, list[float | None]]
    ) -> Balance:
        """The faders as they were, and who is new, or wants another digit, where it is to stand
        among them: as loud as who went silent there, or as far over the rest as it would be with
        nobody held. `sounds` says how loud each one is now, before its fader."""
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
                        at[i] = min(loud - (sounds[name][i] or 0.0), MOST)
                levels[name] = float(at[here].mean()) if here else float(at.mean())
                rides[name] = [
                    float(at[i]) - levels[name] if i in here else 0.0 for i in range(many)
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
            channels={
                name: replace(one, rides=picked(one.rides, np.nan), sounds=picked(one.sounds, None))
                for name, one in self.channels.items()
            },
            arc=picked(self.arc, (np.nan, np.nan)),
            moves=picked(self.moves, (np.nan, np.nan)),
            rounds=[picked(miss, float(np.mean(miss))) for miss in self.rounds],
        )

    def then(self, song: Song, beat: float) -> float | None:
        """At which second of the file that it left was what is now on that beat. None if it is in
        a section that was not there, or that was shorter."""
        now = song.seconds(beat)
        if not self.starts:
            return now
        name, start = next(
            (one for one in reversed(song.sections) if one[1] <= beat + 1e-6), ("", 0.0)
        )
        if name not in (self.sections or [""]):
            return None
        at = self.sections.index(name) if name else 0
        found = self.starts[at] + now - song.seconds(start)
        return found if found < self.starts[at + 1] - 0.01 else None

    def _stood(self, name: str, i: int, sounds: Sequence[float | None]) -> float | None:
        """How loud a part was in a section, by what it `sounds` like before its fader."""
        one = self.channels[name]
        loud = sounds[i] if sounds else None
        if one.wish is None or loud is None:
            return None
        return loud + one.level + (one.rides[i] if one.rides else 0.0)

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

    def _all(self, name: str, many: int) -> list[float]:
        was = self.channels[name]
        return _all(was.level, was.rides or [0.0] * many)

    def stays(self, name: str, wish: Wish | None) -> bool:
        return name in self.channels and self.channels[name].wish == wish

    def told(self, song: Song, desk: "Desk") -> str:
        """Who is held and who is not, in a line."""
        kinds = {name: of_channel(song, name, one) for name, one in desk.channels.items()}
        names = [name for name, _ in song.sections]
        new = [name for name in kinds if name not in self.channels]
        gone = [name for name in self.channels if name not in kinds]
        both = [name for name in kinds if name in self.channels]
        other = [
            name
            for name in both
            if kinds[name] != self.channels[name].kind
            or not self.stays(name, desk.channels[name].heard)
        ]
        some = {
            "new": new, "gone": gone, "other sound or digit": other,
            "new sections": [name for name in names if name not in self.sections],
            "sections gone": [name for name in self.sections if name not in names],
        }  # fmt: skip
        said = "; ".join(f"{what}: {', '.join(names)}" for what, names in some.items() if names)
        held = len(kinds) - len(new) - len(other)
        return f"{held} parts stand where they were" + (f"; {said}" if said else "")


def _all(level: float, rides: Sequence[float]) -> list[float]:
    return [level + ride for ride in rides]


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


def of_channel(song: Song, name: str, channel: "Channel") -> str:
    """What plays in a channel and through what, whatever it plays and wherever its fader is."""
    plays = song.tracks[name].instrument if name in song.tracks else None
    return f"{plays!r} {channel.pan:g} {_kind(*channel.fx)}"


def of_chain(chain: Sequence[Any]) -> str:
    return _kind(*chain)


def of_master(how: "Master") -> str:
    return repr((how.lufs, how.ceiling, how.genre, how.match, how.drive, how.like, _kind(*how.fx)))


def changed(song: Song, old: Path, new: Audio, left: Left | None = None) -> str:
    """Which bars of the piece are not as they were in the file that it had, and how much louder
    or quieter they came out. What was `left` with that file says where each section was in it."""
    if not old.is_file():
        return ""
    last = max(1, int(np.ceil(song.end / song.beats_per_bar)))
    edges = [song.seconds(song.bar(bar)) for bar in range(1, last + 2)]
    runs: list[list[int]] = []
    before: dict[int, Audio | None] = {}
    alike = 0
    for bar, (a, b) in enumerate(itertools.pairwise(edges), 1):
        at = left.then(song, song.bar(bar)) if left else a
        was, now = None if at is None else files.stretch(old, at, b - a), _part(new, a, b)
        before[bar] = was
        if (
            was is not None
            and np.sqrt(np.mean((now - was) ** 2)) <= SAME * np.sqrt(np.mean(was**2)) + 1e-5
        ):
            continue
        if was is not None and _alike(was, now):
            alike += 1
            continue
        if runs and runs[-1][1] == bar - 1:
            runs[-1][1] = bar
        else:
            runs.append([bar, bar])
    if not runs and not alike:
        return "All of it sounds as it did"
    said = []
    for first, final in runs:
        name = f"{first}" if first == final else f"{first}-{final}"
        there = [some for bar in range(first, final + 1) if (some := before[bar]) is not None]
        if len(there) <= final - first:  # some of it was nowhere
            said.append(name)
            continue
        by = loudness(_part(new, edges[first - 1], edges[final])) - loudness(np.hstack(there))
        said.append(f"{name} ({by:+.1f} LU)" if np.isfinite(by) else name)
    same = last - alike - sum(final - first + 1 for first, final in runs)
    others = f"{alike} sound alike, and are not the same wave" if alike else ""
    if not runs:
        return f"No bar changed: of {last}, {others}"
    moved = f"Bars {', '.join(said)} changed, and {same} of {last} are as they were"
    return f"{moved}. The other {others}" if alike else moved


def _alike(was: Audio, now: Audio) -> bool:
    """Whether a bar is the same to who hears it, as loud and of the same tone. A sampler plays each
    note by another of its recordings when what comes before is not the same."""
    if not abs(loudness(now) - loudness(was)) <= CLOSE:
        return False
    one, other = (bands(some)[1] for some in (was, now))
    heard = np.maximum(one, other) > max(one.max(), other.max()) - DEEP
    return bool(np.sqrt(np.mean((one - other)[heard] ** 2)) <= TONE)


def _part(audio: Audio, a: float, b: float) -> Audio:
    """Those seconds of it, and silence where it has ended."""
    out = np.zeros((2, round((b - a) * RATE)), np.float32)
    some = between(audio, round(a * RATE), min(round(a * RATE) + out.shape[1], audio.shape[1]))
    out[:, : some.shape[1]] = some
    return out
