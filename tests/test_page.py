"""The score read back: what is written on a page is what is played, and it can be written again."""

import re
from pathlib import Path

import pytest

from levare import hear, page, taste
from levare.drums import Drums
from levare.engine import Sfz
from levare.errors import LevareError
from levare.score import Song, chord, voiced
from levare.trio import comp, walk

TUNE = (
    "-:.5 C4:.5 Eb4:.5! F4:.5 -:.5 Ab4:.5? F4 | G4:1.333 Ab4:.333 Bb4:.333 C5:2 | -:4 | "
    "F4:.125 -:3.875"
)


def row(text: str, part: str) -> str:
    return next(line.removeprefix(part).strip() for line in text.splitlines()
                if re.match(rf"{part} ", line))  # fmt: skip


def test_a_line_comes_back_as_it_was_written() -> None:
    song = Song("t", 120, "F minor")
    song.track("lead", None).line(0, TUNE, 80)
    song.end = 16
    said = page.page(song, 1, 4)
    assert row(said, "lead") == TUNE
    song.track("again", None).line(0, row(said, "lead"), 80)
    assert song.tracks["again"].notes == song.tracks["lead"].notes


def test_what_was_done_to_a_line_is_told_apart_from_it() -> None:
    song = Song("t", 120, "C")
    lead = song.track("lead", None, late=10, swing=1.5).line(0, "C4 D4 E4 F4", 113)
    for note in lead.notes:
        note.shift = 5
    song.track("bass", None).line(4, "C2:4")
    song.end = 8
    said = page.page(song, 1, 1).splitlines()
    assert said[0] == "bars 1 to 1, C major, 120 bpm"
    assert said[3].split() == ["8888", "+15", "ms,", "swing", "1.5"]
    assert said[-1].split() == ["silent", "bass"]
    assert page.page(song, 2, 2).splitlines()[1].split() == ["sounds", "C"]


def test_a_kit_is_written_in_the_steps_that_the_drummer_thinks_in() -> None:
    song = Song("t", 120)
    drums = Drums(song, "jazz")
    drums.steps(0, step=1 / 3, ride="X..x.xX..x.x", hat_pedal="...X.....X..")
    drums.steps(4, kick="X..x..x...x.....", snare="....X..g....X..g")
    song.end = 8
    said = page.page(song, 1, 1)
    assert (row(said, "ride"), row(said, "hat_pedal")) == ("X..x.xX..x.x", "...X.....X..")
    assert row(page.page(song, 2, 2), "kick") == "X..x..x...x....."
    assert row(page.page(song, 2, 2), "snare") == "....X..g....X..g"
    assert row(said, "sounds") == "-"


def test_a_place_is_a_bar_or_two_or_the_name_of_a_section() -> None:
    song = Song("t", 120)
    song.form(("verse one", 4), ("chorus", 16))
    assert page.place(song, []) == (1, 4)
    assert page.place(song, ["18"]) == (18, 20)
    assert page.place(song, ["2", "3"]) == (2, 3)
    assert page.place(song, ["verse", "one"]) == (1, 4)
    assert page.place(song, ["chorus"]) == (5, 12)
    for wrong in (["bridge"], ["0"], ["21"], ["5", "4"]):
        with pytest.raises(LevareError):
            page.place(song, wrong)
    two = Song("t", 120)
    two.form(("back", 4), ("out", 4))
    with pytest.raises(LevareError, match="one at a time, or the first bar and the last"):
        page.place(two, ["back", "out"])
    song.track("lead", None).line(0, "C4")
    with pytest.raises(LevareError, match="no part called sax: there are lead"):
        page.page(song, 1, 1, ["sax"])


@pytest.mark.parametrize("take", range(4))
def test_the_changes_of_a_trio_are_heard_under_a_bass_that_walks(take: int) -> None:
    said = "F7 | Bb7 | F7 | F7 | Bb7 | Bb7 | F7 | D7 | Gm7 | C7 | F7 | C7"
    song = Song("t", 150, "F")
    song.track("bass", None).line(0, walk(said, "F", seed=take, skips=2), 84)
    comp(song.track("piano", None), 0, said, "F", take=take, bpm=150)
    parts = [track.notes for track in song.tracks.values()]
    heard = page.harmony(parts, 48, 4, taste.key("F"))
    want = [name for name in said.split(" | ") for _ in range(4)]
    assert sum(a == b for a, b in zip(heard, want, strict=True)) >= 36


def test_a_sixth_in_the_tune_does_not_change_the_chord() -> None:
    song = Song("t", 90, "C")
    pad, near = song.track("pad", None), chord("C", 4)
    for bar, name in enumerate(("C", "G", "Am", "F")):
        near = voiced(name, near)
        pad.note(4 * bar, near, 4, 70)
    song.track("lead", None).line(0, "G4 A4:2 G4 | D5 E5:2 D5 | C5:4 | A4 D5:2 C5", 95)
    parts = [track.notes for track in song.tracks.values()]
    heard = page.harmony(parts, 16, 4, taste.key("C"))
    assert heard[::4] == ["C", "G", "Am", "F"]
    assert hear.shared(["C", "C", "G", "G"]) == "C G"
    assert hear.shared(["C", "C", "C"]) == "C"
    assert hear.shared(["C", "C", "G"]) == "C C G"


def test_the_lowest_note_says_what_chord_it_is() -> None:
    """Am with a G on top was once read as a Cmaj7 with nobody on its root."""
    song = Song("t", 72, "A minor")
    song.track("left", None).line(0, "A2:.5 E3:.5 A3:.5 E3:.5 " * 8, 60)
    song.track("right", None).line(0, "E5:3 C5 | B4:2 C5:2 | E5:4 | A4:4", 80)
    heard = page.harmony([t.notes for t in song.tracks.values()], 16, 4, taste.key("A minor"))
    assert {name[:2] for name in heard} == {"Am"}


def test_the_weights_are_those_of_the_signs() -> None:
    assert Path(page.DATA).stat().st_size < 10_000
    signs = page.signs([[]], 1, 4).shape[2]
    assert len(page._known()) == signs * len(hear.HEARD) + 4


def test_a_drum_under_another_has_the_name_of_its_part():
    song = Song("t", 90)
    drums = Drums(song, "vintage")
    drums.steps(0, snare="....X.......X...", kick="X...............")
    drums.layer("snare", "rock", gain=0.7)
    song.end = 4
    rows = [row.split()[0] for row in page.page(song, 1, 1).splitlines()]
    assert rows.count("snare") == 1
    assert rows.count("snare_rock") == 1


def test_a_piece_of_a_kit_is_a_part_too():
    song = Song("t", 90)
    song.track("bass", Sfz("any")).note(0, 40, 4)
    drums = Drums(song, "vintage")
    drums.steps(0, snare="....X.......X...", sidestick="X...............", ride="X...x...X...x...")
    song.end = 4

    def rows(*parts: str) -> list[str]:
        return [row.split()[0] for row in page.page(song, 1, 1, parts).splitlines()[2:]]

    assert rows("sidestick") == ["sidestick"]
    assert rows("ride", "bass") == ["bass", "6", "ride"]
    assert rows("snare") == ["sidestick", "snare"]
    with pytest.raises(LevareError, match=r"no part called tuba: there are bass, .*sidestick"):
        rows("tuba")
