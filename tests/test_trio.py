import itertools
from dataclasses import dataclass

import numpy as np
import pytest

from levare import balance, ear, session, taste
from levare.breath import breathe
from levare.clay import Asked as Words
from levare.clay import _bound, changes, mould, root
from levare.drums import Drums
from levare.errors import LevareError
from levare.laws import Resolves
from levare.mix import Channel, Desk
from levare.score import CHORDS, Song, Track, chord
from levare.trio import _led, colours, comp, everybody, four, spreads, traits, walk

BLUES = "F7 | Bb7 | F7 | F7 | Bb7 | Bb7 | F7 | D7 | Gm7 | C7 | F7 D7 | Gm7 C7"


# The bass.


def arrivals(line: str, chords: str) -> list[int]:
    """What the bass plays when each chord arrives, over its root."""
    at = {note.start: note.pitch for note in Track("bass", None).line(0, line).notes}
    return [(at[beat] - root(name)[0]) % 12 for beat, name in changes(chords)]


def test_a_bass_walks_a_note_on_each_beat_and_tells_the_chords():
    lines = [walk(BLUES, "F", seed=seed) for seed in range(6)]
    assert len(set(lines)) == 6
    for line in lines:
        notes = Track("bass", None).line(0, line).notes
        assert {float(beat) for beat in range(48)} <= {note.start for note in notes}
        assert len(notes) == 48 + 3  # two skips for every eight bars
        assert all(28 <= note.pitch <= 55 for note in notes)
    first = np.array([arrivals(line, BLUES) for line in lines])
    assert (first == 0).mean() > 0.55
    # Whatever comes in, the bass has a note of it there.
    said = [name for _, name in changes(BLUES)]
    new = [i for i, name in enumerate(said) if name != ["", *said][i]]
    assert all(line[i] in CHORDS[root(said[i])[1]] for line in first for i in new)


def test_it_goes_somewhere():
    """Into a chord by a step or a fifth, more often than not, and not in circles."""
    near = []
    for seed in range(8):
        pitches = np.array([pitch for _, pitch in walk(BLUES, "F", seed=seed, skips=0).pitches])
        near += [abs(pitches[4 * bar] - pitches[4 * bar - 1]) for bar in range(1, 12)]
        rocks = (pitches[2:] == pitches[:-2]).mean()
        assert rocks < 0.3
    assert np.isin(near, (1, 2, 5, 7)).mean() > 0.7


def test_a_walk_can_be_asked_again_and_goes_in_three():
    line = walk("Dm7 | G7 | Cmaj7 | Cmaj7", skips=0)
    other = line.again(chords="Dm7 | Db7 | Cmaj7 | Cmaj7")
    assert sum(a == b for a, b in zip(line.pitches, other.pitches, strict=True)) > 8
    waltz = Track("bass", None).line(0, walk("Dm7 | G7 | Cmaj7", beats=3, skips=0)).notes
    assert [note.start for note in waltz] == list(range(9))
    with pytest.raises(ValueError, match="no such style"):
        taste.weights("polka")


# The left hand.


def hand(chords: str = BLUES, key: str = "F", **more) -> Track:
    track = Track("piano", None)
    comp(track, 0, chords, key, **more)
    return track


def struck(track: Track) -> dict[float, set[int]]:
    return {
        at: {note.pitch for note in some}
        for at, some in itertools.groupby(track.notes, key=lambda note: note.start)
    }


@pytest.mark.parametrize("take", range(4))
def test_a_hand_says_which_chord_it_is_and_announces_it(take):
    track = hand(take=take)
    names = changes(BLUES)
    for at, keys in struck(track).items():
        soon = at + (0.5 if at % 1 else 0)
        name = [name for beat, name in names if beat <= soon][-1]
        base, kind = root(name)
        guides = {(base + step) % 12 for step in CHORDS[kind] if step in (3, 4, 10)}
        assert guides <= {key % 12 for key in keys}, (at, name)
        assert all(48 <= key <= 67 for key in keys)
        assert 2 <= len(keys) <= 4
    # Nothing rings into the next chord.
    beats = [beat for beat, _ in names[1:]]
    for note in track.notes:
        end = note.start + note.length
        assert not any(note.start < beat - 0.6 and end > beat + 0.31 for beat in beats)


def test_the_hand_hardly_moves_and_knows_where_a_seventh_goes():
    inside = taste.key("C")
    assert colours("G7", "Cmaj7", inside) == ([4, 10], [2, 9])
    assert colours("A7", "Dm7", inside) == ([4, 10], [1, 8])
    assert colours("Dm7", "G7", inside) == ([3, 10], [7, 2])
    assert 0 in colours("Em7", "A7", inside)[1]  # its ninth is not of the key
    for name in CHORDS:
        assert spreads(f"Bb{name}", "", inside, (48, 67))[0]
    with pytest.raises(LevareError, match="does not fit"):
        spreads("C", "", inside, (48, 50))
    names = ["Dm7", "G7", "Cmaj7", "Cmaj7"]
    said = [(4.0 * i, name) for i, name in enumerate(names)]
    grips = _led(names, [0, 1, 2, 3], [4, 8, 12, 16], said, inside, (48, 67))
    steps = [
        np.abs(np.subtract(a, b)).mean()
        for a, b in itertools.pairwise(grips)
        if len(a) == len(b)
    ]  # fmt: skip
    assert max(steps) < 3


