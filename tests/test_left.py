"""A mix that is held: what a change does not touch stays where it was."""

from dataclasses import replace

import numpy as np
import pytest

from levare import files, fx, left
from levare.engine import RATE, Sfz
from levare.mix import Channel, Desk, Duck, Master, mixdown
from levare.score import Song

HALF = 8 * RATE  # samples of each section, at 60


def tune(*parts):
    song = Song("t", 60)
    song.form(("one", 2), ("two", 2))
    for name in parts:
        song.track(name, Sfz(name)).line(0, "C4:16")
    return song


def tone(hz, level, first=1.0, second=1.0, pulse=0.0):
    at = np.arange(2 * HALF) / RATE
    wave = level * sum(np.sin(2 * np.pi * hz * k * at) / k for k in range(1, 6))
    if pulse:
        wave = wave * (0.1 + (at % pulse < pulse / 4))
    wave[:HALF] *= first
    wave[HALF:] *= second
    return np.stack([wave, wave]).astype(np.float32)


TAKES = {
    "low": tone(80, 0.1, pulse=1),
    "chords": tone(300, 0.05),
    "tune": tone(700, 0.08, first=0.5),
}
DESK = Desk(
    {
        "low": Channel(heard=6),
        "chords": Channel(heard=4, fx=[fx.low_cut(100)], sends={"room": -8}),
        "tune": Channel(heard=8, sends={"room": -6}),
    },
    returns={"room": [fx.high_cut(5000)]},
    ducks={"chords": Duck("low", 3)},
    arc={"one": -6, "two": 0},
    master=Master(lufs=-16, genre="folk"),
)
MORE = {"new": tone(1500, 0.1, first=0)}


def apart(one, other, at):
    """How far one is from the other in a section, in dB, but for its edges."""
    here = slice(at * HALF + RATE, (at + 1) * HALF - RATE)
    a, b = one.master[:, here], other.master[:, here]
    return 20 * np.log10(np.sqrt(np.mean((a - b) ** 2)) / np.sqrt(np.mean(a**2)) + 1e-12)


def again(mixed, folder):
    """What it left, as the next run reads it."""
    mixed.left.write(folder)
    return left.read(folder)


def test_a_mix_that_is_held_is_the_same_one(tmp_path):
    first = mixdown(tune(*TAKES), DESK, TAKES)
    was = again(first, tmp_path)
    assert was == first.left
    assert np.array_equal(mixdown(tune(*TAKES), DESK, TAKES, was=was).master, first.master)


def test_who_comes_in_moves_nobody(tmp_path):
    first = mixdown(tune(*TAKES), DESK, TAKES)
    song = tune(*TAKES, *MORE)
    desk = replace(DESK, channels=DESK.channels | {"new": Channel(heard=7)})
    free = mixdown(song, desk, TAKES | MORE)
    held = mixdown(song, desk, TAKES | MORE, was=again(first, tmp_path))
    assert apart(first, held, 0) < -80 < -45 < apart(first, free, 0)
    assert apart(first, held, 1) > -25  # and there it is heard
    stays = {name: one for name, one in held.left.channels.items() if name != "new"}
    assert stays == first.left.channels
    assert held.left.told(song, desk) == "4 parts stand where they were"
    assert first.left.told(song, desk) == "3 parts stand where they were; new: new"


def test_another_sound_or_digit_moves_that_one(tmp_path):
    first = mixdown(tune(*TAKES), DESK, TAKES)
    was = again(first, tmp_path)
    louder = TAKES | {"tune": TAKES["tune"] * 3}
    song = tune(*TAKES)
    song.tracks["tune"].instrument = Sfz("another")
    held = mixdown(song, DESK, louder, was=was)
    # As loud as the one that it takes the place of.
    assert apart(first, held, 1) < -60
    assert was.told(song, DESK) == "2 parts stand where they were; other sound or digit: tune"
    desk = replace(DESK, channels=DESK.channels | {"tune": Channel(heard=5, sends={"room": -6})})
    softer = mixdown(tune(*TAKES), desk, TAKES, was=was)
    now, before = softer.left.channels, first.left.channels
    assert now["low"] == before["low"]
    assert now["tune"].level < before["tune"].level - 2


def test_who_plays_more_is_not_turned_down_where_it_was(tmp_path):
    first = mixdown(tune(*TAKES), DESK, TAKES)
    more = TAKES | {"low": tone(80, 0.1, second=2, pulse=1)}
    held = mixdown(tune(*TAKES), DESK, more, was=again(first, tmp_path))
    assert apart(first, held, 0) < -80


def test_an_arc_that_asks_for_more_gets_it(tmp_path):
    first = mixdown(tune(*TAKES), DESK, TAKES)
    desk = replace(DESK, arc={"one": -3, "two": 0})
    held = mixdown(tune(*TAKES), desk, TAKES, was=again(first, tmp_path))
    (a, _), (b, _) = first.left.moves[0], held.left.moves[0]
    assert b - a == pytest.approx(3)
    assert held.left.moves[1] == pytest.approx(first.left.moves[1])


def test_another_form_holds_nothing(tmp_path):
    was = again(mixdown(tune(*TAKES), DESK, TAKES), tmp_path)
    was.sections = ["one", "three"]
    free = mixdown(tune(*TAKES), DESK, TAKES)
    assert np.array_equal(mixdown(tune(*TAKES), DESK, TAKES, was=was).master, free.master)
    (tmp_path / left.NOTE).write_text('{"sections": 3}')
    assert left.read(tmp_path) is None


def test_the_bars_that_changed(tmp_path):
    song, old = tune("a"), tmp_path / "a.wav"
    audio = tone(300, 0.05)
    assert left.changed(song, old, audio) == ""
    files.save(old, audio, "PCM_24")
    assert left.changed(song, old, audio) == "All of it sounds as it did"
    audio[:, HALF : HALF + 4 * RATE] *= 2
    said = left.changed(song, old, audio)
    assert said == "Bars 3 (+6.0 LU) changed, and 3 of 4 are as they were"
