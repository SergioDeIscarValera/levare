"""From a song file to a finished piece: render, mix, master, measure, export."""

import io
import itertools
import json
import sys
import time
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from contextlib import redirect_stdout
from dataclasses import replace
from functools import partial
from importlib import import_module
from pathlib import Path
from typing import Any, TextIO, cast

import numpy as np

from levare import (
    alter,
    atlas,
    balance,
    breath,
    ear,
    feel,
    files,
    habits,
    left,
    own,
    pieces,
    square,
    tongue,
)
from levare.aside import HANDS, aside
from levare.cues import TOLD, Apart, Cue, Moved, apart, cut, listed, packed, table, written
from levare.dsp import Audio, each, let_go, settled, spectra
from levare.engine import (
    CACHE,
    INSIDE,
    LEAD_IN,
    RATE,
    RECORDS,
    Job,
    Sfz,
    asked,
    at_hand,
    facts,
    outlasting,
    parts,
    render,
    unanswered,
    unending,
    unplayable,
)
from levare.errors import LevareError
from levare.film import Film, dressed, nearest
from levare.fingers import SOON, alone, repeated, twins
from levare.hear import followed
from levare.midi import whole
from levare.mix import LET_GO, Desk, Duck, mixdown
from levare.mp3 import export_mp3
from levare.news import news
from levare.picture import picture
from levare.rounds import ALIKE, Round, Seam, rounded, seam
from levare.score import NAMES, PEDAL, Song, Track
from levare.sounds import HOME, MANIFEST, stale
from levare.tape import Tape, between, flowing
from levare.turns import Turns

WHOLE = False  # whether a run says all of it each time
# Whether what has not changed since the last run stays where it was, or in which folder that is.
HOLD: bool | Path = False
FRESH = 2 * 3600  # seconds that what a run said is remembered by whoever reads the next one
OK_OR_NOT = ("[ok  ]", "[warn]", "[fail]")
AGAIN = 24  # times that a part repeats one recording, for it to be told
AGAIN_OF = 0.15  # and of its notes
TWINS = 8  # notes
STILL = 4  # long notes
AMPS = ("crunch", "high_gain")  # through which a note does not die away
MACHINES = "machines"  # the library of what never had hands


def libraries(song: Song) -> set[str]:
    """The libraries that play in it, and in the records that it is made of."""
    used = set(song.sources)
    for track in song.tracks.values():
        kind = track.instrument
        if isinstance(kind, Sfz) and kind.pressed:
            used |= set(json.loads((kind.path.parent / RECORDS).read_text()))
        elif isinstance(kind, Sfz):
            both = [kind.path, *([kind.brother.path] if kind.brother else [])]
            used |= {str(path.relative_to(HOME)).split("/")[0] for path in both}
    return used


def to_credit(song: Song) -> list[str]:
    """Who has to be named when the piece is published, by the licences of its samples."""
    manifest = json.loads(MANIFEST.read_text())
    return sorted(
        f"{manifest[n]['credit']} ({manifest[n]['licence']})"
        for n in libraries(song)
        if "credit" in manifest.get(n, {})
    )


def _stale(song: Song) -> list[ear.Finding]:
    """The libraries that have changed since they were brought here."""
    if not (names := stale(sorted(libraries(song)), HOME)):
        return []
    said = f"this Levare has a newer {' and '.join(names)}: `levare setup {' '.join(names)}`"
    return [ear.Finding("warn", "sounds", said)]


def _halved(stem: Any, here: slice, some: Audio) -> Audio:
    """Some of a part, on its way, as its file will have it: in 16 bits and at half its height,
    because alone it may be louder than the master that held it down. It waits on a tape until it is
    known where the piece ends."""
    stem[:, here] = np.rint(some.clip(-2, 2) * (32767 / 2))
    return some


RINGS = 0.003  # of the full scale, -50 dB: what is under it had died away by itself
# Who strikes, by the names of the parts, and between which frequencies it has to be heard.
STRUCK = ("snare", "snares?|claps?", 2000, 5000), ("kick", "kicks?", 40, 110)
EMPTY = 0.5  # seconds that a piece may be over before its length is
SEEN = 0.07  # seconds: further from a cut than this, what begins is not with it


