"""Chords, voices, canons and what a piece feels like."""

import itertools

import numpy as np
import pytest

from levare import feel, taste
from levare.clay import ClashError, changes, letters, mould, moved, root
from levare.guitarist import shapes
from levare.harmony import progression, voices
from levare.laws import Canon, Leaps, Repeats
from levare.pianist import accompany
from levare.score import CHORDS, COUNTED, NAMES, Note, Song, Track, pitch, spelled, voiced


def test_what_is_written_stays_and_the_holes_are_what_they_say():
    text = "Em | _ _ | A_ _7:3 | C/G | B7"
    chords = progression(text, "E minor", "jazz", seed=2)
    said = [word.partition(":")[0] for word in chords.replace("|", "").split()]
    assert said[0] == "Em"
    assert said[3][0] == "A"
    assert said[4].endswith("7")
    assert said[5:] == ["C/G", "B7"]
    assert chords.count("|") == text.count("|")
    assert ":3" in chords
    assert all(a != b for a, b in itertools.pairwise(said))
    assert progression(text, "E minor", "jazz", seed=2) == chords


def test_only_the_kinds_that_were_asked_for():
    chords = progression("_ | _ | _ | _ | _ | _ | _ | _", "D", "jazz", kinds=("", "m"))
    assert {root(chord)[1] for _, chord in changes(chords)} <= {"", "m"}


def test_chords_carry_a_melody():
    """Over each long note, a chord that has it: nobody told it which."""
    tune = "E4:4 | F4:4 | D4:4 | G4:4 | A4:4 | B4:4 | C5:4"
    for seed in range(4):
        chords = progression("_ | _ | _ | _ | _ | _ | _", "C", "folk", melody=tune, seed=seed)
        notes = [note.pitch % 12 for note in Track("t", None).line(0, tune).notes]
        under = [root(chord) for _, chord in changes(chords)]
        inside = [
            note in {(r + step) % 12 for step in CHORDS[kind]}
            for note, (r, kind) in zip(notes, under, strict=True)
        ]
        assert sum(inside) >= 6


def test_it_knows_a_cadence():
    """What everybody would write: the fifth before the first."""
    chords = progression("C | F | _ | C", "C", "folk", heat=0)
    assert root(changes(chords)[2][1])[0] == 7


def _sung(lines):
    return np.array([[n.pitch for n in Track("v", None).line(0, x).notes] for x in lines])


@pytest.mark.parametrize("chords", ["C | Am | F G7 | C", "Em | B7 | Em Am6 | F#m7b5 B7 | E"])
def test_voices_keep_the_rules_of_the_school(chords):
    sung = _sung(voices(chords))
    under = [root(chord) for _, chord in changes(chords)]
    for notes, (r, kind) in zip(sung.T, under, strict=True):
        assert notes[0] % 12 == r
        assert {n % 12 for n in notes} <= {(r + step) % 12 for step in CHORDS[kind]}
        assert (np.diff(notes) > 0).all()
    for a, b in itertools.combinations(range(4), 2):
        gap = (sung[b] - sung[a]) % 12
        for t in range(sung.shape[1] - 1):
            both = sung[a, t] != sung[a, t + 1] and sung[b, t] != sung[b, t + 1]
            assert not (both and gap[t] == gap[t + 1] and gap[t] in (0, 7))
    assert abs(np.diff(sung[1:], axis=1)).mean() < 2.5


def test_the_top_voice_sings_the_tune():
    top = "E4:2 G4:2 | A4:2 F4:2 | G4:4"
    sung = _sung(voices("C G | F Dm | C", top=top, ranges=("C2 C4", "C3 E4", "G3 A4", "C4 C5")))
    assert [NAMES[n % 12] for n in sung[-1]] == ["E", "G", "A", "F", "G"]


@pytest.mark.parametrize("kind", COUNTED)
def test_a_kind_that_nobody_counted_is_played_as_it_is_written(kind):
    said = f"G{kind}"
    assert progression(f"C | {said} | _ | C", "C").split(" | ")[1] == said
    classes = {(7 + step) % 12 for step in CHORDS[kind]}
    assert {note % 12 for note in voiced(said, [60])} == classes
    sung = [pitch(line.split(" | ")[1].split(":")[0]) for line in voices(f"C | {said} | C")]
    assert {note % 12 for note in sung} <= classes
    piano = Song("t", 100).track("piano", None)
    accompany(piano, 0, f"C | {said} | C | {said}")
    assert {n.pitch % 12 for n in piano.notes if 4 <= n.start < 7} <= classes
    assert shapes(said)


