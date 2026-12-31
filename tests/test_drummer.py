"""A human drummer who plays what is written, from performances made up here."""

import mido
import numpy as np
import pytest

from levare import drummer, midi
from levare.drums import GM, KITS, PARTS, Drums, grooves, kit
from levare.engine import Surge
from levare.errors import LevareError
from levare.score import Song

KICK, SNARE, HAT, TOM, RIDE = 36, 38, 42, 45, 51
ROCK = {KICK: "X.......X.......", SNARE: "....X.......X..g", HAT: "x.o.x.o.x.o.x.o."}
FUNK = {KICK: "X..x..x...x.....", SNARE: ".g..X..g.g..X...", HAT: "xoxoxoxoxoxoxoxo"}
JAZZ = {KICK: "o...............", SNARE: "..........g.....", RIDE: "X...x..xX...x..x"}
FILL = {KICK: "X...............", SNARE: "....X...XXXX....", TOM: "............XXXX"}
HARD = {"X": 120, "x": 90, "o": 60, "g": 20}


def recorded(folder, name, style, bpm, bars, late=0, metre="4-4"):
    """A performance: the kick on the grid, and the snare behind it."""
    file = mido.MidiFile(ticks_per_beat=480)
    track = mido.MidiTrack()
    file.tracks.append(track)
    found = []
    for bar, lanes in enumerate(bars):
        for note, text in lanes.items():
            for step, mark in enumerate(text):
                if mark in HARD:
                    at = 120 * (len(text) * bar + step) + (late if note == SNARE else 0)
                    found += [(at, note, HARD[mark]), (at + 40, note, 0)]
    now = 0
    for at, note, hard in sorted(found):
        track.append(mido.Message("note_on", note=note, velocity=hard, time=at - now))
        now = at
    file.save(folder / f"{name}.mid")
    return f"{name},{style},{bpm},beat,{metre},{name}.mid"


@pytest.fixture(autouse=True)
def drummers(tmp_path, monkeypatch):
    folder = tmp_path / "grooves" / "groove"
    folder.mkdir(parents=True)
    rows = [
        recorded(folder, "ann", "rock/groove1", 120, [ROCK] * 7 + [FILL], late=20),
        recorded(folder, "bob", "funk/groove1", 100, [FUNK] * 8, late=10),
        recorded(folder, "cat", "jazz/swing", 130, [JAZZ] * 8),
    ]
    head = "drummer,style,bpm,beat_type,time_signature,midi_filename"
    (folder / "info.csv").write_text("\n".join([head, *rows]))
    monkeypatch.setattr(drummer, "HOME", tmp_path)

    def forget():
        for each in (drummer.performance, drummer.everybody, drummer.gridded):
            each.cache_clear()

    forget()
    yield folder
    forget()


def heard(song, part):
    return {
        (round(4 * n.start), n.velocity > 50) for n in song.tracks[part].notes if n.start < 4
    } if part in song.tracks else set()  # fmt: skip


def test_the_nearest_performance_is_found_and_the_rest_is_up_to_the_drummer():
    song = Song("t", 118)
    found = Drums(song).play(0, 4, kick=ROCK[KICK], snare="....X.......X...")
    assert (found.drummer, found.style, found.fit) == ("ann", "rock/groove1", 1)
    assert heard(song, "kick") == {(0, True), (8, True)}
    assert heard(song, "snare") == {(4, True), (12, True), (15, False)}  # with the ghost note
    assert len(heard(song, "hats")) == 8  # nobody asked for them
    assert "toms" not in song.tracks
    assert "grooves" in song.sources


def test_what_is_written_sounds_where_it_is_written():
    song = Song("t", 100)
    found = Drums(song).play(0, 4, kick="X..x..x...x..x..", snare="....X...........", hat="-")
    assert found.drummer == "bob"
    assert found.fit == 0.83
    assert {at for at, _ in heard(song, "kick")} == {0, 3, 6, 10, 13}
    assert heard(song, "snare") == {(4, True), (1, False), (7, False), (9, False)}
    assert "hats" not in song.tracks


def test_the_hands_are_those_of_the_drummer():
    song = Song("t", 120)
    Drums(song).play(0, 4, kick=ROCK[KICK], snare="....X.......X...", hat="xxxxxxxxxxxxxxxx")
    hats = {round(4 * n.start): n.velocity for n in song.tracks["hats"].notes if n.start < 4}
    assert hats[0] > hats[2]  # written the same, and played one hard and one soft
    # 20 ticks of 480 are 21 ms at this speed, and what is late is drawn a little nearer.
    assert {round(n.shift) for n in song.tracks["snare"].notes} == {19}
    assert {round(n.shift) for n in song.tracks["kick"].notes} == {0}


