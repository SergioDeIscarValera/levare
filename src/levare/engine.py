"""Turns a track into sound: sfizz plays samples, Surge XT plays synths. Each take is cached."""

import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict, dataclass, replace
from functools import lru_cache
from pathlib import Path
from typing import Any

import mido
import numpy as np
import soundfile

from levare.dynamics import Audio
from levare.errors import LevareError
from levare.score import Song, Track
from levare.sfz import inspect, ranges
from levare.sounds import HOME, ROOT, Say

RATE = 48_000
SOUNDS = HOME
SFIZZ = ROOT / "bin" / "sfizz_render"
SURGE = ROOT / "surge" / "lib" / "vst3" / "Surge XT.vst3"
PATCHES = ROOT / "surge" / "share" / "surge-xt"
CACHE = Path.home() / ".cache" / "levare" / "takes"
CACHE_BYTES = 6 << 30
WORKERS = int(os.environ.get("LEVARE_WORKERS", "6"))
VERSION = "2"
CATALOGUE = ROOT / "catalogue.json"
LEAD_IN = 0.15  # seconds of room before the first beat, so that a slow attack can start early


class RenderError(LevareError):
    pass


@dataclass(frozen=True)
class Sfz:
    """An SFZ of the sound library, by its path or by any part of it that names only one."""

    name: str
    switch: int | None = None  # keyswitch held before the first note
    controls: tuple[tuple[int, int], ...] = ()  # where each CC starts
    transpose: int = 0
    tuned: bool = True  # False for a kit, whose keys are pieces and not notes

    @property
    def path(self) -> Path:
        return find(self.name, SOUNDS, ".sfz")


@dataclass(frozen=True)
class Surge:
    """A Surge XT patch by name, with any of its parameters set on top (0 to 1)."""

    name: str
    set: tuple[tuple[str, float], ...] = ()
    transpose: int = 0

    @property
    def path(self) -> Path:
        return find(self.name, PATCHES, ".fxp")


type Instrument = Sfz | Surge


@lru_cache(maxsize=4)
def instruments(root: Path, suffix: str) -> dict[Path, str]:
    """What can be played, by path. An SFZ that another includes is a part, not an instrument."""
    paths = {p: str(p.relative_to(root)) for p in sorted(root.rglob(f"*{suffix}"))}
    if suffix != ".sfz":
        return paths
    parts = set()
    for path in paths:
        for name in re.findall(r'#include\s+"([^"]+)"', path.read_text(errors="replace")):
            parts.add((path.parent / name.replace("\\", "/")).resolve())
    # A part includes from the folder of the instrument, so its own includes resolve elsewhere.
    loose = {p.name for p in parts}
    return {p: n for p, n in paths.items() if p not in parts and p.name not in loose}


def find(name: str, root: Path, suffix: str) -> Path:
    if (root / name).is_file():
        return root / name
    wanted = name.lower().removesuffix(suffix)
    paths = {p: n.lower().removesuffix(suffix) for p, n in instruments(root, suffix).items()}
    found = [p for p, said in paths.items() if wanted in said]
    # The one that ends in that name wins over the ones that hold it, and the factory over guests.
    found = [p for p in found if f"/{paths[p]}".endswith(f"/{wanted}")] or found
    found = [p for p in found if "factory" in paths[p]] or found
    if len(found) != 1:
        if not found:
            raise RenderError(f"nothing is called {name!r}: `levare find` lists what there is")
        some = "\n  ".join(str(p.relative_to(root)) for p in sorted(found)[:20])
        raise RenderError(f"{name!r} names {len(found)} instruments\n  {some}")
    return found[0]


def _shifted(message: mido.Message, by: int) -> mido.Message:
    return message.copy(note=message.note + by) if by and hasattr(message, "note") else message


def _played(
    command: list[str | Path], asked: str | None = None
) -> subprocess.CompletedProcess[str]:
    """Runs a player to its end, for as long as the longest piece could need."""
    try:
        return subprocess.run(
            command, input=asked, check=False, capture_output=True, text=True, timeout=900
        )
    except FileNotFoundError:
        raise RenderError("the players are not installed: run `levare setup`") from None
    except subprocess.TimeoutExpired:
        raise RenderError("the player did not finish in 15 minutes") from None


def _sfizz(path: Path, midi: bytes, out: Path) -> None:
    with tempfile.TemporaryDirectory(dir=CACHE) as folder:
        score = Path(folder) / "take.mid"
        score.write_bytes(midi)
        run = _played(
            [
                *(SFIZZ, "--sfz", path, "--midi", score, "--wav", out, "--float"),
                *("-s", str(RATE), "-q", "3", "-p", "256"),
            ]
        )
    if run.returncode or not out.exists():
        raise RenderError(f"sfizz failed on {path.name}: {(run.stderr or run.stdout)[-400:]}")


def _surge(jobs: list[tuple[Surge, bytes, float, Path]]) -> None:
    """In a process of its own: a plugin that crashes takes its take with it and nothing else."""
    asked = [
        {"patch": str(i.path), "set": i.set, "midi": m.hex(), "length": length, "out": str(out)}
        for i, m, length, out in jobs
    ]
    run = _played([sys.executable, "-m", "levare.surge", SURGE, str(RATE)], json.dumps(asked))
    if "No module named 'pedalboard'" in run.stderr:
        raise RenderError("synths need the `synths` extra of levare: see its README")
    if run.returncode:
        raise RenderError(f"Surge failed: {run.stderr.strip()[-600:]}")


