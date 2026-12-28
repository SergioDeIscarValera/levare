"""A piece that was made here is taken apart by its stems."""

import json
import shutil
from types import SimpleNamespace

import numpy as np
import pytest
import soundfile

from levare import apart, cli, drums, engine, hear, own, session
from levare.engine import RATE, Sfz
from levare.files import taped
from levare.mix import Channel, Desk, Master
from levare.score import Song


def piece():
    song = Song("A Piece", 120)
    song.form(("one", 4))
    song.track("tune", Sfz("sine")).line(0, "C5:1 E5:1 G5:2 | A5:4 | F5:2 D5:2 | C5:4")
    song.track("low bass", Sfz("sine")).line(0, "C2:4 | F2:4 | G2:4 | C2:4")
    song.track("kick", Sfz("sine", tuned=False)).line(0, "C6:1 -:3 | C6:1 -:3 | C6:1 -:3 | C6:4")
    desk = Desk(
        {
            "tune": Channel(-4, sends={"hall": -30}),
            "low bass": Channel(-6),
            "kick": Channel(-8, sends={"hall": -6}),
        },
        returns={"hall": []},
        master=Master(lufs=-18, genre="folk"),
    )
    return song, desk


def test_a_piece_goes_apart_by_its_stems_and_no_network_hears_it(studio, tmp_path, monkeypatch):
    song, desk = piece()
    session.produce(song, desk, tmp_path)
    monkeypatch.setattr(apart, "_joined", lambda *_: pytest.fail("the network was asked"))
    for file in ("a-piece.mp3", "a-piece.wav"):
        audio = taped(tmp_path / file)
        parts = np.asarray(apart.apart(audio, path=tmp_path / file))
        assert parts.shape == (len(apart.PARTS), audio.shape[1])
        master = np.asarray(audio).mean(0)
        assert ((master - parts.sum(0)) ** 2).mean() < 0.01 * (master**2).mean()
        assert not parts[apart.PARTS.index("voice")].any()
        # Each one holds its own notes, and hardly any of the others.
        for part, at, others in (("bass", 65, (523, 1047)), ("drums", 1047, (65, 880))):
            wave = parts[apart.PARTS.index(part)]
            loud = np.abs(np.fft.rfft(wave[: 8 * RATE])) ** 2
            heard = [loud[8 * hertz - 40 : 8 * hertz + 40].sum() for hertz in (at, *others)]
            assert heard[0] > 300 * max(heard[1:])


def test_a_return_is_of_whoever_sends_the_most_to_it(studio, tmp_path):
    song, desk = piece()
    session.produce(song, desk, tmp_path)
    said = json.loads((tmp_path / "stems" / own.NOTE).read_text())
    whose = {"tune": "rest", "low bass": "bass", "kick": "drums", "return-hall": "drums"}
    assert said["whose"] == whose


def test_a_piece_is_heard_in_the_bars_of_its_score(studio, tmp_path, monkeypatch, capsys):
    song, desk = piece()
    session.produce(song, desk, tmp_path)
    path, asked = tmp_path / "a-piece.wav", []

    def hears(*said):
        asked.append(said[-1])
        return SimpleNamespace(told=lambda: "heard")

    monkeypatch.setattr(hear, "hear", hears)
    (tmp_path / "elsewhere").mkdir()
    copy = shutil.copy(path, tmp_path / "elsewhere" / "a-piece.wav")
    stem = tmp_path / "stems" / "kick.flac"
    for file, *more in ((path,), (path, "--bpm", "90"), (copy,), (stem,)):
        monkeypatch.setattr("sys.argv", ["levare", "hear", str(file), *more])
        assert cli.main() == 0
    assert asked[0].seconds(8) == pytest.approx(song.seconds(8), abs=0.01)
    assert asked[1:3] == [None, None]
    assert asked[3].seconds(8) == asked[0].seconds(8)
    assert capsys.readouterr().err.count("[score]") == 2
    # Several go together, each with its own score or none, and a tempo is of one.
    monkeypatch.setattr("sys.argv", ["levare", "hear", str(path), str(copy)])
    assert cli.main() == 0
    assert asked[4] is not None
    assert asked[5] is None
    assert capsys.readouterr().out == f"== {path}\nheard\n\n== {copy}\nheard\n\n"
    monkeypatch.setattr("sys.argv", ["levare", "hear", str(path), str(copy), "--bpm", "90"])
    assert cli.main() == 1
    assert "of one recording" in capsys.readouterr().err


