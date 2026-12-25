"""Turns a track into sound: sfizz plays samples, Surge XT plays synths. Each take is cached."""

import hashlib
import json
import multiprocessing
import os
import subprocess
import tempfile
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass
from pathlib import Path

import mido
import numpy as np
import soundfile

from studio.score import Song, Track
from studio.sfz import inspect
from studio.sounds import HOME as SOUNDS

RATE = 48_000
STUDIO = Path(os.environ.get("STUDIO_HOME", Path.home() / ".local/share/music-studio"))
SFIZZ = STUDIO / "bin" / "sfizz_render"
SURGE = STUDIO / "surge" / "lib" / "vst3" / "Surge XT.vst3"
PATCHES = STUDIO / "surge" / "share" / "surge-xt"
CACHE = Path.home() / ".cache" / "music-studio" / "takes"
CACHE_BYTES = 6 << 30
WORKERS = int(os.environ.get("STUDIO_WORKERS", "4"))
VERSION = "1"


class RenderError(Exception):
    pass


@dataclass(frozen=True)
class Sfz:
    """An SFZ of the sound library, by its path or by any part of it that names only one."""

    name: str
    switch: int | None = None  # keyswitch held before the first note
    controls: tuple[tuple[int, int], ...] = ()  # where each CC starts
    transpose: int = 0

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


def find(name: str, root: Path, suffix: str) -> Path:
    if (root / name).is_file():
        return root / name
    wanted = name.lower().removesuffix(suffix)
    paths = {p: str(p.relative_to(root).with_suffix("")).lower() for p in root.rglob(f"*{suffix}")}
    found = [p for p, said in paths.items() if wanted in said]
    # The one that ends in that name wins over the ones that hold it, and the factory over guests.
    for keep in (lambda p: f"/{paths[p]}".endswith(f"/{wanted}"), lambda p: "factory" in paths[p]):
        found = [p for p in found if keep(p)] or found
    if len(found) != 1:
        some = "\n  ".join(str(p.relative_to(root)) for p in sorted(found)[:20])
        raise RenderError(f"{name!r} names {len(found)} instruments\n  {some}")
    return found[0]


def _shifted(message: mido.Message, by: int) -> mido.Message:
    return message.copy(note=message.note + by) if by and hasattr(message, "note") else message


def _sfizz(path: Path, midi: bytes, out: Path) -> None:
    with tempfile.TemporaryDirectory(dir=CACHE) as folder:
        score = Path(folder) / "take.mid"
        score.write_bytes(midi)
        run = subprocess.run(
            [SFIZZ, "--sfz", path, "--midi", score, "--wav", out, "--float"]
            + ["-s", str(RATE), "-q", "3", "-p", "256"],
            check=False,
            capture_output=True,
            text=True,
            timeout=900,
        )
    if run.returncode or not out.exists():
        raise RenderError(f"sfizz failed on {path.name}: {(run.stderr or run.stdout)[-400:]}")


JUCE = ".ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+"


