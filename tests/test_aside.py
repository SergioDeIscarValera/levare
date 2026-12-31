"""Work that is done by other processes: what comes back, and what happens when one falls."""

import os
import signal
import threading
import time
from pathlib import Path

import numpy as np
import pytest

from levare import aside as desk
from levare.aside import aside
from levare.errors import LevareError
from levare.tape import Tape


def test_what_is_made_comes_back_in_order() -> None:
    def work(name: str) -> tuple[int, int]:
        time.sleep(0.05 if name == "0" else 0)
        return int(name) ** 2, os.getpid()

    made = list(aside(work, "0123456", hands=3))
    assert [(name, some) for name, (some, _) in made] == [(n, int(n) ** 2) for n in "0123456"]
    born = {pid for _, (_, pid) in made}
    assert len(born) == 7
    assert os.getpid() not in born


def test_a_tape_comes_back_by_its_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("levare.engine.CACHE", tmp_path)
    wave = np.random.default_rng(1).normal(size=(2, 100_000)).astype(np.float32)

    def work(name: str) -> dict[str, Tape]:
        tape = Tape(wave.shape)
        tape[..., :] = wave * int(name)
        return {"all": tape, "end": tape.between(90_000, 100_000)}

    open_before = len(list(Path("/dev/fd").iterdir()))
    for name, made in aside(work, "12"):
        assert np.array_equal(np.asarray(made["all"]), wave * int(name))
        assert np.array_equal(np.asarray(made["end"]), (wave * int(name))[:, 90_000:])
    del made
    assert len(list(Path("/dev/fd").iterdir())) == open_before
    assert not list(tmp_path.iterdir())


def test_what_fails_there_fails_here() -> None:
    def work(name: str) -> str:
        if name == "bad":
            raise LevareError("no such string")
        return name

    with pytest.raises(LevareError, match="no such string") as told:
        list(aside(work, ["good", "bad", "later"]))
    assert "in work" in "".join(told.value.__notes__)


class OddError(Exception):
    def __init__(self, what: str, where: str) -> None:
        super().__init__(f"{what} in {where}")


def test_an_error_that_cannot_travel_leaves_its_words() -> None:
    # Only one of them fails: of two that do, what is told is the one that came first.
    def odd(name: str) -> str:
        if name == "one":
            raise OddError("a hole", name)
        return name

    with pytest.raises(RuntimeError, match="OddError: a hole in one") as told:
        list(aside(odd, ["one", "two"]))
    assert "in odd" in "".join(told.value.__notes__)

    def leaves(name: str) -> str:
        if name == "one":
            raise SystemExit(f"no {name}: write it first")
        return name

    with pytest.raises(SystemExit, match="no one: write it first"):
        list(aside(leaves, ["one", "two"]))


def test_what_remembers_is_done_here_and_in_its_order() -> None:
    told = []

    def work(name: str) -> int:
        told.append(name)
        return os.getpid()

    made = dict(aside(work, "abcd", here="bd"))
    assert list(made) == ["a", "b", "c", "d"]
    assert told == ["b", "d"]
    assert {name for name, pid in made.items() if pid == os.getpid()} == {"b", "d"}


def test_one_that_waits_lets_the_others_go_first() -> None:
    """The bass needs what comes of the kick, and nobody else has to stand in line for it."""
    pushed = list[str]()

    def work(name: str) -> tuple[list[str], float]:
        now = time.monotonic()
        time.sleep(0.2 if name == "kick" else 0)
        return [*pushed], now

    made = {}
    for name, some in aside(
        work, ["kick", "bass", "pad"], 2, waits=lambda name: name == "bass" and not pushed
    ):
        made[name] = some
        pushed.append(name)
    assert list(made) == ["kick", "bass", "pad"]
    assert "kick" in made["bass"][0]
    assert made["pad"] < made["bass"]
    # Whoever is asked for by its turn never waits, or nobody would ever come.
    assert len(list(aside(work, ["kick", "bass"], waits=lambda _: True))) == 2


def test_of_the_heavy_ones_a_pair_goes_at_once(tmp_path: Path) -> None:
    def work(name: str) -> int:
        (tmp_path / name).touch()
        time.sleep(0.05)
        most = len(list(tmp_path.glob("h*")))
        (tmp_path / name).unlink()
        return most

    names = ["h1", "h2", "a", "h3", "h4", "b"]
    heavy = {name for name in names if name[0] == "h"}
    for pair in (1, 2):
        made = dict(aside(work, names, 6, heavy=heavy, pair=pair))
        assert list(made) == names
        assert max(made[name] for name in heavy) <= pair


def test_one_that_is_alone_may_start_others() -> None:
    def work(name: str) -> int | set[int]:
        if name == "here":
            return os.getpid()
        return {pid for _, pid in aside(lambda _: os.getpid(), "xy")} | {os.getpid()}

    made = dict(aside(work, ["here", "there"], here=["here"]))
    assert made["here"] == os.getpid()
    assert len(made["there"]) == 3


def test_what_cannot_travel_is_said() -> None:
    with pytest.raises(RuntimeError, match=r"one: .*pickle"):
        list(aside(lambda _: threading.Lock(), ["one", "two"]))


def test_one_that_is_killed_is_said() -> None:
    def work(name: str) -> str:
        if name == "bass":
            os.kill(os.getpid(), signal.SIGKILL)
        return name

    with pytest.raises(LevareError, match=r"process of bass was cut \(SIGKILL\): is there memory"):
        list(aside(work, ["kick", "bass"]))


def test_who_leaves_early_leaves_nobody_behind() -> None:
    def work(name: str) -> int:
        time.sleep(0 if name == "first" else 60)
        return os.getpid()

    for _ in aside(work, ["first", "slow", "slower"], hands=3):
        break
    with pytest.raises(ChildProcessError):
        os.waitpid(-1, os.WNOHANG)


def test_it_is_done_here_when_another_process_would_not_help() -> None:
    def work(_: str) -> int:
        return os.getpid()

    here = os.getpid()
    assert dict(aside(work, ["alone"])) == {"alone": here}
    assert dict(aside(work, "ab", hands=1)) == {"a": here, "b": here}
    stop = threading.Event()
    beside = threading.Thread(target=stop.wait)
    beside.start()
    assert dict(aside(work, "ab")) == {"a": here, "b": here}
    stop.set()
    beside.join()

    def inside(_: str) -> bool:
        assert desk._inside
        return {pid for _, pid in aside(work, "xy")} == {os.getpid()}

    assert dict(aside(inside, "ab")) == {"a": True, "b": True}
