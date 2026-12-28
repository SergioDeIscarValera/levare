import pytest

from levare.score import Song, pitch


def test_the_right_hand_of_a_guitar_is_a_bar_of_marks():
    song = Song("t", 100)
    guitar = song.track("guitar", None)
    grips = [("G2", "B2", "D3", "G3", "B3", "G4"), ("C3", "E3", "G3", "C4", "E4")]
    guitar.strums(8, grips, "b.D.a.-u")
    first = [(note.start, note.pitch) for note in guitar.notes if note.start < 12]
    assert first[0] == (8, pitch("G2"))
    assert [at for at, _ in first] == [8] + [9] * 6 + [10] + [11.5] * 3
    assert first[7] == (10, pitch("B2"))
    assert [key for _, key in first[8:]] == [pitch(key) for key in ("G4", "B3", "G3")]
    assert min(note.pitch for note in guitar.notes if note.start >= 12) == pitch("C3")
    lengths = [note.length for note in guitar.notes if note.start < 12]
    assert lengths[7] == pytest.approx(0.98)  # and what `-` stops
    assert lengths[8] == pytest.approx(0.49)
    down, up = (max(n.velocity for n in guitar.notes if n.start == at) for at in (9, 11.5))
    assert down > up


def test_the_bars_of_a_strum_go_round_and_a_damped_one_is_short():
    guitar = Song("t", 100).track("guitar", None)
    guitar.strums(0, [("E3", "B3")] * 3, "D... | x.x. |", step=0.25)
    assert sorted({note.start for note in guitar.notes}) == [0, 1, 1.5, 2]
    assert {note.length for note in guitar.notes if 1 <= note.start < 2} == {0.06}


def test_a_string_alone_rings_until_it_is_plucked_again():
    banjo = Song("t", 100).track("banjo", None)
    banjo.strums(0, [("D3", "G3", "B3", "D4", "G4")], "32153-1.", step=0.25)
    assert [note.pitch for note in banjo.notes] == [
        pitch(key) for key in ("B3", "D4", "G4", "D3", "B3", "G4")
    ]
    assert [round(note.length / 0.98 / 0.25, 3) for note in banjo.notes] == [4, 4, 3, 2, 1, 2]
    lute = Song("t", 100).track("lute", None).strums(0, [("D3", "A3")], "6")
    assert lute.notes[0].pitch == pitch("D3")


@pytest.mark.parametrize(("bar", "why"), [("DxQ.", "no stroke is Q"), ("D. | | u.", "no strokes")])
def test_a_stroke_that_nobody_knows(bar, why):
    with pytest.raises(ValueError, match=why):
        Song("t", 100).track("guitar", None).strums(0, [("E3",)], bar)
