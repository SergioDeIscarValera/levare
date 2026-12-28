import pytest

from levare.score import Track


def heard(track: Track) -> list[tuple[float, float, int]]:
    return [(n.start, round(n.length, 3), n.pitch) for n in track.notes]


def flute() -> Track:
    return Track("flute", None)


def test_a_note_tied_to_the_same_pitch_is_one_held_over_the_bar() -> None:
    track = flute().line(0, "-:3.5 D5:.5~ | D5:1.5~ D5:1! E5:1", gate=1)
    assert heard(track) == [(3.5, 3, 74), (6.5, 1, 76)]
    assert track.notes[0].velocity == 90


def test_a_tie_reaches_the_next_line() -> None:
    track = flute()
    for start in 0, 4:
        track.line(start, "D5:1 E5:2 D5:1~", gate=1)
    assert heard(track) == [(0, 1, 74), (1, 2, 76), (3, 2, 74), (5, 2, 76), (7, 1.02, 74)]


def test_a_chord_holds_what_it_has_in_common_with_the_next_one() -> None:
    track = flute().line(0, "C4+E4:2~ C4+F4:2", gate=1)
    assert heard(track) == [(0, 4, 60), (0, 2.04, 64), (2, 2, 65)]


@pytest.mark.parametrize("line", ["D5:1~ -:1 D5:1", "D5:1 D5:1", "D5:1~ E5:1 D5:1"])
def test_what_is_not_tied_to_the_same_pitch_is_struck_again(line: str) -> None:
    assert len(flute().line(0, line).notes) == len([w for w in line.split() if w[0] != "-"])


def test_a_note_that_was_taken_away_does_not_swallow_the_next_one() -> None:
    track = flute().line(0, "D5:1~")
    track.notes.clear()
    assert heard(track.line(1, "D5:1", gate=1)) == [(1, 1, 74)]


def test_two_hands_on_a_track_do_not_undo_the_ties_of_each_other() -> None:
    track = flute().line(0, "D5:4~").line(0, "D3:4").line(4, "D5:1", gate=1)
    assert heard(track) == [(0, 5, 74), (0, 3.8, 50)]