def _lasts(song: Song, desk: Desk) -> list[ear.Finding]:
    """Where the notes end in a piece that is to last so many seconds, and what ends it with them
    if they leave it empty before."""
    long = desk.master.length
    if not long:
        return []
    ends = song.seconds(song.end)
    last = song.seconds(max((n.start for t in song.tracks.values() for n in t.notes), default=0.0))
    said = f"the last note begins at {last:.1f} s of {long:g}, and the form ends at {ends:.1f}"
    if long - max(last + alter.RINGS, ends) > EMPTY:
        said += f". `fit(song, {long:g})`, of `levare.alter`, ends them with it"
    return [ear.Finding("ok", "length", said)]


def _drums(stirs: Mapping[str, Any], was: Mapping[str, float]) -> tuple[dict[str, float], str]:
    """How far the snare and the kick stand over all the rest where they strike, and whether they
    did in the piece that is held. `strokes` hears the master, and there a snare that stood 4 dB
    more moved it by half of one."""
    now, said = dict[str, float](), list[str]()
    for name, words, low, high in STRUCK:
        who = [part for part in stirs if own.says(part, words)]
        if not who or not np.isfinite(over := balance.stands(stirs, who, low, high)):
            continue
        now[name] = round(over, 1)
        before = f", and {was[name]:.1f} before" if name in was else ""
        said.append(f"the {name} {over:.1f} dB{before}")
    return now, "; ".join(said)


