"""Several processes that work on the same numbers, as one.

What `aside` is given is one thing for each process, with numbers of its own. When those are many
that is too much to hold, and too much to bring: eight processes with a piece of a recording each
waited for the memory more than half of their time. Here all of them do the same piece. Each goes
through the whole program and makes the short sums again, but the long ones are cut in blocks, and
a block is done by whoever comes first. What is written there all of them see.

It asks for some discipline. What one block writes and another reads is made with `empty`, and all
the processes ask for the same in the same order. On what they share they write only in a block,
and never on what another may still read: the end of `each` is where they wait for all.
"""

import mmap
import os
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Any

import numpy as np

from levare.tape import File

PAGE = 4096  # bytes: what begins in one of its own is in nobody's way


class Gate:
    """It lets by as many as it was opened for, and the others wait: a pipe with a byte for each."""

    def __init__(self, many: int = 0) -> None:
        self._out, self._in = (File(number) for number in os.pipe())
        self.open(many)

    def open(self, many: int = 1) -> None:
        os.write(self._in.number, bytes(many))

    def enter(self) -> None:
        os.read(self._out.number, 1)


class Together:
    """`many` processes with some bytes of room for what they share. With one there is nothing to
    share, and all is as if this were not here."""

    def __init__(self, many: int = 1, room: int = 0) -> None:
        self.many, self._inside, self._turn, self._used = many, False, 0, 0
        if many > 1:
            self._room = np.frombuffer(mmap.mmap(-1, room), np.uint8)
            # The blocks that somebody has begun, and those who found no more of them.
            self._count = np.frombuffer(mmap.mmap(-1, PAGE), np.int64)
            self._key, self._gates = Gate(1), [Gate(), Gate()]

    def empty(self, *shape: int, dtype: Any = np.float32) -> Any:
        """An array that all of them see, until the end of the `passing` that it was made in."""
        if self.many < 2 or self._inside:
            return np.empty(shape, dtype)
        size = int(np.prod(shape)) * np.dtype(dtype).itemsize
        begin, self._used = self._used, self._used + -(-size // PAGE) * PAGE
        if self._used > len(self._room):
            raise MemoryError(f"{self._used} bytes in a room of {len(self._room)}")
        return self._room[begin : begin + size].view(dtype).reshape(shape)

    @contextmanager
    def passing(self) -> Iterator[None]:
        """What is made in here has gone when it ends, and its room is for what comes next."""
        used = self._used
        yield
        if not self._inside:
            self.each(0, 1, lambda *_: None)  # nobody may be reading it still
            self._used = used

    def each(self, places: int, step: int, work: Callable[[int, int], object]) -> None:
        """Does the work from each place to another, some at a time, and waits until all is done."""
        if self.many < 2 or self._inside:
            for at in range(0, places, step):
                work(at, min(at + step, places))
            return
        self._inside = True
        while (at := self._more(0) * step) < places:
            work(at, min(at + step, places))
        self._inside = False
        # Two gates, by turns: who runs ahead cannot take the way of one that is still at the last.
        gate, self._turn = self._gates[self._turn], 1 - self._turn
        if self._more(1) < self.many - 1:
            gate.enter()
        else:
            self._count[:2] = 0
            gate.open(self.many - 1)

    def _more(self, which: int) -> int:
        """How many there were, and one more from now on."""
        self._key.enter()
        before = int(self._count[which])
        self._count[which] = before + 1
        self._key.open()
        return before
