"""A silence where nothing at all is heard: no tail, no pedal, no noise of a record."""

from dataclasses import replace

import numpy as np
import pytest

from levare import fx
from levare.band import stop
from levare.cues import apart
from levare.engine import RATE, Sfz
from levare.errors import LevareError
from levare.excerpt import only
from levare.mix import Channel, Desk, Master, mixdown
from levare.rounds import rounded
from levare.score import PEDAL, Song

HUM = np.full((2, 16 * RATE), 0.1, np.float32) * np.sin(np.arange(16 * RATE) / 30)
DESK = Desk(
    {"piano": Channel(-3, sends={"room": -6})},
    returns={"room": [fx.space("spring"), fx.vinyl(-20)]},
    master=Master(lufs=-16),
)


def piece():
    song = Song("t", 60)
    song.form(("one", 2), ("two", 2))
    song.track("piano", Sfz("piano")).line(0, "C4:4 E4:4 G4:4 C5:4").pedal(0, 4, 12)
    return song


def loudest(audio, first, last):
    return np.abs(audio[:, round(first * RATE) : round(last * RATE)]).max()


def test_in_a_silence_nothing_sounds_and_then_all_of_it_does():
    song = piece()
    stop(song, 6, 2, silence=True)
    mixed = mixdown(song, DESK, {"piano": HUM.astype(np.float32)})
    for audio in (mixed.master, *mixed.stems.values(), *mixed.returns.values()):
        assert loudest(audio, 6.02, 7.99) == 0
        assert loudest(audio, 5, 5.9) > 0
        assert loudest(audio, 8.01, 9) > 0


def test_the_foot_comes_up_and_goes_down_again():
    song = piece()
    stop(song, 6, 2, silence=True)
    feet = sorted(song.tracks["piano"].controls)
    assert [one for one in feet if 5 < one[0] < 9] == [(6, PEDAL, 0), (8, PEDAL, 127)]
    song = piece()
    stop(song, 3, 1, silence=True)  # and there it is changed as it comes back
    feet = sorted(song.tracks["piano"].controls)
    assert [one[2] for one in feet if 2 < one[0] < 4.5] == [0, 0, 127]


def test_who_leans_over_the_silence_waits_for_its_end():
    song = piece()
    song.tracks["piano"].note(7.5, "C3", 2)
    stop(song, 6, 2, silence=True)
    leaning = [n for n in song.tracks["piano"].notes if n.pitch == 48]
    assert [(n.start, n.length) for n in leaning] == [(8, 1.5)]


def test_nobody_goes_on_in_a_silence():
    with pytest.raises(LevareError, match="nobody goes on"):
        stop(piece(), 6, 2, but=["piano"], silence=True)


def test_a_silence_goes_where_its_bars_do():
    song = piece()
    stop(song, 9, 2, silence=True)
    assert only(song, DESK, ["3", "4"])[0].silences == [(1, 2)]
    assert only(song, DESK, ["1", "2"])[0].silences == []
    assert apart(song).silences == [(9, 2)]
    desk = replace(DESK, master=Master(lufs=-16))
    assert rounded(song, desk, "two")[0].silences == [(9, 2), (17, 2)]
