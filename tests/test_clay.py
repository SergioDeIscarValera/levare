"""The solver and the plain reading of each law, one against the other, over every line there is."""

import itertools

import numpy as np
import pytest

from levare.clay import Asked, ClashError, _bound, fit, letters, mould
from levare.laws import (
    Against,
    Echo,
    Height,
    InKey,
    Leaps,
    Near,
    OnChord,
    Peak,
    Repeats,
    Row,
    Tension,
)  # fmt: skip
from levare.score import Track
from levare.taste import SCALES, key

SHORT = Asked("_:1 _:1 _:1 _:1 | _:1", "C | G7", "C", low="B3", high="F4")


@pytest.mark.parametrize(
    "laws",
    [
        [InKey()],
        [OnChord(1, 3)],
        [Leaps(4, 2)],
        [Leaps(12, 1)],
        [Peak()],
        [Peak(1)],
        [Peak(2)],
        [Repeats(1)],
        [Repeats(3)],
        [Row()],
        [Against("C3:2 D3:1 E3:1 | G2:1")],
        [Against("C4:1.5 D4:.5 E4:1 F4:1 | G4:1", crossing=True)],
        [Against("G4+E5:2 A4+F5:2 | G4+D5:1")],
        [Peak(1), Repeats(2), Leaps(5, 3), OnChord(1)],
    ],
    ids=str,
)
def test_a_law_means_the_same_to_the_solver_and_to_a_reader(laws):
    frame, chain = _bound(SHORT, laws)
    sizes = [range(len(choice)) for choice in frame.choices]
    kept = 0
    for path in itertools.product(*sizes):
        notes = [int(choice[x]) for choice, x in zip(frame.choices, path, strict=True)]
        obeys = all(law.kept(frame, notes) for law in laws)
        assert obeys == bool(np.isfinite(chain.cost(path))), notes
        kept += obeys
    assert 2 ** chain.count() == pytest.approx(kept)


def test_what_is_written_stays_and_the_holes_obey():
    line = mould(
        "E4:1.5! ^:.5 *:1 -:1 | v:1 D/F#4:1? =:1 1:1~ | C4+G4:4", "Em | D | C", "E minor", seed=4
    )
    notes = [pitch for _, pitch in line.pitches]
    assert notes[0] == 64 < notes[1]
    assert notes[2] % 12 in (4, 7, 11)
    assert notes[3] < notes[2]
    assert notes[4] in (62, 66, 74)
    assert notes[5] == notes[4]
    assert notes[6] % 12 == 2
    assert [word.partition(":")[2] for word in line.replace("| ", "").split()] == [
        "1.5!", ".5", "1", "1", "1", "1?", "1", "1~", "4"
    ]  # fmt: skip
    assert line.endswith("C4+G4:4")
    played = Track("lead", None).line(0, line)
    assert [note.pitch for note in played.notes][:7] == notes[:7]


def test_the_same_seed_is_the_same_line_and_another_is_another():
    ask = {"text": "_ _ _ _ | _ _ _ _", "chords": "C | F"}
    assert mould(**ask, seed=3) == mould(**ask, seed=3)
    assert len({mould(**ask, seed=seed) for seed in range(8)}) > 5
    assert len(set(mould(**ask).others(6))) == 6


BARS = "_:1.5 _:.5 _ _ | _ _ _:2 | "


def test_bars_that_answer_others():
    laws = [Echo(3, 1, steps=1), Echo(4, 2, backwards=True), Echo(5, 1, bars=2), Peak()]
    text = BARS + "_:1.5 _:.5 _ _ | _:2 _ _ | " + BARS + "_ _ _:2 | C:4"
    line = mould(text, "C | F | Dm | G | C | F | G | C", laws=laws)
    notes = [pitch for _, pitch in line.pitches]
    major = [n for n in range(128) if n % 12 in SCALES["major"]]
    assert [major[major.index(n) + 1] for n in notes[:4]] == notes[7:11]
    assert notes[4:7] == notes[11:14][::-1]
    assert notes[:7] == notes[14:21]
    assert notes.count(max(notes)) == 1


