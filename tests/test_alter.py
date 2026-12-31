"""A finished score, shorter, longer or in another key, and the rest of it as it was."""

from dataclasses import replace

import pytest

from levare import alter, engine, page
from levare.engine import Sfz, Surge
from levare.errors import LevareError
from levare.mix import Channel, Desk
from levare.score import PEDAL, VOLUME, Song


def piece():
    song = Song("t", 120, "C minor")
    song.form(("verse", 2), ("solo", 4), ("bridge", 2))
    tune = song.track("tune", Surge("Lead"))
    for bar in range(8):
        tune.note(4 * bar, 60 + bar, 1, 80 + bar, shift=bar)
    return song


def starts(song):
    return [(note.start, note.pitch) for note in song.tracks["tune"].notes]


def test_a_cut_sews_what_comes_after_to_what_came_before():
    song = piece()
    at = alter.cut(song, 12, 8)
    assert at == {"verse": 0, "solo": 8, "bridge": 16}
    assert song.end == 24
    assert starts(song) == [(0, 60), (4, 61), (8, 62), (12, 65), (16, 66), (20, 67)]
    # Each with the hand that played it.
    assert [(n.velocity, n.shift) for n in song.tracks["tune"].notes][3] == (85, 5)


def test_a_section_that_is_cut_whole_is_gone():
    song = piece()
    assert alter.cut(song, 8, 16) == {"verse": 0, "bridge": 8}
    song = piece()
    assert alter.cut(song, 0, 8) == {"solo": 0, "bridge": 16}


def test_a_cut_leaves_the_foot_the_wheel_and_the_tempo_as_after_it():
    song = piece()
    tune = song.tracks["tune"]
    tune.controls = [(0, PEDAL, 127), (10, PEDAL, 0), (14, PEDAL, 127), (30, PEDAL, 0)]
    tune.bends = [(9, 2.0), (22, 0.0)]
    song.tempo = [(10, 90), (24, 120)]
    song.silences = [(4, 1), (13, 2), (22, 2)]
    alter.cut(song, 12, 8)
    assert sorted(tune.controls) == [
        (0, PEDAL, 127), (10, PEDAL, 0), (12, PEDAL, 127), (22, PEDAL, 0)
    ]  # fmt: skip
    assert sorted(tune.bends) == [(9, 2.0), (14, 0.0)]
    assert sorted(song.tempo) == [(10, 90), (16, 120)]
    assert song.silences == [(4, 1), (14, 2)]


def test_what_rings_over_a_cut_ends_at_the_seam_unless_it_lasted_longer():
    song = piece()
    tune = song.tracks["tune"]
    tune.notes = []
    tune.note(10, 60, 4, 80)
    tune.note(11, 64, 12, 80)
    alter.cut(song, 12, 8)
    assert [(n.start, n.length) for n in tune.notes] == [(10, 2), (11, 4)]


@pytest.mark.parametrize("some", [(0, 3), (0, 0), (28, 8)])
def test_a_cut_takes_whole_bars_of_the_piece(some):
    with pytest.raises(LevareError, match="whole bars"):
        alter.cut(piece(), *some)


def test_room_is_opened_before_a_section():
    song = piece()
    tune = song.tracks["tune"]
    tune.controls = [(20, PEDAL, 127), (28, PEDAL, 0)]
    song.tempo = [(24, 100)]
    at = alter.widen(song, "bridge", ("sax", 2), ("bass", 1))
    assert at == {"verse": 0, "solo": 8, "sax": 24, "bass": 32, "bridge": 36}
    assert song.end == 44
    assert starts(song)[5:] == [(20, 65), (36, 66), (40, 67)]
    assert song.tempo == [(36, 100)]
    assert sorted(tune.controls) == [
        (20, PEDAL, 127), (24, PEDAL, 0), (36, PEDAL, 127), (40, PEDAL, 0)
    ]  # fmt: skip
    assert alter.widen(song, "", ("tail", 1))["tail"] == 44
    with pytest.raises(LevareError, match="no section called chorus"):
        alter.widen(song, "chorus", ("a", 1))
    with pytest.raises(LevareError, match="a section called sax"):
        alter.widen(song, "bridge", ("sax", 1))


def test_a_form_is_laid_out_once():
    with pytest.raises(ValueError, match=r"alter\.widen"):
        piece().form(("more", 2))


