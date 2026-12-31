"""What people do to a line: how they lean on it, join it, slow it and swell it."""

import itertools

import numpy as np
import pytest

from levare import fx
from levare.breath import bow, breathe, phrases, swinging
from levare.engine import RATE
from levare.errors import LevareError
from levare.score import VOLUME, Song

LINE = "A4:1 C5:.5 D5:.5 E5:2 | -:1 D5:.5 C5:.5 B4:1 A4:1 | A4:.5 A4:.5 E5:.5 A5:.5 E5:2"


def played(style: str = "song", much: float = 1.0, shakes: bool = False, text: str = LINE) -> Song:
    song = Song("t", 120, "A minor")
    song.track("lead", None).line(0, text, 80)
    breathe(song, "lead", style=style, much=much, shakes=shakes)
    return song


def test_nothing_is_as_written():
    flat = Song("t", 120).track("lead", None).line(0, LINE, 80)
    for style in ("song", "jazz"):
        assert played(style, 0).tracks["lead"].notes == flat.notes


def test_a_player_leans_on_the_high_notes_and_lets_the_low_ones_go():
    for style in ("song", "jazz"):
        notes = played(style).tracks["lead"].notes
        hard = {n.pitch: n.velocity for n in notes}
        assert hard[81] > 85 > 75 >= hard[69]


def test_much_is_how_far_they_go():
    def spread(much: float) -> int:
        hard = [n.velocity for n in played(much=much).tracks["lead"].notes]
        return max(hard) - min(hard)

    assert 0 == spread(0) < spread(0.5) < spread(1) < spread(2)


def test_an_accent_is_still_one_and_the_loudest_note_fits():
    song = Song("t", 120)
    song.track("lead", None).line(0, "C4:1 E4:1! G4:1 E4:1 C5:1", 112)
    breathe(song, "lead", much=2)
    hard = [n.velocity for n in song.tracks["lead"].notes]
    assert hard[1] > hard[3]
    assert max(hard) <= 127
    assert len(set(hard)) > 2


def test_a_chord_moves_as_one():
    song = Song("t", 120)
    song.track("keys", None).line(0, "C4+E4+G4:1 D4+F4+A4:1 C4+E4+C5:2", 80)
    breathe(song, "keys")
    hard = [n.velocity for n in song.tracks["keys"].notes]
    assert len(set(hard[:3])) == len(set(hard[3:6])) == len(set(hard[6:])) == 1
    assert hard[0] != hard[6]


def test_phrases_end_at_rests_and_long_notes():
    starts = np.array([0, 1, 1.5, 2, 5, 5.5, 6, 6.5, 8, 8.5, 9])
    lengths = np.array([1, 0.5, 0.5, 2, 0.5, 0.5, 0.5, 1.5, 0.5, 0.5, 1])
    pitches = np.array([60, 62, 64, 65, 64, 62, 60, 55, 67, 65, 64])
    assert phrases(starts, lengths, pitches).tolist() == [0] * 4 + [1] * 4 + [2] * 3


def test_the_same_note_again_is_let_go_and_phrases_leave_room_for_air():
    song = Song("t", 120)
    song.track("lead", None).line(0, "A4:.5 A4:.5 B4:.5 G4:2.5 | C5:.5 D5:.5 E5:3", 80, gate=1)
    breathe(song, "lead")
    long = [n.length for n in song.tracks["lead"].notes]
    assert long[0] < long[1] == 0.5
    assert long[3] == pytest.approx(2.5 - 0.24)  # an eighth of a second, at 120


def test_a_long_note_again_is_let_go_no_longer_than_a_short_one():
    song = Song("t", 60)
    song.track("lead", None).line(0, "A4:4 A4:4 A4:.5 A4:.5 B4:1", 80, gate=1)
    breathe(song, "lead")
    first, _, short, *_ = (n.length for n in song.tracks["lead"].notes)
    assert first == pytest.approx(4 - 0.12)
    assert short == pytest.approx(0.5 * 0.87)


def test_jazz_is_late_on_the_beat_and_not_off_it():
    notes = played("jazz").tracks["lead"].notes
    assert notes[0].shift == pytest.approx(26)
    assert next(n for n in notes if n.start == 1.5).shift == 0
    assert swinging(120) == pytest.approx(1.57)
    assert 1 < swinging(250) < 1.4


def test_long_notes_shake_after_a_while_and_stop():
    bends = played(shakes=True).tracks["lead"].bends
    assert not any(beat < 2.3 for beat, _ in bends)
    assert 0.35 < max(by for beat, by in bends if beat < 4) < 0.45
    after = [by for beat, by in bends if 4 <= beat < 5]
    assert after in ([], [0.0])
    assert bends[-1][1] == 0


def test_a_note_that_is_bent_into_shakes_once_it_is_there():
    song = Song("bent", 60)
    track = song.track("lead", None).line(0, "E4:2 G4:2 A4:2", 90)
    track.scoop(0, by=-2, over=0.3).bend((4.5, 0), (5, -2), (5.9, -2), (5.95, 0))
    drawn = set(track.bends)
    breathe(song, "lead", shakes=True)
    shaken = [beat for beat, _ in set(track.bends) - drawn]
    assert min(shaken) > 0.4  # after it has arrived
    assert any(beat < 2 for beat in shaken)
    assert any(2 < beat < 4 for beat in shaken)


