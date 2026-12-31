"""Turns a track into sound: sfizz plays samples, Surge XT plays synths. Each take is cached."""

import hashlib
import json
import lzma
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from bisect import bisect_right
from collections.abc import Collection, Iterator, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import suppress
from dataclasses import asdict, dataclass, replace
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING, Any, cast

import mido

from levare import tonewheel
from levare.errors import LevareError
from levare.score import NAMES, PEDAL, Events, Song, Track
from levare.sfz import GONE, damped, forget, inspect, plays, ranges, restruck, sounding
from levare.sounds import HOME, ROOT, AwayError, Say, lacking
from levare.still import stopped
from levare.system import MAC
from levare.wheel import bent, slid, turned

if TYPE_CHECKING:  # to name an instrument takes no arithmetic, and numpy is slow to load
    from levare.dsp import Audio
    from levare.tape import Take
    from levare.touch import Hand, Row
    from levare.turns import Turns

RATE = 48_000
SOUNDS = HOME
# An image brings the sampler, and the sounds are in a place that outlives it.
BIN = Path(os.environ.get("LEVARE_BIN", ROOT / "bin"))
SFIZZ = BIN / "sfizz_render"
SURGE = ROOT / "surge" / "lib" / "vst3" / "Surge XT.vst3"
PATCHES = ROOT / "surge" / "share" / "surge-xt"
LEARNT = Path(__file__).parent / "data" / "facts.json.xz"  # of the library, by whoever made this
CACHE = Path.home() / ".cache" / "levare" / "takes"
CACHE_BYTES = 3 << 30
SHARE = 4  # and of what the disk has free, no more than one part of these
LOOPS = 30  # days that the loops of an instrument that nobody plays are kept
RECENT = 600  # seconds that a take is let be since it was asked for: a piece may be reading it
WORKERS = int(os.environ.get("LEVARE_WORKERS", min(5, os.cpu_count() or 1)))
VERSIONS = {"Sfz": "2", "Surge": "3"}  # of how each player is asked
CATALOGUE = ROOT / "catalogue.json"
_writes = threading.Lock()  # one at a time in it
RECORDS = "libraries.json"  # beside a record of one's own: what plays in it
INSIDE = "inside.json"  # and who is heard there, and who is not
LEGATO = 0.8  # the play mode of Surge with one voice, that slides only between notes that touch
BEFORE = 0.05  # seconds: a bend that is so near to the next note belongs to it
RANK = {"note_off": 0, "note_on": 2}  # of what happens at once
LEAD_IN = 0.15  # seconds of room before the first beat, so that a slow attack can start early


def records() -> Path:
    """Where the records are that `chop` presses."""
    return CACHE.parent / "records"


class RenderError(LevareError):
    pass


class SilentError(RenderError):
    """Nothing sounds in what a `track` plays."""

    track = ""


@dataclass(frozen=True)
class Sfz:
    """An SFZ of the sound library, by its path or by any part of it that names only one. With
    `glide`, in milliseconds, it has one voice, and slides from a note to the next when they
    touch."""

    name: str
    switch: int | None = None  # keyswitch held before the first note
    controls: tuple[tuple[int, int], ...] = ()  # where each CC starts
    transpose: int = 0
    tuned: bool = True  # False for a kit, whose keys are pieces and not notes
    release: float = 0  # seconds that a note rings once it is let go, or as its file says
    fingers: int = 1  # recordings that take turns for a note, where there was only one for each
    player: int = 0  # which of them comes first: two in unison have to differ
    glide: float = 0
    short: str = ""  # who plays the short notes: "ClarinetStac" for "ClarinetSus"

    @property
    def path(self) -> Path:
        return find(self.name, SOUNDS, ".sfz")

    @property
    def brother(self) -> "Sfz | None":
        """The one that plays the short notes."""
        if not self.short:
            return None
        return replace(self, name=self.short, switch=None, controls=(), glide=0, short="")

    @property
    def plain(self) -> "Sfz":
        """The same with nothing that Levare does to its file, as an audition listens to it."""
        return replace(self, transpose=0, release=0, fingers=1, player=0, glide=0, short="")

    @property
    def pressed(self) -> bool:
        """Whether it is a record that Levare made."""
        return self.name.startswith(str(records()))

    @property
    def known(self) -> bool:
        """Whether Levare made it, a record or the organ: it is on time, in tune, and as loud as it
        was made, so nobody has to listen to it."""
        return self.pressed or self.name == tonewheel.NAME


