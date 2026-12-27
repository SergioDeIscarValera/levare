"""Audio that waits on the disk, and not in memory.

Nobody here needs a whole part at once: a filter, a fader and a meter look at a block of it, and
then at the next one. So what is worked on lies in a file without a name. The system keeps it in
the memory that nobody else wants, and nothing waits for the disk unless somebody does want it.

It is read and written by slices, as an array is, and a slice of it is an array. Most of a part is
silence, and silence is neither written nor read.
"""

import ctypes
import os
import struct
import tempfile
from collections.abc import Iterator
from contextlib import suppress
from pathlib import Path
from typing import Any, Self

import numpy as np

from levare import engine
from levare.errors import LevareError

BLOCK = 1 << 15  # samples: of a size that the processor keeps at hand
BYTES = 4  # in a sample

type Array = np.ndarray[Any, np.dtype[Any]]
type Block = tuple[slice, Array | None]


def keep_the_room() -> None:
    """For a process that will soon be gone: what it lets go of serves it again, and does not go to
    the system and come back clean each time. What is worked on here are blocks that come and go."""
    with suppress(OSError, AttributeError, TypeError):
        for what, size in ((-3, 1 << 25), (-1, 1 << 30)):  # M_MMAP_THRESHOLD, M_TRIM_THRESHOLD
            ctypes.CDLL(None).mallopt(what, size)


class File:
    """It is closed when nobody has a window on it any more."""

    def __init__(self, number: int) -> None:
        self.number = number

    def __del__(self) -> None:
        os.close(self.number)


