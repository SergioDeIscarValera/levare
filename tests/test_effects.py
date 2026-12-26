import types

import numpy as np
import pytest

from levare import dsp, dynamics, fx
from levare.audition import fundamental
from levare.engine import RATE

SONG = types.SimpleNamespace(seconds=lambda beat: beat / 2, bpm=120)


def tone(hz, seconds=2.0, level=0.2):
    t = np.arange(round(seconds * RATE)) / RATE
    return np.repeat((level * np.sin(2 * np.pi * hz * t))[None], 2, axis=0)


def gain(effect, hz, part=slice(RATE // 2, RATE)):
    """What the effect does to a steady tone, in dB."""
    before = tone(hz)
    after = effect(before, SONG)
    return 20 * np.log10(np.std(after[:, part]) / np.std(before[:, part]))


@pytest.mark.parametrize(
    ("effect", "gains"),
    [
        (fx.bell(1000, 6, 2), {1000: 6, 100: 0, 10_000: 0}),
        (fx.shelf_low(200, -5), {40: -5, 200: -2.5, 5000: 0}),
        (fx.shelf_high(5000, 4), {200: 0, 5000: 2, 16_000: 4}),
        (fx.sweep((0, 1000), (4, 1000), resonance=0), {50: 0, 1000: -12, 4000: -50}),
        (fx.sweep((0, 1000), (4, 1000), resonance=0, high=True), {15_000: 0, 1000: -12, 250: -49}),
    ],
)
def test_a_filter_does_what_it_says_at_each_frequency(effect, gains):
    assert {hz: gain(effect, hz) for hz in gains} == pytest.approx(gains, abs=0.7)


def test_a_sweep_opens_with_the_song():
    opening = fx.sweep((0, 200), (4, 12_000))
    assert gain(opening, 4000, slice(0, RATE // 4)) < -40
    assert gain(opening, 4000, slice(-RATE // 4, None)) > -3


def test_a_compressor_holds_the_loud_and_leaves_the_quiet_and_the_picture():
    audio = np.concatenate([tone(300, 1, 0.05), tone(300, 1, 0.8)], axis=1)
    audio[1] *= 0.25
    out = dynamics.compressor(audio, RATE, -20, 4, 5, 100)
    quiet, loud = slice(RATE // 2, RATE), slice(-RATE // 2, None)
    assert np.std(out[0, quiet]) == pytest.approx(np.std(audio[0, quiet]), rel=0.01)
    # 18 dB over the threshold at 4:1 leaves 4.5.
    assert 20 * np.log10(np.abs(out[0, loud]).max() / 0.8) == pytest.approx(-13.5, abs=1)
    assert np.allclose(out[1], out[0] * 0.25)


def test_a_limiter_stops_the_peaks_between_the_samples_and_nothing_else():
    # At a quarter of the rate and 45 degrees, every sample misses the top of the wave.
    turn = np.pi / 2 * np.arange(RATE) + np.pi / 4
    hot = np.repeat((np.sin(turn) * np.where(np.arange(RATE) > RATE // 2, 1, 0.1))[None], 2, 0)
    assert np.abs(hot).max() < 0.71
    out = dynamics.limiter(hot, RATE, -3)
    assert 20 * np.log10(dsp.peaks_between(out).max()) == pytest.approx(-3, abs=0.1)
    early = slice(0, RATE // 2 - RATE // 100)
    assert np.allclose(out[:, early], hot[:, early])


def test_a_double_is_late_and_wanders_no_further_than_it_says():
    audio = tone(440, 6)
    left, right = fx.double(ms=20, cents=10)(audio, SONG)
    assert np.allclose(left, audio[0])
    assert np.abs(right[: RATE // 60]).max() < 1e-3
    pitches = [fundamental(right[at : at + RATE // 4]) for at in range(RATE, 5 * RATE, RATE // 4)]
    cents = 1200 * np.log2(np.array(pitches) / 440)
    assert 4 < np.abs(cents).max() < 11


def test_a_chorus_makes_a_mono_part_wide():
    noise = np.repeat(np.random.default_rng(1).normal(0, 0.1, (1, RATE)), 2, axis=0)
    left, right = fx.chorus()(noise, SONG)
    assert np.corrcoef(left, right)[0, 1] < 0.9


@pytest.fixture
def church(monkeypatch):
    """A space that falls 60 dB in a second and a half, more slowly the lower it is."""
    t = np.arange(round(1.2 * RATE)) / RATE  # the recording ends before its tail does
    noise = np.random.default_rng(0).normal(size=(2, len(t))).astype(np.float32)
    room = noise * 10 ** (-3 * t / 1.5)
    room /= np.sqrt((room**2).sum(1).mean())
    monkeypatch.setattr(fx, "impulse", lambda name: room)
    return room


def lasts(room):
    """The seconds in which a tail falls 60 dB, from how it falls between 5 and 25."""
    left = 10 * np.log10(np.cumsum((room**2).sum(0)[::-1])[::-1] / (room**2).sum() + 1e-12)
    a, b = np.searchsorted(-left, [5, 25])
    return 60 * (b - a) / RATE / 20


@pytest.mark.parametrize("by", [1.5, 3.0])
def test_a_room_lasts_as_many_times_longer_as_asked(church, by):
    longer = fx._longer("church", by)
    assert lasts(longer) == pytest.approx(by * 1.5, rel=0.1)
    assert (longer**2).sum(1).mean() == pytest.approx(1, abs=0.01)
    early = slice(0, round(fx.EARLY / 4 * RATE))  # what the walls say at first is the recording
    said = [np.corrcoef(a[early], b[early])[0, 1] for a, b in zip(longer, church, strict=True)]
    assert min(said) > 0.99
    assert abs(np.corrcoef(*longer[:, RATE:])[0, 1]) < 0.1  # as wide as it was


def test_a_longer_space_can_be_put_on_a_part(church):
    dry = tone(440, seconds=0.5)
    dry = np.pad(dry, ((0, 0), (0, 3 * RATE)))
    plain, longer = (fx.space("church", 0, decay=by)(dry, SONG) for by in (1.0, 3.0))
    late = slice(2 * RATE, 3 * RATE)
    assert np.std(longer[:, late]) > 5 * np.std(plain[:, late])
