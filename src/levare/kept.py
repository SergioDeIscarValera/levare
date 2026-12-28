"""What a network made of a recording, kept with the takes.

The same sound is listened to again and again: the reference of a piece at each check of it, and a
piece by `hear`, by `see` and by `check`. What is made of it goes in a file as those of the takes,
so that the same broom sweeps it, under a name that holds all that could change it: the sound, the
weights of the network, and all that is in Levare."""

import hashlib
import sys
import tempfile
from collections.abc import Callable
from functools import cache
from importlib.metadata import version
from pathlib import Path
from typing import Any

import numpy as np
import soundfile

from levare import engine
from levare.aside import Task
from levare.dsp import Audio
from levare.engine import RATE
from levare.tape import flowing

type Table = Any


@cache
def levare() -> bytes:
    """What tells this Levare from any other: its code, its data and what it stands on."""
    said = hashlib.sha256(f"{sys.version} {np.__version__} {version('scipy')}".encode())
    for path in sorted(Path(__file__).parent.rglob("*")):
        if path.suffix in (".py", ".npz"):
            said.update(path.read_bytes())
    return said.digest()


def _named(audio: Audio, what: str, weights: Path | None) -> Path:
    said = hashlib.sha256(levare() + what.encode())
    if weights:
        found = weights.stat()
        said.update(f"{weights.name} {found.st_size} {found.st_mtime_ns}".encode())
    said.update(repr(audio.shape).encode())
    for _, some in flowing(audio):
        said.update(b"-" if some is None else np.ascontiguousarray(some).tobytes())
    return engine.CACHE / f"{said.hexdigest()[:32]}.wav"


def read(path: Path) -> Table:
    path.touch()  # the ones that nobody reads go first
    return np.ascontiguousarray(soundfile.read(path, dtype="float32")[0].T)


def write(path: Path, made: Table) -> None:
    engine.CACHE.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=engine.CACHE) as folder:
        fresh = Path(folder) / path.name
        soundfile.write(fresh, made.T, RATE, "FLOAT")
        fresh.replace(path)


def kept(
    audio: Audio, what: str, task: Callable[[], Task[Table]], weights: Path | None = None
) -> Task[Table]:
    """The same task, that has nothing to do if it was done before. What it makes are numbers in
    single precision, in one row or in several."""
    path = _named(audio, what, weights)
    if path.exists():
        made = read(path)
        return Task([], lambda _: made)
    parts, joined = task()

    def keep(some: list[Any]) -> Table:
        made = np.asarray(joined(some), np.float32)
        write(path, made)
        return made

    return Task(parts, keep)