def test_another_key_moves_the_notes_and_not_the_drums(monkeypatch, tmp_path):
    song = piece()
    path = tmp_path / "bass.sfz"
    path.write_text("<region> sample=*sine lokey=28 hikey=60\n")
    monkeypatch.setattr(engine, "SOUNDS", tmp_path)
    monkeypatch.setattr(alter, "facts", lambda kind: {"octave": 0})
    song.track("bass", Sfz("bass")).note(0, 30, 1).note(4, 40, 1)
    song.track("kick", Sfz("kick", tuned=False)).note(0, 36, 1)
    assert alter.transpose(song, -3) == {"bass": 1}
    assert song.key == "A minor"
    assert starts(song)[0] == (0, 57)
    # The first would be under the lowest string, and goes an octave up.
    assert [n.pitch for n in song.tracks["bass"].notes] == [39, 37]
    assert [n.pitch for n in song.tracks["kick"].notes] == [36]


def test_some_sections_that_follow_each_other_are_asked_for_by_name():
    song = piece()
    assert page.place(song, ["solo"]) == (3, 6)
    assert page.place(song, ["verse", "solo"]) == (1, 6)
    assert page.place(song, ["solo", "bridge"]) == (3, 8)
    with pytest.raises(LevareError, match="no section called"):
        page.place(song, ["solo", "chorus"])


def test_a_bar_knows_where_it_was_before_the_cuts():
    song = piece()
    alter.cut(song, 24, 4)
    alter.cut(song, 12, 8)
    alter.widen(song, "bridge", ("new", 2))
    # 0 1 2 5 | new new | 7
    assert [song.before(4 * bar) for bar in range(7)] == [0, 4, 8, 20, None, None, 28]


def test_a_piece_ends_with_its_film_by_a_tempo_that_nobody_tells():
    song = piece()  # 16 s, and the last note begins at 14
    song.tempo = [(16, 100)]
    ends = song.seconds(song.end)
    assert alter.fit(song, ends * 1.03) == pytest.approx(120 / 1.03)
    assert song.seconds(song.end) == pytest.approx(ends * 1.03)
    assert song.tempo[0][1] == pytest.approx(100 / 1.03)
    # A last note that comes too late to ring brings the end nearer.
    song = piece()
    song.tracks["tune"].note(31, 60, 1, 80)
    alter.fit(song, 16.5)
    assert song.seconds(31) == pytest.approx(16.5 - alter.RINGS)
    with pytest.raises(LevareError, match="`cut` about 1 bars"):
        alter.fit(piece(), 14)
    with pytest.raises(LevareError, match="`widen` it by about 2 bars"):
        alter.fit(piece(), 20)


def test_what_a_part_plays_for_some_bars_is_given_to_another():
    song = piece()
    song.track("viola", Surge("Lead"))
    tune = song.tracks["tune"]
    tune.controls += [(4, PEDAL, 127), (5, VOLUME, 40), (12, VOLUME, 100)]
    tune.bends += [(6, 0.5)]
    before = [(n.start, n.pitch, n.velocity, n.shift) for n in tune.notes]
    assert alter.give(song, "tune", "viola", 4, 12) == 2
    left, given = (
        [(n.start, n.pitch, n.velocity, n.shift) for n in song.tracks[name].notes]
        for name in ("tune", "viola")
    )
    assert given == before[1:3]
    assert left == before[:1] + before[3:]
    # With its foot and its volume, that are let go where it ends.
    viola = song.tracks["viola"]
    assert viola.controls == [(4, PEDAL, 127), (5, VOLUME, 40), (12, PEDAL, 0), (12, VOLUME, 100)]
    assert viola.bends == [(6, 0.5), (12, 0.0)]
    assert alter.give(song, "tune", "", 0, 4) == 1
    assert starts(song)[0] == (12, 63)
    with pytest.raises(LevareError, match="its bars are 4-8"):
        alter.give(song, "tune", "viola", 0, 12)
    with pytest.raises(LevareError, match="no track called horn: there are tune, viola"):
        alter.give(song, "tune", "horn", 12, 16)


def test_an_arc_may_name_what_a_cut_took_out():
    song = piece()
    desk = Desk({"tune": Channel(0)}, arc={"verse": 0, "solo": 3, "bridge": -2})
    alter.cut(song, 8, 16)
    assert song.gone == {"solo"}
    assert desk.wrong(song) == ""
    other = replace(desk, arc=desk.arc | {"chorus": 0})
    assert other.wrong(song) == "no such sections: chorus. There are ['verse', 'bridge']"


def test_a_bow_joins_what_a_wind_breathed():
    song = Song("t", 120)
    song.end = 16
    horn = song.track("horn", Surge("Lead"))
    song.track("viola", Surge("Lead"))
    for start, length in ((0, 0.8), (1, 1.7), (3, 1), (6, 0.9), (7, 1)):
        horn.note(start, 60 + start, length)
    alter.give(song, "horn", "viola", 0, 16, joined=True)
    # The rest after the third one is written, and stays.
    assert [note.length for note in song.tracks["viola"].notes] == [1, 2, 1, 1, 1]
