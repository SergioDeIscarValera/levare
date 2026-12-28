"""The electric organ, its vibrato and the speaker that turns."""

from itertools import pairwise
from pathlib import Path

import mido
import numpy as np
import pytest

from levare import fx
from levare.dsp import Audio
from levare.engine import RATE, instruments
from levare.errors import LevareError
from levare.score import Song, Track
from levare.sfz import inspect
from levare.tape import whole
from levare.tonewheel import (
    BARS,
    FILE,
    KEYS,
    NAME,
    PARTIALS,
    WHEELS,
    draw,
    organ,
    play,
    put,
    taken,
    wheel,
)

SECONDS = 24


def test_the_wheels_are_a_scale_that_the_gears_do_not_quite_reach() -> None:
    cents = [1200 * np.log2(wheel(n) / 440) - 100 * (n - 46) for n in range(1, WHEELS + 1)]
    assert wheel(46) == 440
    assert 0.3 < max(map(abs, cents)) < 2


def test_a_key_past_the_last_wheel_takes_an_octave_of_it() -> None:
    assert taken(60, 0) == 37
    assert [taken(KEYS[0], partial) for partial in PARTIALS[:3]] == [13, 20, 13]
    assert all(13 <= taken(key, partial) <= WHEELS for key in KEYS for partial in PARTIALS)


def played(notes: list[tuple[float, float, int]], bars: str, percussion: str = "") -> Audio:
    """One side of some notes: from which second to which, and their keys."""
    song = Song("organ", 60)
    track = song.track("organ", organ(bars, percussion))
    for start, end, key in notes:
        track.note(start, key, end - start)
    first = [
        mido.Message("control_change", control=c, value=v) for c, v in track.instrument.controls
    ]
    return play(song.midi(track, first), RATE)[:, 0]


def level(wave: Audio, second: float, hz: float, long: float = 0.2) -> float:
    """How strong a pitch is from a second on."""
    some = wave[round(second * RATE) :][: round(long * RATE)]
    some = some * np.hanning(len(some))
    return 4 * abs(some @ np.exp(-2j * np.pi * hz * np.arange(len(some)) / RATE)) / len(some)


def test_each_bar_is_a_harmonic_and_a_notch_is_three_decibels() -> None:
    for i, partial in enumerate(PARTIALS):
        wave = played([(0, 1, 57)], "".join("8" if i == j else "0" for j in range(9)))
        assert level(wave, 0.5, wheel(taken(57, partial))) == pytest.approx(0.05, rel=0.01)
    soft = played([(0, 1, 57)], "005000000")
    assert level(soft, 0.5, 220) == pytest.approx(0.05 * 10 ** (-9 / 20), rel=0.02)


def test_two_keys_that_take_the_same_wheel_take_the_same_wave() -> None:
    # The fourth bar of a key is the third one of the key an octave over it.
    one, both = (played([(0, 2, 57), (0.31, 2, key)], "008800000") for key in (57, 69))
    assert level(both, 1, 440) == pytest.approx(2 * level(one, 1, 440), rel=0.01)


def test_the_percussion_waits_until_every_key_is_up() -> None:
    wave = played([(0, 2, 60), (1, 3, 67), (4, 5, 60), (4, 5, 64)], "008000000", "third")
    pings = {key: wheel(taken(key, 19)) for key in (60, 64, 67)}
    assert level(wave, 0, pings[60], 0.05) > 0.06
    assert level(wave, 0.5, pings[60]) < 0.01  # it is 60 dB down in a second
    assert level(wave, 1, pings[67], 0.05) < 0.005
    assert all(level(wave, 4, pings[key], 0.05) > 0.06 for key in (60, 64))
    slow = played([(0, 2, 60)], "008000000", "third slow")
    assert level(slow, 0.5, pings[60]) > 0.02


def test_no_strength_changes_it_and_it_ends_in_silence() -> None:
    wave = played([(0, 1, 60)], "888888888")
    assert not wave[round(1.1 * RATE) :].any()
    assert np.abs(np.diff(wave)).max() < 0.2


def test_it_says_what_it_has(tmp_path: Path) -> None:
    put(tmp_path)
    said = inspect(tmp_path / FILE)
    assert said["keys"] == set(KEYS)
    assert said["starts"] == {BARS: 127, BARS + 1: 127, BARS + 2: 127}
    assert set(dict(organ().controls)) <= said["answers"]


