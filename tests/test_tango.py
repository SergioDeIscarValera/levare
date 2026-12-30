import pytest

from levare.errors import LevareError
from levare.score import Song, pitch
from levare.tango import drag, fraseo, walk


def band(plan, **more):
    song = Song("t", 120, "E minor")
    song.end = walk(song, 4, plan, **more)
    return song


def struck(song, name):
    return sorted({round(note.start - 4, 2) for note in song.tracks[name].notes})


def test_a_band_walks_as_each_bar_says():
    song = band("Em m | Em C7 s | B7 3 | Em -")
    assert song.end == 20
    assert struck(song, "piano") == [0, 1, 2, 3, 4, 4.5, 5.5, 6, 7, 8, 9.5, 11]
    assert struck(song, "bass") == struck(song, "piano")
    roots = [note.pitch for note in song.tracks["bass"].notes]
    assert roots[0] == pitch("E1")
    assert roots[7] == pitch("C2")  # the second chord of the bar, from its third beat
    # The bow leaves before the beat that it drags into, and arrives in tune.
    assert struck(song, "bow") == [3.6, 7.75, 9.25, 10.75]
    assert song.tracks["bow"].bends[-1][1] == 0


def test_a_yumba_is_two_blows_and_two_thuds():
    song = band("Em y")
    blows = {note.start - 4: note.velocity for note in song.tracks["bass"].notes}
    assert blows[0] > blows[1] + 30
    assert blows[2] > blows[3] + 30
    rolled = [note.pitch for note in song.tracks["piano"].notes if 3.5 < note.start < 4]
    assert rolled == [pitch(key) for key in ("C#1", "D1", "D#1")]


def test_who_sings_has_a_bass_that_walks_and_chords_after_the_beat():
    song = Song("t", 100, "E minor")
    squeeze = song.track("bandoneon", None)
    walk(song, 0, "Em 2 | F#m7b5 2", also=[squeeze])
    assert [note.pitch for note in song.tracks["bass"].notes] == [28, 35, 30, 30]
    assert {note.start for note in squeeze.notes} == {1, 3, 5, 7}


def test_the_plan_says_what_it_does_not_know():
    for wrong in ("Em", "Em x", "m", "Em m | | Em m", "Em m B7 y"):
        with pytest.raises(LevareError, match="one way to walk"):
            band(wrong)


def test_a_drag_climbs_into_the_beat_and_the_first_one_has_nowhere_to_come_from():
    cello = Song("t", 100).track("cello", None)
    drag(cello, 0, "E2")
    assert [note.start for note in cello.notes] == [0]
    assert not cello.bends
    drag(cello, 4, "E2", 1, by=5, before=0.5)
    assert cello.notes[1].start == 3.5
    assert cello.notes[1].length == 1.5
    assert cello.bends[0] == (3.5, -5)


def test_a_tune_sets_out_late_hurries_and_leans():
    song = Song("t", 120, "E minor")
    tune = song.track("tune", None).line(0, "-:.5 B4:.5 G4:.5 E4:.5 A#4:1.5 B4:.5~ | B4:2 -:2")
    fraseo(song, "tune")
    late = [round(note.shift) for note in tune.notes]
    assert late[:4] == [30, 20, 10, 30]
    fraseo(song, "tune", start=99)
    assert [round(note.shift) for note in tune.notes] == late
    with pytest.raises(LevareError, match="no track called nobody"):
        fraseo(song, "nobody")
