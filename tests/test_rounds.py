"""Music that goes round: what is played, where it jumps back and what nobody hears there."""

import numpy as np
import pytest
import soundfile

from levare import fx, session
from levare.engine import RATE, Sfz
from levare.errors import LevareError
from levare.mix import Channel, Desk, Master
from levare.rounds import RINGS, Seam, rounded, seam
from levare.score import Song

LONG = round(16 / 2 * RATE)  # samples of a turn: four bars at 120


def piece():
    """Two bars of introduction, four that go round and two that end it."""
    song = Song("Una Canción", 120)
    song.form(("in", 2), ("a", 2), ("b", 2), ("out", 2))
    song.track("tune", Sfz("sine")).line(
        0, "C4:4 | G4:4 | C4:1 E4:1! G4:2 | A4:4 | F4:2 D4:2? | C4:4 | B3:4 | C4:4"
    )
    low = song.track("low", Sfz("sine"))
    low.line(0, "C2:4 | G2:4 | C2:4 | F2:4 | G2:4 | C2:2 G2:2 | G2:4 | C2:4")
    desk = Desk(
        {"tune": Channel(-4), "low": Channel(-8)},
        scenes={"in": -6, "a": -3, "out": -9},
        master=Master(lufs=-18, genre="folk", fade=(28, 32)),
    )
    return song, desk


def turning(loop=("a", "b")):
    return rounded(*piece(), loop)


def test_what_is_after_the_loop_goes_and_its_first_bars_come_again():
    song, desk = turning()
    assert [name for name, _ in song.sections] == ["in", "a", "b"]
    assert (song.first, song.end) == (8, 24)
    assert set(desk.scenes) == {"in", "a"}
    assert desk.master.fade is None
    assert song.seconds(song.first + song.more) - song.seconds(song.first) >= RINGS
    tune = song.tracks["tune"]
    assert max(note.start for note in tune.notes) < 24
    struck = [(at, m.note) for at, m in song.events(tune) if m.type == "note_on"]
    first = [(at + 8, key) for at, key in struck if 4 <= at < 4 + song.more / 2]
    assert first == [(at, key) for at, key in struck if at >= 12]


def test_a_short_loop_is_played_twice_at_most():
    song, _ = turning("a")
    assert (song.first, song.end, song.more) == (8, 16, 8)


def test_the_second_turn_is_at_the_tempo_of_the_first():
    song, desk = piece()
    song.tempo = [(10, 60), (14, 120), (26, 40)]
    turn, _ = rounded(song, desk, ("a", "b"))
    for beat in (0, 1, 3, 5, 6):
        after = turn.seconds(24 + beat) - turn.seconds(24)
        assert after == pytest.approx(turn.seconds(8 + beat) - turn.seconds(8))


def test_a_foot_and_a_wheel_are_where_they_were_when_it_began():
    song, desk = piece()
    tune = song.tracks["tune"]
    tune.control(1, (0, 30)).control(1, (20, 90)).bend((0, 0), (4, 2)).bend((18, 0), (19, -1))
    turn, _ = rounded(song, desk, ("a", "b"))
    at = turn.seconds(24)
    said = turn.events(turn.tracks["tune"])
    assert [m.value for s, m in said if s == at and m.type == "control_change"] == [30]
    assert [m.pitch for s, m in said if s == at and m.type == "pitchwheel"] == [8191]


def test_a_curve_comes_back_with_the_loop():
    song, _ = turning()
    way = song.along([(0, 0.0), (8, 10.0), (12, 20.0), (24, 50.0)])
    beats, values = zip(*way, strict=True)
    assert list(beats) == sorted(beats)
    for beat in (0, 2, 4, 10):
        assert np.interp(24 + beat, beats, values) == pytest.approx(
            np.interp(8 + beat, beats, values)
        )
    assert np.interp(23.9, beats, values) == pytest.approx(49.75)
    assert song.repeated((4, 9, 23)) == [4, 9, 23, 25]
    plain = Song("t", 120)
    assert plain.along([(0, 1.0)]) == [(0, 1.0)]
    assert plain.repeated((1, 2)) == (1, 2)


