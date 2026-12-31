"""A piece from its score to its files, with a player that needs no sounds."""

import json
import os
import subprocess
from dataclasses import replace
from functools import partial
from types import SimpleNamespace

import numpy as np
import pytest
import soundfile

from levare import breath, ear, engine, files, fx, held, session, sounds
from levare.dsp import each
from levare.dynamics import limiter
from levare.engine import RATE, RenderError, Sfz
from levare.errors import LevareError
from levare.mix import Channel, Desk, Duck, Master, mixdown
from levare.score import Song
from levare.tape import Tape, between, wound


# It takes the arguments of sfizz_render and plays each note as a sine.
def piece():
    song = Song("A Piece", 120)
    song.form(("one", 2), ("two", 2))
    song.track("tune", Sfz("sine")).line(0, "C4:1 E4:1! G4:2 | A4:4 | F4:2 D4:2? | C4:4")
    song.track("low", Sfz("sine")).line(0, "C2:4 | F2:4 | G2:4 | C2:4")
    desk = Desk({"tune": Channel(-4), "low": Channel(-8)}, master=Master(lufs=-18, genre="folk"))
    return song, desk


def test_what_a_codec_throws_up_is_turned_down_where_it_is():
    t = np.arange(2 * RATE) / RATE
    audio = np.tile(0.5 * np.sin(2 * np.pi * 440 * t), (2, 1)).astype(np.float32)
    heard = np.pad(audio, ((0, 0), (0, 700)))
    heard[:, RATE : RATE + 200] *= 2
    done = limiter(audio, RATE, -3, 20, 80, heard)
    assert done.shape == audio.shape
    assert np.abs(done[:, RATE : RATE + 200]).max() < 0.37
    assert np.abs(done[:, : RATE // 2] - audio[:, : RATE // 2]).max() < 1e-6


def test_each_section_comes_out_as_loud_as_its_arc_says(studio):
    for wishes in ({}, {"tune": 8, "low": 6}):
        song, desk = piece()
        song.sections = [("one", 0), ("two", 8)]
        for name, wish in wishes.items():
            desk.channels[name].heard = wish
        # What is written says the contrary: the end is struck harder.
        for note in song.tracks["tune"].notes:
            note.velocity = 60 if note.start < 8 else 120
        desk.arc = {"one": 0, "two": (-11, -7)}
        done = mixdown(song, desk, engine.render(song, lambda _: None))
        one, two = (level for _, level in ear.compare_sections(done.master, song))
        assert two - one == pytest.approx(-9, abs=0.6)


def test_an_arc_names_every_section_and_goes_alone(studio):
    song, desk = piece()
    takes = engine.render(song, lambda _: None)
    for arc, scenes in (({"one": 0}, {}), ({"one": 0, "two": -3}, {"one": -1})):
        desk.arc, desk.scenes = arc, scenes
        with pytest.raises(ValueError, match="names every section"):
            mixdown(song, desk, takes)


def test_a_note_longer_than_its_recording_goes_round_it_or_is_told(studio, monkeypatch, tmp_path):
    song, _ = piece()
    song.track("horn", Sfz("sine")).line(0, "C4:16")
    known = {"keys": [48, 60, 72], "still": [True, True, False], "lasts": [3.0, 5.0, 4.0]}
    monkeypatch.setattr(engine, "facts", lambda _: known | {"octave": 0, "attack": 0})
    assert [engine.outlasting(song, track) for track in song.tracks.values()] == [
        *({}, {}, {60: (pytest.approx(7.6), 4.5)}),
    ]
    monkeypatch.setattr(held, "endless", lambda *_: None)
    (found,) = session._too_long(song)
    assert found.said.startswith("horn holds C4 for 7.6 s, and its recording is good for 4.5")
    monkeypatch.setattr(held, "endless", lambda *_: tmp_path / "made.sfz")
    assert session._too_long(song) == []


def test_a_curve_that_nobody_hears_is_told(studio):
    song, _ = piece()
    song.tracks["tune"].control(11, (0, 20), (4, 100)).control(7, (0, 100))
    song.track("set", Sfz("sine", controls=((100, 64), (7, 90))))
    first, second = session._unanswered(song)
    assert first.said.startswith("tune: sine does nothing with CC 11: `levare show`")
    assert "fx.swell" in first.said
    assert second.said.startswith("set: sine does nothing with CC 100")
    assert "fx.swell" not in second.said


def test_a_part_that_left_takes_its_files_with_it(studio, tmp_path):
    song, desk = piece()
    session.produce(song, desk, tmp_path / "out")
    song.tracks.pop("low")
    session.produce(song, desk, tmp_path / "out")
    left = {path.name for path in (tmp_path / "out").rglob("*") if path.stem in ("low", "tune")}
    assert left == {"tune.flac", "tune.mid"}


def test_a_part_left_with_nothing_to_play_is_told_and_goes(studio, tmp_path, capsys):
    song, desk = piece()
    song.tracks["low"].notes.clear()
    assert session.produce(song, desk, tmp_path / "out", stems=False)
    said = capsys.readouterr().out
    assert "[warn] notes: low left with nothing to play, and out of the piece" in said
    assert "low" in song.tracks  # what the person wrote is as it was
    song.tracks["tune"].notes.clear()
    with pytest.raises(LevareError, match="A Piece has no notes"):
        session.produce(song, desk, tmp_path / "out")


def test_a_library_that_was_left_behind_is_told_with_what_renews_it(studio, tmp_path, monkeypatch):
    song, _ = piece()
    mark = session.HOME / "salamander" / ".sha256"
    monkeypatch.setattr(sounds, "HOME", session.HOME)
    lock = json.loads(sounds.LOCK.read_text())
    for hash_, told, listed in ((None, 0, "no"), (lock["salamander"], 0, "here"), ("0", 1, "old")):
        if hash_:
            mark.write_text(hash_)
        said = [found.said for found in session._stale(song)]
        assert len(said) == told
        assert all(one.endswith("a newer salamander: `levare setup salamander`") for one in said)
        assert [listed, "salamander"] in [line.split()[:2] for line in sounds.listing()]


def test_a_piece_comes_out_whole(studio, tmp_path, capsys):
    song, desk = piece()
    out = tmp_path / "out"
    session.produce(song, desk, out, lead="tune")
    assert {p.name for p in out.iterdir()} == {
        *("a-piece.wav", "a-piece.mp3", "a-piece.png", "a-piece.mid"),
        *("stems", "midi", "credits.txt", "report.txt", "mix.json"),
    }
    assert {p.name for p in (out / "stems").iterdir()} == {"tune.flac", "low.flac", "whose.json"}
    assert {p.name for p in (out / "midi").iterdir()} == {"tune.mid", "low.mid"}
    assert (out / "credits.txt").read_text().startswith("Salamander Grand Piano by Alexander Holm")
    audio, rate = soundfile.read(out / "a-piece.wav")
    assert rate == RATE
    assert 8 < len(audio) / rate < 9
    said = capsys.readouterr().out
    assert (out / "report.txt").read_text() == said
    assert "[ok  ] loudness: -18" in said
    assert "2 to play" in said


def test_the_noise_of_an_effect_goes_on_from_one_part_to_the_next(studio):
    song, desk = piece()
    luck, calls = np.random.default_rng(1), []

    def hiss(audio, _):
        calls.append(audio.shape)
        return luck.normal(size=audio.shape)

    desk.channels = {"tune": Channel(-8, fx=[hiss]), "low": Channel(-8, fx=[fx.low_cut(60), hiss])}
    desk.channels["tune"].sends = {"air": 0}
    desk.returns = {"air": [hiss]}
    takes = engine.render(song, say=lambda _: None)
    made = mixdown(song, desk, takes, lambda _, audio: wound(audio)).taken
    assert len(calls) == 3
    assert np.abs(np.corrcoef([made[name][0, :] for name in made]) - np.eye(3)).max() < 0.02


def test_a_part_handed_over_is_the_one_that_was_kept(studio):
    song, desk = piece()
    desk.channels["tune"].sends = {"echo": -6}
    desk.returns = {"echo": [fx.echo()]}
    desk.ducks = {"low": Duck("tune")}
    takes = engine.render(song, say=lambda _: None)
    alone = mixdown(song, desk, takes, lambda _, audio: wound(audio))
    whole = mixdown(song, desk, takes)
    assert alone.stems == alone.returns == {}
    assert np.array_equal(alone.master, whole.master)
    kept = whole.stems | {f"return-{name}": audio for name, audio in whole.returns.items()}
    assert set(alone.taken) == set(kept) == {"tune", "low", "return-echo"}
    for name, audio in kept.items():
        assert np.array_equal(alone.taken[name][:, : audio.shape[1]], audio), name


@pytest.mark.parametrize("end", [70_000, 90_000, 99_000])
def test_a_stem_ends_with_its_master_and_leaves_room_over_it(tmp_path, monkeypatch, end):
    audio = np.random.default_rng(1).normal(0, 0.1, (2, 100_000)).astype(np.float32)
    monkeypatch.setattr(engine, "CACHE", tmp_path)
    tape = Tape(audio.shape, np.int16)
    each(audio, partial(session._halved, tape))
    files.save(tmp_path / "part.flac", between(tape, 0, end))
    written, rate = soundfile.read(tmp_path / "part.flac")
    assert rate == RATE
    assert np.allclose(written, audio[:, :end].T / 2, atol=2 / 32768)


def test_the_mp3_stays_under_the_ceiling_of_its_master(tmp_path):
    hiss = np.random.default_rng(1).normal(0, 1, (2, 5 * RATE))
    master = tmp_path / "hot.wav"
    soundfile.write(master, limiter(np.tanh(4 * hiss), RATE, -1.1).T, RATE, subtype="PCM_24")
    plain = tmp_path / "plain.mp3"
    subprocess.run(["ffmpeg", "-v", "error", "-i", master, "-b:a", "320k", plain], check=True)
    assert files.levels(plain)["peak"] > -1
    softer, made = session.export_mp3(master, "Hot", -1), tmp_path / "hot.mp3"
    assert -1.5 < files.levels(made)["peak"] <= -1
    # Each turn begins before the one that asks for it ends, and it is as if it had waited.
    gain = 0.0
    while (over := files.levels(plain)["peak"] + 1) > 0:
        gain -= over + 0.05
        command = ["ffmpeg", "-v", "error", "-y", "-i", master, "-af", f"volume={gain:.2f}dB"]
        subprocess.run([*command, "-metadata", "title=Hot", "-b:a", "320k", plain], check=True)
    assert made.read_bytes() == plain.read_bytes()
    assert softer == pytest.approx(gain)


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
    for take in engine.CACHE.glob("*.wav"):
        os.utime(take, (0, 0))
    song.tracks["low"].note(12, "G2", 1)
    # One that another piece took away between the look and the reading.
    (engine.CACHE / "gone.wav").symlink_to("nowhere")
    takes = engine.render(song, say=lambda _: None)
    left = set(engine.CACHE.glob("*.wav")) - {engine.CACHE / "gone.wav"}
    assert left == set(takes.paths.values())
    assert all(np.abs(takes[name]).max() > 0.1 for name in takes)


def test_a_disk_with_little_room_keeps_fewer_takes(studio, monkeypatch):
    song, _ = piece()
    engine.render(song, say=lambda _: None)
    old = set(engine.CACHE.glob("*.wav"))
    for take in old:
        os.utime(take, (0, 0))
    room = SimpleNamespace(free=0)
    monkeypatch.setattr(engine.shutil, "disk_usage", lambda _: room)
    room.free = 1 << 40
    engine._prune(set())
    assert all(take.exists() for take in old)
    room.free = 0
    engine._prune(set())
    assert not all(take.exists() for take in old)


def test_a_take_that_another_piece_has_just_asked_for_stays(studio, monkeypatch):
    song, _ = piece()
    theirs = set(engine.render(song, say=lambda _: None).paths.values())
    monkeypatch.setattr(engine, "CACHE_BYTES", 1)
    for track in song.tracks.values():
        track.note(12, "G2", 1)
    ours = set(engine.render(song, say=lambda _: None).paths.values())
    assert not theirs & ours
    assert all(take.exists() for take in theirs)


def test_a_note_that_needs_another_keyswitch_says_which(studio):
    (engine.SOUNDS / "salamander" / "sine.sfz").write_text(
        "<global> sw_lokey=24 sw_hikey=25 sw_default=24\n"
        "<group> sw_last=24 sw_label=Short <region> sample=a.wav lokey=60 hikey=64\n"
        "<group> sw_last=25 sw_label=Long <region> sample=a.wav lokey=60 hikey=72\n"
    )
    song = Song("t", 120)
    song.track("tune", engine.Sfz("sine")).note(0, "C5", 1)
    with pytest.raises(RenderError, match=r"only C4-E4 \(60-64\); with switch=25 it plays Long"):
        engine.render(song, say=lambda _: None, raw=True)
    song.track("tune", engine.Sfz("sine", switch=25)).note(0, "C5", 1)
    assert engine.render(song, say=lambda _: None, raw=True)["tune"].any()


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


@pytest.mark.parametrize(
    ("desk", "said"),
    [
        (Desk({"a": Channel(sends={"hal": -9})}, returns={"hall": []}), r"returns: hal\. .*'hall'"),
        (Desk({"a": Channel(6), "b": Channel(9)}), r"every level is over .*`Channel\(heard=8\)`"),
        (Desk({"a": Channel(bus="band")}), r"no such buses: band\. There are \[\]"),
        (Desk({"a": Channel()}, ducks={"a": Duck("kik")}), r"channels: kik\. There are \['a'\]"),
        (
            Desk({"a": Channel()}, scenes={"end": -3}),
            r"sections: end\. There are \['all'\]",
        ),
        (Desk({"a": Channel()}, master=Master(genre="polka")), "no such genre: 'polka'"),
        (Desk({"a": Channel()}, master=Master(like="none.mp3")), "none.mp3"),
    ],
)
def test_a_desk_that_does_not_fit_is_told_before_anybody_plays(desk: Desk, said: str) -> None:
    song = Song("desk", 120)
    song.track("a", engine.Sfz("x")).note(0, 60, 1)
    song.form(("all", 1))
    with pytest.raises(LevareError, match=said):
        session.fitted(song, desk)


def test_a_part_that_nobody_plays_pushes_nobody_down() -> None:
    song = Song("desk", 120)
    song.track("a", engine.Sfz("x")).note(0, 60, 1)
    desk = Desk({"a": Channel(), "kick": Channel()}, ducks={"a": Duck("kick")})
    assert session.fitted(song, desk) == Desk({"a": Channel()})


def test_a_guitar_that_holds_as_still_as_a_key_is_told() -> None:
    song = Song("still", 120)
    lead = song.track("lead", Sfz("x")).line(0, "E4:2 G4:2 A4:2 B4:2 | " * 2 + "E4:.5 G4:.5", 90)
    song.track("chords", Sfz("x")).strums(0, [["E2", "B2"]] * 4, "D...", 90)
    clean = Desk({name: Channel(fx=[fx.low_cut(90), fx.saturate(4)]) for name in song.tracks})
    loud = partial(Channel, fx=[fx.low_cut(90), fx.crunch(28)])
    desk = Desk({name: loud() for name in song.tracks})
    both = ("lead", "chords")
    assert session._stiff(song, clean, both) == []
    (told,) = session._stiff(song, desk, both)
    assert told.said.startswith("8 long notes of lead hold")
    lead.scoop(0, 2, by=-2)
    assert session._stiff(song, desk, both)[0].said.startswith("6 long")
    breath.breathe(song, "lead", shakes=0.9)
    assert session._stiff(song, desk, both) == []


def test_two_sections_do_not_share_a_name() -> None:
    song = Song("form", 120)
    assert [*range(song.form(("a", 2), ("b", 1))["b"])] == [*range(8)]
    with pytest.raises(ValueError, match="two sections are called 'a'"):
        Song("form", 120).form(("a", 2), ("a", 1))


def test_a_song_with_no_form_ends_with_its_last_note():
    song = Song("t", 120)
    session._closed(song)
    assert song.end == 0
    song.track("a", None).note(0, 60, 2).note(4, 62, 3)
    session._closed(song)
    assert song.end == 7
    assert song.spans() == [(0, 3.5)]
    song.end = 16
    session._closed(song)
    assert song.end == 16


def test_a_second_run_says_what_is_new_and_the_report_has_it_all(
    studio, tmp_path, capsys, monkeypatch
):
    song, desk = piece()
    out = tmp_path / "out"

    def said() -> str:
        session.produce(song, desk, out, lead="tune", stems=False)
        return capsys.readouterr().out

    first = said()
    assert first == (out / "report.txt").read_text()
    second = said()
    assert "[ok  ] still: " in second
    assert f"[news] the rest is as before, in {out / 'report.txt'}" in second
    assert len(second) < len(first)
    assert "[ok  ] loudness: -18" in (out / "report.txt").read_text()
    monkeypatch.setattr(session, "WHOLE", True)
    assert "[news]" not in said()
    monkeypatch.setattr(session, "WHOLE", False)
    long_ago = (out / "report.txt").stat().st_mtime - 9 * 3600
    os.utime(out / "report.txt", (long_ago, long_ago))
    assert "[news]" not in said()  # who comes back does not remember


def test_a_run_that_holds_says_what_moved(studio, tmp_path, capsys, monkeypatch):
    song, desk = piece()
    out = tmp_path / "out"
    monkeypatch.setattr(session, "HOLD", True)
    with pytest.raises(LevareError, match="nothing to hold in"):
        session.produce(song, desk, out)
    monkeypatch.setattr(session, "HOLD", False)
    session.produce(song, desk, out)
    first = (out / "a-piece.wav").read_bytes()
    capsys.readouterr()
    monkeypatch.setattr(session, "HOLD", True)
    for _ in range(2):  # and the second time too, though it is no news
        session.produce(*piece(), out)
        said = capsys.readouterr().out
        assert "hold: 2 parts stand where they were. All of it sounds as it did" in said
    assert (out / "a-piece.wav").read_bytes() == first
    # What somebody likes stays in its folder, and each try begins from it in another one.
    monkeypatch.setattr(session, "HOLD", out)
    session.produce(*piece(), tmp_path / "try")
    assert "All of it sounds as it did" in capsys.readouterr().out
    assert (tmp_path / "try" / "a-piece.wav").read_bytes() == first


def test_a_piece_of_a_given_length_says_where_its_notes_end():
    song, desk = piece()
    assert session._lasts(song, desk) == []
    ends = song.seconds(song.end)
    tight = replace(desk, master=replace(desk.master, length=ends))
    (said,) = session._lasts(song, tight)
    assert said.said.endswith(f"and the form ends at {ends:.1f}")
    loose = replace(desk, master=replace(desk.master, length=ends * 1.25))
    (said,) = session._lasts(song, loose)
    assert said.said.endswith(f"`fit(song, {ends * 1.25:g})`, of `levare.alter`, ends them with it")
    cut = ear.Finding("warn", "ending", "gone 0.8 s after it was last full: cut short. Or fade")
    assert "`length` lets go of it there" in session._let_go(cut).said
