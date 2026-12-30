"""What a published piece of each style measures, and a piece beside it with nothing at hand."""

import os
from pathlib import Path

import numpy as np
import pytest

from levare import character, cli, groove, pieces
from levare.aim import CENTRES, of_file
from levare.engine import RATE
from levare.files import ListenError, save
from levare.groove import LOOPS, ROWS, TENTHS
from levare.loudness import strikes
from levare.mix import Channel, Desk, Master
from levare.score import Song


def beat(seconds: int = 24) -> np.ndarray:
    """A kick on every beat and a hat between them, at 120."""
    at = np.arange(seconds * RATE) / RATE
    kick = np.sin(2 * np.pi * 60 * at) * np.exp(-20 * (at % 0.5))
    noise = np.random.default_rng(3).standard_normal(len(at))
    hat = 0.1 * noise * np.exp(-60 * ((at + 0.25) % 0.5))
    return np.stack([0.3 * (kick + hat)] * 2).astype(np.float32)


def test_every_piece_has_all_its_measures() -> None:
    names = [name for piece in pieces.pieces() for name in piece.styles]
    assert len(names) == len(set(names))
    for piece in pieces.pieces():
        assert pieces.of(piece.name) is piece
        assert piece.aim.sides is not None
        assert len(piece.aim.curve) == len(piece.aim.sides) == len(CENTRES)
        assert piece.groove.loop.shape[1] in LOOPS
        assert piece.groove.grows.shape == (len(ROWS), TENTHS)
        assert np.linalg.norm(piece.like) == pytest.approx(1)
        assert -30 < (piece.aim.levels or {})["lufs"] < -5


def test_what_is_kept_is_what_was_measured() -> None:
    piece = pieces.pieces()[0]
    row = pieces.row(piece.aim, piece.groove)
    assert row.size == sum(pieces.LONG.values()) + piece.groove.loop.size
    near, turn = groove.alike(piece.groove.loop, piece.groove.loop)
    assert (round(near, 3), turn) == (1, 0)


def test_a_style_does_for_a_file(monkeypatch, tmp_path: Path, capsys) -> None:
    mine = tmp_path / "mine.wav"
    save(mine, beat())
    monkeypatch.setattr(character, "ready", lambda: False)
    monkeypatch.setattr("sys.argv", ["levare", "check", str(mine), "--like", "Disco"])
    cli.main()
    said = capsys.readouterr().out
    disco = pieces.beside("disco")
    assert pieces.beside("disco-strings") == disco
    assert f"{disco.name} has" in said
    assert "theirs over yours" in said
    assert "yours falls to nothing in" in said  # a kick and a hat, and nobody behind
    assert of_file("disco") is disco.aim
    assert Desk({}, master=Master(like="disco")).wrong(Song("t", 120)) == ""


def test_a_style_is_told_before_anybody_writes(monkeypatch, capsys) -> None:
    monkeypatch.setattr("sys.argv", ["levare", "style"])
    cli.main()
    assert len(capsys.readouterr().out.splitlines()) == len(pieces.pieces())
    monkeypatch.setattr("sys.argv", ["levare", "style", "nu", "disco"])
    cli.main()
    said = capsys.readouterr().out
    assert "who plays" in said
    assert "between strokes" in said
    with pytest.raises(ListenError, match=r"no published piece of the style polka, only of: d"):
        pieces.beside("polka")


def held(seconds: int = 24) -> np.ndarray:
    """What fills the holes where a snare is heard: a chord that never lets go."""
    at = np.arange(seconds * RATE) / RATE
    chord = sum(np.sin(2 * np.pi * hz * at) for hz in (2093, 2637, 3136, 4186))
    return np.stack([0.02 * np.asarray(chord)] * 2).astype(np.float32)


def test_drums_under_who_holds_are_told(monkeypatch, tmp_path: Path, capsys) -> None:
    assert strikes(beat()) > 2 * strikes(beat() + held())
    assert strikes(0 * beat()) == 0
    monkeypatch.setattr(character, "ready", lambda: False)
    said = {}
    for name, band in (("alone", beat()), ("buried", beat() + 3 * held())):
        save(tmp_path / f"{name}.wav", band)
        monkeypatch.setattr("sys.argv", ["levare", "check", str(tmp_path / f"{name}.wav"),
                                         "--like", "disco"])  # fmt: skip
        cli.main()
        (said[name],) = [row for row in capsys.readouterr().out.splitlines() if "strokes:" in row]
    assert said["alone"].startswith("[ok")
    assert "more of its style" in said["alone"]
    assert said["buried"].startswith("[warn]")
    assert "The drums are under who holds" in said["buried"]


def test_an_old_file_is_told(monkeypatch, tmp_path: Path, capsys) -> None:
    song, mine = tmp_path / "it.py", tmp_path / "out" / "new-shoes.wav"
    mine.parent.mkdir()
    song.write_text('song = Song("New Shoes", 115)\n')
    save(mine, beat())
    monkeypatch.setattr("sys.argv", ["levare", "check", str(mine)])
    for late, told in ((-60, False), (60, True)):
        when = mine.stat().st_mtime + late
        os.utime(song, (when, when))
        cli.main()
        assert ("it.py changed after" in capsys.readouterr().out) is told
    was, now = mine.stat().st_mtime - 60, mine.stat().st_mtime + 60
    kept = tmp_path / "kept.py"
    kept.write_bytes(song.read_bytes())  # put away once it was played, as it was
    os.utime(song, (was, was))
    os.utime(kept, (now, now))
    cli.main()
    assert "changed after" not in capsys.readouterr().out


def test_a_form_is_told_when_its_bars_are_known() -> None:
    disco, tango = (next(p for p in pieces.pieces() if s in p.styles) for s in ("disco", "tango"))
    told = pieces.told(disco)
    (form,) = [row for row in told if row.startswith("form")]
    head, _, *rows = form.splitlines()
    assert "of 4 at 115 bpm" in head
    assert [row.split()[0] for row in rows] == ["loud", "busy", "wide", "drums", "bass", "rest"]
    assert not any(row.startswith("form") for row in pieces.told(tango))


def test_a_channel_is_no_piece() -> None:
    with pytest.raises(ListenError, match="no published piece of the style nobody"):
        Desk({"a": Channel()}, master=Master(like="nobody")).wrong(Song("t", 120))