class Tape:
    """(channels, samples) or the samples of one channel, in single precision or as told."""

    def __init__(self, shape: tuple[int, ...], dtype: Any = np.float32) -> None:
        self.dtype = np.dtype(dtype)
        engine.CACHE.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryFile(dir=engine.CACHE) as file:
            self._wind(shape, os.dup(file.fileno()))
        os.truncate(self._file.number, len(self._heard) * self._apart * self.dtype.itemsize)

    def _wind(self, shape: tuple[int, ...], file: int) -> None:
        self.shape, self._file = shape, File(file)
        # Where this window begins: its first row and its first sample.
        self._row, self._start, self._apart = 0, 0, shape[-1]
        self._heard = np.zeros((shape[0] if len(shape) == 2 else 1, -(-shape[-1] // BLOCK)), bool)

    @property
    def ndim(self) -> int:
        return len(self.shape)

    @property
    def size(self) -> int:
        return int(np.prod(self.shape))

    def __len__(self) -> int:
        return self.shape[0]

    def __iter__(self) -> Iterator[Self]:
        return (self.row(i) for i in range(len(self)))

    def _seen(self, **window: Any) -> Self:
        """The same tape through another window: nothing is copied."""
        out = object.__new__(type(self))
        out.__dict__ |= self.__dict__ | window
        return out

    def row(self, i: int) -> Self:
        return self._seen(shape=self.shape[1:], _row=self._row + range(len(self))[i])

    def between(self, start: int, stop: int) -> Self:
        start, stop, _ = slice(start, stop).indices(self.shape[-1])
        size = max(0, stop - start)
        return self._seen(shape=(*self.shape[:-1], size), _start=self._start + start)

    def _place(self, key: Any) -> tuple[range | int, int, int]:
        """The rows that are asked for, or the only one, and from where to where, on the file."""
        rows, time = key if isinstance(key, tuple) else (..., key)
        start, stop, step = time.indices(self.shape[-1])
        if step != 1 or (self.ndim == 2 and not isinstance(key, tuple)):
            raise IndexError("a tape is read by its rows and from one sample to another")
        start, stop = self._start + start, self._start + max(start, stop)
        if self.ndim == 1:
            return self._row, start, stop
        every = range(self._row, self._row + len(self))
        return every if rows is ... else every[rows], start, stop

    def _speaks(self, rows: range | int, start: int, stop: int) -> bool:
        chosen = slice(rows.start, rows.stop) if isinstance(rows, range) else rows
        return bool(self._heard[chosen, start // BLOCK : -(-stop // BLOCK)].any())

    def sounds(self, key: Any) -> bool:
        """False if there is only silence there. It may be true for a silence near a sound."""
        return self._speaks(*self._place(key))

    def any(self) -> bool:
        return self.sounds((..., slice(None)))

    def _read(self, rows: range, start: int, out: Array) -> None:
        for row, place in zip(rows, out, strict=True):
            if self._speaks(row, start, start + len(place)):
                begin = (row * self._apart + start) * self.dtype.itemsize
                os.preadv(self._file.number, [place.data], begin)
            else:
                place[:] = 0

    def __getitem__(self, key: Any) -> Any:
        if isinstance(key, int):
            return self.row(key)
        rows, start, stop = self._place(key)
        one = isinstance(rows, int)
        every = range(rows, rows + 1) if isinstance(rows, int) else rows
        out: Array = np.empty((len(every), stop - start), self.dtype)
        self._read(every, start, out)
        return out[0] if one else out

    def __setitem__(self, key: Any, value: Any) -> None:
        rows, start, stop = self._place(key)
        every = range(rows, rows + 1) if isinstance(rows, int) else rows
        # A row that is not in one piece cannot be handed over as it is.
        full = np.broadcast_to(np.asarray(value, self.dtype), (len(every), stop - start))
        for row, wave in zip(every, np.ascontiguousarray(full), strict=True):
            for block in range(start // BLOCK, -(-stop // BLOCK)):
                begin = max(start, block * BLOCK)
                some = wave[begin - start : (block + 1) * BLOCK - start]
                if self._heard[row, block] or some.any():
                    self._write(some, (row * self._apart + begin) * self.dtype.itemsize)
                    self._heard[row, block] = True

    def _write(self, some: Array, place: int) -> None:
        data = memoryview(some).cast("B")
        try:
            while data:  # a disk that is almost full takes a part of it, and says so the next time
                done = os.pwrite(self._file.number, data, place)
                data, place = data[done:], place + done
        except OSError as error:
            raise LevareError(
                f"{engine.CACHE} cannot take more audio ({error.strerror}). A piece needs some room"
                " there while it is mixed: up to a gigabyte for each minute, with twenty parts"
            ) from error

    def __array__(self, dtype: Any = None, copy: bool | None = None) -> Array:
        everything: Array = self[..., :]
        return everything if dtype is None else everything.astype(dtype, copy=False)


class Take(Tape):
    """What a player left in a WAV of two channels in single precision, from a sample on, and with
    silence after its end: nothing is copied."""

    def __init__(self, path: Path, skip: int, size: int) -> None:
        self.dtype = np.dtype(np.float32)
        self._wind((2, size), os.open(path, os.O_RDONLY))
        begin, end = _data(self._file.number)
        self._begin, self._frames = begin + skip * 2 * BYTES, (end - begin) // (2 * BYTES) - skip
        self._heard[:] = _written(self._file.number, self._begin, self._heard.shape[1])

    def _read(self, rows: range, start: int, out: Array) -> None:
        there = max(0, min(start + out.shape[1], self._frames) - start)
        out[:, there:] = 0
        if there and self._speaks(rows, start, start + there):
            both = np.empty((there, 2), np.float32)
            os.preadv(self._file.number, [both.data], self._begin + start * 2 * BYTES)
            out[:, :there] = both.T[rows.start : rows.stop]
        else:
            out[:, :there] = 0

    def __setitem__(self, key: Any, value: Any) -> None:
        raise TypeError("a take is read and not written")


class Flow:
    """What comes out of a filter or a fader, a block after another, before anybody keeps it: a
    chain of them goes over the audio once. It can be heard only once too: `wound` puts it on a tape
    for who needs to go back."""

    def __init__(self, shape: tuple[int, ...], blocks: Iterator[Block]) -> None:
        self.shape = shape
        self._blocks: Iterator[Block] | None = blocks

    def blocks(self) -> Iterator[Block]:
        blocks, self._blocks = self._blocks, None
        if blocks is None:
            raise RuntimeError("a flow is heard only once")
        return blocks


class Window:
    """What passes by in a flow, for who looks at a stretch of it and then at a later one."""

    def __init__(self, flow: Flow) -> None:
        self.shape, self._blocks = flow.shape, flow.blocks()
        self._start, self._seen = 0, np.zeros((*flow.shape[:-1], 0), np.float32)

    def __getitem__(self, key: Any) -> Any:
        start, stop, _ = key[1].indices(self.shape[-1])
        end = self._start + self._seen.shape[-1]
        first = min(start, end)
        kept = [self._seen[..., first - self._start :]] if first < end else []
        while end < stop:
            here, some = next(self._blocks)
            size = here.stop - here.start
            kept.append(np.zeros((*self.shape[:-1], size), np.float32) if some is None else some)
            end = here.stop
        if kept:  # one alone does not have to be copied
            self._seen = kept[0] if len(kept) == 1 else np.concatenate(kept, axis=-1)
        self._seen, self._start = self._seen[..., start - first :], start
        return self._seen[..., : stop - start]


def flowing(audio: Any, size: int = BLOCK) -> Iterator[Block]:
    """The audio from its first block to its last, with None where there is only silence."""
    if isinstance(audio, Flow):
        yield from audio.blocks()
        return
    end = audio.shape[-1]
    for at in range(0, end, size):
        here = slice(at, min(at + size, end))
        yield here, audio[..., here] if sounds(audio, (..., here)) else None


def poured(like: Any, blocks: Iterator[Block], shape: tuple[int, ...] | None = None) -> Any:
    """What the blocks make: a flow if the audio that they come from is on a tape, and an array if
    it is an array."""
    shape = shape or like.shape
    if not isinstance(like, np.ndarray):
        single = (
            (here, None if some is None else some.astype("f4", copy=False)) for here, some in blocks
        )
        return Flow(shape, single)
    out: Array = np.zeros(shape, np.float32)
    for here, some in blocks:
        if some is not None:
            out[..., here] = some
    return out


def wound(audio: Any) -> Any:
    """Audio that can be read at any place, and more than once."""
    if not isinstance(audio, Flow):
        return audio
    out = Tape(audio.shape)
    for here, some in audio.blocks():
        if some is not None:
            out[..., here] = some
    return out


def _data(file: int) -> tuple[int, int]:
    """Where the samples of a WAV begin and end."""
    end, at = os.fstat(file).st_size, 12
    while at + 8 <= end:
        name, size = struct.unpack("<4sI", os.pread(file, 8, at))
        if name == b"data":
            return at + 8, min(end, at + 8 + size)
        at += 8 + size + size % 2
    raise ValueError("a WAV without samples")


def _written(file: int, begin: int, blocks: int) -> Array:
    """The blocks of a take that are not holes of its file: a silence was never written."""
    out, end = np.zeros(blocks, bool), os.fstat(file).st_size
    wide, at = BLOCK * 2 * BYTES, begin
    while at < end:
        try:
            at = os.lseek(file, at, os.SEEK_DATA)
        except OSError:  # there is nothing after it
            break
        stop = os.lseek(file, at, os.SEEK_HOLE)
        out[(at - begin) // wide : -(-(stop - begin) // wide)] = True
        at = stop
    return out


def sounds(audio: Any, key: Any) -> bool:
    return bool(audio.sounds(key) if isinstance(audio, Tape) else audio[key].any())


def between(audio: Any, start: int, stop: int) -> Any:
    """From one sample to another, and still on its tape if it is on one."""
    return audio.between(start, stop) if isinstance(audio, Tape) else audio[..., start:stop]


def taped(audio: Array) -> Tape:
    """An array on a tape, so that it does not wait in memory."""
    out = Tape(audio.shape)
    out[..., :] = audio
    return out


def gathered(parts: list[Any]) -> Any:
    """One tape that some processes wrote on, each at places of its own."""
    for other in parts[1:]:
        parts[0]._heard |= other._heard
    return parts[0]


def whole(audio: Any) -> Array:
    """As an array, for who needs all of it."""
    return np.asarray(wound(audio))
