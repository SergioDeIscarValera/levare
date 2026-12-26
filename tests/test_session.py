"""A piece from its score to its files, with a player that needs no sounds."""

import json
import subprocess

import numpy as np
import pytest
import soundfile

from levare import engine, files, fx, session
from levare.dynamics import limiter
from levare.engine import RATE, RenderError, Sfz
from levare.mix import Channel, Desk, Duck, Master, mixdown
from levare.score import Song


# It takes the arguments of sfizz_render and plays each note as a sine.
def piece():
    song = Song("A Piece", 120)
    song.form(("one", 2), ("two", 2))
    song.track("tune", Sfz("sine")).line(0, "C4:1 E4:1! G4:2 | A4:4 | F4:2 D4:2? | C4:4")
    song.track("low", Sfz("sine")).line(0, "C2:4 | F2:4 | G2:4 | C2:4")
    desk = Desk({"tune": Channel(-4), "low": Channel(-8)}, master=Master(lufs=-18, genre="folk"))
    return song, desk


def test_a_piece_comes_out_whole(studio, tmp_path, capsys):
    song, desk = piece()
    out = tmp_path / "out"
    session.produce(song, desk, out, lead="tune")
    assert {p.name for p in out.iterdir()} == {
        *("a-piece.wav", "a-piece.mp3", "a-piece.png", "a-piece.mid"),
        *("stems", "midi", "credits.txt"),
    }
    assert {p.name for p in (out / "stems").iterdir()} == {"tune.flac", "low.flac"}
    assert {p.name for p in (out / "midi").iterdir()} == {"tune.mid", "low.mid"}
    assert (out / "credits.txt").read_text().startswith("Salamander Grand Piano by Alexander Holm")
    audio, rate = soundfile.read(out / "a-piece.wav")
    assert rate == RATE
    assert 8 < len(audio) / rate < 9
    said = capsys.readouterr().out
    assert "[ok  ] loudness: -18" in said
    assert "2 to play" in said


def test_a_part_handed_over_is_the_one_that_was_kept(studio):
    song, desk = piece()
    desk.channels["tune"].sends = {"echo": -6}
    desk.returns = {"echo": [fx.echo()]}
    desk.ducks = {"low": Duck("tune")}
    takes = engine.render(song, say=lambda _: None)
    handed = {}
    alone = mixdown(song, desk, takes, handed.__setitem__)
    whole = mixdown(song, desk, takes)
    assert alone.stems == alone.returns == {}
    assert np.array_equal(alone.master, whole.master)
    kept = whole.stems | {f"return-{name}": audio for name, audio in whole.returns.items()}
    assert set(handed) == set(kept) == {"tune", "low", "return-echo"}
    for name, audio in kept.items():
        assert np.array_equal(handed[name][:, : audio.shape[1]], audio), name


@pytest.mark.parametrize("end", [70_000, 90_000, 99_000])
def test_a_stem_ends_with_its_master_even_before_its_last_note(tmp_path, end):
    audio = np.random.default_rng(1).normal(0, 0.1, (2, 100_000)).astype(np.float32)
    stems = session.Stems(tmp_path / "stems", sure=90_000)
    stems.take("part", audio)
    stems.close(end)
    written, rate = soundfile.read(tmp_path / "stems" / "part.flac")
    assert rate == RATE
    assert np.allclose(written, audio[:, :end].T / 2, atol=2 / 32768)


def test_the_mp3_stays_under_the_ceiling_of_its_master(tmp_path):
    hiss = np.random.default_rng(1).normal(0, 1, (2, 5 * RATE))
    master = tmp_path / "hot.wav"
    soundfile.write(master, limiter(np.tanh(4 * hiss), RATE, -1.1).T, RATE, subtype="PCM_24")
    plain = tmp_path / "plain.mp3"
    subprocess.run(["ffmpeg", "-v", "error", "-i", master, "-b:a", "320k", plain], check=True)
    assert files.levels(plain)["peak"] > -1
    assert -1.5 < files.levels(session.export_mp3(master, "Hot", -1))["peak"] <= -1


def test_only_the_part_that_changed_is_played_again(studio):
    song, _ = piece()
    said = []
    first = engine.render(song, said.append)
    song.tracks["low"].note(12, "G2", 1)
    again = engine.render(song, said.append)
    assert [line for line in said if "kept" in line] == [
        "[render] 0 takes kept, 2 to play",
        "[render] 1 takes kept, 1 to play",
    ]
    assert np.array_equal(first["tune"], again["tune"])


def test_a_full_cache_lets_go_of_the_old_takes_and_not_of_this_piece(studio, monkeypatch):
    song, _ = piece()
    engine.render(song, say=lambda _: None)
    monkeypatch.setattr(engine, "CACHE_BYTES", 1)
    song.tracks["low"].note(12, "G2", 1)
    takes = engine.render(song, say=lambda _: None)
    assert set(engine.CACHE.glob("*.wav")) == set(takes.paths.values())
    assert all(np.abs(takes[name]).max() > 0.1 for name in takes)


def test_a_silent_take_is_refused_and_never_kept(studio):
    song, _ = piece()
    engine.render(song, say=lambda _: None)
    learnt = json.loads(engine.CATALOGUE.read_text())
    assert [facts["octave"] for facts in learnt.values()] == [0]
    song.tracks["tune"].note(15, "E4", 1)
    studio(gain=0)
    with pytest.raises(RenderError, match="track tune: sine is silent"):
        engine.render(song, say=lambda _: None)
    studio()
    assert np.abs(engine.render(song, say=lambda _: None)["tune"]).max() > 0.1


def test_a_note_out_of_reach_is_refused_with_the_range(studio):
    song, _ = piece()
    song.tracks["tune"].note(0, "C7", 1)
    with pytest.raises(RenderError, match=r"cannot play C7 \(96\), only C2-C6 \(36-84\)"):
        engine.render(song, say=lambda _: None)


def test_players_that_are_not_there_say_how_to_install_them(studio):
    engine.SFIZZ.unlink()
    song, _ = piece()
    with pytest.raises(RenderError, match="run `levare setup`"):
        engine.render(song, say=lambda _: None)