def _near_the_end(master: Audio) -> tuple[int, int]:
    """The quarter of a second before a master with a length begins to let go."""
    end = master.shape[1] - round(LET_GO * RATE)
    return max(0, end - RATE // 4), end


def _let_go(ending: ear.Finding) -> ear.Finding:
    """An ending that is cut short by the length that the piece was given: it was asked for."""
    said = ending.said.partition(",")[0]
    return ear.Finding("ok", "ending", f"{said}: `length` lets go of it there")


def _watched(film: Film | None, song: Song) -> list[ear.Finding]:
    """What the music does not see of the film."""
    if not film or not film.beats:
        return []
    far = nearest(film, song)
    out = []
    if quiet := [n for n in film.beats if far[n] > SEEN]:
        places = ", ".join(f"{n} on beat {film.beats[n]:g}" for n in quiet)
        out.append(ear.Finding("warn", "film", f"nothing begins with {places}"))
    else:
        worst = 1000 * max(far[n] for n in film.beats)
        said = f"something begins with each of the {len(film.beats)} on a beat, {worst:.0f} ms away"
        out.append(ear.Finding("ok", "film", f"{said} at most"))
    if loose := [n for n in film.cuts if n not in film.beats]:
        places = ", ".join(f"{n} at beat {film.beat(film.cuts[n].second):.2f}"
                           + (", and something begins there" if far[n] <= SEEN else "")
                           for n in loose)  # fmt: skip
        out.append(ear.Finding("ok", "film", f"on no beat: {places}"))
    return out


def _too_long(song: Song) -> list[ear.Finding]:
    """The notes that go on for longer than their recording does, where it could not be looped."""
    out = []
    for name, track in song.tracks.items():
        kind, long = track.instrument, outlasting(song, track)
        if long and isinstance(kind, Sfz) and not unending(kind):
            pitch, (asked, lasts) = max(long.items(), key=lambda said: said[1])
            said = f"{name} holds {NAMES[pitch % 12]}{pitch // 12 - 1} for {asked:.1f} s, and its"
            said += f" recording is good for {lasts:.1f}. Play it again before that"
            if more := sorted({*long} - {pitch}):
                some = ", ".join(f"{NAMES[key % 12]}{key // 12 - 1}" for key in more)
                said += f", and {some} too"
            out.append(ear.Finding("warn", "long", said))
    return out


def _unanswered(song: Song) -> list[ear.Finding]:
    """The curves that nobody hears."""
    out = []
    for name, track in song.tracks.items():
        if said := unanswered(track):
            hint = ". `fx.swell` in its channel makes a held note grow" if track.controls else ""
            out.append(ear.Finding("warn", "controls", f"{name}: {said}{hint}"))
    return out


def _inside(song: Song) -> dict[str, dict[str, Any]]:
    """What there is to say of the records that it is made of, by the part that plays each."""
    out, seen = {}, set[Path]()
    for name, track in song.tracks.items():
        kind = track.instrument
        if isinstance(kind, Sfz) and kind.pressed and kind.path not in seen:
            seen.add(kind.path)
            if (said := kind.path.parent / INSIDE).is_file():
                out[name] = json.loads(said.read_text())
    return out


def _unheard(song: Song) -> list[ear.Finding]:
    """What is wrong inside those records: from here each is one part, and nobody would notice."""
    return [
        ear.Finding("warn", "record", f"inside {name}: {wrong}")
        for name, said in _inside(song).items()
        for wrong in said["wrong"]
    ]


def _every(song: Song) -> list[tuple[str, Track]]:
    """Each part, and those whose short notes have a player of their own in two."""
    return [(name, part) for name, track in song.tracks.items() for part in parts(song, track)]


def _late(song: Song) -> list[ear.Finding]:
    """The parts whose short notes are played by recordings of long ones, that speak late."""
    out = []
    for name, track in song.tracks.items():
        kind = track.instrument
        if not isinstance(kind, Sfz) or not kind.tuned or kind.known or kind.short:
            continue
        if not (other := tongue.brother(kind.path)) or facts(kind)["attack"] < tongue.LATE:
            continue
        if (many := len(tongue.brief(song, track)[1].notes)) >= tongue.MANY:
            said = f"{name} has {many} short notes in recordings of long ones, that speak"
            said += f" {facts(kind)['attack']:.0f} ms late and swell: with"
            said += f' `Sfz("{kind.name}", short="{other.stem}")` it tongues them'
            out.append(ear.Finding("warn", "tongue", said))
    return out


def _again(song: Song) -> list[ear.Finding]:
    """The parts that are given away as a machine by one recording that comes back and back, or that
    two players play at once."""
    told, both, out = [], [], []
    plays: list[tuple[str, Sfz, list[tuple[float, int]]]] = []
    for name, track in _every(song):
        kind = track.instrument
        if not isinstance(kind, Sfz) or not kind.tuned or kind.known or not alone(kind.path):
            continue
        if MACHINES in kind.path.parts:  # who repeats itself for a living
            continue
        shift = kind.transpose + facts(kind)["octave"]
        played = [(on, key + shift, hard) for on, _, key, hard in song.played(track)]
        for other, its, notes in plays:
            same = its.path == kind.path and its.switch == kind.switch
            pedals = _pedals(track) and _pedals(song.tracks.get(other, track))
            if same and not pedals and (kind.fingers == 1 or kind.player == its.player):
                many = twins([(on, key) for on, key, _ in played], notes)
                both += [f"{other} and {name} {many}"] * (many >= TWINS)
        plays.append((name, kind, [(on, key) for on, key, _ in played]))
        many = repeated(played, kind.path) if kind.fingers == 1 else 0
        if many >= AGAIN and many > len(played) * AGAIN_OF:
            told.append(f"{name} {many}")
    if told:
        said = f"times that the same recording comes back within {SOON:g} s, as in a machine: "
        said += f"{', '.join(told)}. There is one for each note: with `Sfz(NAME, fingers=3)` those"
        out.append(ear.Finding("warn", "again", f"{said} of its neighbours take turns with it"))
    if both:
        said = f"notes where two players are one recording, twice as loud: {', '.join(both)}. Give"
        said += " each another: `Sfz(NAME, fingers=3, player=1)`, `player=2`"
        out.append(ear.Finding("warn", "twins", said))
    return out


def _stiff(song: Song, desk: Desk, lead: str | Sequence[str]) -> list[ear.Finding]:
    """The tunes of a guitar through its amplifier whose long notes hold as still as a key does."""
    out = []
    for name in feel.leads(lead):
        track, channel = song.tracks[name], desk.channels[name]
        chain = [*channel.fx, *(desk.buses[channel.bus].fx if channel.bus in desk.buses else [])]
        if not any(getattr(one, "__qualname__", "").split(".")[0] in AMPS for one in chain):
            continue
        together = Counter(round(note.start, 2) for note in track.notes)
        held = [
            (note.start, note.start + note.length)
            for note in track.notes
            if together[round(note.start, 2)] == 1
            and song.seconds(note.start + note.length) - song.seconds(note.start) >= breath.LONG
        ]
        moved = [beat for beat, bent in track.bends if bent]
        still = sum(not any(on <= beat < off for beat in moved) for on, off in held)
        if still >= STILL and still > len(held) / 2:
            said = f"{still} long notes of {name} hold as still as a key. A guitarist bends into"
            said += f' some, `song.tracks["{name}"].scoop(BEAT, by=-2, over=0.3)`, and shakes the'
            said += f' rest, `breathe(song, "{name}", shakes=0.9)`'
            out.append(ear.Finding("warn", "still", said))
    return out


def _pedals(track: Track) -> bool:
    return any(number == PEDAL and value >= 64 for _, number, value in track.controls)


def _hands(song: Song) -> list[ear.Finding]:
    """The tracks that are the hands of one player and sound as two pianos: a string that rings in
    one under the pedal is struck in the other, and the two of them beat."""
    some = [
        (
            name,
            track,
            [(on, off, key + track.instrument.transpose) for on, off, key in song.rings(track)],
        )
        for name, track in song.tracks.items()
        if isinstance(track.instrument, Sfz) and track.instrument.tuned and _pedals(track)
    ]
    met, out = list[str](), []
    for (one, first, rings), (two, second, others) in itertools.combinations(some, 2):
        a, b = cast("Sfz", first.instrument), cast("Sfz", second.instrument)
        if a.path != b.path or a.switch != b.switch:
            continue
        many = sum(
            any(key == its and on < off and at < until for on, off, key in rings)
            for at, until, its in others
        )
        if many >= TWINS and many > len(others) * AGAIN_OF:
            met += [name for name in (one, two) if name not in met]
            out.append(f"{one} and {two} {many}")
    if not out:
        return []
    said = f"notes on a string that rings in another track of the same piano: {', '.join(out)}. Two"
    said += " pianos on one chord cancel and beat, and it sounds dirty: once each has breathed,"
    said += f' `song.hands("piano", {", ".join(json.dumps(name) for name in met)})` makes them one'
    return [ear.Finding("warn", "hands", said)]


def _lowest(song: Song) -> float:
    """The frequency where the lowest part lives, but for its few deepest notes: under it there is
    nothing to miss."""
    lows = [
        float(np.percentile([note.pitch for note in track.notes], 10))
        for track in song.tracks.values()
        if track.notes and getattr(track.instrument, "tuned", True)
    ]
    return float(440 * 2 ** ((min(lows, default=0) - 69) / 12))


def _playing(song: Song) -> tuple[Song, list[ear.Finding]]:
    """The song without the parts that were left with nothing to play, as the toms when a `stop`
    takes the only stroke they had."""
    empty = [name for name, track in song.tracks.items() if not track.notes]
    if len(empty) == len(song.tracks):
        raise LevareError(f"{song.title} has no notes")
    said = f"{', '.join(empty)} left with nothing to play, and out of the piece"
    kept = {name: track for name, track in song.tracks.items() if name not in empty}
    return replace(song, tracks=kept), [ear.Finding("warn", "notes", said)] if empty else []


def _stayed(
    was: left.Left,
    now: left.Left,
    song: Song,
    desk: Desk,
    path: Path | None,
    master: Audio,
    stems: Mapping[str, Audio],
) -> ear.Finding:
    """What a run that holds the last one left as it was."""
    if not was.formed([name for name, _ in song.sections]):
        said = "no section has the name of one that was there, and nothing could be held"
        return ear.Finding("warn", "hold", said)
    moved = {name: float(np.median([*by.values()])) for name, by in was.moves_by(now).items()}
    there = left.changed(song, path, master, was, stems, moved) if path else ""
    said = "; ".join(filter(None, (was.told(song, desk), was.slipped(now), was.moved(now))))
    return ear.Finding("ok", "hold", ". ".join(filter(None, (said, there))))


def _sewn(joined: Seam) -> ear.Finding:
    """Whether the second turn sounds as the first one where one gives way to the other."""
    said = f"the turns differ by {joined.louder:+.1f} LU where they meet"
    said += f", and by {joined.apart:.0f} dB under the music in the wave"
    if abs(joined.louder) <= ALIKE:
        return ear.Finding("ok", "seam", said)
    return ear.Finding("warn", "seam", said + ". Something of the introduction goes on in the loop")


def _whole(short: list[Cue]) -> ear.Finding:
    """Whether what rang at the end of each piece had died away when it was cut."""
    if loud := [cue for cue in short if cue.left < TOLD]:
        said = ", ".join(f"{cue.name} {cue.left:.0f} dB" for cue in loud)
        return ear.Finding("warn", "tails", f"still ringing when cut, under their loudest: {said}")
    return ear.Finding("ok", "tails", f"{len(short)} cues, and each rings to its end")


def _say(found: list[ear.Finding]) -> None:
    for finding in found:
        print(f"[{finding.level:4}] {finding.check}: {finding.said}")


def read(
    song: Song,
    desk: Desk,
    folder: Path | str,
    lead: str | Sequence[str] = (),
    stems: bool = True,
    film: Film | None = None,
    loop: str | Sequence[str] = (),
    cues: bool = False,
) -> bool:
    """What `produce` can say without playing anything: `levare feel` puts it in its place."""
    if cues:
        apart(song)  # it says what is wrong with them
    if loop:
        song, desk = rounded(song, desk, loop)
    song, empty = _playing(song)
    desk = fitted(song, desk)
    found = [*empty, *ear.score_findings(song), *_watched(film, song), *_lasts(song, desk)]
    found += [
        *_stale(song),
        *_too_long(song),
        *_unanswered(song),
        *_again(song),
        *_hands(song),
        *_stiff(song, desk, lead),
        *_late(song),
        *_unheard(song),
    ]
    for name, track in _every(song):
        if isinstance(track.instrument, Sfz):
            shift = track.instrument.transpose + facts(track.instrument)["octave"]
            if missing := unplayable(track, shift):
                found.append(ear.Finding("fail", "range", f"{name}: {missing}"))
    _say(found)
    print(feel.told(song, feel.strips(song, lead, desk=desk)))
    if some := atlas.cast(song):
        print(f"\n{atlas.table(some)}")
    if signs := square.told(song):
        print(f"\n{signs}")
    return all(f.level != "fail" for f in found)


def fitted(song: Song, desk: Desk) -> Desk:
    """The desk for what plays. A channel that nobody plays in does no harm; a part without one
    does, and it may be one that nobody wrote: a drummer hits what is there."""
    if left := [name for name in song.tracks if name not in desk.channels]:
        spare = [name for name in desk.channels if name not in song.tracks]
        also = f" The desk has {', '.join(spare)}, that nobody plays." if spare else ""
        raise LevareError(
            f"{', '.join(left)} without a channel in the desk: give one to each. A human drummer"
            f' brings the pieces that you do not name, and "-" keeps one silent.{also}'
        )
    if wrong := desk.wrong(song):
        raise LevareError(wrong)
    _ = desk.master.aim  # a genre or a file that is not there
    plays = {name: channel for name, channel in desk.channels.items() if name in song.tracks}
    some = {name: [duck for duck in by if duck.by in plays] for name, by in desk.pushed.items()}
    ducks: dict[str, Duck | Sequence[Duck]] = {n: by for n, by in some.items() if by and n in plays}
    return replace(desk, channels=plays, ducks=ducks)


def produce(
    song: Song,
    desk: Desk,
    folder: Path | str,
    lead: str | Sequence[str] = (),
    stems: bool = True,
    film: Film | None = None,
    loop: str | Sequence[str] = (),
    cues: bool = False,
) -> bool:
    """Writes the piece in the folder and says what it measures, on the screen and in `report.txt`.
    True when nothing failed. With a film, that film with the music on it too. With a `loop`, a
    section or some that follow each other, the piece has no end: they go round for ever, and one
    turn of them is in a file of its own. With `cues`, each section is a short piece of its own, in
    a file that has all of its tail."""
    if loop and film:
        raise LevareError("a film ends, and a loop does not: one of the two")
    if cues and (loop or film):
        raise LevareError("`cues` makes a piece of each section: it goes with no loop and no film")
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    report = folder / "report.txt"
    fresh = not WHOLE and report.is_file() and time.time() - report.stat().st_mtime < FRESH
    told = _Told(sys.stdout, report.read_text() if fresh else "")
    _closed(song)
    try:
        with redirect_stdout(told):
            return _produced(song, desk, folder, lead, stems, film, loop, cues)
    finally:
        report.write_text(told.kept.getvalue())
        if told.held:
            print(f"{news(told.before, told.held)}\n[news] the rest is as before, in {report}")


def _closed(song: Song) -> None:
    """A song with no form ends with its last note. With no end at all nothing sounds in any
    section, and a balance of what does not sound is silence."""
    notes = [note for track in song.tracks.values() for note in track.notes]
    song.end = song.end or max((note.start + note.length for note in notes), default=0.0)


class _Told(io.TextIOBase):
    """What is said, on its way to the screen: whoever comes back later does not have to play all of
    it again to read it. Once the piece is mixed, and if it is known what was said of it before,
    the rest is held: only what is new in it has to be read."""

    def __init__(self, screen: TextIO, before: str = "") -> None:
        self.screen, self.kept, self.before, self.held = screen, io.StringIO(), before, ""

    def write(self, text: str) -> int:
        self.kept.write(text)
        if self.held or (self.before and text.startswith(OK_OR_NOT)):
            self.held += text
            return len(text)
        return self.screen.write(text)

    def flush(self) -> None:
        self.screen.flush()


def _turns(song: Song, was: left.Left | None) -> Turns:
    """Which of its recordings each note is to be, by the piece that is held."""
    folder = CACHE.parent / "held"
    if not was:
        return Turns(folder)

    def then(at: float) -> float | None:
        found, _ = was.then(song, song.beat(max(0.0, at - LEAD_IN)))
        return None if found is None else found + LEAD_IN

    same = {name for name, part in song.tracks.items() if was.played(name, part.instrument)}
    return Turns(folder, {name: some for name, some in was.turns.items() if name in same}, then)


def _begun(
    song: Song, clock: Song, desk: Desk, lead: str | Sequence[str], turns: Turns
) -> tuple[dict[str, Job], list[ear.Finding], list[str], dict[str, str]]:
    """What is to be played, what the instruments lack for it, who has to be named and which of
    its recordings each note is, to be written beside the piece. Meanwhile this process loads the
    filters, which takes as long, and those who mix are born with them."""

    def work(what: str) -> Any:
        if what == "filters":
            return import_module("scipy.signal")
        told = [
            *_stale(song), *_too_long(song), *_unanswered(song), *_again(song), *_hands(song),
            *_stiff(song, desk, lead), *_late(song), *_unheard(song),
        ]  # fmt: skip
        return asked(clock, turns=turns), told, to_credit(song), turns.now

    done: Any = dict(aside(work, ["filters", "score"], here=["filters"]))["score"]
    return cast("tuple[dict[str, Job], list[ear.Finding], list[str], dict[str, str]]", done)


def _produced(
    song: Song, desk: Desk, folder: Path, lead: str | Sequence[str], stems: bool, film: Film | None,
    loop: str | Sequence[str], cues: bool,
) -> bool:  # fmt: skip
    if loop:
        song, desk = rounded(song, desk, loop)
    song, empty = _playing(song)
    at_hand(song)
    desk = fitted(song, desk)
    held = folder if HOLD is True else Path(HOLD or folder)
    was = left.read(held := left.where(held, folder.name)) if HOLD else None
    if HOLD and not was:
        some = " or ".join(f"`--hold {one}`" for one in left.inside(held))
        said = f"say which piece: {some}" if some else "run it once as it was, and then change it"
        raise LevareError(f"nothing to hold in {held}: {said}")
    begun, clock = time.monotonic(), apart(song) if cues else song
    asks, lacks, named, turns = _begun(song, clock, desk, lead, _turns(song, was))
    takes = render(clock, jobs=asks)
    played = time.monotonic()

    def taker(part: str, audio: Audio) -> dict[str, Any]:
        """All that is asked of each part, while it goes by."""
        out: dict[str, Any] = {}
        if stems:
            out["stem"] = Tape(audio.shape, np.int16)
            audio = each(audio, partial(_halved, out["stem"]))
        if part not in desk.channels:
            for _ in flowing(audio):
                pass
            return out
        looks, tune, weighs = [], [], []
        for rows in spectra(audio, balance.SIZE, around=True):
            looks.append(balance.banded(rows))
            weighs.append(looks[-1].sum(1))
            if lead:
                tune.append(ear.presence(rows.mean(0)))
        return out | {
            "stirs": balance.spread(looks),
            "weighs": np.concatenate(weighs),
            "heard": np.concatenate(tune).T if lead else 0,
        }

    mixed = mixdown(clock, desk, takes, taker, was)
    how, master = desk.master, settled(mixed.master)
    print(f"[mix] played in {played - begun:.0f} s, mixed in {time.monotonic() - played:.0f} s")
    joined = seam(song, master) if isinstance(song, Round) else None
    if joined:
        master = joined.sew(master)
    short, placed, bars = list[Cue](), song, master  # as it is in the file, and by its bars
    if isinstance(clock, Apart):
        short, bars = cut(clock, master), written(clock, master)
        placed = replace(clock, starts=[cue.place / RATE for cue in short])
        master = packed(short, master)
    elif not joined:
        let_go(master)
    name = files.named(song.title)
    path = folder / f"{name}.wav"
    if was and mixed.left:
        before = held / path.name if placed is song else None
        alone = {part: some["stem"] for part, some in mixed.taken.items() if stems}
        empty.append(_stayed(was, mixed.left, clock, desk, before, master, alone))
    files.save(path, master, "PCM_24")
    stirs = {part: mixed.taken[part]["stirs"] for part in desk.channels}
    strikes, drums = _drums(stirs, was.stands if was else {})
    if mixed.left:
        mixed.left.turns, mixed.left.stands = turns, strikes
        mixed.left.write(folder)
    heard = {part: mixed.taken[part]["heard"] for part in desk.channels}
    tune = [note for part in feel.leads(lead) for note in song.tracks[part].notes]
    jobs: dict[str, Callable[[], Any]] = {
        "mp3": lambda: export_mp3(path, song.title, how.ceiling),
        "measure": lambda: ear.measure(
            path, how.aim, how.loud, how.ceiling, master, _lowest(song),
            partial(balance.living, stirs),
            {part: Moved(short, tape) if short else tape
             for part, tape in ((part, takes.tape(part)) for part in takes)},
            {part: Moved(short, some["stem"]) if short else some["stem"]
             for part, some in mixed.taken.items() if stems},
            partial(
                balance.filled,
                {part: mixed.taken[part]["weighs"] for part in desk.channels},
                feel.leads(lead),
            ),
            desk.dusty,
            any(own.says(name, "snares?|claps?") for name in song.tracks),
        ),
        "rows": lambda: feel.strips(song, lead, bars),
        "bars": lambda: (ear.faint(bars, song), ear.compare_sections(bars, song)),
        "score": lambda: [*ear.score_findings(song), *_watched(film, song)],
        "picture": lambda: picture(path, folder / f"{name}.png", placed, master, how.aim),
    }  # fmt: skip
    if joined:
        turn = joined.turn(master)
        jobs["turn"] = lambda: files.save(folder / f"{name}-loop.wav", turn, "PCM_24")
        jobs["packed"] = lambda: files.save(folder / f"{name}-loop.ogg", turn, "VORBIS")
    if short:
        (folder / "cues").mkdir(exist_ok=True)
        (folder / f"{name}-cues.json").write_text(listed(short) + "\n")
        for cue in short:
            one = folder / "cues" / files.named(cue.name)
            wave = between(master, cue.place, cue.place + cue.size)
            jobs[f"{one}.wav"] = partial(files.save, one.with_suffix(".wav"), wave, "PCM_24")
            jobs[f"{one}.ogg"] = partial(files.save, one.with_suffix(".ogg"), wave, "VORBIS")
        for old in [*(folder / "cues").glob("*.wav"), *(folder / "cues").glob("*.ogg")]:
            if old.stem not in {files.named(cue.name) for cue in short}:
                old.unlink()
    if tune:
        jobs["clear"] = lambda: followed(song, tune, bars)
    if film:
        jobs["film"] = lambda: dressed(film, master, path, max(how.loud, -16), how.ceiling)
    if stems:
        (folder / "stems").mkdir(exist_ok=True)
        (folder / "midi").mkdir(exist_ok=True)
        for part, some in mixed.taken.items():
            file, wave = folder / "stems" / f"{part}.flac", settled(some["stem"])
            if joined:
                wave = joined.sew(wave)
            else:
                wave = packed(short, wave) if short else let_go(between(wave, 0, master.shape[1]))
            jobs[f"stem {part}"] = partial(files.save, file, wave)
        # A part that is no longer in the piece would be taken for one that is.
        for old in [*(folder / "stems").glob("*.flac"), *(folder / "midi").glob("*.mid")]:
            if old.stem.removeprefix("return-") not in {*desk.channels, *desk.returns}:
                old.unlink()

        def scores() -> None:
            for part in song.tracks:
                (folder / "midi" / f"{part}.mid").write_bytes(whole(song, part))
            (folder / f"{name}.mid").write_bytes(whole(song))

        jobs["midi"] = scores
    # Most of these are an encoder that goes over a file: small, and more of them fit at once.
    done = dict(aside(lambda job: jobs[job](), jobs, hands=2 * HANDS))
    if stems:
        loud = {part: float(some.mean()) for part, some in stirs.items()}
        own.sign(folder / "stems", song, desk, loud, [path, path.with_suffix(".mp3")])
    faint, levels = done["bars"]
    found = [*empty, *done["score"], *_lasts(song, desk), *lacks, *faint]
    found += done["measure"]
    if how.length and np.abs(between(master, *_near_the_end(master))).max() > RINGS:
        found = [_let_go(f) if f.check == "ending" and f.level == "warn" else f for f in found]
    if done["mp3"]:
        said = f"all of it {-done['mp3']:.2f} dB under the WAV, for its peaks to stay under"
        found.append(ear.Finding("ok", "mp3", f"{said} {how.ceiling:g} dBTP"))
    if not joined and not short:
        found += ear.goodbye(master, song)
    wrong = balance.complaints(clock, stirs, mixed.balance) + balance.jumps(clock, stirs)
    found += [ear.Finding("warn", "balance", said) for said in wrong]
    if drums:
        found.append(ear.Finding("ok", "drums", f"over all the rest, where they strike: {drums}"))
    if joined:
        found = [f for f in found if f.check != "ending"] + [_sewn(joined)]
    if short:
        # A cue may stop as it likes.
        found = [f for f in found if f.check != "ending" or f.level != "warn"] + [_whole(short)]
    _say(found)
    if short:
        print(table(short))
        print(f"[cue] each is alone in cues/, and {name}-cues.json says where it is in {name}")
    if joined:
        a, b = joined.start / RATE, joined.stop / RATE
        print(f"[loop] play {name} from its start, and at {b:.4f} s go back to {a:.4f}, for ever:"
              f" samples {joined.stop} and {joined.start}")  # fmt: skip
        print(f"[loop] {name}-loop.wav and .ogg are one turn, {b - a:.4f} s, that goes round whole")
    if film:
        print(f"[film] {done['film']}")
    print(feel.told(song, done["rows"] | ({"clear": done["clear"]} if tune else {})))
    groups = {bus: [n for n, one in desk.channels.items() if one.bus == bus] for bus in desk.buses}
    print("\n" + balance.told(clock, stirs, mixed.balance, groups), end="\n\n")
    for part, inside in _inside(song).items():
        print(f"inside {part}, as its own desk left it\n{inside['heard']}\n")
    print("[form]", "  ".join(f"{n} {level}" for n, level in levels))
    for part in feel.leads(lead):
        covers = [f"{n} {share}%" for n, share in ear.masking(heard, part)[:5]]
        print(f"[mask] over {part} in its own bands: {'  '.join(covers)}")
    (folder / "credits.txt").write_text("\n".join(named) + "\n" if named else "Nobody to credit.\n")
    minutes, seconds = divmod(round(master.shape[1] / RATE), 60)
    spent = time.monotonic() - begun
    print(f"[done] {path}, {minutes}:{seconds:02d} long, in {spent:.0f} s")
    if not short and master.shape[1] >= habits.SHORT * RATE:
        mine = habits.of(song)
        if said := habits.again(mine):
            print(f"[habits] {said}")
        habits.keep(mine)
    piece = pieces.of(asked := str(desk.master.like or desk.master.genre))
    # A genre may be wider than the style of its piece: a reggaeton is a hiphop, and no boom bap.
    if piece and (desk.master.like or piece.styles[0] == asked):
        print(f"[next] beside {piece.name}, that is published: "
              f"levare check {path} --like {piece.styles[0]}")  # fmt: skip
    return all(f.level != "fail" for f in found)
