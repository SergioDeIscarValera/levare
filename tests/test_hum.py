import runpy
from pathlib import Path

import numpy as np
import pytest
import soundfile

from levare import hum, session, taste
from levare.cli import main
from levare.drums import Drums
from levare.engine import RATE
from levare.errors import LevareError
from levare.score import Track, chord
from levare.sketch import sketch

# Everybody knows it: Twinkle, twinkle, little star. (sixteenths, pitch), in C.
STAR = [(4, 60), (4, 60), (4, 67), (4, 67), (4, 69), (4, 69), (8, 67),
        (4, 65), (4, 65), (4, 64), (4, 64), (4, 62), (4, 62), (8, 60)] * 2  # fmt: skip
BPM = 96


def voice(notes: list[tuple[float, float]], bpm: float, seed: int = 0) -> np.ndarray:
    """Somebody who sings la, la, la: with vibrato, breath, a consonant at each note, not quite in
    tune nor in time, and flatter and flatter."""
    chance = np.random.default_rng(seed)
    size = round((sum(long for long, _ in notes) * 15 / bpm + 1.5) * RATE)
    pitch, level = np.zeros(size), np.zeros(size)
    now = 0.4
    for i, (long, note) in enumerate(notes):
        begin = round((now + chance.normal(0, 0.015)) * RATE)
        now += long * 15 / bpm
        end = round((now - 0.05) * RATE)
        t = np.arange(end - begin) / RATE
        off = 0.3 - 0.015 * i + chance.normal(0, 0.12)
        pitch[begin:end] = note + off + 0.3 * np.sin(2 * np.pi * 5.5 * t) * np.minimum(1, t * 3)
        level[begin:end] = np.minimum(1, t * 40) * np.minimum(1, (t[-1] - t) * 25)
    pitch = np.maximum.accumulate(np.where(pitch > 0, np.arange(size), 0)).astype(int), pitch
    held = pitch[1][pitch[0]]
    phase = 2 * np.pi * np.cumsum(440 * 2 ** ((held - 69) / 12)) / RATE
    wave = sum(np.sin(k * phase) / k**1.3 for k in range(1, 12))
    out = 0.15 * level * wave + 0.002 * chance.normal(size=size)
    return np.stack([out, out]).astype(np.float32)


@pytest.fixture(scope="module")
def star() -> hum.Hummed:
    return hum.hum(Path("star.wav"), voice(STAR, BPM), beats=4)


def test_hears_each_note_of_a_voice(star: hum.Hummed) -> None:
    assert len(star.sung) == len(STAR)
    begins = 0.4 + np.r_[0, np.cumsum([long for long, _ in STAR])][:-1] * 15 / BPM
    assert star.sung[:, 0] == pytest.approx(begins, abs=0.08)


def test_writes_what_was_meant_and_not_what_was_sung(star: hum.Hummed) -> None:
    assert (star.key.letter, star.key.name) == ("C", "major")
    assert star.bpm == pytest.approx(BPM, rel=0.04)
    notes = Track("tune", None).line(0, star.line).notes
    assert [note.pitch for note in notes] == [note for _, note in STAR]
    gaps = np.diff([note.start for note in notes])
    assert gaps == pytest.approx([long / 4 for long, _ in STAR[:-1]])


def test_puts_chords_under_it(star: hum.Hummed) -> None:
    said = star.chords.split(" | ")
    assert len(said) == star.bars == star.line.count("|") + 1
    assert said == ["C", "F C", "F C", "G7 C"] * 2


def test_who_knows_says_it() -> None:
    audio = voice(STAR[:14], BPM, seed=2)
    told = hum.hum(Path("star.wav"), audio, bpm=2 * BPM, beats=4, one=0.4)
    assert told.bpm == pytest.approx(2 * BPM, rel=0.05)
    other = hum.hum(Path("star.wav"), audio, beats=3, key="F major")
    assert (other.beats, other.key.letter) == (3, "F")


def test_a_singer_who_goes_flat_is_forgiven() -> None:
    chance = np.random.default_rng(4)
    true = np.array([note for _, note in STAR])
    sung = true - np.arange(len(true)) * 0.04 + chance.normal(0, 0.2, len(true))
    begins = np.cumsum([long for long, _ in STAR]) * 15 / BPM
    written, inside = hum.meant(np.stack([begins, begins + 0.3, sung], 1))
    assert (written == true).mean() > 0.9
    assert (np.round(sung) == true).mean() < 0.7
    assert inside.tonic == 0


def test_a_tune_becomes_a_song_file(tmp_path: Path, monkeypatch) -> None:
    said = {}
    monkeypatch.setattr(Drums, "play", lambda *_, **more: None)  # its drummers are a download
    monkeypatch.setattr(session, "produce", lambda *all_, **more: said.update(song=all_[0]) or True)
    for beats, line, chords in ((4, "C2:1 E2:1 G2:2 | C3:4", "C | F"), (3, "A4:3 | A4:3", "D | D")):
        path = tmp_path / f"my_tune_{beats}.py"
        text = sketch(path, "me.m4a", 90, beats, "C major", line, chords)
        assert "My tune" in text
        assert "SOURCE" not in text
        with pytest.raises(LevareError, match="is there already"):
            sketch(path, "me.m4a", 90, beats, "C major", line, chords)
        with pytest.raises(SystemExit):
            runpy.run_path(str(path), run_name="__main__")
        song = said["song"]
        assert song.beats_per_bar == beats
        lead = [note.pitch for note in song.tracks["lead"].notes]
        assert 60 <= np.mean(lead) <= 74
        assert min(note.pitch % 12 for note in song.tracks["bass"].notes[-1:]) == (
            chord(chords.split()[-1])[0] % 12
        )


def test_the_command_tells_it(tmp_path: Path, monkeypatch, capsys) -> None:
    soundfile.write(tmp_path / "star.wav", voice(STAR[:14], BPM).T, RATE)
    asked = ["levare", "hum", str(tmp_path / "star.wav"), "--beats", "4", "--song"]
    monkeypatch.setattr("sys.argv", [*asked, str(tmp_path / "star.py")])
    assert main() == 0
    out = capsys.readouterr().out
    assert "tune    C4:1 C4:1 G4:1 G4:1 | A4:1 A4:1 G4:2" in out
    assert (tmp_path / "star.py").exists()


def test_no_voice_no_tune(tmp_path: Path) -> None:
    with pytest.raises(LevareError, match="nothing sounds"):
        hum.hum(tmp_path / "x.wav", np.zeros((2, RATE), np.float32))
    noise = np.random.default_rng(0).normal(size=(2, 3 * RATE)).astype(np.float32) * 0.1
    with pytest.raises(LevareError, match="a tune needs 4"):
        hum.hum(tmp_path / "x.wav", noise)
    assert taste.key("C").tonic == 0
