"""What an effect that somebody wrote made of a part, so that it does not make it again.

A wah or a tape echo written in a song takes ten seconds, and it is asked for at every render: also
at the one that only turned a fader. What it makes is kept with the takes, under a name that holds
all that could change it: its code and all that the code reaches, the sound, the clock of the song
and the tracks that it asked for. One that reaches what nobody can tell by what it is, like a file
or a noise that goes on from one part to the next, is not kept, nor is one that leaves anything
another way than it was."""

import builtins
import copy
import dataclasses
import dis
import functools
import hashlib
import json
import os
import re
import time
import types
from collections.abc import Callable, Iterable, Iterator
from contextlib import suppress
from pathlib import Path
from typing import Any

import numpy as np

from levare import engine
from levare.aside import fit
from levare.dsp import Audio
from levare.kept import levare, read, write
from levare.score import Song, Track

type Effect = Callable[[Audio, Song], Audio]

# What gives the same for the same, and is told by its name.
TRUSTED = {
    "bisect", "cmath", "collections", "copy", "copyreg", "dataclasses", "fractions", "functools",
    "heapq", "itertools", "levare", "math", "numpy", "operator", "re", "scipy", "statistics",
    "string", "typing",
}  # fmt: skip
# What goes out to look for something, or to leave it.
OUTSIDE = {
    "__import__", "breakpoint", "compile", "delattr", "eval", "exec", "globals", "hash", "id",
    "input", "locals", "open", "print", "setattr", "vars",
    "fromfile", "genfromtxt", "load", "loadtxt", "memmap", "random", "save", "savetxt", "savez",
    "savez_compressed", "tofile", "wavfile",
}  # fmt: skip
SEEDED = {"default_rng", "Generator", "PCG64", "Random", "RandomState", "SeedSequence"}
PLAIN = {bool, int, float, complex, bytes, range, slice}
WORTH = 0.5  # seconds that it takes, for what it makes to be worth its room


class UntoldError(Exception):
    """Nobody can tell what this gives by what it is."""


def _trusted(module: str | None) -> bool:
    return (module or "").partition(".")[0] in TRUSTED


def _reached(code: types.CodeType) -> Iterator[str]:
    """The names that the code looks for out of itself, if it goes where one can follow."""
    steps = [(step.opname, step.argval, step.argrepr) for step in dis.get_instructions(code)]
    for (what, name, how), (_, after, _) in zip(steps, [*steps[1:], ("", "", "")], strict=True):
        looked = what in ("LOAD_GLOBAL", "LOAD_NAME")
        lost = what in ("STORE_GLOBAL", "DELETE_GLOBAL")
        if what == "IMPORT_NAME":
            lost = not _trusted(name) or name == "numpy.random"
        elif looked or what in ("LOAD_ATTR", "IMPORT_FROM"):
            # `np.random.normal` is the noise that all share. `default_rng(3).random()` is one that
            # begins here, and there `random` is not looked at, but called.
            shared = name == "random" and (looked or "NULL" not in how)
            lost = after not in SEEDED if shared else name in OUTSIDE - {"random"}
        if lost:
            raise UntoldError(name)
        if looked and name != "random":
            yield name
    for one in code.co_consts:
        if isinstance(one, types.CodeType):
            yield from _reached(one)