def test_a_filter_opens_again_when_the_loop_does():
    song, _ = turning()
    noise = np.random.default_rng(1).normal(size=(2, round(song.seconds(song.stops) * RATE)))
    some = noise.astype(np.float32) * 0.1
    some[:, 12 * RATE :] = some[:, 4 * RATE : 4 * RATE + some.shape[1] - 12 * RATE]
    for effect in (
        fx.sweep((8, 200), (16, 8000), (24, 300)),
        fx.swell((8, -20), (16, 0), (24, -9)),
    ):
        out = effect(some, song)
        early, late = out[:, 5 * RATE : 7 * RATE], out[:, 13 * RATE : 15 * RATE]
        assert np.abs(late - early).max() < 0.02 * np.abs(early).max()


def test_what_cannot_go_round_is_said():
    song, desk = piece()
    with pytest.raises(LevareError, match="no section called c"):
        rounded(song, desk, "c")
    with pytest.raises(LevareError, match="follow each other"):
        rounded(song, desk, ("in", "b"))
    song.sections = []
    with pytest.raises(LevareError, match="a loop goes by sections"):
        rounded(song, desk, "a")


def test_a_turn_goes_on_in_its_own_beginning():
    """A tone that never stops, with another under it only the first time: neither the jump nor the
    turn alone have a step where they are joined."""
    song, _ = turning()
    t = np.arange(round(song.seconds(song.stops) * RATE)) / RATE
    wave = 0.3 * np.sin(2 * np.pi * 110.3 * t) + 0.2 * np.sin(2 * np.pi * 57 * t) * (t < 5)
    made = np.stack([wave, wave]).astype(np.float32)
    join = seam(song, made)
    assert join.stop - join.start == LONG
    assert abs(join.louder) < 0.1
    sewn = join.sew(made)
    turn = join.turn(sewn)
    assert turn.shape[1] == LONG
    assert np.array_equal(sewn[:, join.stop : join.stop + 999], sewn[:, join.start :][:, :999])
    most = np.abs(np.diff(made)).max() * 1.05
    ever = np.concatenate([sewn[:, : join.stop], sewn[:, join.start : join.stop]], 1)
    for audio in (ever, np.concatenate([turn, turn], 1)):
        assert np.abs(np.diff(audio)).max() < most


def test_a_render_that_ended_before_the_jump_is_silence_there():
    join = Seam(start=1000 * 48, stop=2000 * 48, first=1500 * 48, fold=4800, louder=0, apart=0)
    sewn = join.sew(np.ones((2, 1200 * 48), np.int16))
    assert sewn.dtype == np.int16
    assert join.turn(sewn).shape[1] == 1000 * 48


def test_a_piece_that_goes_round_comes_out_with_its_turn(studio, tmp_path, capsys):
    song, desk = piece()
    out = tmp_path / "out"
    assert session.produce(song, desk, out, loop=("a", "b"))
    said = capsys.readouterr().out
    assert "[ok  ] seam: the turns differ by" in said
    assert "ending" not in said
    assert "go back to" in said
    turn, _ = soundfile.read(out / "una-cancion-loop.wav")
    packed, _ = soundfile.read(out / "una-cancion-loop.ogg")
    assert len(turn) == len(packed) == LONG
    whole, stem = (soundfile.info(out / name) for name in ("una-cancion.wav", "stems/tune.flac"))
    assert whole.frames == stem.frames
    # What was written still has its end.
    assert song.sections[-1] == ("out", 24)
    assert len(song.tracks["low"].notes) == 9


def test_a_film_does_not_go_round(studio, tmp_path):
    with pytest.raises(LevareError, match="a film ends"):
        session.produce(*piece(), tmp_path, film=object(), loop="a")  # type: ignore[arg-type]
