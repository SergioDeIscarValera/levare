"""A master that has to sound like a file, and the checks against it."""

import re

import numpy as np
import pytest
import soundfile

from levare import aim, cli, ear, files, mix
from levare.engine import RATE
from levare.errors import LevareError
from levare.fx import high_cut, shelf_high, toned, width
from levare.genres import ALSO, SLOPES
from levare.loudness import loudness
from levare.mix import Bus, Channel, Desk, Master
from levare.score import Song
from levare.tape import taped, whole

ONE = Song("t", 60)
EARED = (aim.CENTRES > 45) & (aim.CENTRES < 13000)


def music(seconds=8, wide=0.4, level=0.1):
    """Noise that falls as music does, in the middle and at the sides."""
    size = seconds * RATE
    rng = np.random.default_rng(5)
    fall = 1 / np.sqrt(np.maximum(np.fft.rfftfreq(size, 1 / RATE), 30))
    centre, side = np.fft.irfft(np.fft.rfft(rng.standard_normal((2, size))) * fall, size)
    audio = np.stack([centre + wide * side, centre - wide * side])
    return (audio * level / audio.std()).astype(np.float32)


@pytest.fixture
def liked(tmp_path):
    def keep(audio, name="liked"):
        soundfile.write(tmp_path / f"{name}.wav", audio.T, RATE, subtype="FLOAT")
        return tmp_path / f"{name}.wav"

    return keep


def apart(audio, path):
    tone, sides = aim.spread(audio)
    to = aim.of_file(path)
    gap = (tone - to.curve)[EARED]
    return np.abs(gap - gap.mean()).max(), np.abs(sides - to.sides)[aim.CENTRES > 200].max()


def test_a_master_takes_the_tone_the_width_and_the_loudness_of_a_file(liked):
    audio = music()
    path = liked(audio)
    dull = width(0.6)(shelf_high(3000, -6)(audio, ONE), ONE)
    assert min(apart(dull, path)) > 4
    done = mix.master(dull, mix.Master(like=path, drive=0), ONE)
    tone, wide = apart(done, path)
    assert tone < 1.5
    assert wide < 1.5
    assert loudness(done) == pytest.approx(loudness(audio), abs=0.3)
    half = mix.master(dull, mix.Master(like=path, drive=0, match=0.5), ONE)
    assert tone + 1 < apart(half, path)[0] < apart(dull, path)[0]


def test_the_middle_stays_in_the_middle_and_so_does_the_bass(liked):
    path = liked(music(wide=0.9))
    lone = np.repeat(music(wide=0)[:1], 2, axis=0)
    done = mix.master(lone, mix.Master(like=path), ONE)
    assert np.abs(done[0] - done[1]).max() < 1e-4
    before = music(wide=0.2)
    done = mix.master(before, mix.Master(like=path), ONE)
    more = aim.spread(done)[1] - aim.spread(before)[1]
    assert np.abs(more[aim.CENTRES < 80]).max() < 1
    assert more[aim.CENTRES > 300].min() > 3


@pytest.mark.parametrize(("level", "lufs"), [(0.4, -13), (0.1, None), (0.001, -20)])
def test_a_file_is_followed_as_far_as_punch_goes(liked, level, lufs):
    path = liked(music(level=level))
    wanted = loudness(files.load(path)) if lufs is None else lufs
    assert mix.Master(like=path).loud == pytest.approx(wanted, abs=0.2)
    assert mix.Master(lufs=-14, like=path).loud == -14
    assert mix.Master().loud == -14


def test_what_a_codec_cut_away_is_not_asked_for(liked):
    audio = music()
    bins = np.fft.rfft(audio)
    bins[:, np.fft.rfftfreq(audio.shape[1], 1 / RATE) > 11000] = 0
    cut = aim.of_file(liked(np.fft.irfft(bins, audio.shape[1]).astype(np.float32)))
    whole = aim.of_file(liked(audio, "whole"))
    assert np.abs(cut.curve - whole.curve).max() < 3


def test_there_is_nothing_to_like_in_silence_or_in_no_file(liked, tmp_path):
    with pytest.raises(files.ListenError, match="silent"):
        aim.of_file(liked(np.zeros((2, 2 * RATE), np.float32)))
    with pytest.raises(files.ListenError, match="no file"):
        _ = mix.Master(like=tmp_path / "gone.mp3").aim


def test_the_ear_measures_against_a_file(liked, tmp_path, monkeypatch, capsys):
    path, other = liked(music()), liked(width(0.3)(music(level=0.03), ONE), "other")
    same = {f.check: f.level for f in ear.measure(path, aim.of_file(path))}
    assert {same[name] for name in ("loudness", "tone", "bands", "width", "dynamics")} == {"ok"}
    drawn = tmp_path / "x.png"
    words = ["levare", "check", other, "--like", path, "--picture", drawn]
    monkeypatch.setattr("sys.argv", [str(word) for word in words])
    cli.main()
    said = capsys.readouterr().out
    assert "[warn] loudness" in said
    assert "[warn] width" in said
    assert "liked has" in said
    assert drawn.is_file()