class _Teller:
    """Says to a sum all that something could answer with."""

    def __init__(self) -> None:
        self.sum = hashlib.sha256()
        self.met: dict[int, tuple[int, Any]] = {}

    def put(self, kind: str, what: bytes | memoryview | str = b"") -> None:
        what = what.encode(errors="surrogatepass") if isinstance(what, str) else what
        self.sum.update(f"{kind} {len(what)} ".encode())
        self.sum.update(what)

    def all(self, kind: str, values: Iterable[Any]) -> None:
        values = list(values)
        self.put(kind, str(len(values)))
        for value in values:
            self.tell(value)

    def tell(self, value: Any) -> None:
        kind = type(value)
        if (
            value is None
            or value is ...
            or kind in (bool, int, float, complex, bytes, range, slice)
        ):
            self.put(kind.__name__, repr(value))
        elif kind is str or isinstance(value, Path):
            self.put(kind.__name__, str(value))
            if len(str(value)) < 1000 and re.search(r"[./]", str(value)):
                with suppress(OSError, ValueError):  # the name of a file stands for what it holds
                    found = Path(value).stat()
                    self.put("file", f"{found.st_size} {found.st_mtime_ns}")
        elif id(value) in self.met:
            self.put("again", str(self.met[id(value)][0]))
        else:
            self.met[id(value)] = len(self.met), value  # held, so that no other takes its place
            self.thing(value, kind)

    def thing(self, value: Any, kind: type) -> None:
        if kind in (tuple, list):
            self.all(kind.__name__, value)
        elif kind is dict:
            self.all("dict", (one for pair in value.items() for one in pair))
        elif kind in (set, frozenset):
            self.put(kind.__name__, b"".join(sorted(map(told, value))))
        elif (kind is np.ndarray or isinstance(value, np.generic)) and value.dtype != object:
            flat = np.ascontiguousarray(value).ravel()
            self.put(f"{value.dtype.str} {value.shape}", flat.view(np.uint8).data)
        elif kind is types.FunctionType:
            self.function(value)
        elif kind is types.CodeType:
            self.code(value)
        elif kind is types.ModuleType:
            self.named(value.__name__, "random" if value is np.random else "")
        elif isinstance(value, type):
            self.named(value.__module__, value.__qualname__)
        elif kind.__name__ in ("ufunc", "_Function"):  # those of numpy, and of scipy.fft
            self.named(value.__module__ or "scipy", value.__name__)
        elif kind is functools._lru_cache_wrapper:
            self.all("cached", (value.__wrapped__,))
        elif dataclasses.is_dataclass(value) and _trusted(kind.__module__):
            self.put(kind.__qualname__, repr(value))
        else:
            self.other(value, kind)

    def other(self, value: Any, kind: type) -> None:
        """Any other thing by what it would be made again from, in another place."""
        try:
            made = value.__reduce_ex__(4)
        except Exception as error:
            raise UntoldError(kind.__qualname__) from error
        if isinstance(made, str):
            self.named(value.__module__, made)
            return
        if not _trusted(kind.__module__) and made[0] is not getattr:
            raise UntoldError(kind.__qualname__)
        make, given, state, *lots = (*made, None)[: max(3, len(made))]
        if isinstance(state, dict):  # without what comes of the rest once somebody asks for it
            lazy = functools.cached_property
            state = {k: v for k, v in state.items() if not isinstance(vars(kind).get(k), lazy)}
        self.all("made", (make, given, state, *(some and list(some) for some in lots)))

    def named(self, module: str | None, name: str) -> None:
        if name in OUTSIDE or not (module == "builtins" or _trusted(module)):
            raise UntoldError(f"{module}.{name}")
        self.put("name", f"{module}.{name}")

    def function(self, value: types.FunctionType) -> None:
        self.all("holds", (value.__defaults__, value.__kwdefaults__, vars(value)))
        self.all("round", (cell.cell_contents for cell in value.__closure__ or ()))
        if _trusted(value.__module__):
            self.named(value.__module__, value.__qualname__)
            return
        self.tell(value.__code__)
        # Not all that is in its file, but what it looks for there.
        for name in sorted(set(_reached(value.__code__))):
            self.put("there", name)
            self.tell(value.__globals__.get(name, getattr(builtins, name, None)))

    def code(self, value: types.CodeType) -> None:
        self.put("code", value.co_code + value.co_exceptiontable)
        self.put("flags", f"{value.co_flags} {value.co_argcount} {value.co_kwonlyargcount}")
        self.all("names", (value.co_names, value.co_varnames, value.co_freevars, value.co_consts))


def told(value: Any) -> bytes:
    """A sum of all that a value could answer with."""
    teller = _Teller()
    teller.tell(value)
    return teller.sum.digest()


def _track(song: Song, name: str) -> str:
    """All that a track says, or which tracks there are, with no name."""
    return repr(dict.get(song.tracks, name) if name else sorted(dict.keys(song.tracks)))


