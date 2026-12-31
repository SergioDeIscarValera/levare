"""What the whole band does at once."""

import pytest

from levare import ear
from levare.band import brass, catch, harmony, loop, push, stop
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


def test_a_section_goes_up_with_its_chords() -> None:
    line, name = "D5:1 F5:.5 G5:2! | C5:3.5 D5:1.5", "Gm7 | F7 | F7"
    song = Song("horns", 120)
    here, there = ([song.track(f"{n}{i}", Sfz(n)) for i in range(4)] for n in "ab")
    brass(here[:2], here[2:], 0, line, name)
    brass(there[:2], there[2:], 16, line, name, up=2)
    for one, other in zip(here[:2], there[:2], strict=True):
        assert [n.pitch + 2 for n in one.notes] == [n.pitch for n in other.notes]
    for some in zip(*(track.notes for track in there), strict=True):  # as low as trombones go
        of = chord("Am7" if some[0].start < 19 else "G7")
        assert {n.pitch % 12 for n in some} <= {key % 12 for key in (*of, some[0].pitch)}


def test_a_section_that_leans_into_a_chord_has_its_notes() -> None:
    song = Song("horns", 120)
    one, two = song.track("1", Sfz("1")), song.track("2", Sfz("2"))
    harmony([one, two], 0, "D5:3.5 C5:1.5 | -:3", "Gm | F")
    assert two.notes[1].pitch == pitch("A4")  # of F, that has not begun
    with pytest.raises(LevareError, match="name its track"):
        harmony([(one, -12), two], 0, "D5:1", "Gm")


def test_a_section_that_comes_in_before_the_bar_keeps_its_chords_on_it() -> None:
    song = Song("horns", 120)
    on, off = ([song.track(f"{n}{i}", Sfz(n)) for i in range(2)] for n in "ab")
    chords = "D | A | E | A"
    harmony(on, 8, "F#5:3.5 E5:1! C#5:3 E5:4 E5:3.5 A5:1", chords)
    harmony(off, 8, "D5:.5 F#5:3.5 E5:1! C#5:3 E5:4 E5:3.5 A5:1", chords, slide=[4], pickup=0.5)
    for one, other in zip(on, off, strict=True):
        assert other.notes[0].start == 7.5
        slid = other.notes.pop(1)  # it comes from under the next one
        assert slid.pitch == other.notes[1].pitch - 1
        assert [n.pitch for n in one.notes[1:]] == [n.pitch for n in other.notes[1:]]
        assert [n.start for n in one.notes[1:]] == [n.start for n in other.notes[1:]]
    assert off[1].notes[0].pitch % 12 in {key % 12 for key in chord("D")}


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


def test_a_section_slides_into_a_chord_from_the_same_one_a_semitone_under() -> None:
    song = Song("horns", 120)
    one, two = song.track("1", Sfz("1")), song.track("2", Sfz("2"))
    harmony([one, two], 8, "C5:3.5 Gb4:.5 | G4:2", "Eb6 | Eb6", slide=[4])
    for track in (one, two):
        _, before, there = track.notes
        assert there.pitch - before.pitch == 1
        assert before.start + before.length == there.start == 12
    with pytest.raises(LevareError, match="slide with into beat 0"):
        harmony([one, two], 16, "C5:4", "Eb6", slide=[0])


def test_the_trombones_say_the_chord_of_the_trumpets_an_octave_under() -> None:
    song = Song("horns", 120)
    high = [song.track(f"trumpet {i}", Sfz("t")) for i in range(4)]
    low = [song.track(f"trombone {i}", Sfz("b")) for i in range(3)]
    brass(high, low, 0, "Eb5:1 G5:2", "Eb6 | Eb6")
    assert [len(track.notes) for track in (*high, *low)] == [2] * 7
    for at in (0, 1):
        up = {track.notes[at].pitch for track in high}
        down = [track.notes[at].pitch for track in low]
        assert down == sorted(down, reverse=True)
        assert max(down) <= pitch("F4")
        assert {key % 12 for key in down} <= {key % 12 for key in up}


def test_a_drummer_catches_the_hits_of_the_band() -> None:
    song = Song("horns", 120)
    catch(Drums(song, "jazz"), 4, 7.5, crash=[7.5])
    assert [note.start for note in song.tracks["snare"].notes] == [4, 7.5]
    assert [note.start for note in song.tracks["cymbals"].notes] == [7.5]


def test_a_lip_that_shakes_a_note_leaves_it_where_it_was() -> None:
    song = Song("horns", 120)
    horn = song.track("1", Sfz("1")).line(0, "G5:4 F5:1")
    horn.shake(0, by=2)
    assert max(up for _, up in horn.bends) == 2
    assert min(up for _, up in horn.bends) == 0
    assert horn.bends[-1][1] == 0
    assert horn.bends[-1][0] < 4
    with pytest.raises(ValueError, match="a beat or more begins on 9"):
        horn.shake(9)


def test_a_line_that_is_written_again_over_itself_is_told(studio) -> None:
    song, player = Song("horns", 100), Sfz("sine.sfz")
    high, low = song.track("trumpet", player), song.track("horn", player)
    line, chords = "E4:1 G4 A4 B4 | G4:2 E4:2", "Em:4 Em:4"

    def told() -> list[str]:
        return [found.said for found in ear.score_findings(song) if found.check == "twice"]

    harmony([high, low], 0, line, chords)
    assert not told()
    high.notes.append(high.notes[2])  # two strings of one note, as a ukulele has
    assert not told()
    high.line(8, line)
    harmony([high, low], 8, line, chords)
    (said,) = told()
    assert said.startswith("trumpet strikes each key twice at once by bar 3.")
