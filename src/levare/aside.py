"""Work that is done aside, by processes that are born for one thing and leave nothing behind.

Threads do not help here. Each sum is short, and between one and the next all of them wait for the
same lock: six threads took as long as one, and twice the processor. A process born from this one
has all that it knows at no cost, works on its own, and gives back all of its memory as it goes.
What it made comes back by a socket. The audio does not: it stays on its tape, and what comes back
is the file itself, that has no name.
"""

import io
import os
import pickle
import re
import selectors
import signal
import socket
import struct
import sys
import threading
import traceback
import warnings
from collections.abc import Callable, Container, Iterable, Iterator, Sequence
from itertools import filterfalse
from pathlib import Path
from typing import Any, NamedTuple

from levare.errors import LevareError
from levare.tape import File, keep_the_room

HANDS = min(4, os.cpu_count() or 1)  # processes at once
FILES = 253  # that one message can hand over

_inside = False  # one of them does not start others, unless it is alone


def fit(each: int, most: int) -> int:
    """How many can work at once if each takes so many bytes: `most`, if there is room for them."""
    free = re.findall(r"MemAvailable:\s+(\d+) kB", Path("/proc/meminfo").read_text())
    room = [int(kilobytes) << 10 for kilobytes in free]
    # What a container may take, or whoever started this for it, or "max".
    name = Path("/proc/self/cgroup").read_text().rpartition("::")[2].strip().lstrip("/")
    mine = Path("/sys/fs/cgroup", name)
    for group in (mine, *mine.parents[:-3]):
        given = group / "memory.max"
        if given.exists() and (told := given.read_text().strip()).isdecimal():
            room.append(int(told))
    return max(1, min(most, min(room, default=0) // each))


def one_by_one() -> bool:
    """Whether what is asked for would be done in this process, one thing after another. One that
    is born among threads may wait for one that it does not have."""
    return _inside or threading.active_count() > 1


class _Pickler(pickle.Pickler):
    def __init__(self, out: io.BytesIO, files: list[int]) -> None:
        super().__init__(out, protocol=pickle.HIGHEST_PROTOCOL)
        self.files = files

    def persistent_id(self, some: Any) -> int | None:
        if not isinstance(some, File):
            return None
        self.files.append(some.number)
        return len(self.files) - 1


class _Unpickler(pickle.Unpickler):
    def __init__(self, data: bytes, files: list[File]) -> None:
        super().__init__(io.BytesIO(data))
        self.files = files

    def persistent_load(self, at: int) -> File:
        return self.files[at]


class _Work:
    """One of them, seen from here."""

    def __init__(self, work: Callable[[str], Any], name: str, single: bool) -> None:
        self.name = name
        self.socket, there = socket.socketpair()
        for stream in (sys.stdout, sys.stderr):
            stream.flush()
        with warnings.catch_warnings():
            # The threads that it may see are those of the algebra under numpy, which knows of this.
            warnings.simplefilter("ignore", DeprecationWarning)
            self.pid = os.fork()
        if not self.pid:
            self.socket.close()
            _do(work, name, there, single)
        there.close()
        self.size, self.data = -1, bytearray()
        self.files: list[File] = []

    def listen(self) -> bool:
        """Takes some of what it says. False when it has said all."""
        if self.size < 0:
            head, files, *_ = socket.recv_fds(self.socket, 8, FILES)
            self.files = [File(number) for number in files]
            if len(head) == 8:
                (self.size,) = struct.unpack("<Q", head)
                return True
        elif some := self.socket.recv(1 << 20):
            self.data += some
            return True
        return False

    def end(self) -> Any:
        self.socket.close()
        _, code = os.waitpid(self.pid, 0)
        self.pid = 0
        if len(self.data) != self.size:
            code = os.waitstatus_to_exitcode(code)
            how = signal.Signals(-code).name if code < 0 else f"code {code}"
            raise LevareError(f"the process of {self.name} was cut ({how}): is there memory left?")
        made, error = _Unpickler(bytes(self.data), self.files).load()
        if error is not None:
            raise error
        return made

    def stop(self) -> None:
        if self.pid:
            self.socket.close()
            os.kill(self.pid, signal.SIGKILL)
            os.waitpid(self.pid, 0)


def _travels(error: BaseException) -> BaseException:
    """The error as it is, if it can be made again on the other side, or its words."""
    try:
        if type(pickle.loads(pickle.dumps(error))) is type(error):  # noqa: S301
            return error
    except Exception:  # noqa: S110
        pass
    words = RuntimeError(f"{type(error).__name__}: {error}")
    for note in error.__notes__:
        words.add_note(note)
    return words


def _do(work: Callable[[str], Any], name: str, to: socket.socket, single: bool) -> None:
    """The whole life of one of them."""
    global _inside
    _inside, code = not single, 1
    keep_the_room()
    try:
        said: tuple[Any, BaseException | None]
        try:
            said = (work(name), None)
        except (Exception, SystemExit) as error:
            # Where it failed is known here and nowhere else.
            error.add_note("".join(traceback.format_exception(error)).rstrip())
            said = (None, _travels(error))
        out, files = io.BytesIO(), list[int]()
        try:
            _Pickler(out, files).dump(said)
        except Exception as error:
            out, files = io.BytesIO(), []
            _Pickler(out, files).dump((None, RuntimeError(f"{name}: {error!r}")))
        socket.send_fds(to, [struct.pack("<Q", out.tell())], files)
        to.sendall(out.getbuffer())
        for stream in (sys.stdout, sys.stderr):
            stream.flush()
        code = 0
    finally:
        os._exit(code)


def aside[Made](
    work: Callable[[str], Made],
    names: Iterable[str],
    hands: int | None = None,
    here: Container[str] = (),
    waits: Callable[[str], bool] = lambda _: False,
    heavy: Container[str] = (),
    pair: int = 2,
) -> Iterator[tuple[str, Made]]:
    """What the work makes of each name, in order, by some processes at once. What it returns has to
    be plain: tapes, arrays, numbers. The names that are to be done `here` stay in this process, for
    what has to remember something from one to the next. One that `waits` for what comes of some
    before it lets the others go first. Of the `heavy` ones, that hold whole parts in memory and
    would stand in each other's way, a `pair` goes at once and no more. Whoever runs threads gets
    all of it done here, one after another: a process that is born among threads may wait for one
    that it does not have."""
    names, hands = list(names), hands or HANDS
    if hands < 2 or len(names) < 2 or one_by_one():
        yield from ((name, work(name)) for name in names)
        return
    left = [name for name in names if name not in here]
    single = len(left) == 1
    going, done = dict[int, _Work](), dict[str, Any]()
    try:
        with selectors.DefaultSelector() as ears:

            def held(other: str) -> bool:
                crowd = sum(one.name in heavy for one in going.values())
                return (other in heavy and crowd >= pair) or (other != name and waits(other))

            def start() -> None:
                while len(going) < hands and (some := next(filterfalse(held, left), None)):
                    left.remove(some)
                    one = _Work(work, some, single)
                    going[one.socket.fileno()] = one
                    ears.register(one.socket, selectors.EVENT_READ, one)

            for name in names:
                start()
                if name in here:
                    yield name, work(name)
                    continue
                while name not in done:
                    start()
                    for key, _ in ears.select():
                        if not key.data.listen():
                            ears.unregister(key.fileobj)
                            done[key.data.name] = going.pop(key.fd).end()
                start()  # who waits for this one may take a while with it
                yield name, done.pop(name)
    finally:
        for one in going.values():
            one.stop()


class Task[Made](NamedTuple):
    """Something that several can make at once: what each of them does, and how what they bring is
    put together, that is done here."""

    parts: Sequence[Callable[[], Any]]
    joined: Callable[[list[Any]], Made]


def alone[Made](work: Callable[[], Made]) -> Task[Made]:
    """What only one can make."""
    return Task([work], lambda made: made[0])


def tasks(some: Iterable[Task[Any]]) -> Iterator[Any]:
    """What each task makes, in order and as soon as it is done, with the parts of all of them
    under way at once."""
    some = list(some)
    parts = {f"{i} {j}": part for i, task in enumerate(some) for j, part in enumerate(task.parts)}
    made = aside(lambda name: parts[name](), parts)
    for task in some:
        yield task.joined([next(made)[1] for _ in task.parts])