def test_what_is_not_there():
    song = played()
    with pytest.raises(LevareError, match="no track called lute: there are lead"):
        breathe(song, "lute")
    with pytest.raises(LevareError, match="no style called tango: there are song, jazz"):
        breathe(song, "lead", style="tango")


def test_the_clock_is_the_one_of_the_tempo_as_it_is_now():
    """It is worked out once and kept, and a song may be written on after it was asked for."""
    song = Song("", 120)
    assert song.seconds(8) == 4
    song.tempo.append((4, 60))
    assert song.seconds(8) == 6
    assert song.beat(6) == 8
    song.tempo[0] = (4, 240)
    assert song.seconds(8) == 3
    song.bpm = 60
    assert song.seconds(8) == 5


def test_a_ritard_slows_more_and_more_and_then_the_tempo_is_back():
    song = Song("t", 120)
    song.ritard(8, 16, 0.5)
    paces = [song.pace(beat) for beat in range(17)]
    assert paces[:8] == [120] * 8
    assert all(a > b for a, b in itertools.pairwise(paces[8:16]))
    assert paces[8] - paces[9] < paces[14] - paces[15]
    assert 55 < song.pace(15.9) < 70
    assert paces[16] == 120


def test_a_hold_and_a_sway_fit_with_the_tempo_that_was_there():
    song = Song("t", 120, tempo=[(4, 60)])
    song.hold(3, 1, 3)
    assert song.seconds(3) == pytest.approx(1.5)
    assert song.seconds(4) == pytest.approx(3)
    assert song.seconds(5) == pytest.approx(4)
    song = Song("t", 120, tempo=[(16, 90)])
    whole = song.seconds(32)
    song.sway(0, 32, 16, 0.08)
    assert song.pace(0) < song.pace(8) > song.pace(15)
    assert song.pace(16) < 90 < song.pace(24)
    assert song.seconds(32) == pytest.approx(whole, rel=0.005)


def test_a_swell_grows_and_the_highs_grow_more():
    song = Song("t", 60)
    at = np.arange(4 * RATE) / RATE
    for hz, grown in ((200, 12), (9000, 13.8)):
        wave = np.tile(0.1 * np.sin(2 * np.pi * hz * at), (2, 1)).astype(np.float32)
        out = fx.swell((1, 0), (3, 12))(wave, song)
        first, last = out[0, : RATE // 2].std(), out[0, -RATE // 2 :].std()
        assert 20 * np.log10(last / first) == pytest.approx(grown, abs=0.5)
        assert first == pytest.approx(wave[0].std(), rel=0.02)


def bowed(text: str, **how: object) -> list[tuple[float, float]]:
    """The volume that a bow writes on a line at 60, where a beat is a second."""
    song = Song("t", 60)
    song.track("lead", None).line(0, text, 80, gate=1)
    bow(song, "lead", **how)
    return [(at, 40 * np.log10(v / 100)) for at, number, v in song.tracks["lead"].controls]


def test_the_first_note_of_a_phrase_grows_and_the_last_dies():
    moves = bowed("C4:2 D4:1 E4:2 -:3 G4:2 A4:2")
    times, levels = map(np.array, zip(*moves, strict=True))
    level = lambda at: levels[np.abs(times - at).argmin()]  # noqa: E731
    assert level(0) == pytest.approx(-5.5)
    assert level(0.4) == pytest.approx(-2.5)
    assert level(1.5) == level(2.5) == 0
    assert level(3.5) > level(4.5) > level(4.8) > level(5) == pytest.approx(-13)
    assert level(8) == pytest.approx(-5.5)


def test_the_volume_is_back_before_anything_else_sounds():
    moves = bowed("C4:1 -:1 E4:.25 F4:.25 G4:.25", blown=True)
    last = max(moves)
    assert last[0] == pytest.approx(1.98)
    assert last[1] == 0


def test_a_wind_begins_at_once_and_a_short_note_is_left_alone():
    assert min(bowed("C4:2 D4:2", blown=True))[1] == 0
    assert bowed("C4:.25 -:.75 D4:.4 -:.6 E4:.25") == []


def test_how_much_a_bow_moves():
    deep = [min(level for _, level in bowed("C4:3", much=much)) for much in (0, 0.5, 1)]
    assert deep == pytest.approx([0, -6.5, -13])


def test_a_volume_that_somebody_wrote_is_theirs():
    song = Song("t", 60)
    track = song.track("lead", None).line(0, "C4:2 -:1 D4:2", 80, gate=1)
    track.control(VOLUME, (0, 100), (1, 60))
    mine = list(track.controls)
    bow(song, "lead")
    assert [c for c in track.controls if c[0] < 2.5] == mine
    assert len(track.controls) > len(mine)


def test_shakes_may_be_a_little():
    def wide(shakes: bool | float) -> float:
        return max(b for _, b in played(shakes=shakes).tracks["lead"].bends)

    assert wide(0.4) == pytest.approx(0.4 * wide(True))


def test_only_what_was_written_afterwards_breathes():
    def melody():
        song = Song("x", 100)
        song.track("lead", None).line(0, "C4:1 E4:1 G4:1 C5:1 | " * 4, 80)
        return song

    song = melody()
    breathe(song, "lead", only=(8, 16))
    lead, flat = song.tracks["lead"].notes, melody().tracks["lead"].notes
    assert lead[:8] == flat[:8]
    assert [n.velocity for n in lead[8:]] != [n.velocity for n in flat[8:]]
    breathe(song, "lead", only=(40, 50))  # nobody plays there
