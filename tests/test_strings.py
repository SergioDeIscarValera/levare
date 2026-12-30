"""One string for each key, one piano for two hands, and two microphones that agree."""

from pathlib import Path

import numpy as np
import pytest
import soundfile

from levare import fx
from levare.engine import RATE, Sfz
from levare.score import Song
from levare.session import _hands
from levare.sfz import OURS, restruck, sections

ONE = "<region> sample=a.wav lokey=0 hikey=127\n"


def written(folder: Path, text: str) -> Path:
    folder.mkdir(exist_ok=True)
    soundfile.write(folder / "a.wav", np.zeros(100), RATE)
    path = folder / "one.sfz"
    path.write_text(text)
    return path


def groups(path: Path) -> list[str]:
    return [
        one.said.get("group", "0") for one in sections(path.read_text()) if one.header == "region"
    ]


def test_a_new_blow_ends_the_last_one_of_its_key(tmp_path):
    made = restruck(written(tmp_path / "a", ONE), tmp_path / "out")
    assert "note_polyphony=1" in made.read_text()
    assert "note_selfmask=off" in made.read_text()
    assert groups(made) == ["0"]


def test_what_one_blow_plays_together_does_not_end_itself(tmp_path):
    """Two recordings that melt into each other are one blow; two strengths are not."""
    melt = (
        "<region> sample=a.wav lokey=60 hikey=60 xfout_lovel=40 xfout_hivel=60\n"
        "<region> sample=a.wav lokey=60 hikey=60 xfin_lovel=40 xfin_hivel=60 hivel=90\n"
        "<region> sample=a.wav lokey=60 hikey=60 lovel=91\n"
    )
    made = restruck(written(tmp_path / "a", melt), tmp_path / "out")
    assert groups(made) == ["0", str(OURS + 1), "0"]


def test_the_groups_of_a_library_are_its_own(tmp_path):
    two = ONE + ONE.replace("<region>", "<region> group=3 off_by=4")
    path = written(tmp_path / "a", two)
    assert restruck(path, tmp_path / "out") == path


def test_a_soft_blow_ends_a_strong_one_too(tmp_path):
    said = "<global> note_polyphony=1 off_time=0.5\n" + ONE
    text = restruck(written(tmp_path / "a", said), tmp_path / "out").read_text()
    assert text.count("note_polyphony") == 1
    assert "off_time=0.5" not in text
    assert "note_selfmask=off" in text


def two_hands(*names: str) -> Song:
    song = Song("Two hands", 60, beats_per_bar=4)
    for name in names:
        track = song.track(name, Sfz("salamander"), late=10 if name == "right" else 0)
        for beat in range(16):
            track.note(beat / 2, "C4", 0.4, 60)
        track.pedal(0, 4, 8)
    return song


def test_the_pedal_holds_what_is_let_go():
    song = two_hands("left")
    assert song.rings(song.tracks["left"])[0] == pytest.approx((0, 4, 60))
    assert song.rings(song.tracks["left"])[8] == pytest.approx((4, 8, 60))


def test_two_tracks_of_one_piano_are_told_of_and_joined(studio):
    song = two_hands("left", "right")
    (found,) = _hands(song)
    assert 'song.hands("piano", "left", "right")' in found.said
    piano = song.hands("piano", "left", "right")
    assert list(song.tracks) == ["piano"]
    assert len(piano.notes) == 32
    assert sorted({note.shift for note in piano.notes}) == [0, 10]
    assert _hands(song) == []


def test_the_hands_are_there_and_nothing_bends_them():
    song = two_hands("left", "right")
    with pytest.raises(ValueError, match="no track called middle"):
        song.hands("piano", "left", "middle")
    song.tracks["right"].bend((0, 0), (1, 1))
    with pytest.raises(ValueError, match="a wheel would bend"):
        song.hands("piano", "left", "right")


def test_two_microphones_agree():
    t = np.arange(2 * RATE) / RATE
    wave = np.sin(2 * np.pi * 220 * t) * np.exp(-t)
    apart = np.stack([wave, -0.5 * wave]).astype(np.float32)
    both = fx.agree()(apart, Song("x", 60))
    inside = slice(RATE // 4, RATE)
    assert np.array_equal(both[0], apart[0])
    assert np.allclose(both[1, inside], 0.5 * wave[inside], atol=0.01)


def test_what_is_over_it_is_left_as_it_was():
    noise = np.random.default_rng(1).normal(0, 0.1, (2, RATE)).astype(np.float32)
    high = fx.low_cut(6000, 8)(noise, Song("x", 60))
    both = fx.agree(1000)(high, Song("x", 60))
    assert np.allclose(both[1, 4096:-4096], high[1, 4096:-4096], atol=1e-3)