def test_a_mirror():
    line = mould("G4 _ _ _ | G4 _ _ _", laws=[Echo(2, 1, upside_down=True)])
    major = [n for n in range(128) if n % 12 in SCALES["major"]]
    places = [major.index(pitch) - major.index(67) for _, pitch in line.pitches]
    assert places[4:] == [-place for place in places[:4]]


def test_it_says_what_clashes_and_nothing_else():
    laws = [Repeats(3), Leaps(5), OnChord(1), Peak()]
    with pytest.raises(ClashError) as said:
        mould("_ _ _ C5 | _ C4 _ _", "C | F", laws=laws)
    told = str(said.value)
    assert "Leaps(most=5)" in told
    assert "'C5'" in told
    assert "'C4'" in told
    assert not any(word in told for word in ("Repeats", "OnChord", "Peak"))


def test_another_harmony_with_the_same_tune_moves_few_notes():
    text = "_ _ _ _ | _ _ _:2 | _ _ _ _ | C:4"
    line = mould(text, "C | Am | F G | C", laws=[OnChord(1, 3)], seed=2)
    other = line.again(chords="Cm | Ab | Fm G | C", key="C minor", laws=(InKey(),))
    same = sum(a == b for a, b in zip(line.pitches, other.pitches, strict=True))
    assert len(line.pitches) > same >= len(line.pitches) // 2
    assert line.again(keep=20).pitches == line.pitches


@pytest.mark.parametrize(("law", "row"), [(Height, 0), (Tension, 1)])
def test_a_row_of_digits_pulls_the_line(law, row):
    text = "_ _ _ _ | _ _ _ _ | _ _ _ _ | _ _ _ _"

    def rows(digits):
        lines = [mould(text, "C | F | G | C", laws=[law(digits, 3)], seed=s) for s in range(6)]
        told = [(line.told.height, line.told.tension)[row] for line in lines]
        return np.array([[int(digit) for digit in said] for said in told]).mean(0)

    rise, fall = rows("1368"), rows("8631")
    assert (np.diff(rise) > 0).all()
    assert (np.diff(fall) < 0).all()


def test_bars_stay_where_they_were_written():
    line = mould("-:2 _ _ |_:2 -:2| _:4", "C | F | C", beats=4)
    assert line.count("|") == 2
    assert line.bars(1, 3) == line
    assert line.bars(2, 2) == line.split(" | ")[1]
    waltz = mould("_:1 | _:2 _:1 | _:3", "C | F", beats=3, upbeat=1)
    assert waltz.bars(2, 2) == waltz.split(" | ")[2]


def test_any_line_fits_other_chords():
    text = "A4:1.5 C5:.5! E5 -:1 | D5:2 C5+E5:2~"
    line = fit(text, "Am | F", "A minor", keep=8)
    assert line.replace(line.split()[-1], "") == text.replace("C5+E5:2~", "")
    other = fit(text, "Ab | Db", "Ab", laws=[InKey()])
    assert all(p % 12 in {0, 1, 3, 5, 7, 8, 10} for _, p in other.pitches)
    assert [w.partition(":")[2] for w in other.split()] == [
        w.partition(":")[2] for w in text.split()
    ]


def test_near_is_soft():
    assert mould("_ _", laws=[Near(((0, 60), (1, 62)), 30)]).pitches == ((0, 60), (1, 62))


def test_notes_are_spelt_as_the_key_does():
    assert letters(key("E major"))[8] == "G#"
    assert letters(key("Eb major"))[8] == "Ab"
    assert letters(key("E minor"))[3] == "D#"
    assert letters(key("F# major"))[5] == "E#"
    assert letters(key("Gb"))[11] == "Cb"
    assert letters(key("D minor"))[1] == "C#"
    assert letters(key("G minor"))[6] == "F#"
    assert mould("B3", key="Gb") == "Cb4"
    assert Track("lead", None).line(0, "Cb4").notes[0].pitch == 59


def test_what_is_not_a_line_is_told():
    for text, words in (("H4", "not a note"), ("H", "nor a hole"), ("", "needs a note")):
        with pytest.raises(ValueError, match=words):
            mould(text)
    with pytest.raises(ValueError, match="not a chord"):
        mould("_", "Cfoo")
    with pytest.raises(ValueError, match="not a key"):
        mould("_", key="C nothing")
