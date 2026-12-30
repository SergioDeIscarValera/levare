"""What the pieces made here have in common."""

from dataclasses import replace
from pathlib import Path

import pytest

from levare import habits
from levare.drums import Drums
from levare.engine import Sfz
from levare.habits import Piece
from levare.score import Song


@pytest.fixture(autouse=True)
def written(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    path = tmp_path / "new folder" / "pieces.jsonl"
    monkeypatch.setattr(habits, "KEPT", path)
    return path


def tune(up: int = 0) -> Song:
    """Sixteen bars of a tune, and four more where it may go to another key."""
    song = Song("Tune", 100, "C major")
    lead = song.track("lead", Sfz("nobody"))
    for bar in range(20):
        lead.line(4 * bar, "C4 E4 G4 A4", up=up if bar >= 15 else 0)
    return song


@pytest.mark.parametrize("up", [0, 1, 2, 3, -2])
def test_the_key_that_a_piece_ends_in(up: int) -> None:
    assert habits.lift(tune(up)) == up


def test_a_fifth_away_may_be_only_another_chord() -> None:
    assert habits.lift(tune(-5)) == 0


def test_a_piece_with_no_notes_has_no_key() -> None:
    assert habits.lift(Song("Empty", 100)) == 0


def test_a_kit_is_one_sound() -> None:
    song = Song("Kit", 100)
    drums = Drums(song, "909")
    drums.hit("kick", 0)
    drums.hit("snare", 1)
    assert habits.of(song).sounds == ('Drums "909"',)


ONE = Piece("One", 115, "G minor", 2, ("bass", "guitar", "piano"))


def test_a_piece_takes_the_place_of_the_one_of_its_title(written: Path) -> None:
    habits.keep(ONE)
    habits.keep(replace(ONE, title="Two"))
    habits.keep(replace(ONE, bpm=90))
    assert [(one.title, one.bpm) for one in habits.kept()] == [("Two", 115), ("One", 90)]
    assert not list(written.parent.glob("*.new"))


def test_only_the_last_ones_are_kept() -> None:
    for number in range(habits.MANY + 5):
        habits.keep(replace(ONE, title=str(number)))
    assert [one.title for one in habits.kept()] == [str(n) for n in range(5, habits.MANY + 5)]


def test_a_line_that_was_cut_is_no_reason_to_stop(written: Path) -> None:
    habits.keep(ONE)
    written.write_text(written.read_text() + '{"title": "Cut", "bp\n{"title": "Old"}\n')
    assert habits.kept() == [ONE]


def test_what_comes_back() -> None:
    assert "nothing to repeat" in habits.told()
    for title in ("Two", "Three", "Four"):
        habits.keep(replace(ONE, title=title))
    said = habits.told()
    assert "Four   115 bpm  G minor, and +2 semitones at the end" in said
    assert "guitar  in 3" in said
    said = habits.again(ONE)
    assert "3 of its 3 sounds come back: bass (in 3), guitar (in 3), piano (in 3)" in said
    assert "115 bpm is, within 2, that of 3" in said
    assert "3 went +2 semitones at the end as well" in said


def test_nothing_is_said_of_a_piece_unlike_the_rest() -> None:
    for title in ("Two", "Three", "Four"):
        habits.keep(replace(ONE, title=title))
    assert not habits.again(Piece("New", 90, "D major", 0, ("bass", "flute", "harp", "bell")))


def test_a_piece_is_not_beside_itself() -> None:
    habits.keep(replace(ONE, title="Two"))
    habits.keep(replace(ONE, title="Three"))
    habits.keep(ONE)
    assert not habits.again(ONE)
