"""Scores that come from outside, and that go out to other programs."""

import io
from pathlib import Path

import mido
import pytest

from levare import midi
from levare.drums import KITS, Drums, kit
from levare.errors import LevareError
from levare.score import Song


def band() -> Song:
    song = Song("t", 100, "Bb minor", tempo=[(4, 80), (8, 120)])
    song.form(("one", 2), ("two", 2))
    lead = song.track("lead", None, late=12, swing=1.6)
    lead.line(0, "Bb4:.5 C5:.5 Db5 F5:.5 Eb5:.5 Db5 | " * 4, 90)
    lead.bend((0, 0), (1, 2)).control(1, (0, 0), (4, 100))
    Drums(song, "rock").steps(0, kick="X.......X......." * 4, snare="....X.......X..." * 4)
    return song


def back(song: Song, folder: Path) -> Song:
    (folder / "t.mid").write_bytes(midi.whole(song))
    return midi.read(folder / "t.mid")


def test_a_song_goes_out_and_comes_back_as_it_was_played(tmp_path: Path) -> None:
    song = band()
    read = back(song, tmp_path)
    assert (read.title, read.key, read.beats_per_bar, read.end) == ("t", "Bb minor", 4, 16)
    assert read.sections == [("one", 0), ("two", 8)]
    assert [round(read.pace(beat)) for beat in (0, 5, 9)] == [100, 80, 120]
    assert list(read.tracks) == list(song.tracks)
    for one, other in zip(song.tracks.values(), read.tracks.values(), strict=True):
        assert len(one.notes) == len(other.notes)
        for (on, *_, hard), (on_, *_, hard_) in zip(
            song.played(one), read.played(other), strict=True
        ):
            assert (on, hard) == (pytest.approx(on_, abs=0.002), hard_)


def test_a_swing_is_said_once_and_the_notes_are_eighths(tmp_path: Path) -> None:
    lead = back(band(), tmp_path).tracks["lead"]
    assert lead.swing == pytest.approx(1.6, abs=0.05)
    assert [round(note.start, 1) for note in lead.notes[:4]] == [0, 0.5, 1, 2]


def test_any_kit_goes_out_in_the_keys_that_everybody_has(tmp_path: Path) -> None:
    song = band()
    read = back(song, tmp_path)
    assert {note.pitch for note in read.tracks["kick"].notes} == {36}
    assert read.tracks["kick"].instrument == KITS["jazz"][0]
    assert kit(read.tracks["snare"])[read.tracks["snare"].notes[0].pitch] == "snare"
    file = mido.MidiFile(file=io.BytesIO(midi.whole(song)))
    channels = [{m.channel for m in lane if m.type == "note_on"} for lane in file.tracks[1:]]
    assert channels[0] == {0}
    assert all(one == {9} for one in channels[1:])


def test_a_brush_that_goes_round_does_so_in_other_programs():
    song = Song("t", 100)
    drums = Drums(song, "brushes")
    drums.stir(0, 4)
    drums.hit("snare", 4)
    lane = mido.MidiFile(file=io.BytesIO(midi.whole(song))).tracks[1]
    assert [m.program for m in lane if m.type == "program_change"] == [40]
    assert [m.note for m in lane if m.type == "note_on" and m.velocity][-1] == 38
    assert 40 in {m.note for m in lane if m.type == "note_on"}


def test_a_beat_is_the_inverse_of_a_second() -> None:
    song = band()
    song.ritard(12, 16)
    for beat in (0, 1.5, 4, 7.9, 8, 13.3, 15.9, 20):
        assert song.beat(song.seconds(beat)) == pytest.approx(beat)


def test_a_file_with_all_its_channels_in_one_track(tmp_path: Path) -> None:
    lane = mido.MidiTrack([
        mido.MetaMessage("time_signature", numerator=7, denominator=8),
        mido.Message("program_change", channel=0, program=0),
        mido.Message("program_change", channel=1, program=33),
        mido.Message("program_change", channel=2, program=34),
        *(mido.Message("note_on", channel=c, note=60) for c in (0, 1, 2, 9)),
        *(mido.Message("note_off", channel=c, note=60, time=48 * (c == 0)) for c in (0, 1, 2, 9)),
    ])  # fmt: skip
    mido.MidiFile(type=0, ticks_per_beat=96, tracks=[lane]).save(tmp_path / "t.mid")
    song = midi.read(tmp_path / "t.mid")
    assert list(song.tracks) == ["piano", "bass", "bass 2", "drums"]
    # Seven eighths: a beat is an eighth, and there are twice as many in a minute.
    assert (song.beats_per_bar, song.bpm, song.end) == (7, 240, 7)
    assert song.tracks["piano"].notes[0].length == 1


def test_all_of_it_late_by_the_same_is_put_on_its_beats(tmp_path: Path) -> None:
    song = Song("t", 100)
    song.track("a", None).line(0, "-:.083 " + "C4:.5 D4:.25 E4:.25 " * 20)
    song.end = 24
    starts = [note.start for note in back(song, tmp_path).tracks["a"].notes]
    assert starts[:4] == pytest.approx([0, 0.5, 0.75, 1], abs=0.01)


def test_what_has_no_bars_says_so(tmp_path: Path) -> None:
    song, at = Song("t", 120), 0.0
    track = song.track("a", None)
    for step in range(200):
        track.note(at, 60 + step % 7, 0.2)
        at += 0.1 + step * 0.618 % 0.8
    song.end = at
    assert midi.loose(back(song, tmp_path))
    assert not midi.loose(back(band(), tmp_path))


@pytest.mark.parametrize(
    "what", [b"", b"# not one\n", b"MThd\0\0\0\6\0\1\0\1\1\xe0MTrk\0\0\0\4\0\xff/\0"]
)
def test_what_is_not_music_is_refused(what: bytes, tmp_path: Path) -> None:
    (tmp_path / "t.mid").write_bytes(what)
    with pytest.raises(LevareError):
        midi.read(tmp_path / "t.mid")


def test_a_key_that_is_none_does_not_stop_a_file(tmp_path: Path) -> None:
    path = tmp_path / "t.mid"
    whole = midi.whole(band())
    said = whole.index(b"\xff\x59\x02")
    for wrong in (b"\xfb\xff", b"\x0c\x5f", b"\x00\x02"):
        path.write_bytes(whole[: said + 3] + wrong + whole[said + 5 :])
        read = midi.read(path)
        assert read.key == ""
        assert list(read.tracks) == list(band().tracks)