class _Watched(dict[str, Track]):
    """The tracks of a song, that note how each was when somebody first asked for it."""

    def __init__(self, song: Song) -> None:
        super().__init__(song.tracks)
        self.song, self.asked = song, dict[str, str]()

    def ask(self, *names: Any) -> None:
        for name in names or ("", *super().keys()):
            if name not in self.asked:
                self.asked[name] = _track(self.song, name)

    def __getitem__(self, name: str) -> Track:
        self.ask(name)
        return super().__getitem__(name)

    def __contains__(self, name: object) -> bool:
        self.ask(name)
        return super().__contains__(name)

    def get(self, name: str, other: Any = None) -> Any:
        self.ask(name)
        return super().get(name, other)

    def __iter__(self) -> Iterator[str]:
        self.ask()
        return super().__iter__()

    def __len__(self) -> int:
        self.ask()
        return super().__len__()

    def keys(self) -> Any:
        self.ask()
        return super().keys()

    def values(self) -> Any:
        self.ask()
        return super().values()

    def items(self) -> Any:
        self.ask()
        return super().items()


def _clock(song: Song) -> str:
    """All of a song but its tracks."""
    has = {f.name: getattr(song, f.name) for f in dataclasses.fields(song) if f.repr}
    has.pop("tracks")
    has.pop("written", None)  # the song that an `Apart` was made from, whose tracks are these
    return told((type(song), has)).hex()  # and not its words: a set has them in any order


def _book(effect: Effect) -> Path:
    """Where it is written what is known of an effect, that tells it from any other."""
    return engine.CACHE / f"{told((levare(), effect)).hex()[:32]}.json"


def _known(book: Path) -> dict[str, Any]:
    try:
        known: dict[str, Any] = json.loads(book.read_text())
    except (OSError, ValueError):
        return {}
    return known


def _memory(what: str) -> int:
    found = re.search(rf"{what}:\s+(\d+) kB", Path("/proc/self/status").read_text())
    return int(found[1]) << 10 if found else 0


def at_once(effects: Iterable[Effect]) -> int:
    """How many of these can be done at once, in processes of their own: two if there is memory, as
    more only stand in each other's way. None if one of them was not yet seen to leave everything
    as it was: another may wait for what it leaves."""
    room = 1
    try:
        for effect in effects:
            known = _known(_book(effect))
            if not known:
                return 0
            room = max(room, known["room"])
    except UntoldError:
        return 0
    return fit(room, 2)


def again(effect: Effect, audio: Audio, song: Song) -> Audio:
    """What an effect makes of the audio, or what it made of the same when it was last asked."""
    try:
        book = _book(effect)
    except UntoldError:
        return np.asarray(effect(audio, song), np.float32)
    known = _known(book)
    if known and known["took"] < WORTH:
        return np.asarray(effect(audio, song), np.float32)
    clock = _clock(song)
    sound = told((audio, clock))

    def place(asked: dict[str, str]) -> Path:
        return engine.CACHE / f"{told((book.name, sound, sorted(asked.items()))).hex()[:32]}.wav"

    for names in known.get("asked", ()):
        path = place({name: _track(song, name) for name in names})
        if engine.claimed(path):
            book.touch()
            return read(path)
    there = copy.copy(song)
    there.tracks = watched = _Watched(song)
    with suppress(OSError):  # the most that it held is counted from here
        Path("/proc/self/clear_refs").write_text("5")
    before, begun = _memory("VmRSS"), time.monotonic()
    made = np.asarray(effect(audio, there), np.float32)
    took, room = time.monotonic() - begun, _memory("VmHWM") - before
    asked = watched.asked
    with suppress(UntoldError):
        same = _clock(there) == clock and _book(effect) == book
        if same and all(_track(song, name) == was for name, was in asked.items()):
            engine.CACHE.mkdir(parents=True, exist_ok=True)
            tried = [names for names in known.get("asked", ()) if names != sorted(asked)]
            known = {"took": took, "room": room, "asked": [sorted(asked), *tried][:8]}
            _write(book, known)
            if took >= WORTH and made.ndim == 2:
                write(place(asked), made)
            return made
    book.unlink(missing_ok=True)
    return made


def _write(book: Path, known: dict[str, Any]) -> None:
    fresh = book.with_suffix(f".{os.getpid()}")
    fresh.write_text(json.dumps(known))
    fresh.replace(book)
