"""Loops: where they are put, what they sound like, and the instrument that is made of them."""

import os
from pathlib import Path

import numpy as np
import pytest
import soundfile

from levare import held, sfz

RATE = 48_000


def horn(seconds: float = 6, hertz: float = 220, breath: float = 0.02) -> np.ndarray:
    """A note that begins, stays with a slow wave in it, and ends as the player runs out of air."""
    t = np.arange(round(seconds * RATE)) / RATE
    wave = sum(np.sin(2 * np.pi * hertz * k * t) / k for k in range(1, 6))
    level = np.clip(t / 0.08, 0, 1) * np.clip((seconds - t) / 0.5, 0, 1) * 10 ** (-t / 60)
    noise = np.random.default_rng(3).standard_normal((2, len(t))) * breath
    return ((wave + noise) * level * (1 + 0.1 * np.sin(2 * np.pi * 0.7 * t)) * 0.2).T


def test_a_held_note_goes_round_and_nobody_can_tell_where() -> None:
    audio = horn()
    loop = held.looped(audio, RATE)
    assert loop is not None
    assert loop.alike > 0.95
    assert 0.2 * RATE < loop.start < loop.end < 5.6 * RATE
    assert loop.end - loop.start > 1.5 * RATE
    made = held.melted(audio, RATE, loop)
    assert np.abs(made[: loop.start] - audio[: loop.start]).max() < 1e-9
    round_ = np.concatenate([made[: loop.end], made[loop.start : loop.end]])
    # Neither a jump in the wave nor a step in its level.
    steps = np.abs(np.diff(round_, axis=0)).max(1)
    here = slice(loop.end - RATE // 100, loop.end + RATE // 100)
    assert steps[here].max() <= steps[RATE // 2 : loop.start].max() * 1.05
    before, after = (
        np.sqrt((round_[loop.end + a : loop.end + a + RATE // 5] ** 2).mean())
        for a in (-RATE // 5, 0)
    )
    assert after / before == pytest.approx(1, abs=0.06)


def test_a_slow_vibrato_is_not_the_end_of_the_note() -> None:
    t = np.arange(8 * RATE)[:, None] / RATE
    dips = 1 - 0.55 * np.exp(-(((t - 2.6) % 2.6 - 1.3) ** 2) / 0.05)
    first, last = held.calm(horn(8) * dips, RATE)
    assert last - first < 0.4 * len(t)
    loop = held.looped(horn(8) * dips, RATE)
    assert loop is not None
    assert loop.end - loop.start > 2 * RATE


@pytest.mark.parametrize("fall", [1.2, 3])
def test_a_note_that_dies_away_has_no_way_round(fall: float) -> None:
    t = np.arange(6 * RATE)[:, None] / RATE
    assert (
        held.looped(np.repeat(np.sin(2 * np.pi * 220 * t) * np.exp(-t * fall), 2, 1), RATE) is None
    )


def test_an_instrument_is_made_once_with_what_it_includes(tmp_path: Path) -> None:
    (tmp_path / "in put").mkdir()
    for name, seconds in (("a b.wav", 5), ("c.wav", 4), ("short.wav", 0.3)):
        soundfile.write(tmp_path / "in put" / name, horn(seconds), RATE)
    (tmp_path / "more.txt").write_text("<region> sample=$NAME.wav key=62\n")
    path = tmp_path / "horn.sfz"
    path.write_text(
        "<control> default_path=in put\\\n<global> ampeg_release=0.7\n"
        "<region> sample=a b.wav lokey=58 hikey=61 // the low one\n"
        '#define $NAME c\n#include "more.txt"\n'
        "<region> sample=short.wav key=63\n<region> sample=*sine key=64\n"
    )
    made = held.endless(path, tmp_path / "held")
    assert made is not None
    said = made.read_text()
    assert said.count("loop_mode=loop_continuous loop_start=") == 2
    assert "ampeg_release=0.7" in said
    assert "lokey=58 hikey=61" in said
    assert "default_path" not in said
    assert f"sample={(tmp_path / 'in put' / 'short.wav').resolve()} key=63" in said
    assert "sample=*sine key=64" in said
    when = made.stat().st_mtime_ns
    assert held.endless(path, tmp_path / "held") == made
    assert made.stat().st_mtime_ns == when


def test_what_has_loops_of_its_own_or_nothing_held_is_left_alone(tmp_path: Path) -> None:
    soundfile.write(tmp_path / "a.wav", horn(), RATE)
    soundfile.write(tmp_path / "b.wav", horn(0.4), RATE)
    for name, text in (
        ("own", "<region> sample=a.wav loop_start=10 loop_end=9000\n"),
        ("none", "<region> sample=b.wav\n"),
    ):
        (tmp_path / f"{name}.sfz").write_text(text)
        for _ in range(2):
            assert held.endless(tmp_path / f"{name}.sfz", tmp_path / "held") is None


def test_the_loops_that_nobody_plays_are_let_go(tmp_path: Path) -> None:
    folder, day = tmp_path / "held", 86_400
    soundfile.write(tmp_path / "a.wav", horn(), RATE)
    made = []
    for name in ("old", "new"):
        (tmp_path / f"{name}.wav").write_bytes((tmp_path / "a.wav").read_bytes())
        (tmp_path / f"{name}.sfz").write_text(f"<region> sample={name}.wav\n")
        one = held.endless(tmp_path / f"{name}.sfz", folder)
        assert one is not None
        made.append(one)

    def aged(days: float) -> None:
        for path in folder.iterdir():
            before = path.stat().st_mtime - days * day
            os.utime(path, (before, before))

    aged(20)
    when = made[1].stat().st_mtime_ns
    held.endless(tmp_path / "new.sfz", folder)
    assert made[1].stat().st_mtime_ns == when  # its takes are known by it
    sfz.forget(folder, 30)
    assert [one.is_file() for one in made] == [True, True]
    aged(20)
    sfz.forget(folder, 30)
    assert [one.is_file() for one in made] == [False, True]
    (loop,) = folder.glob("*.flac")
    assert loop.name in made[1].read_text()