def juce64(data: bytes) -> str:
    """The base 64 a JUCE host keeps a plugin state in: its own alphabet, low bits first."""
    out = []
    for index in range((len(data) * 8 + 5) // 6):
        bit = index * 6
        pair = int.from_bytes(data[bit // 8 : bit // 8 + 2], "little")
        out.append(JUCE[pair >> bit % 8 & 63])
    return f"{len(data)}." + "".join(out)


_surge = None


def _surge_plugin():
    global _surge
    if _surge is None:
        import pedalboard

        _surge = pedalboard.load_plugin(str(SURGE))
    return _surge


def _play_surge(path: Path, settings, events, length: float, out: Path) -> None:
    plugin = _surge_plugin()
    patch = path.read_bytes()
    if patch[60:64] != b"sub3":
        raise RenderError(f"{path.name} is not a Surge patch")
    body = (
        '<?xml version="1.0" encoding="UTF-8"?> <VST3PluginState><IComponent>'
        f"{juce64(patch[60:])}</IComponent></VST3PluginState>"
    ).encode()
    plugin.raw_state = b"VC2!" + len(body).to_bytes(4, "little") + body + b"\0"
    for name, value in settings:
        if name not in plugin.parameters:
            close = [p for p in plugin.parameters if name.split("_")[-1] in p][:12]
            raise RenderError(f"Surge has no parameter {name}; near it: {close}")
        plugin.parameters[name].raw_value = value
    messages = [message.copy(time=at) for at, message in events]
    # The patch lands while the plugin runs, so a short silent pass comes first.
    plugin([], duration=0.2, sample_rate=RATE)
    audio = plugin(messages, duration=length, sample_rate=RATE)
    soundfile.write(out, audio.T, RATE, subtype="FLOAT")


def _take(instrument, midi: bytes, events, length: float, out: Path) -> Path:
    part = out.with_suffix(f".{os.getpid()}.wav")
    try:
        if isinstance(instrument, Sfz):
            _sfizz(instrument.path, midi, part)
        else:
            _play_surge(instrument.path, instrument.set, events, length, part)
        part.rename(out)
    finally:
        part.unlink(missing_ok=True)
    return out


def _prune() -> None:
    takes = sorted(CACHE.glob("*.wav"), key=lambda p: p.stat().st_mtime, reverse=True)
    total = 0
    for take in takes:
        total += take.stat().st_size
        if total > CACHE_BYTES:
            take.unlink()


def unplayable(track: Track) -> list[int]:
    """Pitches the instrument has no sample for: they would be silence in the mix."""
    if not isinstance(track.instrument, Sfz):
        return []
    keys = inspect(track.instrument.path)["keys"]
    return sorted(
        {n.pitch for n in track.notes if n.pitch + track.instrument.transpose not in keys}
    )


def render(song: Song, say=print) -> dict[str, np.ndarray]:
    """Every track as stereo float audio of one length, tail included."""
    CACHE.mkdir(parents=True, exist_ok=True)
    jobs = {}
    for name, track in song.tracks.items():
        if not track.notes:
            raise RenderError(f"track {name} has no notes")
        if missing := unplayable(track):
            raise RenderError(f"track {name}: {track.instrument.name} cannot play {missing}")
        kind = track.instrument
        events = [(at, _shifted(m, kind.transpose)) for at, m in song.events(track)]
        first = []
        if isinstance(kind, Sfz):
            first = [mido.Message("control_change", control=c, value=v) for c, v in kind.controls]
            if kind.switch is not None:
                first.append(mido.Message("note_on", note=kind.switch, velocity=1))
                first.append(mido.Message("note_off", note=kind.switch, time=20))
        midi = song.midi(track, first) if not kind.transpose else _moved(song, track, first)
        last = max(at for at, _ in events)
        said = json.dumps([VERSION, type(kind).__name__, asdict(kind)], sort_keys=True)
        digest = hashlib.sha256(said.encode() + str(kind.path).encode() + midi).hexdigest()[:32]
        jobs[name] = (kind, midi, events, last + 6.0, CACHE / f"{digest}.wav")
    fresh = {name: job for name, job in jobs.items() if not job[4].exists()}
    say(f"[render] {len(jobs) - len(fresh)} takes kept, {len(fresh)} to play")
    if fresh:
        # Spawned, not forked: a plugin host does not survive a fork.
        with ProcessPoolExecutor(WORKERS, multiprocessing.get_context("spawn")) as pool:
            for name, done in {n: pool.submit(_take, *job) for n, job in fresh.items()}.items():
                try:
                    done.result()
                except RenderError as error:
                    raise RenderError(f"track {name}: {error}") from None
                say(f"[render] {name}")
    takes = {}
    for name, job in jobs.items():
        os.utime(job[4])
        audio, rate = soundfile.read(job[4], dtype="float32", always_2d=True)
        if rate != RATE:
            raise RenderError(f"track {name} came out at {rate} Hz")
        audio = audio.T if audio.shape[1] == 2 else np.repeat(audio.T, 2, axis=0)
        if np.abs(audio).max(initial=0) < 1e-4:
            raise RenderError(f"track {name} is silent: {job[0].name}")
        takes[name] = audio
    size = max(a.shape[1] for a in takes.values())
    size = min(size, round((song.seconds(song.end) + 8) * RATE)) if song.end else size
    _prune()
    return {
        n: np.pad(a, ((0, 0), (0, max(0, size - a.shape[1]))))[:, :size] for n, a in takes.items()
    }


def _moved(song: Song, track: Track, first) -> bytes:
    from copy import deepcopy

    other = deepcopy(track)
    for note in other.notes:
        note.pitch += track.instrument.transpose
    return song.midi(other, first)
