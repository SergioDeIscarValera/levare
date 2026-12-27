from pathlib import Path

import numpy as np
import pytest

from levare import files, loupe, midi
from levare.cli import main
from levare.engine import RATE
from levare.errors import LevareError
from levare.score import Song


def tone(hz: float, seconds: float, level: float = 0.5) -> np.ndarray:
    wave = level * np.sin(2 * np.pi * hz * np.arange(round(seconds * RATE)) / RATE)
    return np.stack([wave, wave]).astype(np.float32)


@pytest.fixture
def piece(tmp_path: Path) -> Path:
    """Two bars at 120 with an A3 in the first and an E4 in the second, and a kit that hisses."""
    song = Song("t", 120)
    song.track("lead", "piano").line(0, "A3:4 | E4:4")
    song.end = 8
    (tmp_path / "t.mid").write_bytes(midi.whole(song))
    (tmp_path / "stems").mkdir()
    lead = np.concatenate([tone(220, 2), tone(329.63, 2, 0.05)], axis=1)
    files.save(tmp_path / "stems/lead.flac", lead)
    hiss = np.random.default_rng(1).normal(size=(2, 4 * RATE)).astype(np.float32) * 0.02
    hiss[:, : 2 * RATE] = 0
    files.save(tmp_path / "stems/hats.flac", hiss)
    return tmp_path


def rows(said: str, title: str) -> dict[str, list[str]]:
    """The cells of a table under the names of its rows, and its heads under nothing."""
    lines = said.split(f"\n{title}")[1].split("\n\n")[0].splitlines()[1:]
    return {"": lines[0].split()} | {line.split()[0]: line.split()[1:] for line in lines[1:]}


def test_a_bar_of_a_stem_is_found_by_the_score_of_its_piece(piece, capsys, monkeypatch):
    monkeypatch.setattr("sys.argv", ["levare", "zoom", *map(str, sorted(piece.glob("stems/*"))),
                                     "--bars", "2"])  # fmt: skip
    main()
    said = capsys.readouterr().out
    assert said.startswith("bar 2, from 0:02.000, a column for each 0.25 beats")
    level, pitch = rows(said, "level"), rows(said, "pitch")
    assert level[""][:3] == ["2.1", "2.1.25", "2.1.5"]
    assert {*level["lead"]} == {"-29"}  # a twentieth of a sine
    assert {*pitch["lead"][1:]} == {"E4"}
    assert "hats" not in pitch
    assert "a noise, no lines" in said


def test_a_whole_piece_has_a_column_for_each_bar(piece):
    path = piece / "stems/lead.flac"
    grid = loupe.by_bars(midi.beside(path), [])
    assert grid.names[0] == "1.1"
    long = Song("long", 120)
    long.end = 4 * 50
    grid = loupe.by_bars(long, [])
    assert (len(grid.names), grid.names[1], grid.edges[-1]) == (25, "3", 100)


def test_a_moment_is_told_in_milliseconds(piece, capsys):
    grid = loupe.by_seconds(1.9, 2.1)
    said = loupe.look([piece / "stems/lead.flac"], grid)
    assert grid.names[:3] == ["0", "10", "20"]
    level = rows(said, "level")["lead"]
    assert (level[0], level[-1]) == ("-9", "-29")
    assert "peak" not in said
    assert "-6.0 dB at 0:01.9" in said
    assert "there before, down again" in said


def test_a_blow_is_timed():
    fall = tone(200, 1, 0.8) * np.exp(-np.arange(RATE) / RATE / 0.05)  # 20 dB in 115 ms
    audio = np.concatenate([np.zeros((2, RATE // 10), np.float32), fall], axis=1)
    said = loupe._blow(audio, 10)
    assert "at 0:10.10" in said
    after = int(said.split("down again ")[1].split()[0])
    assert after == pytest.approx(115, abs=8)


def test_all_that_is_out_of_tune_by_the_same_goes_by_its_own_a():
    flat = [440 * 2 ** ((step - 0.42) / 12) for step in (0, 3, 7, 12, -5)]
    assert loupe.tuning(flat) == -42
    assert [loupe.called(hz, -42) for hz in flat[:2]] == ["A4", "C5"]
    assert loupe.called(flat[0]) == "A4-42"
    assert loupe.tuning([440, 453, 466.16, 480]) == 0  # each its own way


def test_what_is_not_there_says_so(piece, monkeypatch, capsys):
    for said, asked in (
        ("there is no nobody.flac", ["nobody.flac"]),
        ("is no moment: say 72.5 or 1:12.5", [str(piece / "stems/lead.flac"), "--at", "bar3"]),
        ("there is nothing to look at", [str(piece / "stems/lead.flac"), "--at", "3", "2"]),
        ("say --at instead", [str(piece / "alone.wav"), "--bars", "2"]),
    ):
        files.save(piece / "alone.wav", tone(220, 1))
        monkeypatch.setattr("sys.argv", ["levare", "zoom", *asked])
        assert main() == 1
        assert said in capsys.readouterr().err


def test_a_stretch_of_a_file_is_the_same_as_in_all_of_it(tmp_path):
    audio = np.random.default_rng(2).uniform(-0.5, 0.5, (2, 3 * RATE)).astype(np.float32)
    files.save(tmp_path / "x.wav", audio)
    some = files.stretch(tmp_path / "x.wav", 1.5, 0.5)
    assert np.abs(some - audio[:, int(1.5 * RATE) : 2 * RATE]).max() < 1e-4
    past = files.stretch(tmp_path / "x.wav", 2.5, 1)
    assert past.shape == (2, RATE)
    assert not past[:, RATE // 2 :].any()
    assert files.lasts(tmp_path / "x.wav") == 3
    with pytest.raises(LevareError, match="cannot listen"):
        files.lasts(Path(__file__))


def test_a_stem_is_heard_alone_at_the_tempo_of_its_piece(piece, monkeypatch):
    asked = {}

    def take(path, one, bpm, whole, say):
        asked.update(one=one, bpm=bpm, whole=whole)
        return midi.read(piece / "t.mid")

    monkeypatch.setattr("levare.dictation.take", take)
    monkeypatch.setattr("sys.argv", ["levare", "see", str(piece / "stems/lead.flac")])
    main()
    assert asked == {"one": 0.0, "bpm": 120, "whole": True}


def test_the_octaves_add_up_to_the_level_wherever_the_sound_is():
    blow = tone(1000, 0.1)
    said = set()
    for before in (0.0, 0.7, 1.9):
        audio = np.zeros((2, 2 * RATE), np.float32)
        audio[:, round(before * RATE) :][:, : blow.shape[1]] = blow
        said.add(tuple(loupe._octaves(audio)))
        assert loupe._lines(audio)[0][0] == pytest.approx(1000, abs=2)
    (row,) = said
    assert row[5] == "-22"  # a sine of half the scale is at -9, and it sounds a twentieth of it
