"""What gives away that a machine wrote a score."""

import pytest

from levare import square
from levare.engine import Sfz
from levare.score import Song


def boxed(bars: int = 32) -> Song:
    """As a program writes: every bar alike, on the beat, all in at once and out at once."""
    song = Song("box", 100, "C major")
    tune, bass, pad = (song.track(name, Sfz(name)) for name in ("tune", "bass", "pad"))
    scale = ("C4", "D4", "E4", "F4", "G4", "A4", "B4")
    for bar in range(bars):
        if bar % 16 < 8:
            for beat in range(4):
                tune.note(4 * bar + beat, scale[(4 * bar + beat) % 7], 1)
            root = ("C", "F", "G", "D")[bar % 4]
            bass.note(4 * bar, f"{root}2", 4)
            pad.note(4 * bar, [f"{root}3", f"{root}4"], 4)
    song.end = 4 * bars
    return song


def test_a_box_is_square_and_says_where() -> None:
    said = square.told(boxed())
    assert int(said.split()[1]) >= 5
    for name in ("again", "beat", "copied", "early", "block"):
        assert f"\n  {name}" in said
    assert "3 of 3 at bar 9" in said
    assert "`push(song, beat)`" in said


def test_each_sign_moves_with_what_it_counts() -> None:
    song = boxed()
    before = square.count(song)
    tune = song.tracks["tune"]
    for note in tune.notes:
        if note.start % 4 == 3:
            note.pitch = next(n.pitch for n in tune.notes if n.start == note.start - 1)
        if note.start % 8 == 4:
            note.start, note.length = note.start - 0.5, 1.5
    after = square.count(song)
    assert after["again"][0] > before["again"][0] == 0
    assert after["early"][0] > before["early"][0] == 0
    assert after["beat"][0] > before["beat"][0] == 0
    assert after["copied"][0] < before["copied"][0]


def test_a_place_is_a_share_of_people() -> None:
    row = square.people()["again"][1]
    assert square.place("again", float(row[0]) - 1, True) == 1
    assert square.place("again", float(row[-1]) + 1, True) == 0
    assert square.place("again", float(row[10]), True) == pytest.approx(0.5, abs=0.02)
    for name, rows in square.people().items():
        assert rows.shape == (2, 21), name
        assert (rows[:, 1:] >= rows[:, :-1]).all(), name


def test_a_jingle_is_too_short_to_say() -> None:
    assert square.told(boxed(8)) == ""
    assert square.told(Song("nothing", 100)) == ""


def test_an_ending_together_is_no_sign() -> None:
    song = boxed(16)
    where = square.count(song)["block"][1]
    assert where == "3 of 3 at bar 9"
