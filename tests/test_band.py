"""What the whole band does at once."""

import pytest

from levare.band import harmony, loop, push, stop
from levare.drums import Drums
from levare.engine import Sfz
from levare.errors import LevareError
from levare.score import Song, chord, pitch


def band() -> Song:
    song = Song("band", 100)
    song.track("bass", Sfz("bass")).line(0, "E2:4 | A2:1 A2 A2 A2")
    song.track("lead", Sfz("lead")).line(0, "E4:3 F4:.5 G4:.5 | A4:4")
    Drums(song).steps(0, kick="X...x...x...x..." * 2, hat="x.x.x.x.x.x.x.x." * 2)
    return song


def starts(song: Song, part: str) -> list[float]:
    return [note.start for note in song.tracks[part].notes]


def test_a_band_that_is_pushed_comes_in_before_the_bar_and_holds_over_it() -> None:
    song = band()
    hats = starts(song, "hats")
    assert push(song, 4) == 3
    assert starts(song, "bass") == [0, 3.5, 5, 6, 7]
    held, early = song.tracks["bass"].notes[:2]
    assert held.length == pytest.approx(3.5)
    assert early.start + early.length == pytest.approx(4.95)
    # What was in the way is not played, and what came before it stays.
    assert starts(song, "lead") == [0, 3, 3.5]
    assert starts(song, "kick") == [0, 1, 2, 3, 3.5, 5, 6, 7]
    assert starts(song, "hats") == hats


def test_who_is_left_out_waits_for_the_beat() -> None:
    song = band()
    push(song, 4, by=0.25, but=["lead"])
    assert starts(song, "bass")[1] == 3.75
    assert starts(song, "lead") == [0, 3, 3.5, 4]
    with pytest.raises(LevareError, match="no part called tuba: there are bass"):
        push(song, 4, but=["tuba"])
    with pytest.raises(LevareError, match="nothing before it"):
        push(song, 0)


def test_a_bend_goes_with_its_note() -> None:
    song = band()
    song.tracks["lead"].bend((4, -1), (4.5, 0))
    push(song, 4)
    assert song.tracks["lead"].bends[0] == (3.5, -1)
    assert song.tracks["lead"].bends[-1] == (4, 0)


def test_a_band_that_stops_leaves_one_alone() -> None:
    song = band()
    stop(song, 3, 1, but="lead")
    assert starts(song, "bass") == [0, 4, 5, 6, 7]
    assert song.tracks["bass"].notes[0].length == 3
    assert starts(song, "lead") == [0, 3, 3.5, 4]
    assert not [at for part in ("kick", "hats") for at in starts(song, part) if 3 <= at < 4]


def test_what_leans_over_the_end_of_a_stop_is_of_what_comes() -> None:
    song = Song("band", 100)
    song.track("lead", Sfz("lead")).line(0, "E4:2 F4:.5 G4:1 A4:.5~ | A4:2 B4:2")
    song.track("bass", Sfz("bass")).line(0, "E2:3.5 A2:.5 | A2:4")
    stop(song, 2, 2)
    assert starts(song, "lead") == [0, 3.5, 6]
    assert starts(song, "bass") == [0, 4]


def test_a_loop_goes_round_the_same_until_it_is_told() -> None:
    song = Song("loop", 93)
    drums = Drums(song, "vintage")
    drums.steps(0, kick="X..x......x.....", snare="....X..g....X...")
    song.track("lead", Sfz("lead")).line(0, "E4:16")
    song.track("bass", Sfz("bass")).line(0, "E2:3.5 F2:.5").bend((3.5, 0), (4, 1))
    loop(song, 0, 4, 10, but=["lead"])
    assert starts(song, "kick") == [0, 0.75, 2.5, 4, 4.75, 6.5, 8, 8.75]
    kick = song.tracks["kick"].notes
    assert [n.velocity for n in kick[:3]] == [n.velocity for n in kick[3:6]]
    assert starts(song, "bass") == [0, 3.5, 4, 7.5, 8]
    assert (7.5, 0) in song.tracks["bass"].bends
    assert starts(song, "lead") == [0]
    with pytest.raises(LevareError, match="kick already plays on beat 4, where the loop"):
        loop(song, 0, 4, 12, but=["lead"])


def test_a_piece_that_no_kit_has_is_told_with_the_ones_there_are() -> None:
    with pytest.raises(LevareError, match="a kit has no hats: there are kick, snare"):
        Drums(Song("t", 120)).hit("hats", 0)


def test_a_section_plays_a_tune_in_as_many_voices_as_it_has() -> None:
    song = Song("horns", 120)
    one, two, low, last = (song.track(name, Sfz(name)) for name in ("1", "2", "3", "4"))
    harmony([one, two, (low, -12), last], 4, "D5:1 F5:.5 G5:2! | C5:1", "Gm7 | F7")
    assert [note.pitch for note in one.notes] == [pitch(k) for k in ("D5", "F5", "G5", "C5")]
    assert [note.pitch for note in low.notes] == [note.pitch - 12 for note in one.notes]
    gm = {key % 12 for key in chord("Gm7")}
    for top, under in ((one, two), (low, last)):
        for a, b in list(zip(top.notes, under.notes, strict=True))[:3]:
            assert (a.start, a.length) == (b.start, b.length)
            assert a.pitch - b.pitch >= 3
            assert b.pitch % 12 in gm


def test_a_section_that_leans_into_a_chord_has_its_notes() -> None:
    song = Song("horns", 120)
    one, two = song.track("1", Sfz("1")), song.track("2", Sfz("2"))
    harmony([one, two], 0, "D5:3.5 C5:1.5 | -:3", "Gm | F")
    assert two.notes[1].pitch == pitch("A4")  # of F, that has not begun
    with pytest.raises(LevareError, match="name its track"):
        harmony([(one, -12), two], 0, "D5:1", "Gm")


def test_a_note_falls_off_its_end_and_the_next_one_is_in_tune() -> None:
    song = Song("horns", 120)
    horn = song.track("1", Sfz("1")).line(0, "D5:2 -:1 C5:1")
    horn.fall(0, by=-6).scoop(3)
    first, second = horn.notes
    assert first.start + first.length < second.start
    down = [semitones for beat, semitones in horn.bends if beat < first.start + first.length]
    assert down[0] == 0
    assert min(down) == pytest.approx(-6, abs=0.6)
    wheel = sorted(horn.bends)
    assert [semitones for beat, semitones in wheel if beat < 2.985][-1] == 0  # back in tune
    assert [semitones for beat, semitones in wheel if beat < 3][-1] == -1  # and under the next
    levels = [value for beat, control, value in horn.controls if control == 7]
    assert min(levels) == pytest.approx(30)
    assert levels[-1] == 100
    with pytest.raises(ValueError, match="no note begins on beat 9"):
        horn.fall(9)
