import numpy as np
import pytest

from levare import dsp, dynamics, fx
from levare.audition import fundamental
from levare.engine import RATE
from levare.errors import LevareError
from levare.score import Song

SONG = Song("t", 120)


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


def lines(audio, *hertz):
    """How loud each of some frequencies is, in dB."""
    some = audio[0, RATE // 2 : RATE // 2 + RATE]
    seen = np.abs(np.fft.rfft(some * np.hanning(RATE))) / (RATE / 4)
    return [20 * np.log10(seen[round(hz) - 2 : round(hz) + 3].max() + 1e-9) for hz in hertz]


def test_a_real_speaker_is_hollow_in_the_middle_and_shut_over_it():
    heard = {hz: gain(fx.speaker(), hz) for hz in (40, 160, 800, 3000, 8000)}
    assert heard[3000] - heard[800] > 12
    assert heard[160] - heard[800] > 8
    assert heard[3000] - heard[8000] > 20
    assert heard[160] - heard[40] > 15
    ribbon = {hz: gain(fx.speaker(3), hz) for hz in (3000, 8000)}
    assert ribbon[3000] - ribbon[8000] > heard[3000] - heard[8000]


def test_a_rock_amplifier_breaks_up_and_folds_nothing_back():
    def spectrum(hz, hot):
        some = fx.crunch(hot)(tone(hz), SONG)[0, RATE // 2 : RATE // 2 + RATE]
        return np.abs(np.fft.rfft(some * np.hanning(RATE))) ** 2

    hz, each = 1975, np.arange(RATE // 2 + 1)
    own = np.abs(each - hz * np.round(each / hz)) < 6
    for hot in (8, 24, 32):
        power = spectrum(hz, hot)
        assert 10 * np.log10(power[~own & (each > 60)].sum() / power[own].sum()) < -38, hot
    # The harder it is driven, the more there is over the note.
    over = [(power := spectrum(300, hot))[500:].sum() / power[290:311].sum() for hot in (2, 14, 28)]
    assert over[0] < over[1] / 2 < over[2] / 3
    loud, soft = tone(200, level=0.5), tone(200, level=0.05)
    both = np.concatenate([loud, soft], axis=1).astype(np.float32)
    out = fx.crunch()(both, SONG)
    left = np.std(out[:, RATE // 2 : RATE]) / np.std(out[:, 5 * RATE // 2 : 3 * RATE])
    assert 20 * np.log10(left) < 10  # of the 20 dB that went in: it holds a note up


def test_a_sampler_leaves_the_images_that_no_filter_took_out():
    pace = 26_040 * 2 ** (-5 / 12)
    here, image = lines(fx.sampler()(tone(1000), SONG), 1000, pace - 1000)
    assert here == pytest.approx(lines(tone(1000), 1000)[0], abs=0.5)
    assert image - here == pytest.approx(20 * np.log10(1000 / (pace - 1000)), abs=1)
    assert lines(fx.sampler()(tone(14_000), SONG), 14_000)[0] < -50  # over what it can take in
    assert lines(fx.sampler(pitch=0)(tone(9000), SONG), 9000)[0] > -20


def test_a_sampler_counts_in_few_steps():
    out = fx.sampler(bits=4)(tone(200), SONG)
    assert len(np.unique(out)) <= 17
    assert len(np.unique(fx.sampler(bits=12)(tone(200), SONG))) > 1000
    assert not fx.sampler()(np.zeros((2, RATE), np.float32), SONG).any()
    for wrong in ({"bits": 1}, {"pitch": -24}, {"rate": 500}):
        with pytest.raises(LevareError, match="a sampler of"):
            fx.sampler(**wrong)


def test_the_dust_lies_where_the_record_plays():
    size = 30 * RATE
    loop = np.zeros((2, size), np.float32)
    loop[:, 4 * RATE : 24 * RATE] = tone(300, seconds=20)
    dust = fx.vinyl(-30)(loop, SONG) - loop
    assert not dust[:, : 2 * RATE].any()
    assert not dust[:, 27 * RATE :].any()
    here = slice(5 * RATE, 23 * RATE)
    under = 20 * np.log10(np.std(dust[:, here]) / np.std(loop[:, here]))
    assert under == pytest.approx(-30, abs=1.5)
    turns = round(8 * 1.8 * RATE)  # and each eight turns it is the same
    a, b = dust[:, 5 * RATE : 8 * RATE], dust[:, 5 * RATE + turns : 8 * RATE + turns]
    assert np.allclose(a, b, atol=1e-6)
    assert not np.allclose(fx.vinyl(-30, seed=1)(loop, SONG) - loop, dust, atol=1e-4)
    assert not fx.vinyl()(np.zeros((2, RATE), np.float32), SONG).any()


def test_a_hand_on_a_record_takes_the_sound_to_and_fro():
    song = Song("t", 120)  # half a second to a beat
    size, at = 4 * RATE, round(song.seconds(2) * RATE)
    stab = np.zeros((2, size), np.float32)
    t = np.arange(RATE // 2) / RATE
    stab[:, at : at + len(t)] = 0.3 * np.sin(2 * np.pi * (300 * t + 400 * t**2))  # it rises
    out = fx.scratch(2, strokes=((0.5, 0.0, 0.2), (0.5, 0.2, 0.0)))(stab, song)
    assert not out[:, : at - 1].any()
    assert not out[:, at + RATE // 2 + 1 :].any()
    there, back = out[0, at : at + RATE // 4], out[0, at + RATE // 4 : at + RATE // 2]
    assert np.abs(there).max() == pytest.approx(0.3, abs=0.02)
    assert np.allclose(there, back[::-1], atol=0.01)  # the way back is the way there, backwards
    assert np.abs(np.diff(out)).max() < 0.05  # and the fader hides where it turns
    with pytest.raises(LevareError, match="takes the beats"):
        fx.scratch()


def test_strings_that_nobody_plays_answer_to_the_note_that_they_share():
    quiet = np.zeros((2, 3 * RATE))
    notes = np.concatenate([tone(220, 1), quiet, tone(247, 1), quiet], axis=1)
    out = fx.ring(-10, 1.0, ["A3", "D4"])(notes, SONG)
    assert dsp.power(out - notes) == pytest.approx(dsp.power(notes) / 10, rel=0.01)
    # A second after each one: there is a string for the first, and none for the other.
    shared, alone = (np.std(out[:, at * RATE : (at + 2) * RATE]) for at in (2, 6))
    assert shared > 3 * alone
    assert np.array_equal(fx.ring()(quiet, SONG), quiet)


def test_a_harp_has_the_strings_of_its_key():
    assert {note % 12 for note in fx._harp("G major")} == {7, 9, 11, 0, 2, 4, 6}
    assert fx._harp("G major")[0] == 24
    assert len(fx._harp("")) == 80


def test_somebody_shuts_the_door_of_a_gated_room(monkeypatch):
    rng = np.random.default_rng(1)
    room = rng.normal(size=(2, 3 * RATE)) * np.linspace(1, 0.5, 3 * RATE) * 0.01
    monkeypatch.setattr(fx, "impulse", lambda _: room)
    dry = np.zeros((2, 6 * RATE), np.float32)
    for at in (1, 3):
        dry[:, at * RATE : at * RATE + 4000] = rng.normal(size=4000) * np.linspace(0.5, 0, 4000)
    wet = fx.space("a hall", predelay=0, gate=0.25)(dry, SONG)

    def loud(a, b):
        return float(np.sqrt((wet[:, round(a * RATE) : round(b * RATE)] ** 2).mean()))

    rings, shut = [(1, 1.25), (3, 3.25)], [(0, 0.98), (1.32, 2.98), (3.32, 6)]
    assert min(loud(a, b) for a, b in rings) > 0.01
    assert max(loud(a, b) for a, b in shut) < 1e-6


def test_what_rises_begins_dark_and_faint_and_stops_on_the_beat():
    noise = np.random.default_rng(2).normal(size=(2, 10 * RATE)).astype(np.float32) * 0.1
    out = fx.rise((4, 12), (12, 16))(noise, SONG)

    def seen(beat):
        part = out[0, round(beat / 2 * RATE) :][: RATE // 4]
        power = np.abs(np.fft.rfft(part)) ** 2
        hz = np.fft.rfftfreq(len(part), 1 / RATE)
        return 10 * np.log10(power.sum() + 1e-9), (power * hz).sum() / (power.sum() + 1e-9)

    (early, dark), (late, bright), (again, _), (after, _) = map(seen, (4.5, 11.4, 12.2, 16.2))
    assert late > early + 25
    assert bright > 5 * dark
    assert again < late - 25  # the second one begins again from the bottom
    assert after < early - 25


def test_what_is_played_backwards_ends_where_it_began_and_the_rest_stays():
    noise = np.random.default_rng(2).normal(size=(2, 10 * RATE)).astype(np.float32) * 0.1
    out = np.asarray(fx.backwards((4, 8), (12, 13))(noise, SONG))
    for a, b in ((2, 4), (6, 6.5)):
        here = slice(round(a * RATE), round(b * RATE))
        assert np.array_equal(out[:, here], noise[:, here][:, ::-1])
    for a, b in ((0, 2), (4, 6), (6.5, 10)):
        here = slice(round(a * RATE), round(b * RATE))
        assert np.array_equal(out[:, here], noise[:, here])