def test_wishes_and_the_rests_of_the_lead():
    some, digits = everybody()
    assert len(some) == 360
    assert max(traits(one)[0] for one in some) < 7
    busy = comp(Track("p", None), 0, BLUES, busy=9, off=2)
    calm = comp(Track("p", None), 0, BLUES, busy=0, off=9)
    assert busy.digits["busy"] > 6 > calm.digits["busy"]
    assert calm.digits["off"] > busy.digits["off"]
    assert digits.min() == 0 <= digits.max() == 9
    lead = Track("lead", None)
    for bar in range(8):
        lead.line(4 * bar, "C5:.5 D5:.5 E5:.5 F5:.5 -:2", 80)
    on = [
        np.mean([at % 4 < 2 for at in struck(hand("C7 | " * 8, "C", take=take, lead=who))])
        for who in (lead, None)
        for take in range(5)
    ]
    assert np.mean(on[:5]) < np.mean(on[5:]) - 0.1
    with pytest.raises(LevareError, match="no wish called loud"):
        hand(loud=3)


# What a stranger may do.


def test_a_stranger_passes_and_the_solver_agrees_with_a_reader():
    asked = Words("_:.5 _:.5 _:1 _:.5 -:.5 | _:1", "C | G7", "C", low="B3", high="F4")
    law = Resolves()
    frame, chain = _bound(asked, [law])
    kept = 0
    for path in itertools.product(*(range(len(choice)) for choice in frame.choices)):
        notes = [int(choice[x]) for choice, x in zip(frame.choices, path, strict=True)]
        obeys = law.kept(frame, notes)
        assert obeys == bool(np.isfinite(chain.cost(path))), notes
        kept += obeys
    assert 2 ** chain.count() == pytest.approx(kept)
    line = mould("_:.5 C#4:.5 _ -:2", "C", "C", laws=[law])
    assert line.pitches[2][1] in (60, 62)


# What a mix says before anybody wonders.


@dataclass(frozen=True)
class Horn:
    tuned: bool = True


def song(swing: float = 1.0) -> Song:
    made = Song("t", 120)
    made.track("sax", Horn(), swing=2.0).line(0, "C4:.5 E4:.5 G4:.5 B4:.5 " * 4)
    made.track("hats", Horn(), swing=swing).line(0, "C4:.5 E4:.5 G4:.5 B4:.5 " * 4)
    return made


def test_who_forgot_to_swing():
    said = [f.said for f in ear.score_findings(song()) if f.check == "flam"]
    assert len(said) == 1
    assert said[0].startswith("sax swings and hats do not")
    assert "swing=2" in said[0]
    assert not [f for f in ear.score_findings(song(2.0)) if f.check == "flam"]


def test_a_part_without_a_channel_is_said_by_name():
    with pytest.raises(LevareError, match=r"hats without a channel.*organ, that nobody plays"):
        session.fitted(song(), Desk({"sax": Channel(), "organ": Channel()}))
    desk = session.fitted(song(), Desk({n: Channel() for n in ("sax", "hats", "organ")}))
    assert list(desk.channels) == ["sax", "hats"]


def test_a_kit_gives_its_tracks():
    made = Song("t", 120)
    drums = Drums(made, prefix="far ")
    with pytest.raises(AttributeError, match="nobody has played the kick"):
        _ = drums.kick
    drums.steps(0, kick="X...")
    assert drums.kick is made.tracks["far kick"]
    with pytest.raises(AttributeError, match="a kit has no gong"):
        _ = drums.gong


def test_an_accent_is_not_taken_back():
    made = Song("t", 120)
    line = "C4 E4 G4 E4 D4 F4 A3:2! -:2 " * 3 + "C5:1? E5:1? G4 E4 D4 F4 A3:2 -:2"
    made.track("sax", Horn()).line(0, line, 80)
    before = [note.velocity for note in made.tracks["sax"].notes]
    breathe(made, "sax", style="jazz")
    after = [note.velocity for note in made.tracks["sax"].notes]
    marked = [(a, b) for a, b in zip(before, after, strict=True) if a > 80]
    assert len(marked) == 3
    assert all(b >= a for a, b in marked)
    assert all(b <= a for a, b in zip(before, after, strict=True) if a < 80)
    assert any(b < a for a, b in zip(before, after, strict=True) if a == 80)


def test_who_lives_where():
    time = np.arange(2 * 48000) / 48000

    def tone(hertz: float) -> np.ndarray:
        return balance.excites(np.tile(np.sin(2 * np.pi * hertz * time), (2, 1)) * 0.1)

    parts = {"bass": tone(60), "piano": tone(500), "flute": tone(2500)}
    assert balance.living(parts, 50, 63) == "bass"
    assert balance.living(parts, 400, 630) == "piano"
    assert balance.living(parts, 2500, 2500) == "flute"
    struck = tone(2500) * np.where(np.arange(parts["flute"].shape[1]) % 10 < 3, 50, 0)
    both = {"flute": parts["flute"], "clap": struck.astype(np.float32)}
    assert balance.living(both, 2500, 2500) == "clap"
    assert balance.living(both, 2500, 2500, still=True) == "flute"
    centres = np.array([50.0, 63, 80, 100, 500, 800])
    gap = np.array([-12.0, -9, -2, 8, 9, 0])
    runs = ear._runs(centres, gap, 7)
    assert runs == [(50, 63, -12), (100, 500, 9)]


def test_a_swing_guitar_plays_three_strings_on_each_beat():
    song = Song("t", 170)
    guitar = song.track("guitar", "guitar")
    four(guitar, 4, "Eb6 | C7 Fm7")
    assert sorted({note.start for note in guitar.notes}) == list(range(4, 12))
    assert {sum(note.start == beat for note in guitar.notes) for beat in range(4, 12)} == {3}
    c7 = {note.pitch % 12 for note in guitar.notes if note.start in (8, 9)}
    assert c7 <= {key % 12 for key in chord("C7")}