def _prune() -> None:
    takes = sorted(CACHE.glob("*.wav"), key=lambda p: p.stat().st_mtime, reverse=True)
    total = 0
    for take in takes:
        total += take.stat().st_size
        if total > CACHE_BYTES:
            take.unlink()


def facts(instrument: Instrument) -> dict[str, Any]:
    """What an audition found: the octave it is off by, and how long it takes to speak."""
    from levare.audition import learn

    # Without its transposition, which an audition would take for a wrong octave and undo.
    plain = replace(instrument, transpose=0)
    known = json.loads(CATALOGUE.read_text()) if CATALOGUE.exists() else {}
    key = str(plain.path.relative_to(ROOT))
    # A keyswitch or a parameter makes another sound of the same file.
    settings = {k: v for k, v in asdict(plain).items() if k in ("switch", "controls", "set") and v}
    if settings:
        key += f" {json.dumps(settings, sort_keys=True)}"
    if key not in known:
        known[key] = learn(plain)
        # Whole or not at all: another piece may be reading it.
        fresh = CATALOGUE.with_suffix(f".{os.getpid()}")
        fresh.write_text(json.dumps(known, indent=1, sort_keys=True) + "\n")
        fresh.replace(CATALOGUE)
    tuned = getattr(instrument, "tuned", True)
    return known[key] if tuned else known[key] | {"octave": 0}


def unplayable(track: Track, shift: int) -> list[int]:
    """Pitches the instrument has no sample for: they would be silence in the mix."""
    if not isinstance(track.instrument, Sfz):
        return []
    keys = inspect(track.instrument.path)["keys"]
    return sorted({n.pitch for n in track.notes if n.pitch + shift not in keys})


def render(song: Song, say: Say = print, raw: bool = False) -> dict[str, Audio]:
    """Every track as stereo float audio of one length, tail included."""
    CACHE.mkdir(parents=True, exist_ok=True)
    jobs = {}
    for name, track in song.tracks.items():
        if not track.notes:
            raise RenderError(f"track {name} has no notes")
        kind = track.instrument
        if not isinstance(kind, Sfz | Surge):
            raise RenderError(f"track {name} is played by {kind!r}, which is no Sfz and no Surge")
        known = {"octave": 0, "attack": 0} if raw else facts(kind)
        shift = kind.transpose + known["octave"]
        early = LEAD_IN - known["attack"] / 1000
        if missing := unplayable(track, shift):
            raise RenderError(
                f"track {name}: {kind.name} cannot play {missing}, "
                f"only {ranges({k - shift for k in inspect(kind.path)['keys']})}"
            )
        events = [(max(0, at + early), _shifted(m, shift)) for at, m in song.events(track)]
        first = []
        if isinstance(kind, Sfz):
            first = [mido.Message("control_change", control=c, value=v) for c, v in kind.controls]
            if kind.switch is not None:
                first.append(mido.Message("note_on", note=kind.switch, velocity=1))
                first.append(mido.Message("note_off", note=kind.switch, time=20))
        midi = song.midi(track, first, events)
        last = max(at for at, _ in events)
        changed = kind.path.stat().st_mtime_ns
        said = json.dumps([VERSION, type(kind).__name__, asdict(kind), changed], sort_keys=True)
        digest = hashlib.sha256(said.encode() + str(kind.path).encode() + midi).hexdigest()[:32]
        jobs[name] = (kind, midi, last + 6.0, CACHE / f"{digest}.wav")
    fresh = {name: job for name, job in jobs.items() if not job[3].exists()}
    say(f"[render] {len(jobs) - len(fresh)} takes kept, {len(fresh)} to play")
    if fresh:
        with ThreadPoolExecutor(WORKERS) as pool, tempfile.TemporaryDirectory(dir=CACHE) as folder:
            parts = {name: Path(folder) / f"{index}.wav" for index, name in enumerate(fresh)}
            synths = {
                n: j for n, j in ((n, j[0]) for n, j in fresh.items()) if isinstance(j, Surge)
            }
            tasks = {}
            for name in set(fresh) - set(synths):
                kind, midi, _, _ = fresh[name]
                tasks[pool.submit(_sfizz, kind.path, midi, parts[name])] = [name]
            for turn in range(min(2, len(synths))):
                mine = list(synths)[turn::2]
                batch = [(synths[name], *fresh[name][1:3], parts[name]) for name in mine]
                tasks[pool.submit(_surge, batch)] = mine
            for task in as_completed(tasks):
                try:
                    task.result()
                except RenderError as error:
                    raise RenderError(f"{', '.join(tasks[task])}: {error}") from None
                for name in tasks[task]:
                    parts[name].rename(fresh[name][3])
                    say(f"[render] {name}")
    takes: dict[str, Audio] = {}
    for name, job in jobs.items():
        os.utime(job[3])
        audio, rate = soundfile.read(job[3], dtype="float32", always_2d=True)
        if rate != RATE:
            raise RenderError(f"track {name} came out at {rate} Hz")
        audio = audio[round(LEAD_IN * RATE) :]
        audio = audio.T if audio.shape[1] == 2 else np.repeat(audio.T, 2, axis=0)
        if np.abs(audio).max(initial=0) < 1e-4:
            job[3].unlink()
            raise RenderError(f"track {name} is silent: {job[0].name}")
        takes[name] = audio
    size = max(a.shape[1] for a in takes.values())
    size = min(size, round((song.seconds(song.end) + 8) * RATE)) if song.end else size
    _prune()
    return {
        n: np.pad(a, ((0, 0), (0, max(0, size - a.shape[1]))))[:, :size] for n, a in takes.items()
    }