@dataclass(frozen=True)
class Surge:
    """A Surge XT patch by name, with any of its parameters set on top (0 to 1). With `glide`, in
    milliseconds, it has one voice, and slides from a note to the next when they touch."""

    name: str
    set: tuple[tuple[str, float], ...] = ()
    transpose: int = 0
    glide: float = 0
    tuned: bool = True  # False for a drum, whose keys are not notes

    @property
    def settings(self) -> tuple[tuple[str, float], ...]:
        """All that is set on top of the patch, in both of its halves for a glide."""
        if not self.glide:
            return self.set
        slow = min(1.0, max(0.0, (math.log2(self.glide / 1000) + 8) / 10))
        slides = ((f"{half}_{what}", value) for half in "ab"
                  for what, value in (("play_mode", LEGATO), ("portamento", slow)))  # fmt: skip
        return (*slides, *self.set)

    @property
    def path(self) -> Path:
        return find(self.name, PATCHES, ".fxp")


type Instrument = Sfz | Surge
# Who plays, from which file, the notes, how many seconds, and where the take is kept.
type Job = tuple[Instrument, Path, bytes, float, Path]


@lru_cache(maxsize=4)
def instruments(root: Path, suffix: str) -> dict[Path, str]:
    """What can be played, by path. An SFZ that another includes is a part, not an instrument."""
    if suffix == ".sfz":
        tonewheel.put(root)
    paths = {
        Path(folder, name): os.path.relpath(os.path.join(folder, name), root)  # noqa: PTH118
        for folder, _, names in _walked(root)
        for name in names
        if name.endswith(suffix)
    }
    paths = dict(sorted(paths.items()))
    if suffix != ".sfz":
        return paths
    # Many say the same of the same folder, and to follow a path to its end is slow.
    said = {
        (path.parent, name)
        for path in paths
        for name in re.findall(r'#include\s+"([^"]+)"', path.read_text(errors="replace"))
    }
    parts = {(folder / name.replace("\\", "/")).resolve() for folder, name in said}
    # A part includes from the folder of the instrument, so its own includes resolve elsewhere.
    loose = {p.name for p in parts}
    whole = {p: n for p, n in paths.items() if p not in parts and p.name not in loose}
    return {p: n for p, n in whole.items() if plays(p)}


def _walked(root: Path) -> Iterator[tuple[str, list[str], list[str]]]:
    """All the folders but those of a library that is still being unpacked."""
    for folder, inside, names in os.walk(root):
        if folder == str(root):
            inside[:] = [name for name in inside if name[0] != "."]
        yield folder, inside, names


@lru_cache(maxsize=4)
def away(root: Path) -> dict[Path, str]:
    """The instruments of the libraries that are not here, as `instruments` will say them."""
    if root != SOUNDS or not (gone := set(lacking())):
        return {}
    names = (key.removeprefix("sounds/") for key in learnt())
    return {root / name: name for name in names if name.split("/")[0] in gone}