def test_gains_by_band_are_the_ones_asked_for():
    gains = np.where(aim.CENTRES > 1000, 4.0, -2.0)
    audio = music()
    more = aim.bands(aim.shaped(audio, gains))[1] - aim.bands(audio)[1]
    far = np.abs(np.log2(aim.CENTRES / 1000)) > 0.7
    assert np.abs(more - gains)[far].max() < 0.3


def test_a_part_may_take_the_tone_of_a_recording(liked):
    dark = whole(high_cut(1500, 1)(music(), ONE))
    made = whole(toned(liked(dark))(taped(music(level=0.02)), ONE))
    gap = aim.bands(made)[1] - aim.bands(dark)[1]
    near = aim.BODY & (aim.CENTRES > 160)
    assert np.ptp(gap[near]) < 1
    bright = liked(music(), "bright")
    raised = aim.bands(whole(toned(bright)(dark, ONE)))[1] - aim.bands(dark)[1]
    assert raised[aim.CENTRES > 9000].max() < 1.5  # what is not there is noise
    assert np.ptp(raised) > 4


def test_a_bus_is_told_that_the_sends_go_in_a_channel():
    desk = Desk({"tune": Channel(-8, bus="all")}, {"hall": []}, {"all": Bus([], {"hall": -13})})
    assert "the sends go in its channels" in desk.wrong(ONE)


def test_a_file_that_is_not_there_is_missed_before_anybody_plays():
    with pytest.raises(LevareError, match=r"no file /.*nobody\.mp3 to sound like"):
        Desk({}, master=Master(like="nobody.mp3")).wrong(ONE)
    with pytest.raises(LevareError, match=r"no file /.*nobody\.mp3 to sound like"):
        toned("nobody.mp3")


def test_a_piece_is_far_from_a_genre_when_few_of_its_recordings_are_as_far(tmp_path):
    def said(tilt: float, more: float = 0.0) -> dict[str, ear.Finding]:
        to = aim.of_genre("rock")
        gains = to.curve + tilt * np.log2(aim.CENTRES / 1000) - aim.bands(music())[1]
        gains += np.where(np.abs(aim.CENTRES - 500) < 60, more, 0)
        files.save(tmp_path / "x.wav", whole(aim.shaped(music(), gains - gains.max())))
        return {found.check: found for found in ear.measure(tmp_path / "x.wav", to)}

    near, one, far = said(0), said(0, 12), said(-6)
    assert near["bands"].level == near["tone"].level == "ok"
    assert "Most of all" not in near["bands"].said
    # One band that is off does not make it another kind of music, but it is told where.
    assert one["bands"].level == "ok"
    assert re.search(r"Most of all 500 Hz \+\d", one["bands"].said)
    assert far["bands"].level == far["tone"].level == "warn"
    assert re.search(r"nearer than 1?\d of a hundred recordings", far["bands"].said)


def test_what_nobody_plays_is_not_missed():
    to = aim.of_genre("pop")
    hollow = to.curve - np.where(aim.CENTRES < 90, 30, 0) - np.where(aim.CENTRES > 12000, 30, 0)
    gap, far = aim.off(hollow, to, lowest=110)
    assert far == pytest.approx(0)
    assert not gap.any()
    assert aim.off(hollow, to)[1] > 4


@pytest.mark.parametrize("genre", SLOPES)
def test_each_genre_says_how_near_its_own_recordings_are(genre):
    to = aim.of_genre(genre)
    assert len(to.curve) == len(aim.CENTRES)
    (low, high), tenths = to.usual
    assert low - 0.2 < to.slope < high  # the jazz of that paper is a dark one
    assert len(tenths) == 11
    assert list(tenths) == sorted(tenths)


def test_a_style_is_measured_among_the_recordings_it_is_in():
    assert aim.of_genre("disco").name == aim.of_genre("funk").name
    for said, measured in (("Hip-Hop", "hiphop"), ("R&B", "rnb"), ("Drum & Bass", "dnb")):
        assert aim.of_genre(said).name == aim.of_genre(measured).name
    assert set(ALSO) <= set(SLOPES)
    names = [name for some in ALSO.values() for name in some.split()]
    assert len(names) == len({*names, *SLOPES}) - len(SLOPES)  # and among those of one genre
    with pytest.raises(LevareError, match="no such genre: 'polka'"):
        aim.of_genre("polka")
