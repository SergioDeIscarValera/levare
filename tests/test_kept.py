"""What was made of a recording is not made again, unless something of it changed."""

from pathlib import Path

import numpy as np
import pytest

from levare import engine, kept
from levare.aside import Task, tasks
from levare.dsp import Audio

type Table = np.ndarray


@pytest.fixture(autouse=True)
def nothing_kept(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(engine, "CACHE", tmp_path / "takes")


def test_it_is_made_once_for_each_sound_and_each_network(tmp_path: Path, monkeypatch) -> None:
    done = tmp_path / "done"
    weights = tmp_path / "weights"
    weights.write_bytes(b"1")

    def ask(audio: Audio, what: str = "who") -> Table:
        def part(number: int) -> Table:
            with done.open("a") as file:  # from another process too
                file.write(".")
            return np.arange(6).reshape(2, 3) / 7 + audio.sum() + number

        def task() -> Task[Table]:
            return Task([lambda: part(0), lambda: part(1)], np.concatenate)

        return next(tasks([kept.kept(audio, what, task, weights)]))

    one, other = np.ones((1, 50_000), np.float32), np.ones((1, 50_001), np.float32)
    first = ask(one)
    assert first.shape == (4, 3)
    assert first.dtype == np.float32
    assert np.array_equal(ask(one), first)
    assert len(done.read_text()) == 2
    ask(other)
    ask(one, "like")
    weights.write_bytes(b"22")
    ask(one)
    assert len(done.read_text()) == 8
    monkeypatch.setattr(kept, "_levare", lambda: b"another")
    ask(one)
    assert len(done.read_text()) == 10


@pytest.mark.parametrize("shape", [(512,), (4, 0), (960, 440)])
def test_it_comes_back_with_its_shape(shape: tuple[int, ...]) -> None:
    made = np.random.default_rng(3).normal(size=shape).astype(np.float32)
    audio = np.ones((2, 9), np.float32)
    for _ in range(2):
        task = kept.kept(audio, "it", lambda: Task([lambda: made], lambda some: some[0]))
        assert np.array_equal(next(tasks([task])), made)
    assert len(list(engine.CACHE.glob("*.wav"))) == 1  # that the broom of the takes sweeps
