"""Hands on a neck: what can be held, what people choose, and somebody's strokes over new chords."""

from collections import defaultdict

import numpy as np
import pytest

from levare import ear, guitarist
from levare.clay import root
from levare.engine import Sfz
from levare.errors import LevareError
from levare.guitarist import STYLES, TRAITS, fingers, holds, pick, shapes
from levare.score import CHORDS, NAMES, Song, Track

CHANGES = "Am7 | D9 | Gmaj7 | Cmaj7 | F#m7b5 | B7 | Em | E7"


def played(chords: str = CHANGES, style: str = "folk", **more) -> Track:
    track = Song("t", 90).track("guitar", None)
    pick(track, 0, chords, style, **more)
    return track


def grip(said: str) -> np.ndarray:
    return np.array([[-1 if fret == "x" else int(fret) for fret in said]])


def tones(name: str) -> set[int]:
    tonic, kind = root(name)
    return {(tonic + step) % 12 for step in CHORDS[kind]}


@pytest.mark.parametrize(
    ("said", "many"),
    [("022000", 1), ("x32010", 3), ("133211", 4), ("x24442", 4), ("000000", 0), ("320033", 4),
     ("x02220", 1), ("1x3x5x", 9), ("121212", 4), ("101010", 3), ("123123", 5)],
)  # fmt: skip
def test_the_fewest_fingers_of_a_grip(said, many):
    assert fingers(grip(said))[0] == many


def test_the_grips_of_a_song_book():
    assert [said for said, _ in shapes("C | G | Am | Em | E")] == [
        "x3201x", "32003x", "x0221x", "02200x", "02210x",
    ]  # fmt: skip
    (said, keys), *_ = shapes("D/F#")
    assert said == "20023x"
    assert keys == [42, 45, 50, 57, 62]
    assert all(said.startswith("xx") and len(keys) == 4 for said, keys in shapes(CHANGES, 4))
    assert min(min(keys) for _, keys in shapes("Am | F", fret=7)) >= 45
    chops = shapes("Cmaj9 | Am9 | Dm9", 3, fret=5)
    assert all(said.startswith("xxx") and "0" not in said for said, _ in chops)


def test_every_stroke_can_be_held_and_no_string_doubles_another():
    some = np.random.default_rng(4)
    for trial in range(12):
        names = [NAMES[some.integers(12)] + some.choice(list(CHORDS)) for _ in range(8)]
        track = played(" | ".join(names), STYLES[trial % 5], take=trial)
        together = defaultdict(list)
        for note in track.notes:
            together[note.start].append(note.pitch)
        for keys in together.values():
            assert len(set(keys)) == len(keys)
            assert holds(frozenset(keys))


def test_the_chord_is_there_and_nothing_rings_into_the_next():
    for style in STYLES:
        track = played(style=style, full=9)
        for bar, name in enumerate(CHANGES.split(" | ")):
            long = defaultdict(float)
            for note in track.notes:
                if 4 * bar - 0.1 <= note.start < 4 * bar + 3.2:
                    long[note.pitch % 12] += note.length
            own = sum(long[tone] for tone in tones(name))
            assert own > 0.8 * sum(long.values())
        ends = max(note.start + note.length for note in track.notes)
        assert ends <= 32.05


def test_the_passages_are_whole():
    some, _, _ = guitarist.everybody()
    assert len(some) == 180
    assert {one.style for one in some} == {0, 1, 2, 3, 4}
    frets = np.concatenate([one.notes for one in some])
    assert frets[:, 3].max() == 5
    assert 0 <= frets[:, 4].min() <= frets[:, 4].max() < 24
    assert (np.concatenate([np.diff(one.notes[:, 1]) for one in some]) >= 0).all()


def test_wishes_styles_and_the_low_end():
    few, many = (len({n.start for n in played(busy=digit).notes}) for digit in (0, 9))
    assert many > 2 * few
    thin, full = (played(full=digit) for digit in (0, 9))
    strings = [len(t.notes) / len({n.start for n in t.notes}) for t in (thin, full)]
    assert strings[1] > strings[0] + 1
    assert min(note.pitch for note in played(low="D3").notes) >= 50
    soft, loud = (np.median([n.velocity for n in played(velocity=v).notes]) for v in (50, 90))
    assert soft < 60 < 80 < loud
    who = [pick(Song("t", 90).track("g", None), 0, CHANGES, "jazz", take=i) for i in range(4)]
    assert {one.style for one in who} == {"jazz"}
    assert len({(one.player, one.bpm) for one in who}) == 4
    assert who[0].grips[0][0] == "Am7"


