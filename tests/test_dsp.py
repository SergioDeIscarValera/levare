"""The arithmetic goes by blocks and skips the silences: it has to say what the plain way says."""

import types

import numpy as np
import pytest
from scipy import signal

from levare import dsp, fx
from levare.engine import RATE
from levare.loudness import leaves, left, loudness, moved, moves, whistle, whistles

SONG = types.SimpleNamespace(seconds=lambda beat: beat / 2, bpm=120)


@pytest.fixture
def part():
    """Two phrases of noise, with silence before, between and after, and no round length."""
    audio = np.random.default_rng(1).normal(0, 0.1, (2, 5 * dsp.BLOCK + 777)).astype(np.float32)
    audio[:, : dsp.BLOCK + 50] = 0
    audio[:, 2 * dsp.BLOCK - 9 : 4 * dsp.BLOCK + 3] = 0
    audio[:, -200:] = 0
    return audio


def apart(one, other):
    """The widest gap between two, in dBFS."""
    return 20 * np.log10(np.abs(np.asarray(one) - other).max() + 1e-12)


def test_filters_in_a_row_are_what_each_would_do_after_the_other(part):
    chain = [fx.low_cut(120), fx.bell(800, 4), fx.shelf_high(6000, -3)]
    plain = part.astype(np.float64)
    for effect in chain:
        plain = signal.sosfilt(effect.sos, plain)
    assert apart(fx.run(part, chain, SONG), plain) < -120


def test_what_is_silent_stays_exactly_so(part):
    out = fx.run(part, [fx.low_cut(120), fx.compress(), fx.saturate()], SONG)
    assert not out[:, : dsp.BLOCK].any()
    assert out[:, dsp.BLOCK : 2 * dsp.BLOCK].any()


@pytest.mark.parametrize("early", [0, 900, -900])
def test_a_convolution_is_the_one_of_scipy_moved_in_time(part, early):
    taps = np.random.default_rng(2).normal(0, 0.05, (2, 3001))
    whole = np.pad(signal.fftconvolve(part, taps, axes=1), ((0, 0), (max(0, -early), 3000)))
    plain = whole[:, max(0, early) :][:, : part.shape[1]]
    assert apart(dsp.convolved(part, taps, early), plain) < -115


