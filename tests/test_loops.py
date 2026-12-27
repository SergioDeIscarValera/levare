"""What comes back in a recording: the loop, its strokes and its swing."""

import numpy as np
import pytest
from scipy.signal import butter, sosfilt

from levare import loops
from levare.engine import RATE

BPM, BARS = 90, 8
WRITTEN = {
    "kick": "X.....X.X....... X..X....X.......",
    "snare": "....X.......X... ....X.......X.X.",
    "hats": "X.X.X.X.X.X.X.X. X.X.X.X.X.X.XXX.",
}


def struck(kind: str, luck: np.random.Generator) -> np.ndarray:
    """A stroke of a kit that nobody recorded."""
    t = np.arange(round(0.2 * RATE)) / RATE
    noise = luck.normal(size=len(t))
    if kind == "kick":
        return np.sin(2 * np.pi * (55 * t + 6 * (1 - np.exp(-t * 40)) / 2)) * np.exp(-t * 18)
    low, high, fades = {"snare": (180, 6000, 25), "hats": (7000, 16000, 70)}[kind]
    band = butter(2, (low, high), "bandpass", fs=RATE, output="sos")
    return sosfilt(band, noise) * np.exp(-t * fades) * (1 if kind == "snare" else 0.3)


def beat(late: float = 0.5, voice: bool = False, hats: str = "") -> tuple[np.ndarray, np.ndarray]:
    """Eight bars of a loop of two, and when each beat falls."""
    luck, long = np.random.default_rng(3), 60 / BPM
    out = np.zeros(round((BARS * 4 * long + 1) * RATE))
    for kind, row in WRITTEN.items():
        row = hats if hats and kind == "hats" else row
        marks = row.replace(" ", "") * (BARS // 2)
        for i, mark in enumerate(marks):
            if mark == "X":
                at = round((i // 2 / 2 + i % 2 * late / 2) * long * RATE)
                one = struck(kind, luck)
                out[at : at + len(one)] += one
    if voice:
        t = np.arange(len(out)) / RATE
        steps = luck.choice([220, 247, 262, 294, 330], len(out) // 9000 + 1).repeat(9000)
        out += 0.3 * np.sign(np.sin(2 * np.pi * np.cumsum(steps[: len(t)]) / RATE))
    return np.stack([out, out]).astype(np.float32) / 4, np.arange(BARS * 4 + 1) * long


def marks(row: list[int]) -> str:
    return "".join("X" if digit else "." for digit in row)


@pytest.mark.parametrize("voice", [False, True])
def test_the_loop_is_found_and_its_strokes_with_it(voice) -> None:
    audio, beats = beat(voice=voice)
    found = loops.loop(loops.levels(audio), beats, 4)
    assert (found.bars, found.late) == (2, 0.5)
    for kind in ("kick", "snare"):
        assert marks(found.strokes[kind]) == WRITTEN[kind].replace(" ", "")
    said = found.told()
    assert said[0] == "  beat    comes back every 2 bars"
    assert said[2].startswith("  snare   .... 9... .... 9... | ")


def test_the_holes_of_a_loop_are_told() -> None:
    audio, beats = beat()
    t = np.arange(audio.shape[1]) / RATE
    # A bass that is there in the first and the third beat of each bar, and under the snare is not.
    bass = 0.1 * np.sin(2 * np.pi * 50 * t) * ((t * BPM / 60) % 2 < 1)
    found = loops.loop(loops.levels((audio + bass).astype(np.float32)), beats, 4)
    low = np.array(found.fills["low"]).reshape(2, 4, 4)
    assert low[:, (0, 2)].min() > low[:, (1, 3)].max()
    assert any(line.startswith("  low     ") for line in found.told())


def test_the_swing_of_the_sixteenths_is_measured() -> None:
    audio, beats = beat(late=0.62, hats="X" * 32)
    found = loops.loop(loops.levels(audio), beats, 4)
    assert found.late == pytest.approx(0.62, abs=0.03)
    assert "its sixteenths swing 1." in found.told()[0]


def test_a_tune_that_goes_round_with_no_kit_has_no_strokes() -> None:
    beats = np.arange(BARS * 4 + 1) * 60 / BPM
    t = np.arange(round(beats[-1] * RATE)) / RATE
    hz = np.array([220, 262, 330, 262, 196, 247, 294, 247] * BARS)
    each = np.minimum((t / (beats[1])).astype(int), len(hz) - 1)
    since = t % beats[1]
    # No click where a note begins or ends: that would be a stroke.
    soft = np.clip(np.minimum(since, beats[1] - since) / 0.02, 0, 1) * np.exp(-3 * since)
    tone = sum(np.sin(2 * np.pi * hz[each] * t * k) / k**2 for k in range(1, 12)) * soft
    found = loops.loop(loops.levels(np.stack([tone, tone]).astype(np.float32)), beats, 4)
    assert found.strokes == {}
    assert found.told()[0].endswith(", with no drums")


def test_what_never_comes_back_is_no_loop() -> None:
    luck = np.random.default_rng(0)
    audio = np.zeros((2, 20 * RATE), np.float32)
    for at in luck.integers(0, 19 * RATE, 60):
        one = struck(luck.choice(["kick", "snare", "hats"]), luck)
        audio[:, at : at + len(one)] += one.astype(np.float32) / 4
    assert loops.loop(loops.levels(audio), np.arange(0, 19, 0.61), 4) is None
    assert loops.loop(loops.levels(audio), np.arange(3) * 0.5, 4) is None  # not two bars
