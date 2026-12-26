"""The picture, looked at by another program and with the pieces that nobody expects."""

import subprocess

import numpy as np
import pytest
import soundfile

from levare.aim import of_genre
from levare.engine import RATE
from levare.picture import ITS_OWN, picture
from levare.score import Song
from levare.sheet import HEAT, INK, Plot, Sheet, even_steps, heat


def pixels(path):
    """As ffmpeg reads them, in rows of red, green and blue."""
    command = ["ffmpeg", "-v", "error", "-i", path, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    raw = subprocess.run(command, capture_output=True, check=True).stdout
    wide = int.from_bytes(path.read_bytes()[16:20])
    return np.frombuffer(raw, np.uint8).reshape(-1, wide, 3)


def test_another_program_reads_what_was_drawn(tmp_path):
    sheet = Sheet(120, 50)
    sheet.ink[10:20, 5:90] = np.random.default_rng(1).integers(0, 256, (10, 85, 3))
    sheet.text(8, 35, "Ñandú 12 dB", INK)
    sheet.save(tmp_path / "a.png")
    assert np.array_equal(pixels(tmp_path / "a.png"), sheet.ink.round())
    assert (sheet.ink[26:44] < 60).any()


def test_a_line_goes_through_its_points_and_stays_in_its_plot():
    sheet = Sheet(100, 100)
    plot = Plot(sheet, 20, 10, 60, 80, (0, 6), (0, 8))
    plot.line(np.array([0, 3, 6]), np.array([2, 6, 20]), (0, 0, 0))
    dark = sheet.ink[:, :, 0] < 128
    assert dark[70 - 2 : 70 + 2, 20].any()
    assert dark[30 - 2 : 30 + 2, 50].any()
    assert dark[10:90, 20:80].sum() == dark.sum() > 0


def test_a_scale_has_round_numbers():
    assert even_steps(0, 121, 12).tolist() == [0, 20, 40, 60, 80, 100, 120]
    assert even_steps(-38, 27, 7).tolist() == [-30, -20, -10, 0, 10, 20]
    assert heat(np.array([-1, 0, 1, 2])).tolist() == [
        [*c] for c in (HEAT[0], HEAT[0], *[HEAT[-1]] * 2)
    ]


def test_the_tone_of_a_genre_is_drawn_when_it_is_asked_for(tmp_path):
    wave = np.random.default_rng(1).normal(0, 0.1, (RATE, 2))
    soundfile.write(tmp_path / "a.wav", wave, RATE)
    for genre, there in (("folk", True), ("rock", False), (None, False)):
        to = of_genre(genre) if genre else None
        picture(tmp_path / "a.wav", tmp_path / "a.png", to=to)
        assert (pixels(tmp_path / "a.png") == ITS_OWN).all(2).any() == there


@pytest.mark.parametrize("seconds", [0.01, 0.7, 5])
@pytest.mark.parametrize("level", [0, 1.5])
@pytest.mark.filterwarnings("error")
def test_it_draws_the_short_the_silent_and_the_too_loud(tmp_path, seconds, level):
    wave = np.random.default_rng(1).normal(0, level, (round(seconds * RATE), 2))
    soundfile.write(tmp_path / "a.wav", wave, RATE, subtype="FLOAT")
    song = Song("odd", 120)
    song.form(("a very long name for so short a part", 0.25), ("夜", 0.25), ("", 1))
    picture(tmp_path / "a.wav", tmp_path / "a.png", song)
    assert pixels(tmp_path / "a.png").shape == (800, 1200, 3)