def test_a_file_that_is_not_as_it_was_left_is_anybodys(studio, tmp_path):
    song, desk = piece()
    session.produce(song, desk, tmp_path)
    path = tmp_path / "a-piece.wav"
    other = shutil.copy(path, tmp_path / "copy.wav")
    assert own.apart(other, taped(other)) is not None  # the same one with another name
    wave, _ = soundfile.read(path)
    soundfile.write(path, wave * 0.5, RATE, "PCM_24")
    assert own.apart(path, taped(path)) is None
    (tmp_path / "stems" / "kick.flac").unlink()
    assert own.apart(other, taped(other)) is None


def test_a_record_with_drums_in_it_is_left_to_the_network(tmp_path, monkeypatch):
    monkeypatch.setattr(engine, "CACHE", tmp_path / "takes")
    song, desk = piece()
    folder = engine.records() / "loop-1"
    folder.mkdir(parents=True)
    (folder / "loop.sfz").touch()
    monkeypatch.setattr(Sfz, "path", property(lambda kind: folder / "loop.sfz"))
    song.track("loop", Sfz(str(folder / "loop.sfz"), tuned=False)).line(0, "C2:4")
    desk.channels["loop"] = Channel(-6)
    loud = dict.fromkeys(desk.channels, 1.0)
    kit = drums.KITS["jazz"][0].name.split("/")[0]
    for plays, signed in ((["jrhodes3d"], True), (["jrhodes3d", kit], False)):
        (folder / engine.RECORDS).write_text(json.dumps(plays))
        own.sign(tmp_path, song, desk, loud, [])
        assert (tmp_path / own.NOTE).exists() is signed


def test_drums_and_basses_are_known_by_their_names_and_where_they_play():
    song = Song("Names", 100)
    for part, name, line, group in (
        ("low", "patches_factory/Basses/Sub 2", "C2:4", "bass"),
        ("screech", "Rozzer/Basses/God Gave Me Bad Acid", "C6:4", "rest"),
        ("piano", "Upright Piano, Knight", "C4:4", "rest"),
        ("reed", "BassoonSus", "C2:4", "rest"),
        ("baritone", "emily_clean", "C2:4", "rest"),
        ("closed", "Cybersoda/Drums/Short Hat", "C4:4", "drums"),
        ("kick", "patches_factory/Basses/Sub 2", "C1:4", "drums"),
        ("timpani", "Timpani.sfz", "C2:4", "drums"),
        ("that", "salamander", "C4:4", "rest"),
        ("bassline", "05-darkblack_pluck.sfz", "E1:4", "bass"),
        ("shine", "VSCO-2-CE/Percussion/Tongue Drum.sfz", "C4:4", "rest"),
    ):
        kind = Sfz(name) if name.endswith(".sfz") else engine.Surge(name)
        track = song.track(part, kind).line(0, line)
        assert own._group(track, part) == group, part


def test_two_that_play_the_same_note_each_keep_their_own(tmp_path):
    """And as loud as the master left them."""
    t = np.arange(4 * RATE) / RATE
    note, high = np.sin(2 * np.pi * 220 * t), np.sin(2 * np.pi * 660 * t)
    stems = {"drums": 0.3 * note, "bass": 0.1 * note + 0.05 * high, "rest": 0.1 * high}
    whose = {}
    for group, wave in stems.items():
        soundfile.write(tmp_path / f"{group}.flac", np.tile(wave, (2, 1)).T, RATE)
        whose[tmp_path / f"{group}.flac"] = group
    turned = 0.5 + 0.1 * np.sin(2 * np.pi * 0.5 * t)  # what a master does to all of them
    master = np.tile(sum(stems.values()) * turned, (2, 1)).astype(np.float32)
    parts = np.concatenate([some for _, some in own._shared(master, whose)], axis=1)
    assert parts.shape == (4, len(t))
    for part, wave in zip(parts, stems.values(), strict=False):
        assert np.abs(part - wave * turned)[RATE // 2 : -RATE // 2].max() < 0.01
