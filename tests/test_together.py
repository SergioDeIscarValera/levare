import numpy as np
import pytest

from levare.aside import aside
from levare.together import Together


def test_many_do_what_one_would() -> None:
    def work(us: Together) -> tuple[list[float], np.ndarray]:
        said = []
        for turn in range(200):  # many waits, one right after another
            with us.passing():
                x = us.empty(50)

                def fill(a: int, b: int, x=x, turn=turn) -> None:
                    inside = us.empty(b - a)  # in a block it is nobody else's
                    inside[:] = np.arange(a, b)
                    us.each(b - a, 1, lambda i, _: x.__setitem__(a + i, inside[i] * turn))

                us.each(50, 3, fill)
                said.append(float(x.sum()))
        last = us.empty(2, 3, dtype=np.float64)
        us.each(2, 1, lambda i, _: last.__setitem__(i, i))
        return said, last.copy()

    alone, last = work(Together())
    us = Together(4, 1 << 16)
    for _, (said, theirs) in aside(lambda _: work(us), "abcd", 4):
        assert said == alone
        assert np.array_equal(theirs, last)


def test_a_block_is_done_once() -> None:
    us = Together(4, 1 << 16)
    done = us.empty(1000)
    done[:] = 0

    def work(_: str) -> None:
        def one(a: int, b: int) -> None:
            done[a:b] += 1

        us.each(1000, 7, one)

    list(aside(work, "abcd", 4))
    assert (done == 1).all()


def test_nobody_waits_for_one_that_fails() -> None:
    us = Together(3, 1 << 16)

    def work(name: str) -> None:
        if name == "b":
            raise ValueError("this one")
        us.each(3, 1, lambda *_: None)

    with pytest.raises(ValueError, match="this one"):
        list(aside(work, "abc", 3))


def test_the_room_has_an_end() -> None:
    with pytest.raises(MemoryError, match="in a room of"):
        Together(2, 4096).empty(4096)