def test_what_a_drummer_hurries_is_gone_and_each_hand_keeps_its_place():
    beat = np.repeat(np.arange(32) / 2, 2)
    piece = np.tile([KICK, HAT], 32)
    hurry = 25 * np.sin(beat / 4)  # ahead for some bars and behind for others
    late = np.where(piece == HAT, 8.0, 0.0) + hurry
    out = drummer.steady(beat, piece, late, np.full(64, 90.0))
    hats, kicks = out[piece == HAT], out[piece == KICK]
    assert np.ptp(kicks) < np.ptp(late) / 5
    assert hats - kicks == pytest.approx(np.full(32, 8), abs=1)
    # A stroke that falls where the rest of its hand does not is the drummer's own, and stays.
    late = np.zeros(64)
    late[20] = 12
    assert drummer.steady(beat, piece, late, np.full(64, 90.0))[20] > 8
    # The toms of a fill go with the rest.
    piece = np.where(beat >= 14, TOM, KICK)
    late = np.where(piece == TOM, -25.0, 0.0)
    assert np.abs(drummer.steady(beat, piece, late, np.full(64, 90.0))).max() < 12


def test_a_drummer_stands_as_near_to_the_beat_as_is_asked():
    late = []
    for loose in (1, 0.3, 0):
        song = Song("t", 120)
        Drums(song).play(0, 4, kick=ROCK[KICK], snare="....X.......X...", loose=loose)
        late.append(max(abs(n.shift) for n in song.tracks["snare"].notes))
    assert late[0] > 15
    assert late[1:] == [pytest.approx(0.3 * late[0]), 0]


def test_a_fill_is_the_drummers_own():
    song = Song("t", 120)
    lanes = {"kick": ROCK[KICK], "snare": "....X.......X...", "hat": ROCK[HAT]}
    Drums(song).play(0, 4, fill=True, **lanes)
    assert {n.start for n in song.tracks["toms"].notes} == {15, 15.25, 15.5, 15.75}
    assert [n.start for n in song.tracks["snare"].notes if n.start >= 14] == [
        14,
        14.25,
        14.5,
        14.75,
    ]


def test_somebody_else_and_a_style():
    song = Song("t", 120)
    drums = Drums(song)
    takes = [drums.play(0, 2, kick=ROCK[KICK], take=i).drummer for i in range(4)]
    assert takes[0] == "ann"
    assert set(takes[:3]) == {"ann", "bob", "cat"}
    assert takes[3] == takes[0]
    assert drums.play(0, 2, "jazz", kick=ROCK[KICK]).drummer == "cat"
    assert "hits=" not in repr(drums.play(0, 2))


def test_a_performance_on_other_pieces(drummers):
    song = Song("t", 120)
    row = grooves("jazz")[0]
    drums = Drums(song, "vintage")
    drums.groove(row["midi_filename"], 0, 4, pieces={"ride": "shaker", "kick": ""})
    assert set(song.tracks) == {"snare", "percussion"}
    assert {n.pitch for n in song.tracks["percussion"].notes} == {GM["shaker"]}
    # The kit has no shaker: it is lent one.
    assert song.tracks["percussion"].instrument == KITS["jazz-full"][0]
    assert Drums(song, "rock", {"percussion": "jazz"}).kits["percussion"] == KITS["jazz"]
    with pytest.raises(LevareError, match="a kit has no cajon: there are kick"):
        drums.groove(row["midi_filename"], 0, 4, pieces={"ride": "cajon"})


def test_what_cannot_be_played():
    drums = Drums(Song("t", 120))
    for asked, said in (
        ({"kick": "x..."}, "kick has 4 steps, and a bar has 16"),
        ({"triangle": "x" * 16}, "a drummer has no triangle: there are kick, snare"),
        ({"style": "polka"}, "no drummer called polka plays 2 bars of 4 in a row"),
    ):
        with pytest.raises(LevareError, match=said):
            drums.play(0, 2, **asked)
    with pytest.raises(LevareError, match="no drummer plays 40 bars"):
        drums.play(0, 40)


def test_the_hits_are_read_once(drummers):
    _, hits = drummer.everybody()
    drummer.everybody.cache_clear()
    for file in drummers.glob("*.mid"):
        file.unlink()
    assert (drummer.everybody()[1] == hits).all()
    assert len(grooves("funk")) == 1