def find(name: str, root: Path, suffix: str) -> Path:
    if (root / name).is_file():
        return root / name
    wanted = name.lower().removesuffix(suffix)
    # With those that are not here, so that a name says the same one on any computer.
    known = instruments(root, suffix) | away(root)
    paths = {p: n.lower().removesuffix(suffix) for p, n in known.items()}
    found = [p for p, said in paths.items() if wanted in said]
    # The one that ends in that name wins over the ones that hold it, and the factory over guests.
    found = [p for p in found if f"/{paths[p]}".endswith(f"/{wanted}")] or found
    found = [p for p in found if "factory" in paths[p]] or found
    if len(found) != 1:
        if not found and suffix == ".fxp" and not root.exists():
            raise RenderError("there is no Surge XT here: `levare setup`, see the README")
        if not found:
            raise RenderError(f"nothing is called {name!r}: `levare find` lists what there is")
        some = "\n  ".join(str(p.relative_to(root)) for p in sorted(found)[:20])
        raise RenderError(f"{name!r} names {len(found)} instruments\n  {some}")
    if found[0] in away(root):
        raise AwayError([known[found[0]].split("/")[0]], repr(name))
    return found[0]


def at_hand(song: Song) -> None:
    """Says at once all the libraries that a song plays with and are not here."""
    gone: list[str] = []
    for track in song.tracks.values():
        try:
            _ = cast(Instrument, track.instrument).path
        except AwayError as lost:
            gone += lost.names
    if gone:
        raise AwayError(gone)


def _shifted(message: mido.Message, by: int) -> mido.Message:
    return message.copy(note=message.note + by) if by and hasattr(message, "note") else message


