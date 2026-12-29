"""The short notes of a part, played by the recordings that were made short."""

import re
from pathlib import Path

import mido
import pytest

from levare import engine, tongue
from levare.engine import Sfz
from levare.score import Song, pitch


def names(track):
    return [note.pitch for note in track.notes]


def test_a_short_note_is_struck_and_one_that_is_tied_is_not():
    song = Song("t", 120)
    track = song.track("tune", None).line(0, "D5:.5 E5:1 F5:.25~ G5:.25~ A5:.5 | D5:.5 E5+G5:.25")
    held, struck = tongue.brief(song, track)
    assert names(held) == [pitch(p) for p in ("E5", "F5", "G5", "A5")]
    assert names(struck) == [pitch(p) for p in ("D5", "D5", "E5", "G5")]
    song.tempo.append((0, 40))  # a quarter of a beat is a long note there
    assert not tongue.brief(song, track)[1].notes


def test_the_wheel_and_the_pedal_stay_with_the_long_notes():
    song = Song("t", 120)
    track = song.track("tune", None).line(0, "D5:.5 E5:2").bend((1, 0), (2, 1))
    held, struck = tongue.brief(song, track)
    assert held.bends == track.bends
    assert not struck.bends


def test_whose_a_note_is_goes_before_it_and_a_key_has_one_owner():
    def note(what, key, at):
        return at, mido.Message(what, note=key)

    held = [note("note_on", 62, 0.0), note("note_off", 62, 1.0), note("note_on", 64, 2.0)]
    struck = [note("note_on", 62, 0.98), note("note_off", 62, 1.1)]
    said = [
        (round(at, 3), m.type, m.value if m.type == "control_change" else m.note)
        for at, m in tongue.together(held, struck)
    ]
    assert said == [
        (0, "note_on", 62),
        (0.978, "note_off", 62),
        (0.98, "control_change", 127),
        (0.98, "note_on", 62),
        (1.1, "note_off", 62),
        (2, "control_change", 0),
        (2, "note_on", 64),
    ]


def test_one_file_has_both_and_neither_takes_the_curves_of_the_other(tmp_path):
    one, other = tmp_path / "PipeSus.sfz", tmp_path / "PipeStac.sfz"
    curve = "<curve> curve_index=20\nv000=0\nv127=1\n<region> sample=*sine gain_curvecc131=20\n"
    one.write_text(curve)
    other.write_text(curve)
    text = tongue.joined(one, other, 3.5, tmp_path).read_text()
    first, last = text.split("<control>")
    assert "hicc119=63" in first
    assert "locc119=64" in last
    assert "global_volume=3.5" in last
    assert re.findall(r"(?:index|curvecc131)=(\d+)", text) == ["20", "20", "120", "120"]


@pytest.mark.parametrize(
    ("held", "struck"),
    [
        ("ClarinetSus", "ClarinetStac"),
        ("SViolinVib", "SViolinSpic"),
        ("Alto Recorder - SusVib", "Alto Recorder - Staccato"),
        ("ViolaEnsSusVib-Quiet", "ViolaEnsSpic"),
        ("Piano", None),
        ("ClarinetStac", None),
    ],
)
def test_an_instrument_knows_who_tongues_for_it(held, struck, tmp_path):
    for name in ("ClarinetStac", "SViolinSpic", "Alto Recorder - Staccato", "ViolaEnsSpic"):
        (tmp_path / f"{name}.sfz").touch()
    found = tongue.brother(tmp_path / f"{held}.sfz")
    assert (found and found.stem) == struck


def test_the_brother_plays_with_the_same_hands():
    kind = Sfz("ClarinetSus", transpose=-2, fingers=3, controls=((1, 90),), short="ClarinetStac")
    assert kind.brother == Sfz("ClarinetStac", transpose=-2, fingers=3)
    assert Sfz("ClarinetSus").brother is None


def test_a_short_note_that_nobody_recorded_short_is_played_by_the_long_ones(monkeypatch):
    kind = Sfz("Long", short="Short")
    monkeypatch.setattr(Sfz, "path", property(lambda self: Path(f"{self.name}.sfz")))
    monkeypatch.setattr(engine, "sounding", lambda *_: frozenset({60, 72}))
    monkeypatch.setattr(engine, "facts", lambda _: {"octave": 12, "attack": 0})
    song = Song("t", 120)
    horn = song.track("horn", kind).line(0, "C3:.25 -:.75 C4:.25 -:.75 D4:.25 -:.75 C4:4")
    held, struck = engine.parts(song, horn)
    assert [note.pitch for note in held.notes] == [62, 60]
    assert [note.pitch for note in struck.notes] == [48, 60]
    assert struck.instrument.name == "Short"
