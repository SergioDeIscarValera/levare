"""What each pedal does, measured on what comes out of it."""

import numpy as np
import pytest

from levare import fx
from levare.engine import RATE
from levare.errors import LevareError
from levare.score import Song


def song() -> Song:
    made = Song("t", 120)  # a beat is half a second
    made.end = 16
    return made


def struck(*beats: float, long: float = 8, hz: float = 800) -> np.ndarray:
    """A short tone at each of some beats."""
    out = np.zeros((2, round(long * RATE)), np.float32)
    tone = np.sin(2 * np.pi * hz * np.arange(2400) / RATE) * np.hanning(2400)
    for beat in beats:
        at = round(beat / 2 * RATE)
        out[:, at : at + 2400] = 0.5 * tone
    return out


def level(audio: np.ndarray, second: float, long: float = 0.05) -> np.ndarray:
    """Of each side, in dB."""
    some = audio[:, round(second * RATE) : round((second + long) * RATE)]
    return 10 * np.log10((some**2).mean(1) + 1e-12)


def centre(audio: np.ndarray, second: float, long: float) -> float:
    """The frequency in the middle of what sounds there."""
    some = audio[0, round(second * RATE) : round((second + long) * RATE)]
    power = np.abs(np.fft.rfft(some * np.hanning(len(some)))) ** 2
    return float(power @ np.fft.rfftfreq(len(some), 1 / RATE) / power.sum())


def test_a_tape_repeats_in_time_from_side_to_side_and_dies_away():
    out = fx.tape(1, 0.5, wow=0)(struck(0), song())
    assert level(out, 0).max() < -100  # wet only
    turns = [level(out, 0.5 * turn) for turn in range(1, 6)]
    assert all(np.argmax(sides) == turn % 2 for turn, sides in enumerate(turns, 1))
    falls = np.diff([sides.max() for sides in turns])
    assert np.all((falls < -5) & (falls > -9))
    assert level(out, 0.75).max() < -60


def test_a_tape_that_feeds_itself_goes_on_and_is_never_louder_than_it_can():
    out = fx.tape(1, ((0, 1.3), (8, 1.3), (8.5, 0)))(struck(0), song())
    kept = [level(out, 0.5 * turn, 0.5).max() for turn in (1, 3, 7)]
    assert np.ptp(kept) < 4  # as loud after eight times round as after one
    assert np.abs(out).max() < 0.6
    assert level(out, 7).max() < -60  # the hand went back


def test_a_dirty_tape_has_what_nobody_played():
    audio = struck(0, hz=500)
    clean, dirty = (fx.tape(1, 0, 20, 20000, dirt, 0)(audio, song()) for dirt in (-40, 12))

    def third(audio):
        power = np.abs(np.fft.rfft(audio[0, 24000:26400])) ** 2
        return 10 * np.log10(power[70:80].sum() / power[20:30].sum())

    assert third(dirty) > third(clean) + 30


def test_the_motor_wavers_as_much_as_it_is_told():
    audio = np.tile(np.sin(2 * np.pi * 1000 * np.arange(8 * RATE) / RATE), (2, 1)).astype("f4")
    for wow, least, most in ((0, 0, 0.02), (1, 0.6, 1.1)):
        out = fx.tape(0.5, 0, wow=wow)(audio, song())[0, RATE:]
        up = np.flatnonzero((out[:-1] < 0) & (out[1:] >= 0))
        exact = up + out[up] / (out[up] - out[up + 1])
        speed = 10 / np.diff(exact[::10]) * RATE / 1000 - 1
        assert least <= 100 * np.abs(speed).max() <= most


def test_the_heads_of_a_tape_are_not_that_near():
    with pytest.raises(LevareError, match="too few between the heads"):
        fx.tape(0.001)(struck(0), song())


def test_a_hand_lets_one_stroke_in():
    audio = struck(0, 1, 2, 3, 4)
    out = fx.throw((1, 0.5), (2.9, 0.2), (3, 0.5))(audio, song())
    heard = [level(out, beat / 2).max() > -40 for beat in range(5)]
    assert heard == [False, True, False, True, False]
    at = slice(RATE // 2, RATE // 2 + 2400)
    assert np.array_equal(out[:, at], audio[:, at])
    assert not fx.throw()(audio, song()).any()


def test_a_brake_falls_until_it_stops_and_then_it_goes_on():
    audio = np.tile(np.sin(2 * np.pi * 1000 * np.arange(4 * RATE) / RATE), (2, 1)).astype("f4")
    out = fx.brake((2, 2))(audio, song())
    hz = [centre(out, 1 + at, 0.05) for at in (0, 0.4, 0.7)]
    assert hz[0] == pytest.approx(1000, rel=0.02)
    assert hz[1] == pytest.approx(1000 * (1 - 0.425**1.3), rel=0.03)
    assert hz[2] < 450
    assert level(out, 1.98, 0.02).max() < -20
    for there in (slice(0, RATE), slice(2 * RATE, None)):
        assert np.array_equal(out[:, there], audio[:, there])


def noise(long: float = 4) -> np.ndarray:
    wave = np.random.default_rng(0).standard_normal((1, round(long * RATE)))
    return np.tile(0.1 * wave, (2, 1)).astype("f4")


def test_a_foot_moves_the_voice_of_a_wah():
    rocked = fx.wah()(noise(), song())
    heel, toe = (
        np.mean([centre(rocked, beat / 2 + at, 0.04) for beat in range(1, 8)])
        for at in (-0.02, 0.23)
    )
    assert heel < 1200 < 2000 < toe
    pressed = fx.wah((0, 0), (8, 1))(noise(), song())
    way = [centre(pressed, at, 0.2) for at in (0, 1, 2, 3, 3.8)]
    assert way == sorted(way)


def test_a_wah_that_is_touched_opens_with_the_strength():
    audio = noise()
    audio[:, 2 * RATE :] *= 0.05
    out = fx.wah(touch=True)(audio, song())
    assert centre(out, 1, 0.5) > 1.6 * centre(out, 3.4, 0.5)


def test_a_cloth_on_a_drum_leaves_its_front_and_shortens_the_rest():
    t = np.arange(4 * RATE) / RATE
    boom = np.sin(2 * np.pi * 90 * t) * np.exp(-(t % 1) * 20)
    audio = np.tile(0.5 * boom, (2, 1)).astype("f4")
    out = fx.damp(2.5)(audio, song())
    fronts = [level(out, at, 0.004) - level(audio, at, 0.004) for at in (1, 2, 3)]
    assert np.allclose(fronts, 0, atol=0.5)
    falls = level(audio, 1.05, 0.02) - level(audio, 1.0, 0.02)
    assert np.allclose(level(out, 1.05, 0.02) - level(out, 1.0, 0.02), 2 * falls, atol=3)
    assert np.allclose(level(audio, 1.4, 0.05) - level(out, 1.4, 0.05), 16, atol=1)


def test_a_room_breathes_between_the_strokes_and_goes_with_the_last_one():
    audio = struck(2, 6, 10)
    out = fx.air(-40)(audio, song())
    loud = 10 * np.log10((audio**2).mean() * 8 / 5)
    assert np.allclose(level(out, 3.5, 0.5), loud - 40, atol=3)
    assert level(out, 0, 0.5).max() < -100
    assert level(out, 7.5, 0.5).max() < -100
