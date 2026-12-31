"""A record of one's own: what is asked of the players, and the instrument that comes out."""

import json
from pathlib import Path

import numpy as np
import pytest
import soundfile

from levare import chop, engine, session
from levare.engine import RATE, Sfz, facts
from levare.errors import LevareError
from levare.mix import Channel, Desk
from levare.score import Song
from levare.sfz import inspect


@pytest.fixture
def asked(tmp_path, monkeypatch):
    """Players that write down what they are asked, and play a tone."""
    songs = []

    def render(song, say):
        songs.append(song)
        t = np.arange(round(song.seconds(song.end) * RATE)) / RATE
        tone = np.stack([0.2 * np.sin(2 * np.pi * 220 * t)] * 2).astype(np.float32)
        return dict.fromkeys(song.tracks, tone)

    monkeypatch.setattr(engine, "CACHE", tmp_path / "takes")
    monkeypatch.setattr(chop, "render", render)
    monkeypatch.setattr(chop, "libraries", lambda _: {"grooves"})
    return songs


def old() -> tuple[Song, Desk]:
    song = Song("An Old One", 90, "D minor", tempo=[(4, 80)])
    song.end = 8
    song.track("horns", Sfz("horns"), late=12).note(0, "D3", 1, shift=6)
    song.track("break", Sfz("kit", tuned=False)).note(0, 38, 1)
    return song, Desk({"horns": Channel(-8), "break": Channel(-8)})


def test_the_band_plays_higher_and_faster_and_the_record_turns_slower(asked) -> None:
    song, desk = old()
    record = chop.chop(song, desk, 0, 4, 6, pitch=4)
    (fast,) = asked
    pace = 2 ** (4 / 12)
    assert (fast.bpm, fast.tempo) == (90 * pace, [(4, 80 * pace)])
    assert fast.tracks["horns"].notes[0].pitch == song.tracks["horns"].notes[0].pitch + 4
    assert fast.tracks["break"].notes[0].pitch == 38  # the key of a drum is no note
    assert fast.tracks["horns"].late == pytest.approx(12 / pace)
    assert fast.tracks["horns"].notes[0].shift == pytest.approx(6 / pace)
    assert song.bpm == 90  # and the song is as it was
    assert inspect(record.path)["keys"] == {36, 37, 38}
    said = record.path.read_text()
    assert "transpose=-4 tune=0" in said
    places = [round(fast.seconds(beat) * RATE) for beat in (0, 4, 6)]
    assert [int(word[7:]) for word in said.split() if word.startswith("offset=")] == places
    wave, rate = soundfile.read(record.path.parent / "record.wav")
    assert rate == RATE
    assert len(wave) / RATE == pytest.approx(song.seconds(8) / pace, abs=0.5)


def test_a_record_out_of_tune_still_keeps_the_time(asked) -> None:
    song, desk = old()
    record = chop.chop(song, desk, tune=-30)
    pace = 2 ** (0.3 / 12)
    assert asked[0].bpm == pytest.approx(90 * pace)
    assert asked[0].tracks["horns"].notes[0].pitch == song.tracks["horns"].notes[0].pitch
    assert "transpose=0 tune=-30" in record.path.read_text()
    with pytest.raises(LevareError, match="50 hundredths"):
        chop.chop(song, desk, tune=70)


def test_a_record_is_pressed_once_and_nothing_has_to_be_learnt_of_it(asked, monkeypatch) -> None:
    song, desk = old()
    first = chop.chop(song, desk)
    pressed = first.path.stat().st_mtime_ns
    assert chop.chop(song, desk) == first
    assert first.path.stat().st_mtime_ns == pressed
    assert chop.chop(song, desk, 2) != first
    assert first.pressed
    assert facts(first) == {
        "octave": 0,
        "attack": 0,
        "hand": [],
        "even": [],
        "late": [],
        "tune": [],
    }
    assert not Sfz("salamander").pressed
    beat = Song("beat", 90)
    beat.track("record", first).line(0, "C2:8")
    assert beat.tracks["record"].notes[0].length == 8  # to the next one: no hole between two
    assert Song("a", 90).track("b", Sfz("b")).line(0, "C2:8").notes[0].length == 7.6
    monkeypatch.setattr(session, "MANIFEST", first.path.parent / "manifest.json")
    session.MANIFEST.write_text(json.dumps({"grooves": {"credit": "A Drummer", "licence": "CC"}}))
    assert session.to_credit(beat) == ["A Drummer (CC)"]


def test_the_song_says_who_is_lost_inside_its_record(asked) -> None:
    song, desk = old()
    desk.channels["break"] = Channel(-60)
    record = chop.chop(song, desk, 4, 0)
    beat = Song("beat", 90)
    beat.track("record", record).line(0, "C2:4 C#2:4")
    beat.track("again", record).line(0, "C2:8")
    ((part, said),) = session._inside(beat).items()
    assert part == "record"
    first, *rows = said["heard"].splitlines()
    assert first.split() == ["heard", "C#2", "C2"]  # in the order of the record
    assert any(row.startswith("horns") for row in rows)
    assert rows[-1].startswith("in LUFS: C#2 -")
    (found,) = [one for one in session._unheard(beat) if "nobody hears" in one.said]
    assert (found.level, found.check) == ("warn", "record")
    assert found.said.startswith("inside record: nobody hears break")
    (record.path.parent / session.INSIDE).unlink()  # one that an older Levare pressed
    assert session._unheard(beat) == []
    chop.chop(song, desk, 4, 0)
    assert session._unheard(beat)


def test_the_oldest_records_make_room(asked, monkeypatch) -> None:
    monkeypatch.setattr(chop, "MOST", 2)
    song, desk = old()
    made = [chop.chop(song, desk, cut) for cut in (0, 1, 2)]
    there = [Path(record.name).exists() for record in made]
    assert there.count(True) == 2
    assert there[-1]


def test_a_cut_is_inside_the_record(asked) -> None:
    song, desk = old()
    with pytest.raises(LevareError, match="from 0 to 8"):
        chop.chop(song, desk, 0, 8)
    with pytest.raises(LevareError, match="12 semitones up or down"):
        chop.chop(song, desk, pitch=13)