def test_a_moving_filter_remembers_from_one_hop_to_the_next(part):
    hop = 128
    count = -(-part.shape[1] // hop)
    sections = np.stack(
        [signal.butter(4, hz, fs=RATE, output="sos") for hz in np.geomspace(200, 9000, count)]
    )
    memory, plain = np.zeros((2, 2, 2)), []
    for index, sos in enumerate(sections):
        out, memory = signal.sosfilt(sos, part[:, index * hop : (index + 1) * hop], zi=memory)
        plain.append(out)
    assert apart(dsp.moving(sections, part, hop), np.concatenate(plain, axis=1)) < -115


def test_twice_the_rate_and_back_leaves_what_a_person_hears():
    t = np.arange(RATE) / RATE
    wave = np.stack([np.sin(2 * np.pi * hz * t) for hz in (60, 9000)]) * np.hanning(RATE)
    assert apart(dsp.bent(wave.astype(np.float32), lambda hot: hot), wave) < -60


def test_nearly_the_peak_is_the_percentile(part):
    plain = np.percentile(np.abs(part), 99.9)
    assert dsp.nearly_peak(part) == pytest.approx(plain, rel=1e-6)


def test_the_spectra_are_those_of_welch(part):
    rows = np.concatenate(list(dsp.spectra(part[0], 4096, flat=True)))
    power = (np.abs(rows) ** 2).mean(0)[1:-1] * 2 / (RATE * 4096 * 3 / 8)
    plain = signal.welch(part[0].astype(np.float64), RATE, nperseg=4096)[1][1:-1]
    assert np.allclose(power, plain, rtol=1e-3, atol=1e-12)


@pytest.mark.parametrize(
    ("levels", "lufs"),
    [
        # Three signals of EBU Tech 3341: a tone, one between quieter ones, and one with silences.
        ([(-23, 20)], -23),
        ([(-36, 10), (-23, 60), (-36, 10)], -23),
        ([(-72, 10), (-36, 10), (-23, 60), (-36, 10), (-72, 10)], -23),
    ],
)
def test_loudness_is_that_of_the_norm(levels, lufs):
    parts = [
        10 ** (level / 20) * np.sin(2 * np.pi * 1000 * np.arange(seconds * RATE) / RATE)
        for level, seconds in levels
    ]
    audio = np.tile(np.concatenate(parts).astype(np.float32), (2, 1))
    assert loudness(audio) == pytest.approx(lufs, abs=0.1)


def test_a_bar_of_a_fast_piece_has_a_loudness():
    tone = np.sin(2 * np.pi * 1000 * np.arange(RATE) / RATE).astype(np.float32) * 10 ** (-23 / 20)
    for seconds, lufs in ((0.96, -23), (0.4, -23), (0.3, -np.inf)):
        audio = np.tile(tone[: round(seconds * RATE)], (2, 1))
        assert loudness(audio) == pytest.approx(lufs, abs=0.3)


def test_how_long_a_piece_takes_to_leave():
    t = np.arange(40 * RATE) / RATE
    tone = np.repeat((0.2 * np.sin(2 * np.pi * 440 * t))[None], 2, axis=0)
    # It stops at 30 seconds, or falls from there on so many dB in each one.
    for fall, takes in ((300, 0), (27, 1), (9, 3), (4.5, 6)):
        gone = tone * 10 ** (-fall * np.maximum(0, t - 30) / 20)
        assert leaves(gone) == pytest.approx(takes, abs=0.4)
    assert leaves(tone) == 0
    assert leaves(0 * tone) == 0
    assert left(0) < left(3) < 50 < left(6) < left(30) == 100


def test_how_much_a_piece_moves_is_told_beat_by_beat():
    t = np.arange(12 * RATE) / RATE
    tone = np.tile(np.sin(2 * np.pi * 500 * t), (2, 1)).astype(np.float32) / 3
    beaten = tone * np.where(t % 0.6 < 0.3, 1, 10 ** (-12 / 20)).astype(np.float32)
    # What a song does from one minute to the next is another thing.
    grown = tone * np.where(t < 6, 0.5, 1).astype(np.float32)
    assert moves(tone) == pytest.approx(0, abs=0.2)
    assert moves(grown) == pytest.approx(0, abs=0.2)
    assert moves(beaten) == pytest.approx(12, abs=0.5)
    assert moves(tone[:, :RATE]) == 0
    assert moved(4.3) == pytest.approx(30)
    assert moved(0) == 0 < moved(1) < moved(12) < moved(99) == 100


def test_a_beginning_that_was_cut_has_no_step():
    t = np.arange(4800) / RATE
    bow = np.stack([np.cos(2 * np.pi * 100 * t)] * 2).astype(np.float32) * 0.3
    drum = np.stack([np.sin(2 * np.pi * 100 * t)] * 2).astype(np.float32) * 0.3
    calm = dsp.settled(bow.copy())
    assert not calm[:, 0].any()
    assert np.abs(np.diff(calm)).max() < 0.02
    assert np.array_equal(calm[:, 240:], bow[:, 240:])
    assert np.array_equal(dsp.settled(drum.copy()), drum)
    # A kick under the ceiling, that a slow part leans the other way.
    kick = -0.9 * np.sin(2 * np.pi * 150 * t) + 0.15 * np.cos(2 * np.pi * 20 * t)
    kick = kick.clip(-0.89, 0.89)
    both = np.stack([kick, kick]).astype(np.float32)
    calm = dsp.settled(both.copy())
    assert np.abs(calm).max() <= np.abs(both).max() + 1e-6
    assert np.array_equal(calm[:, 480:], both[:, 480:])
    assert np.abs(np.diff(calm)).max() < 0.02
    assert dsp.settled((bow * 9999).astype(np.int16)).dtype == np.int16
    assert dsp.settled(np.ones((2, 5), np.float32)).shape == (2, 5)


@pytest.mark.parametrize("points", [1, 2, 7, 5000])
def test_a_curve_is_read_the_same_out_of_the_points_around(points):
    rng = np.random.default_rng(points)
    # To the tenth, so some of them fall in one place and the line jumps there.
    places, levels = np.sort(rng.uniform(1, 9, points)).round(1), rng.normal(size=points)
    line = dsp.traced(places, levels)
    for start in (0, places[0], 4.95, places[-1], 9.5):
        at = start + np.arange(4096) / 44100
        assert np.array_equal(line(at), np.interp(at, places, levels))


def test_what_still_rings_at_the_end_falls_away():
    t = np.arange(5 * RATE) / RATE
    rings = np.stack([0.3 * np.sin(2 * np.pi * 220 * t)] * 2).astype(np.float32)
    gone = dsp.let_go(rings.copy())
    assert np.abs(gone[:, -480:]).max() < 1e-4
    assert np.array_equal(gone[:, : 2 * RATE], rings[:, : 2 * RATE])
    assert np.abs(np.diff(gone)).max() <= np.abs(np.diff(rings)).max() * 1.01
    died = rings * np.float32(10) ** (-t.astype(np.float32) * 0.9)
    assert np.array_equal(dsp.let_go(died.copy()), died)
    whole = (rings * 32767).astype(np.int16)
    assert np.abs(dsp.let_go(whole.copy())[:, -480:]).max() < 4
    assert np.array_equal(
        dsp.let_go((died * 32767).astype(np.int16)), (died * 32767).astype(np.int16)
    )
    assert dsp.let_go(np.ones((2, 5), np.float32)).shape == (2, 5)


def test_a_whistle_is_found_in_its_place():
    t = np.arange(8 * RATE) / RATE
    under = sum(np.sin(2 * np.pi * hz * t) for hz in (220, 440, 660, 880, 1320))
    high = 1.2 * np.sin(2 * np.pi * 3900 * t) * ((t > 5) & (t < 6))
    calm, sharp = (np.tile(0.1 * wave, (2, 1)).astype(np.float32) for wave in (under, under + high))
    assert whistle(calm)[0] < 0.01
    share, at, hz = whistle(sharp)
    assert 0.2 < share < 0.6
    assert 4.95 < at < 6
    assert hz == pytest.approx(3900, abs=RATE / 4096)
    assert whistle(0 * calm) == whistle(calm[:, :1000]) == (0, 0, 0)
    assert whistles(0) == 0 < whistles(0.2) < whistles(share) < whistles(1) == 100
