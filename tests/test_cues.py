"""Short pieces that share a song: each waits for the one before, and comes out with its tail."""

import json

import numpy as np
import pytest
import soundfile

from levare import session
from levare.cues import QUIET, REST, Moved, apart, cut, listed, packed, written
from levare.engine import RATE, Sfz
from levare.errors import LevareError
from levare.mix import Channel, Desk, Master, _steps
from levare.rounds import RINGS
from levare.score import Song


def piece():
    """A win of two bars, a miss of one and a prize of one, at 120."""
    song = Song("Ráfagas", 120)
    song.form(("Win", 2), ("Miss", 1), ("Prize", 1))
    song.track("tune", Sfz("sine")).line(0, "C4:4 | G4:3 -:1 | E4:2 C4:1 -:1 | A4:1 C5:1 -:2")
    return song


def alone(at, long, level=0.5):
    """A tone that dies away from each of those seconds."""
    t = np.arange(round(long * RATE)) / RATE
    wave = sum(
        level * np.sin(2 * np.pi * 220 * (t - a)) * np.exp(-6 * (t - a)) * (t >= a) for a in at
    )
    return np.stack([wave, wave]).astype(np.float32)


def test_each_section_waits_until_the_one_before_is_quiet():
    song = apart(piece())
    assert song.starts == [0, 4 + RINGS, 6 + 2 * RINGS]
    assert [song.seconds(beat) for beat in (0, 7, 8, 12, 13)] == [0, 3.5, 10, 18, 18.5]
    assert song.spans() == [(0, 4), (10, 12), (18, 20)]
    struck = [on for on, *_ in song.played(song.tracks["tune"])]
    assert struck == [0, 2, 10, 11, 18, 18.5]


def test_a_note_rings_on_after_its_section_and_leaves_time_to_die_away():
    song = piece()
    song.track("pad", Sfz("sine")).note(4, "C4", 4.0).note(8, "E4", 40.0)
    pad = song.tracks["pad"]
    waiting = apart(song)
    assert [off for _, off, *_ in waiting.played(pad)] == [4.0, 18 - RINGS / 2]
    # It is as long as it was written, for who looks for a recording that lasts.
    assert waiting.lasts(pad.notes[0]) == 2.0


def test_a_part_that_comes_early_does_not_begin_in_the_one_before():
    song = piece()
    song.tracks["tune"].late = -30
    struck = [on for on, *_ in apart(song).played(song.tracks["tune"])]
    assert struck[2] == 10
    assert struck[3] == pytest.approx(10.97)


def test_a_curve_and_a_fader_wait_with_their_section():
    song = apart(piece())
    seconds, levels = zip(*song.timed([(0, 0.0), (16, 16.0)]), strict=True)
    assert [*seconds] == sorted(seconds)
    for second, level in ((3, 6), (4, 8), (9, 8), (10, 8), (12, 12), (17, 12), (19, 14)):
        assert np.interp(second, seconds, levels) == pytest.approx(level, abs=0.01)
    ride = _steps([0.0, -6.0, 3.0], song)
    told = [float(ride(slice(round(at * RATE), round(at * RATE) + 1))[0]) for at in (0, 9.9, 10)]
    assert told == pytest.approx([1, 1, 10 ** (-6 / 20)], rel=1e-3)