def _played(
    command: list[str | Path], asked: str | None = None, around: dict[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    """Runs a player to its end, for as long as the longest piece could need."""
    try:
        return subprocess.run(
            command, input=asked, stdin=None if asked else subprocess.DEVNULL, env=around,
            check=False, capture_output=True, text=True, timeout=900,
        )  # fmt: skip
    except FileNotFoundError:
        raise RenderError("the players are not installed: run `levare setup`") from None
    except subprocess.TimeoutExpired:
        raise RenderError("the player did not finish in 15 minutes") from None


def _sfizz(path: Path, midi: bytes, out: Path) -> None:
    if path.stem == tonewheel.NAME:
        import soundfile

        soundfile.write(out, tonewheel.play(midi, RATE), RATE, "FLOAT")
        return
    score = out.with_suffix(".mid")
    score.write_bytes(midi)
    run = _played(
        [
            *(SFIZZ, "--sfz", path, "--midi", score, "--wav", out, "--float"),
            *("-s", str(RATE), "-q", "3", "-p", "256"),
        ]
    )
    if run.returncode or not out.exists():
        raise RenderError(f"sfizz failed on {path.name}: {(run.stderr or run.stdout)[-400:]}")


def _surge(kind: Surge, midi: bytes, length: float, out: Path) -> None:
    """In a process of its own: a plugin that crashes takes its take with it and nothing else."""
    asked = {
        **{"patch": str(kind.path), "set": kind.settings, "midi": midi.hex(), "length": length},
        **{"out": str(out), "home": str(ROOT / "surge" / "home")},
    }
    around = stopped(BIN, f"{kind}".encode() + midi)
    run = _played(
        [sys.executable, "-m", "levare.surge", SURGE, str(RATE)], json.dumps(asked), around
    )
    if "No module named 'pedalboard'" in run.stderr:
        raise RenderError("synths need the `synths` extra of levare: see its README")
    if run.returncode:
        raise RenderError(f"Surge failed: {run.stderr.strip()[-600:]}")


def _take(
    kind: Instrument, path: Path, midi: bytes, length: float, kept: Path, folder: Path
) -> None:
    """Plays a take from the file of an instrument and keeps it, unless nothing sounds in it."""
    import soundfile

    fresh = folder / kept.name
    if isinstance(kind, Surge):
        _surge(kind, midi, length, fresh)
    else:
        _sfizz(path, midi, fresh)
    with soundfile.SoundFile(fresh) as take:
        if take.samplerate != RATE:
            raise RenderError(f"it came out at {take.samplerate} Hz")
        if max(abs(block).max() for block in take.blocks(1 << 16, dtype="float32")) < 1e-4:
            raise SilentError(f"{kind.name} is silent")
    whole = fresh.with_suffix(".whole")
    _hollow(fresh, whole)
    whole.rename(kept)


def _hollow(take: Path, copy: Path) -> None:
    """Most of a take is silence, and written as a hole it takes no room on the disk."""
    if not MAC:
        command = ["cp", "--sparse=always", str(take), str(copy)]
        subprocess.run(command, stdin=subprocess.DEVNULL, check=True)
        return
    with take.open("rb") as whole, copy.open("wb") as out:
        while block := whole.read(1 << 16):
            if block.count(0) == len(block):
                out.seek(len(block), os.SEEK_CUR)
            else:
                out.write(block)
        out.truncate()


def claimed(take: Path) -> bool:
    """Whether a take is there, and from now on it is asked for: nobody lets go of it."""
    try:
        os.utime(take)
    except FileNotFoundError:
        return False
    return True


def _prune(needed: set[Path]) -> None:
    """Lets go of the oldest takes over the limit, and of none that is about to be read, here or by
    another piece that is rendered at the same time."""
    found, now = [], time.time()
    for take in (*CACHE.glob("*.wav"), *CACHE.glob("*.json")):
        with suppress(FileNotFoundError):  # another piece, that plays now, let go of it first
            found.append((take.stat(), take))
    held = sum(said.st_blocks * 512 for said, _ in found)
    most = min(CACHE_BYTES, (shutil.disk_usage(CACHE).free + held) // SHARE)
    total = 0
    for said, take in sorted(found, key=lambda one: one[0].st_mtime, reverse=True):
        total += said.st_blocks * 512
        if total > most and take not in needed and now - said.st_mtime > RECENT:
            take.unlink(missing_ok=True)


def _known() -> dict[str, dict[str, Any]]:
    return json.loads(CATALOGUE.read_text()) if CATALOGUE.exists() else {}


def _learnt(key: str, what: dict[str, Any]) -> None:
    """Whole or not at all: another piece may be reading it, or have written in the meantime."""
    with _writes:
        new = CATALOGUE.with_suffix(f".{os.getpid()}")
        new.write_text(json.dumps(_known() | {key: what}, indent=1, sort_keys=True) + "\n")
        new.replace(CATALOGUE)


def beside(held: Sfz, struck: Sfz) -> float:
    """What the recordings of the short notes lack to be as loud as the long ones, in dB."""
    from levare.audition import lacking

    key = f"{held.path.relative_to(ROOT)} beside {struck.path.relative_to(ROOT)}"
    if not (found := _known().get(key)):
        found = {"dB": lacking(held.plain, struck.plain)}
        _learnt(key, found)
    return float(found["dB"])


def signed(path: Path) -> str:
    """What tells a file from another of the same name."""
    return hashlib.sha256(path.read_bytes()).hexdigest()[:12]


@lru_cache(maxsize=1)
def learnt() -> dict[str, Any]:
    """What is known of the library before anybody plays it."""
    if not LEARNT.exists():
        return {}
    known: dict[str, Any] = json.loads(lzma.decompress(LEARNT.read_bytes()))
    return known


def _named(plain: Instrument) -> str:
    """Under which name it is kept what is known of one, that is not transposed."""
    key = str(plain.path.relative_to(ROOT))
    # A keyswitch or a parameter makes another sound of the same file.
    settings = {k: v for k, v in asdict(plain).items() if k in ("switch", "controls", "set") and v}
    if isinstance(plain, Surge) and plain.settings:
        settings["set"] = [*plain.settings, "heard"]  # what was learnt before had not heard them
    return f"{key} {json.dumps(settings, sort_keys=True)}" if settings else key


def facts(instrument: Instrument, struck: Collection[int] = ()) -> dict[str, Any]:
    """What an audition found: the octave it is off by, how long it takes to speak, and what it
    lacks for a stronger note to be louder: all of it, or each of the pieces that are `struck`."""
    from levare.audition import hand, holds, keys, learn, pieces

    if isinstance(instrument, Sfz) and instrument.known:
        return {"octave": 0, "attack": 0, "hand": [], "even": [], "late": [], "tune": []}

    # Without its transposition, which an audition would take for a wrong octave and undo.
    tuned = instrument.tuned
    plain = instrument.plain if isinstance(instrument, Sfz) else replace(instrument, transpose=0)
    key = _named(plain)
    old: dict[str, Any] = _known().get(key, {})
    # The instruments of the library come with what is known of them.
    given = learnt().get(key, {})
    if given and given["file"] == signed(plain.path):
        pieces_ = given.get("pieces", {}) | old.get("pieces", {})
        old = given | old | ({"pieces": pieces_} if pieces_ else {})
    already = old
    strange = old.get("way", 1) < 3 and any(abs(c or 0) > 100 for c in old.get("cents", ()))
    if strange or not old:
        old = learn(plain)
    # What was learnt by an older one lacks what is asked since.
    if "still" not in old:
        old = old | holds(plain, old["keys"])
    if tuned and "hand" not in old:
        old = old | {"hand": hand(plain, old["keys"])}
    if tuned and "tune" not in old:
        old = keys(plain, old["cents"], any(old["still"]), old["octave"]) | old
    heard = old.get("pieces", {})
    if isinstance(plain, Sfz) and (fresh := [n for n in struck if str(n) not in heard]):
        old = old | {"pieces": heard | pieces(plain, fresh)}
    if old != already:
        _learnt(key, old)
    return old if tuned else old | {"octave": 0, "hand": [], "even": [], "late": [], "tune": []}


def pitched(track: Track) -> bool:
    """Whether its keys are notes. The key of a kit is a piece, and that of a synthetic drum struck
    always on the same one says nothing either, nor that of a wind that rises."""
    kind = track.instrument
    if not getattr(kind, "tuned", True):
        return False
    if not isinstance(kind, Surge) or len({note.pitch for note in track.notes}) != 1:
        return True
    try:
        told = kind.path.stem.lower()
        return kind.path.parent.name not in ("Drums", "Percussion", "FX") and not any(
            word in told for word in ("noise", "whoosh", "riser")
        )
    except LevareError:  # it is not here
        return True


def unplayable(track: Track, shift: int) -> str:
    """The notes that the instrument has no sample for, if any: they would be silence in the mix."""
    kind = track.instrument
    if not isinstance(kind, Sfz):
        return ""
    keys, asked = sounding(kind.path, kind.switch), {n.pitch + shift for n in track.notes}
    if not (missing := sorted(asked - keys)):
        return ""
    said = ", ".join(f"{NAMES[n % 12]}{n // 12 - 1} ({n})" for n in (k - shift for k in missing))
    every = inspect(kind.path)
    has = [switch for switch in every["under"] if asked <= sounding(kind.path, switch)]
    other = f"; with switch={has[0]} it plays {every['switches'][has[0]] or 'them'}" if has else ""
    return f"{kind.name} cannot play {said}, only {ranges({k - shift for k in keys})}{other}"


def unanswered(track: Track) -> str:
    """The controls that are sent to an instrument that does nothing with them, if any."""
    kind = track.instrument
    if not isinstance(kind, Sfz):
        return ""
    answers = inspect(kind.path)["answers"]
    sent = {number for _, number, _ in track.controls} | {number for number, _ in kind.controls}
    if not (lost := sorted(sent - answers)):
        return ""
    said = " and ".join(f"CC {number}" for number in lost)
    return f"{kind.name} does nothing with {said}: `levare show` says what it answers to"


def outlasting(song: Song, track: Track) -> dict[int, tuple[float, float]]:
    """The notes that are held for longer than their recording is good for: how long, and that."""
    kind = track.instrument
    if not isinstance(kind, Sfz) or not kind.tuned or not track.notes:
        return {}
    known, out = facts(kind), dict[int, tuple[float, float]]()
    if not any(known.get("still", ())):
        return {}
    for note in track.notes:
        asked = song.lasts(note)
        key = note.pitch + kind.transpose + known["octave"]
        near = min(range(len(known["keys"])), key=lambda i: abs(known["keys"][i] - key))
        # In the last half second the player is letting go.
        good = known["lasts"][near] - 0.5
        if known["still"][near] and asked > max(good, out.get(note.pitch, (0.0, 0.0))[0]):
            out[note.pitch] = asked, good
    return out


def played_from(song: Song, track: Track, kind: Instrument) -> Path:
    """The file that plays a track: its own, or one whose notes have no end when it needs them, and
    in which the strength of a note counts as in the others."""
    from levare.touch import evened

    path = (unending(kind) if outlasting(song, track) else None) or kind.path
    if not isinstance(kind, Sfz) or kind.known:
        return path
    known = facts(kind)
    hands: dict[int | None, Hand] = {None: known["hand"]}
    if not kind.tuned:
        struck = sorted({note.pitch + kind.transpose for note in track.notes})
        found = facts(kind, struck)["pieces"]
        hands = {key: found[str(key)] for key in struck}
    asked = known.get("even", ()), known.get("tune", ())
    return evened(path, hands, CACHE.parent / "held", *asked)


def unending(kind: Instrument) -> Path | None:
    """The file of an instrument whose recordings go round, if they can."""
    from levare.held import endless

    return endless(kind.path, CACHE.parent / "held")


class Takes(Mapping[str, "Audio"]):
    """Every track as stereo audio of one length, tail included. Each is read from the disk when
    it is asked for: a long piece of many parts would not fit in memory whole."""

    def __init__(self, paths: dict[str, Path], size: int) -> None:
        self.paths, self.size = paths, size

    def __getitem__(self, name: str) -> "Audio":
        from levare.tape import whole

        return whole(self.tape(name))

    def tape(self, name: str) -> "Take":
        """The same, to be read a slice at a time."""
        from levare.tape import Take

        return Take(self.paths[name], round(LEAD_IN * RATE), self.size)

    def __iter__(self) -> Iterator[str]:
        return iter(self.paths)

    def __len__(self) -> int:
        return len(self.paths)


def parts(song: Song, track: Track) -> list[Track]:
    """The part, or the two that its long notes and its short ones are when each has a player. A
    short note that nobody recorded short is played by the long ones."""
    kind = track.instrument
    if not isinstance(kind, Sfz) or not (brother := kind.brother):
        return [track]
    from levare.tongue import brief

    held, struck = brief(song, track)
    there = sounding(brother.path, brother.switch) if struck.notes else frozenset()
    shift = brother.transpose + (facts(brother)["octave"] if struck.notes else 0)
    near = {id(note) for note in struck.notes if note.pitch + shift in there}
    if len(near) < len(struck.notes):
        held = replace(held, notes=[note for note in track.notes if id(note) not in near])
        struck = replace(struck, notes=[note for note in struck.notes if id(note) in near])
    return [part for part in (held, replace(struck, instrument=brother)) if part.notes]


def _file(song: Song, track: Track, wide: int, raw: bool) -> Path:
    """The file that plays a part, with all that is asked of it made."""
    kind, folder = cast("Instrument", track.instrument), CACHE.parent / "held"
    path = kind.path if raw else played_from(song, track, kind)
    if not isinstance(kind, Sfz):
        return path
    if wide:
        path = bent(path, wide, folder)
    if raw:
        return path
    if kind.release:
        path = damped(path, kind.release, folder)
    if kind.fingers > 1 and kind.tuned:
        from levare.fingers import fingered

        path = fingered(path, kind.fingers, folder, kind.player)
    if kind.tuned and _again_ringing(song, track):
        path = restruck(path, folder)
    return path


def _again_ringing(song: Song, track: Track) -> bool:
    """Whether the pedal holds a string that is struck again."""
    if all(number != PEDAL or value < 64 for _, number, value in track.controls):
        return False
    until: dict[int, float] = {}
    for on, off, key in song.rings(track):
        if on < until.get(key, -1.0) - GONE / 10:
            return True
        until[key] = off
    return False


def _events(song: Song, track: Track, known: dict[str, Any]) -> Events:
    """What a player is told and when, for it to be heard on time and in its octave."""
    kind = cast("Instrument", track.instrument)
    shift = kind.transpose + known["octave"]
    early = LEAD_IN - known["attack"] / 1000
    # A note is asked for before it is to be heard, and a wheel is heard at once.
    wait = known["attack"] / 1000 if track.graced else 0
    events = [
        (max(0, at + early + wait * (m.type == "pitchwheel")), _shifted(m, shift))
        for at, m in song.events(track)
    ]
    return prompt(sorted(events, key=lambda one: one[0]), known.get("late", ()))


def prompt(events: Events, late: "Sequence[Row]") -> Events:
    """Each note as much sooner as its key speaks later than the others, with its bends and its
    swells: what is written together is heard together. It ends where it is written, and in a run
    it begins in the second half of the note before, not to tread on it."""
    from levare.touch import added

    if not any(any(more) for *_, more in late):
        return events
    begun, by = list[float](), list[float]()
    for at, message in events:
        if message.type == "note_on":
            last = bisect_right(begun, at - BEFORE)
            room = (at - begun[last - 1]) / 2 if last else at
            begun.append(at)
            by.append(min(room, added(late, message.note, message.velocity) / 1000))
    out: Events = []
    ends, notes = dict[int, int](), iter(by)
    for at, message in events:
        # What is a moment before a note was written for it.
        own = max(0, bisect_right(begun, at + BEFORE) - 1)
        if message.type == "note_on":
            at -= next(notes)
            if message.note in ends:
                # A string that is struck again is let go before.
                last = ends.pop(message.note)
                out[last] = min(at, out[last][0]), out[last][1]
        elif message.type == "note_off":
            ends[message.note] = len(out)
            # It waits for one that comes after it and begins later than it was to.
            at -= min(0, by[own]) if abs(begun[own] - at) < BEFORE else 0
        else:
            at -= by[own]
            if own + 1 < len(begun):
                at = min(at, begun[own + 1] - BEFORE - by[own + 1])
        out.append((max(0, at), message))
    return sorted(out, key=lambda one: (one[0], RANK.get(one[1].type, 1)))


def _meet(song: Song) -> None:
    """Learns at once all the synths of a piece that nobody has played before. Each takes three
    seconds, and one after another they were most of a first render."""
    known = _known()
    fresh = {
        _named(kind): kind
        for track in song.tracks.values()
        if track.notes and isinstance(kind := track.instrument, Surge)
    }
    if len(new := [kind for name, kind in fresh.items() if name not in known]) > 1:
        with ThreadPoolExecutor(WORKERS) as pool:
            list(pool.map(facts, new))


def asked(song: Song, raw: bool = False, turns: "Turns | None" = None) -> dict[str, Job]:
    """What each player is to be asked for, and where the take is kept. With the `turns` of the
    piece that this one comes from, its notes are by the recordings that they were by."""
    jobs = {}
    if not raw:
        _meet(song)
    for name, track in song.tracks.items():
        if not track.notes:
            raise RenderError(f"track {name} has no notes")
        kind = track.instrument
        if not isinstance(kind, Sfz | Surge):
            raise RenderError(f"track {name} is played by {kind!r}, which is no Sfz and no Surge")
        if track.bends and kind.name == tonewheel.NAME:
            raise RenderError(
                f"track {name}: the wheels of an organ all turn on one motor: no bend"
            )
        if isinstance(kind, Sfz) and kind.glide:
            track = slid(track, kind.glide)
        both, wide = [track] if raw else parts(song, track), track.wide if track.bends else 0
        files, events = [], []
        for part in both:
            plays = cast("Instrument", part.instrument)
            known = {"octave": 0, "attack": 0} if raw else facts(plays)
            if missing := unplayable(part, plays.transpose + known["octave"]):
                raise RenderError(f"track {name}: {missing}")
            files.append(_file(song, part, wide, raw))
            events.append(_events(song, part, known))
        path, told = files[0], events[0]
        kind = cast("Instrument", both[0].instrument)
        if len(both) > 1:
            from levare.tongue import joined, together

            more = beside(cast("Sfz", kind), cast("Sfz", both[1].instrument))
            path = joined(files[0], files[1], more, CACHE.parent / "held")
            told = together(events[0], events[1])
        if turns and isinstance(kind, Sfz):
            path, told = turns.taken(name, path, told)
        first = []
        if isinstance(kind, Sfz):
            first = [mido.Message("control_change", control=c, value=v) for c, v in kind.controls]
            if kind.switch is not None:
                first.append(mido.Message("note_on", note=kind.switch, velocity=1))
                first.append(mido.Message("note_off", note=kind.switch, time=20))
        midi = song.midi(track, first, told)
        last = max(at for at, _ in told)
        if track.bends and isinstance(kind, Surge):
            kind = replace(kind, set=(*kind.set, *turned(path, track.wide)))
        changed = path.stat().st_mtime_ns
        whose = type(kind).__name__
        known = asdict(kind)
        if isinstance(kind, Sfz):
            known.pop("release")  # it is in the file
            known.pop("fingers")
            known.pop("player")
            known.pop("glide")  # it is in the notes
            known.pop("short")
        else:
            known.pop("glide")
            known.pop("tuned")  # it plays the same
            if kind.settings:  # until the fourth version nobody heard them
                known |= {"set": kind.settings, "heard": 4}
            if track.bends or track.controls:  # they went in steps of a sixth of a second
                known |= {"wheel": 2}
        said = json.dumps([VERSIONS[whose], whose, known, changed], sort_keys=True)
        digest = hashlib.sha256(said.encode() + str(path).encode() + midi).hexdigest()[:32]
        jobs[name] = (kind, path, midi, last + 6.0, CACHE / f"{digest}.wav")
    return jobs


def render(
    song: Song, say: Say = print, raw: bool = False, jobs: dict[str, Job] | None = None
) -> Takes:
    """Plays what is not kept from before, and hands over every track. The `jobs` are what is
    `asked` for, if somebody worked it out."""
    import soundfile

    CACHE.mkdir(parents=True, exist_ok=True)
    jobs = asked(song, raw) if jobs is None else jobs
    fresh = {name: job for name, job in jobs.items() if not claimed(job[4])}
    say(f"[render] {len(jobs) - len(fresh)} takes kept, {len(fresh)} to play")
    if fresh:
        with ThreadPoolExecutor(WORKERS) as pool, tempfile.TemporaryDirectory(dir=CACHE) as folder:
            # The longest scores first, so that none is left playing alone at the end.
            order = sorted(fresh, key=lambda name: -len(fresh[name][2]))
            # Two tracks may be the same take, and each is played in a folder of its own.
            tasks = {}
            for index, name in enumerate(order):
                place = Path(folder) / str(index)
                place.mkdir()
                tasks[pool.submit(_take, *fresh[name], place)] = name
            for task in as_completed(tasks):
                try:
                    task.result()
                except RenderError as error:
                    pool.shutdown(cancel_futures=True)
                    told = type(error)(f"track {tasks[task]}: {error}")
                    if isinstance(told, SilentError):
                        told.track = tasks[task]
                    raise told from None
                say(f"[render] {tasks[task]}")
    paths = {name: job[4] for name, job in jobs.items()}
    for path in paths.values():
        claimed(path)
    size = max(soundfile.info(path).frames for path in paths.values()) - round(LEAD_IN * RATE)
    # A sampler ends with its last note, and the hall where it played rings on.
    size = max(size, round(max(length for _, _, _, length, _ in jobs.values()) * RATE))
    if song.end:  # an echo may go on to the end of the form, long after the last note
        end = song.seconds(song.stops)
        size = min(max(size, round((end + 6) * RATE)), round((end + 8) * RATE))
    _prune(set(paths.values()))
    forget(CACHE.parent / "held", LOOPS)
    return Takes(paths, size)