def test_nobody_is_here(tmp_path, monkeypatch):
    monkeypatch.setattr(drummer, "HOME", tmp_path / "empty")
    drummer.everybody.cache_clear()
    with pytest.raises(LevareError, match="levare sounds grooves"):
        Drums(Song("t", 120)).play(0, 2)


def test_a_drum_goes_under_another_with_the_same_strokes():
    song = Song("t", 93)
    drums = Drums(song, "vintage", late=6, swing=1.2, grid=0.5)
    drums.steps(0, snare="....X.......X...", rimshot="............x...")
    under = drums.layer("snare", "rock", gain=0.8)
    assert under is song.tracks["snare_rock"]
    assert (under.late, under.swing, under.grid) == (6, 1.2, 0.5)
    over = drums.snare
    assert [n.start for n in under.notes] == [n.start for n in over.notes]
    assert {n.pitch for n in under.notes} == {KITS["rock"][1]["snare"], KITS["rock"][1]["rimshot"]}
    assert all(u.velocity < o.velocity for u, o in zip(under.notes, over.notes, strict=True))
    # What is written afterwards has both, and a drum that is doubled no more has one.
    drums.hit("snare", 8)
    drums.hit("kick", 8)
    assert [n.start for n in under.notes] == [n.start for n in over.notes]
    del song.tracks["snare_rock"]
    drums.hit("snare", 9)
    assert len(over.notes) == len(under.notes) + 1
    with pytest.raises(LevareError, match="no snare of tin: kick, snare"):
        drums.layer("snare", "tin")
    with pytest.raises(AttributeError, match="nobody has played the toms"):
        drums.layer("toms", "rock")


def test_a_drum_from_anywhere_is_a_piece_of_the_kit(tmp_path):
    song = Song("t", 100)
    kick, crack, clap = Surge("Kick 1"), Surge("T9 Snare"), Surge("Clap")
    own = {"kick": (kick, "G1"), "snare": (crack, 48), "hat_open": (Surge("Hat"), "C2")}
    drums = Drums(song, "909", own, late=3)
    drums.steps(
        0, kick="X...X...", snare="..X...X.", hat="xxxxxxxx", hat_open=".......X", sidestick="x"
    )
    assert set(song.tracks) == {"kick", "snare", "hats", "hat_open", "sidestick"}
    assert drums.kick.instrument == Surge("Kick 1", tuned=False)  # no pitch to put right
    assert {n.pitch for n in drums.kick.notes} == {31}
    assert drums.hat_open.late == 3
    assert drums.sidestick.instrument == KITS["909"][0]
    slap = drums.layer("snare", (clap, "C2"), 0.8, "slap")
    assert [(n.start, n.pitch) for n in slap.notes] == [(0.5, 36), (1.5, 36)]
    assert slap.notes[0].velocity < drums.snare.notes[0].velocity
    assert drums.layer("snare", "rock").notes[0].pitch == KITS["rock"][1]["snare"]
    drums.hit("snare", 4)
    assert [t.notes[-1].start for t in (slap, song.tracks["snare_rock"])] == [4, 4]
    assert [kit(track) for track in (drums.kick, slap)] == [{31: "kick"}, {36: "snare"}]
    (tmp_path / "song.mid").write_bytes(midi.whole(song))
    struck = {n.pitch for t in midi.read(tmp_path / "song.mid").tracks.values() for n in t.notes}
    assert struck == {GM[piece] for piece in ("kick", "snare", "hat", "hat_open", "sidestick")}
    with pytest.raises(LevareError, match="a kit has no kicks"):
        Drums(song, "909", {"kicks": (kick, "C1")})


def test_brushes_go_round_on_the_snare():
    song = Song("t", 60)
    drums = Drums(song, "brushes")
    drums.stir(4, 8, velocity=60)
    drums.hit("snare", 5)
    turns = [n for n in drums.snare.notes if n.pitch == KITS["brushes"][1]["stir"]]
    assert [(n.start, n.length) for n in turns] == [(4, 2), (6, 2), (8, 2), (10, 2)]
    assert turns[0].velocity < turns[1].velocity == 60
    assert len(drums.layer("snare", "vintage").notes) == 1  # there nobody has a brush
    with pytest.raises(LevareError, match=r'only Drums\(song, "brushes"\) has stir'):
        Drums(song, "rock").stir(0, 4)