def test_the_silence_goes_and_the_tails_stay():
    song = apart(piece())
    made = alone((0, 10, 18), 26)
    cues = cut(song, made)
    assert [cue.name for cue in cues] == ["Win", "Miss", "Prize"]
    # It falls 60 dB in 1.15 s, and the last moment fades.
    assert [cue.size / RATE for cue in cues] == pytest.approx([1.2] * 3, abs=0.03)
    assert all(cue.left == QUIET for cue in cues)
    assert cues[1].place == cues[0].size + round(REST * RATE)
    every = packed(cues, made)
    assert every.shape[1] == cues[2].place + cues[2].size
    for cue in cues:
        some = every[:, cue.place : cue.place + cue.size]
        assert np.abs(some[:, 480:40000] - made[:, cue.start :][:, 480:40000]).max() < 1e-6
        assert np.abs(some[:, -1]).max() < 1e-9
    # A part that ended before the piece did, in whole numbers as a stem is.
    stem = packed(cues, (made[:, : 11 * RATE] * 9999).astype(np.int16))
    assert stem.shape == every.shape
    assert stem.dtype == np.int16
    assert not stem[:, cues[2].place :].any()
    here = cues[1].place + 1000
    moved = Moved(cues, made)[:, here : here + 50]
    assert np.array_equal(moved, made[:, cues[1].start + 1000 :][:, :50])
    bars = written(song, made)
    assert bars.shape[1] == 8 * RATE
    assert np.array_equal(bars[:, 4 * RATE : 6 * RATE], made[:, 10 * RATE : 12 * RATE])


def test_what_never_dies_away_is_told_and_fades():
    song = apart(piece())
    made = np.full((2, 26 * RATE), 0.1, np.float32)
    first = cut(song, made)[0]
    assert first.left == pytest.approx(0)
    assert first.of(made)[0, -1] == pytest.approx(0, abs=1e-6)


def test_a_stroke_shorter_than_a_second_has_a_loudness_too():
    song = apart(piece())
    made = np.zeros((2, 26 * RATE), np.float32)
    for at in (0, 10, 18):
        made[:, at * RATE : at * RATE + 4800] = 0.3 * np.sin(np.arange(4800) / 8)
    said = json.loads(listed(cut(song, made)))
    assert -40 < said["Win"]["lufs"] < -10
    assert said["Miss"]["file"] == "cues/miss.ogg"


def test_what_cannot_be_apart_is_said(tmp_path):
    song = piece()
    with pytest.raises(LevareError, match="no loop and no film"):
        session.produce(song, Desk({}), tmp_path, cues=True, loop="Win")
    with pytest.raises(LevareError, match="nobody plays in Miss"):
        cut(apart(song), alone((0, 18), 26))
    song.sections.append(("miss", 20))
    with pytest.raises(LevareError, match="would be the file miss"):
        apart(song)
    song.sections = []
    with pytest.raises(LevareError, match="each section is a cue"):
        apart(song)


def test_each_comes_out_in_a_file_of_its_own(studio, tmp_path, capsys):
    song, out = piece(), tmp_path / "out"
    desk = Desk({"tune": Channel(-4)}, arc={"Win": 0, "Miss": -4, "Prize": -1},
                master=Master(lufs=-18, genre="folk"))  # fmt: skip
    (out / "cues").mkdir(parents=True)
    (out / "cues" / "old.ogg").touch()
    assert session.produce(song, desk, out, cues=True)
    said = capsys.readouterr().out
    assert "[ok  ] tails: 3 cues, and each rings to its end" in said
    names = {file.name for file in (out / "cues").iterdir()}
    assert names == {
        f"{name}.{kind}" for name in ("win", "miss", "prize") for kind in ("wav", "ogg")
    }
    every, _ = soundfile.read(out / "rafagas.wav")
    told = json.loads((out / "rafagas-cues.json").read_text())
    assert [*told] == ["Win", "Miss", "Prize"]
    for cue in told.values():
        packed_, _ = soundfile.read(out / cue["file"])
        plain, _ = soundfile.read((out / cue["file"]).with_suffix(".wav"))
        at = round(cue["start"] * RATE)
        assert len(plain) == len(packed_) == round(cue["length"] * RATE)
        assert np.array_equal(every[at : at + len(plain)], plain)
    assert told["Win"]["lufs"] > told["Miss"]["lufs"] + 2
    assert soundfile.info(out / "stems" / "tune.flac").frames == len(every)
    assert song.seconds(8) == 4  # what was written is as it was
