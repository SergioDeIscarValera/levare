"""Hands that played some chords, over others."""

import numpy as np
import pytest

from levare import pianist
from levare.clay import root
from levare.errors import LevareError
from levare.pianist import KINDS, TRAITS, accompany
from levare.score import CHORDS, NAMES, Song, Track

CHANGES = "Am7 | D9 | Gmaj7 | Cmaj7 | F#m7b5 | B7 | Em | E7"


def played(chords: str = CHANGES, **more) -> Track:
    track = Song("t", 90).track("piano", None)
    accompany(track, 0, chords, **more)
    return track


def tones(name: str) -> set[int]:
    tonic, kind = root(name)
    return {(tonic + step) % 12 for step in CHORDS[kind]}


def test_only_the_chord_sounds_and_all_that_makes_it_that_chord():
    for take in range(6):
        track = played(take=take)
        for bar, name in enumerate(CHANGES.split(" | ")):
            here = {n.pitch % 12 for n in track.notes if 4 * bar <= n.start < 4 * bar + 4}
            assert here <= tones(name)
            tonic, kind = root(name)
            third = next(s for s in CHORDS[kind] if s in (3, 4))
            assert (tonic + third) % 12 in here


def test_nothing_rings_into_the_next_chord():
    for note in played().notes:
        assert note.start + note.length <= 4 * (note.start // 4 + 1) + 0.06


def test_the_same_chords_give_the_same_notes():
    some, _ = pianist.everybody()
    same = many = 0
    for one in some[:60]:
        ends = [*one.chords[1:, 0], 16 * pianist.BARS]
        for (at, base, kind), end in zip(one.chords, ends, strict=True):
            keys = one.notes[(one.notes[:, 0] >= at) & (one.notes[:, 0] < end), 2]
            if len(keys):
                name = NAMES[base] + KINDS[kind]
                given = pianist._fingered(np.unique(keys), base, KINDS[kind], name, (21, 108))
                same += sum(given.get(int(key)) == key for key in keys)
                many += len(keys)
    assert same / many > 0.9


def test_no_finger_crosses_another_and_none_goes_far():
    fingers = np.array([45, 52, 57, 60, 64])  # A minor
    for name in ("Fmaj7", "Bb", "C#m7", "Eb13", "G/B"):
        given = pianist._fingered(fingers, 9, "m", name, (33, 84))
        keys = [given[int(f)] for f in fingers]
        assert keys == sorted(set(keys))
        assert max(abs(a - b) for a, b in zip(keys, fingers, strict=True)) <= 8
        lowest = 11 if name == "G/B" else root(name)[0]
        assert keys[0] % 12 == lowest


def test_wishes_and_ends_of_the_keyboard():
    few, many = (len(played(busy=digit).notes) for digit in (0, 9))
    assert many > 2 * few
    track = played(low="C3", high="G4")
    assert {48 <= n.pitch <= 67 for n in track.notes} == {True}
    soft, loud = (np.median([n.velocity for n in played(velocity=v).notes]) for v in (50, 90))
    assert (soft, loud) == pytest.approx((50, 90), abs=2)
    takes = {accompany(Song("t", 90).track("p", None), 0, CHANGES, take=i).song for i in range(5)}
    assert len(takes) > 2


def test_long_and_short_pieces_and_two_chords_in_a_bar():
    assert max(n.start for n in played(" | ".join(["C G", "Am F"] * 10)).notes) > 76
    assert {n.pitch % 12 for n in played("C").notes} <= {0, 4, 7}
    halves = played("C F#").notes
    assert {n.pitch % 12 for n in halves if n.start < 2} <= {0, 4, 7}
    assert {n.pitch % 12 for n in halves if n.start >= 2} <= {6, 10, 1}


def test_what_is_not_a_wish_or_a_chord():
    with pytest.raises(LevareError, match=f"no wish called sad: there are {', '.join(TRAITS)}"):
        played(sad=9)
    with pytest.raises(ValueError, match="not a chord: 'H7'"):
        played("Am | H7")