def test_who_plays_can_play_with_brushes(drummers):
    song = Song("t", 118)
    Drums(song, "brushes").play(0, 4, style="jazz")
    assert {"kick", "snare", "cymbals"} >= set(song.tracks) > {"cymbals"}
    said = set(drummer.PIECES)
    assert all(said <= keys.keys() for _, keys in KITS.values())


def test_a_bar_of_six_is_played_by_who_played_in_six(drummers):
    six = {KICK: "X...........", SNARE: "......X....g", HAT: "x.o.o.x.o.o."}
    row = recorded(drummers, "dan", "rock", 120, [six] * 4, metre="6-8")
    with (drummers / "info.csv").open("a") as text:
        text.write("\n" + row)
    song = Song("t", 118, beats_per_bar=3)
    found = Drums(song).play(0, 2, step=0.5, kick="x.....", snare="...X..")
    assert (found.drummer, found.fit) == ("dan", 1)


def test_a_machine_plays_as_any_other_kit(drummers):
    song = Song("t", 100)
    machine = Drums(song, "909", {"kick": "808"})
    machine.steps(0, kick="X...x...X...x...", clap="....X.......X...", shaker="x.x.x.x.x.x.x.x.")
    assert set(song.tracks) == {"kick", "clap", "percussion"}
    assert machine.kick.instrument == KITS["808"][0]
    assert {track.instrument for name, track in song.tracks.items() if name != "kick"} == {
        KITS["909"][0]
    }
    assert {n.pitch for n in machine.clap.notes} == {39}
    assert len(machine.layer("clap", "808").notes) == 2
    for name in ("808", "909", "eighties", "dembow"):
        assert GM.keys() <= KITS[name][1].keys()
        Drums(Song("t", 118), name).play(0, 4, style="rock")


def test_a_kit_without_a_clap_borrows_it():
    song = Song("t", 100)
    for name in ("vintage", "rock", "brushes"):
        drums = Drums(song, name, prefix=f"{name} ")
        drums.hit("clap", 0)
        assert song.tracks[f"{name} clap"].instrument == KITS["909"][0]
    assert Drums(song, "jazz", {"clap": "808"}).kits["clap"] == KITS["808"]
    with pytest.raises(LevareError, match="no clap of jazz"):
        drums.layer("clap", "jazz")


def test_a_snare_and_some_people_go_into_any_kit():
    song = Song("t", 132)
    drums = Drums(song, "rock", {"snare": "aluminium", "clap": "people"})
    drums.steps(0, kick="X...", snare="..X.", rimshot="...X", sidestick="X...", clap="..X.")
    assert drums.snare.instrument == PARTS["aluminium"][0]
    assert drums.clap.instrument == PARTS["people"][0]
    assert drums.kick.instrument == KITS["rock"][0]
    assert kit(drums.snare) == {38: "snare", 40: "rimshot", 37: "sidestick"}
    assert len(drums.layer("snare", "deep").notes) == 3
    with pytest.raises(LevareError, match=r'maple is a snare and no kit: .*{"snare": "maple"}'):
        Drums(song, "maple")
    with pytest.raises(LevareError, match="people has no snare: it has clap"):
        Drums(song, "rock", {"snare": "people"})


def test_what_only_one_kit_has():
    song = Song("t", 100)
    Drums(song, "dembow").steps(0, snare_tight="...x......x.....", snare="......x.......x.")
    assert len({n.pitch for n in song.tracks["snare"].notes}) == 2
    with pytest.raises(LevareError, match=r'only Drums\(song, "dembow"\) has snare_tight'):
        Drums(song, "808").hit("snare_tight", 0)
    with pytest.raises(LevareError, match="no kit called 707: there are jazz"):
        Drums(song, "707")
    with pytest.raises(LevareError, match="no kit called tin: there are jazz"):
        Drums(song, "808", {"snare": "tin"})


def test_a_roll_grows_in_the_room_that_it_has():
    song = Song("t", 140)
    Drums(song, "808").roll("hat", 3, 1, 6, (52, 96))
    hats = song.tracks["hats"].notes
    assert [note.start for note in hats] == pytest.approx([3 + one / 6 for one in range(6)])
    assert (hats[0].velocity, hats[-1].velocity) == (52, 96)
    assert hats[0].length <= 1 / 6


def test_who_is_asked_for_no_ride_keeps_the_time_on_the_hats():
    song = Song("t", 130)
    found = Drums(song).play(0, 4, style="jazz", ride="-")
    assert found.drummer == "cat"
    assert "cymbals" not in song.tracks
    assert {at for at, _ in heard(song, "hats")} == {0, 4, 7, 8, 12, 15}