def test_the_instrument_is_there_for_whoever_looks_for_it(tmp_path: Path) -> None:
    put(tmp_path / "nothing")
    assert not (tmp_path / "nothing").exists()
    found = {path.stem: path for path in instruments(tmp_path, ".sfz")}
    before = found[NAME].stat().st_mtime_ns
    put(tmp_path)
    assert found[NAME].stat().st_mtime_ns == before


def test_the_bars_are_written_as_an_organist_does() -> None:
    controls = dict(organ("80 4000 008", "third slow").controls)
    assert [controls[BARS + i] for i in range(9)] == [127, 0, 64, 0, 0, 0, 0, 0, 127]
    assert (controls[30], controls[31], controls[32]) == (0, 127, 127)


@pytest.mark.parametrize("bars", ["88800000", "888000009", "full"])
def test_a_registration_is_nine_digits_to_eight(bars: str) -> None:
    with pytest.raises(LevareError, match="nine digits"):
        organ(bars)


def test_a_percussion_that_an_organ_has_not_is_refused() -> None:
    with pytest.raises(LevareError, match="'fourth' is no percussion"):
        organ("888000000", "fourth")


def test_a_hand_moves_the_bars_at_once_or_little_by_little() -> None:
    at_once = draw(Track("organ", organ("800000000")), (8, "880000000"))
    assert (8, BARS + 1, 127) in at_once.controls
    slowly = draw(Track("organ", organ("800000000")), (8, "880000000"), over=2)
    way = [value for _, control, value in slowly.controls if control == BARS + 1]
    assert (way[0], way[-1]) == (0, 127)
    assert all(b > a for a, b in pairwise(way))
    assert {control for _, control, _ in slowly.controls} == {BARS + 1}


def tone(hz: float) -> Audio:
    t = np.arange(SECONDS * RATE) / RATE
    return np.tile(0.2 * np.sin(2 * np.pi * hz * t), (2, 1)).astype(np.float32)


def turns(audio: Audio, begin: float, end: float) -> tuple[float, float]:
    """How many times a second a level comes and goes in a stretch, and by how many dB."""
    hop = 240
    some = audio[0, round(begin * RATE) : round(end * RATE)]
    level = 20 * np.log10(np.sqrt((some.reshape(-1, hop) ** 2).mean(1)) + 1e-9)
    size = 16 * len(level)
    seen = np.abs(np.fft.rfft((level - level.mean()) * np.hanning(len(level)), size))
    return np.fft.rfftfreq(size, hop / RATE)[seen.argmax()], np.ptp(level)


def test_the_horn_is_at_its_speed_at_once_and_the_drum_takes_its_time() -> None:
    song = Song("organ", 60)
    speaker = fx.leslie((0, "slow"), (8, "fast"))
    horn, drum = (whole(speaker(tone(hz), song)) for hz in (2000, 200))
    assert turns(horn, 1, 7)[0] == pytest.approx(0.5, abs=0.1)
    assert turns(horn, 10, 12)[0] == pytest.approx(6.6, abs=0.2)
    assert turns(drum, 10, 11)[0] < 4
    assert turns(drum, 22, 24)[0] == pytest.approx(6.0, abs=0.3)
    # What a microphone heard at each side of a real one: the lows are still, and the same in both.
    assert 6 < turns(horn, 18, 20)[1] < 12
    assert 2 < turns(drum, 18, 20)[1] < 4
    assert np.corrcoef(drum)[0, 1] > 0.98


def test_a_speaker_goes_slow_or_fast() -> None:
    with pytest.raises(LevareError, match="not quick"):
        fx.leslie((0, "quick"))


def test_a_vibrato_bends_the_note_and_a_chorus_keeps_it_beside() -> None:
    song, still = Song("organ", 60), tone(1000)
    only, both = (whole(fx.scanner(setting)(still, song)) for setting in ("V3", "C3"))
    assert turns(only, 2, 4)[1] < 0.5
    assert turns(both, 2, 4)[1] > 3
    seen = np.abs(np.fft.rfft(only[0, RATE : 3 * RATE] * np.hanning(2 * RATE)))
    assert seen[2000] < 0.5 * seen.max()
    with pytest.raises(LevareError, match="V1 to V3"):
        fx.scanner("C4")