@pytest.mark.parametrize("minor", [0, 1])
def test_no_key_is_written_with_two_marks_on_a_note(minor):
    """A flat major was told as G# major, with its chords of E#m and its B#."""
    for tonic in range(12):
        inside = taste.key(f"{spelled(tonic, minor)} {('major', 'minor')[minor]}")
        assert inside.tonic == tonic
        seven = (0, 2, 3, 5, 7, 8, 10) if minor else (0, 2, 4, 5, 7, 9, 11)
        scale = [letters(inside)[(tonic + step) % 12] for step in seven]
        assert sorted(name[0] for name in scale) == list("ABCDEFG")
        assert max(map(len, scale)) <= 2


def test_no_way_is_said():
    with pytest.raises(ClashError):
        voices("C | G", ranges=("C2 D2", "C2 D2"))
    with pytest.raises(ValueError, match="not a kind for a hole"):
        progression("_foo", "C")


def test_a_canon_goes_with_itself():
    laws = [Canon(8), Leaps(9), Repeats(2)]
    text = "_:2 _:2 | _:2 _:2 | _ _ _ _ | _ _ _ _ | _ _ _:2 | D5:4"
    line = mould(text, "D A | Bm F#m | G D | G A | D A | D", "D", laws=laws, low="A4", high="D6")
    lead = Track("lead", None).line(0, line, gate=1).notes
    answer = Track("answer", None).line(0, moved(line, "D", later=8), gate=1).notes
    assert [n.pitch for n in answer] == [n.pitch for n in lead]
    for beat in range(8, 20, 2):
        now = [n.pitch for n in (*lead, *answer) if n.start <= beat < n.start + n.length]
        assert len(now) == 2
        assert abs(now[0] - now[1]) % 12 in (0, 3, 4, 7, 8, 9)


def test_moved_walks_by_the_key():
    assert moved("C4:1 E4:2! | -:1 B4+D5", "C", 2) == "E4:1 G4:2! | -:1 D5+F5"
    assert moved("D#5:1", "E minor", 7) == "D#6:1"
    assert moved("G4", "E minor", later=4) == "-:4 G4"


# What it feels like.


def _digit(row, notes, inside="C", **more):
    song = Song("x", 120, inside, end=4)
    track = song.track("lead", None)
    for name in notes.split():
        track.note(0, name, 4)
    return feel.strips(song, **more)[row][0]


def test_far_chords_are_far():
    far = [_digit("away", c) for c in ("C3 E3 G3", "G3 B3 D4 F4", "E3 G#3 B3", "F#3 A#3 C#4")]
    assert far == sorted(far)
    assert far[0] == 0
    assert far[-1] == 9


def test_a_third_is_sweet_up_and_mud_down():
    assert _digit("rough", "C5 E5 G5") < _digit("rough", "C3 E3 G3") < _digit("rough", "C2 E2 G2")
    assert _digit("rough", "C4 G4") < _digit("rough", "C4 C#4 D4")


def test_what_comes_back_is_no_news():
    song = Song("x", 120, "C", end=32)
    lead = song.track("lead", None)
    lead.line(0, "C4 F#4 A3 Eb5").copy(0, 4, [4 * bar for bar in range(1, 7)])
    lead.line(28, "C4 B4 E3 Ab4")
    new = feel.strips(song, "lead")["new"]
    assert new[0] > 5
    assert max(new[2:7]) < 3
    assert new[7] > 4


def test_rows_line_up_with_the_sections():
    song = Song("x", 120, "A minor")
    at = song.form(("intro", 2), ("theme", 6))
    lead = song.track("lead", None).line(at["theme"], "A4:4 " * 6)
    assert lead.notes
    rows = feel.strips(song, "lead")
    said = feel.told(song, rows).splitlines()
    assert len({len(row) for row in rows.values()}) == 1
    assert len(rows["busy"]) == 8
    assert said[0].split() == ["intro", "1", "theme", "3"]
    place = said[0].index("theme")
    assert all(line[place - 1] == " " != line[place] for line in said)


def test_a_key_is_heard_when_nobody_says_it():
    notes = [
        Note(i, 1, pitch(n), 90)
        for i, n in enumerate(["G4", "A4", "B4", "C5", "D5", "E5", "F#5", "G5", "D5", "G4"])
    ]
    assert feel.home("", notes).letter == "G"
    assert feel.home("F# dorian", notes).name == "dorian"