def test_a_guitar_alone_has_the_root_in_the_bass_and_with_a_bass_what_it_likes():
    def rooted(**more) -> float:
        there = []
        for take in range(6):
            for note, name in _lowest(played("G | C | Em | D", take=take, **more), 4):
                there.append(note % 12 == root(name)[0])
        return float(np.mean(there))

    assert rooted() > 0.9 > rooted(low="D3")


def _lowest(track: Track, bars: int) -> list[tuple[int, str]]:
    names = ["G", "C", "Em", "D"]
    return [
        (min(n.pitch for n in track.notes if 4 * i - 0.1 <= n.start < 4 * i + 3.4), names[i])
        for i in range(bars)
    ]


def test_a_grip_keeps_the_notes_that_give_a_chord_its_name() -> None:
    chords = "Dmaj9 | F#m9 | G13 | Bbmaj7 | A7sus4 | Em6 | C#m7b5 | A13"
    named = {"Dmaj9": "F# C# E", "F#m9": "A E G#", "G13": "B F E", "Bbmaj7": "D A", "Em6": "G C#"}
    named |= {"A7sus4": "D G", "C#m7b5": "E B", "A13": "C# G F#"}
    want = [{NAMES.index(note) for note in named[name].split()} for name in chords.split(" | ")]
    for strings in 6, 4:
        for notes, (tab, keys) in zip(want, shapes(chords, strings), strict=True):
            assert notes <= {key % 12 for key in keys}, tab
    track = played(chords, "bossa")
    for bar, notes in enumerate(want[:-1]):
        there = {n.pitch % 12 for n in track.notes if -0.6 <= n.start - 4 * bar < 3.4}
        assert notes <= there, chords.split(" | ")[bar]


def test_somebody_brings_their_own_grips():
    track = Song("t", 90).track("guitar", None)
    done = pick(track, 0, "G | Cadd9 | G", "folk", own={"G": "320033", "Cadd9": "x32033"})
    assert [name for name, _ in done.grips] == ["G", "Cadd9", "G"]
    for (name, how), first in zip(done.grips, ("3", "x", "3"), strict=True):
        assert how[0] == first
        asked = {"G": "320033", "Cadd9": "x32033"}[name]
        assert all(one in ("x", other) for one, other in zip(how, asked, strict=True))
    for wrong in ("32003", "32o033", "xxxxxx", "1x3x5x"):
        with pytest.raises(LevareError, match=r"^G as"):
            pick(track, 0, "G", "folk", own={"G": wrong})


def test_what_is_not_a_style_or_a_wish():
    with pytest.raises(LevareError, match="no guitarist plays metal: there are bossa"):
        played(style="metal")
    with pytest.raises(LevareError, match=f"no wish called sad: there are {', '.join(TRAITS)}"):
        played(sad=9)


def test_a_chord_that_no_hand_holds_is_told():
    assert holds(frozenset([40, 47, 52, 56, 59, 64]))
    assert holds(frozenset([50, 57, 61, 66, 71]))  # x57677, the last finger over two strings
    assert not holds(frozenset([60, 61, 62]))
    assert not holds(frozenset(range(40, 80, 5)))
    song = Song("t", 90)
    song.track("strings", Sfz("violins")).note(0, [60, 61, 62], 1)
    song.track("steel", Sfz("Shinyguitar/Programs/main.sfz")).note(4, [60, 61, 62], 1)
    said = [found.said for found in ear.score_findings(song) if found.check == "hands"]
    assert len(said) == 1
    assert said[0].startswith("steel: no left hand holds C4 C#4 D4, in bar 2. `shapes(chords)`")
    # A baritone is held as any other, some frets down.
    low = Song("t", 90)
    low.track("low", Sfz("emily guitar")).note(0, [33, 40, 45, 49, 52, 57], 1)
    assert not guitarist.unheld(low)
    # Whoever stands in for a mandolin has the neck of a mandolin.
    other = Song("t", 90)
    other.track("mandolin", Sfz("emily guitar")).note(0, [60, 61, 62], 1)
    assert not guitarist.unheld(other)
