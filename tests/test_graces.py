"""The ornaments of a tune: by the clock, inside one breath where there is breath."""

import pytest

from levare import atlas, graces
from levare.engine import Sfz
from levare.score import Song, pitch

BLOWN, STRUCK = Sfz("ClarinetSus"), Sfz("Upright Piano")


@pytest.fixture(autouse=True)
def _known(monkeypatch):
    """Without the library, who blows is known by its name."""
    monkeypatch.setattr(graces, "breathes", lambda kind: kind == BLOWN)


def played(what, text, bpm=120):
    return Song("t", bpm).track("tune", what).line(0, text)


def turns(track):
    """Where the wheel turns round, one after another."""
    way = [0.0]
    for _, semitones in track.bends:
        if semitones != way[-1]:
            way.append(semitones)
    around = zip(way, way[1:], way[2:], strict=False)
    return [0, *(b for a, b, c in around if (b - a) * (c - b) < 0), way[-1]]


@pytest.mark.parametrize(
    ("letter", "goes"),
    [("m", [0, 2, 0]), ("c", [0, 2, 0]), ("r", [0, 2, -1, 0]), ("g", [0, -1, 0])],
)
def test_what_is_blown_moves_inside_its_breath(letter, goes):
    track = played(BLOWN, f"D5:2{letter} C#5:1 E5:1")
    assert [note.pitch for note in track.notes] == [pitch(p) for p in ("D5", "C#5", "E5")]
    assert turns(track) == goes
    assert track.graced
    assert all(at < 2 for at, _ in track.bends)


def test_a_trill_goes_to_the_note_beside_and_comes_back():
    track = played(BLOWN, "D5:4t Eb5:1")
    away = turns(track)
    assert set(away) == {0, 1}
    assert len(away) > 12
    assert track.bends[-1][1] == 0


def test_a_sob_breaks_off_upwards_and_the_next_note_is_in_its_place():
    track = played(BLOWN, "D5:1k C5:1")
    assert max(up for _, up in track.bends) == 3
    assert track.bends[-1][1] == 0
    assert track.bends[-1][0] < 1
    assert track.notes[0].length < 0.8


def test_what_is_struck_strikes_each_of_them_and_lasts_the_same():
    track = played(STRUCK, "D5:2m E5:1")
    assert [note.pitch for note in track.notes] == [pitch(p) for p in ("D5", "E5", "D5", "E5")]
    assert not track.bends
    first, other, back, _ = track.notes
    assert other.velocity < first.velocity
    assert back.start + back.length == pytest.approx(1.9)
    assert first.start + first.length == pytest.approx(other.start)


def test_a_finger_is_as_fast_in_a_slow_tune():
    def flick(bpm):
        song = Song("t", bpm)
        track = song.track("tune", STRUCK).line(0, "D5:2c E5:1")
        return song.lasts(track.notes[0])

    assert flick(60) == pytest.approx(flick(180))


def test_a_tie_holds_the_note_that_was_written():
    track = played(STRUCK, "D5:1m~ | D5:1 E5:1")
    assert [note.pitch for note in track.notes].count(pitch("D5")) == 2
    assert track.notes[2].start + track.notes[2].length == pytest.approx(1.95)


def test_who_breathes_is_told_by_what_holds(monkeypatch):
    monkeypatch.undo()

    class Place:
        def __init__(self, held):
            self.digits = [held if trait == "held" else 5 for trait in atlas.TRAITS]

    monkeypatch.setattr(atlas, "of", lambda kind: Place(9 if "Flute" in kind.name else 1))
    assert graces.breathes(Sfz("Flute"))
    assert not graces.breathes(Sfz("Harp"))
    monkeypatch.setattr(atlas, "of", lambda _: Place(9))
    assert not graces.breathes(Sfz("Button Accordion"))
    assert not graces.breathes(None)


def test_a_dance_runs_away_and_stays_there():
    song = Song("t", 100)
    song.hurry(4, 12, 1.5)
    paces = [song.pace(beat) for beat in (0, 4, 6, 8, 10, 12, 40)]
    assert paces[0] == 100
    assert paces[1:] == sorted(paces[1:])
    assert paces[-1] == paces[-2] == 150
