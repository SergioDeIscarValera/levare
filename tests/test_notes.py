from pathlib import Path

import numpy as np
import pytest

from levare import apart, cli, dictation, hear, midi, notes
from levare.engine import RATE
from levare.files import save
from levare.notes import Played
from levare.score import Track
from levare.taste import key

type Table = np.ndarray


def struck(pitch: int, long: float, hard: float = 1.0) -> Table:
    """A string: its overtones, each one softer and shorter than the one before."""
    at = np.arange(round((long + 0.05) * RATE)) / RATE
    hertz = 440 * 2 ** ((pitch - 69) / 12)
    wave = sum(
        np.sin(2 * np.pi * hertz * n * at) * np.exp(-at * (1 + n)) / n**1.5 for n in range(1, 9)
    )
    wave *= np.minimum(1, at / 0.003) * np.minimum(1, (long + 0.05 - at) / 0.05)
    return (0.2 * hard * wave).astype(np.float32)


def laid(some: list[tuple[float, float, int]], seconds: float, hard: float = 1.0) -> Table:
    out = np.zeros((2, round(seconds * RATE)), np.float32)
    for begins, long, pitch in some:
        at = round(begins * RATE)
        wave = struck(pitch, long, hard)[: out.shape[1] - at]
        out[:, at : at + len(wave)] += wave
    return out


CHORDS = [(0.5, 0.9, 50), (0.5, 0.9, 57), (0.5, 0.9, 65), (1.5, 0.4, 62), (2.0, 0.9, 43),
          (2.0, 0.9, 59), (2.0, 0.9, 62), (2.0, 0.9, 67), (3.0, 0.5, 71)]  # fmt: skip


def test_every_note_of_a_chord_is_written_and_no_overtone() -> None:
    found = notes.played(laid(CHORDS, 4))
    assert sorted((round(n.begins * 2) / 2, n.pitch) for n in found) == sorted(
        (begins, pitch) for begins, _, pitch in CHORDS
    )
    for note in found:
        begins, long, _ = next(
            c for c in CHORDS if c[2] == note.pitch and abs(c[0] - note.begins) < 0.3
        )
        assert abs(note.begins - begins) < 0.04
        assert abs(note.ends - begins - long) < 0.25


def test_a_soft_note_is_a_soft_note() -> None:
    both = laid([(0.5, 0.8, 60)], 3) + laid([(1.5, 0.8, 60)], 3, hard=0.25)
    first, second = notes.played(both)
    assert first.hard > 1.6 * second.hard


def test_silence_has_no_notes() -> None:
    assert notes.played(np.zeros((2, RATE), np.float32)) == []


def test_it_is_heard_the_same_wherever_it_is_cut() -> None:
    """The recording is heard two seconds at a time, and nobody should see where."""
    power = notes.looks(laid(CHORDS, 4)[0])
    held, _ = notes.heard(power)
    later, _ = notes.heard(np.concatenate([power[:70] * 0 + power[:1], power]))
    assert np.abs(held[40:200] - later[110:270]).mean() < 0.01


def heard(bars: int, bpm: float = 120, first: int = 1) -> hear.Heard:
    beats = 0.25 + np.arange(bars * 4 + first) * 60 / bpm
    return hear.Heard(
        *(float(beats[-1] + 1), beats, 4, first, 0.5, key("C major"), 0.0, [(0, "C")], []),
        *([("A", 1)], {"voice": [0] * bars}),
    )


def test_notes_fall_where_somebody_would_write_them() -> None:
    track, found = Track("all", None), heard(2)
    one = float(found.beats[1])
    played = [
        Played(one - 0.4, one, 50, 80),  # before the first bar
        Played(one + 0.012, one + 0.5, 60, 90),
        Played(one + 0.76, one + 0.9, 64, 90),  # a beat and a half
        *(Played(one + 1 + i / 6, one + 1.1 + i / 6, 67 + i, 70) for i in range(3)),
        Played(one + 2.63, one + 2.9, 72, 60),  # the second sixteenth of the sixth beat
    ]
    dictation.written(track, played, found)
    assert [(round(n.start, 3), n.pitch) for n in track.notes] == [
        *((0, 60), (1.5, 64), (2, 67), (2.333, 68), (2.667, 69), (5.25, 72)),
    ]
    assert track.notes[0].shift == pytest.approx(12, abs=0.1)
    assert track.notes[0].length == pytest.approx(0.976, abs=0.01)


def test_nobody_plays_and_nothing_is_written() -> None:
    track = Track("all", None)
    dictation.written(track, [], heard(2))
    assert track.notes == []


def test_a_recording_is_seen_as_a_score(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    song, score = tmp_path / "some.flac", tmp_path / "some.mid"
    line = [(i * 0.5, 0.42, pitch) for i, pitch in enumerate((60, 64, 67, 72, 65, 69, 72, 69) * 2)]
    save(song, laid(line, 8.5))
    said = ["levare", "see", str(song), "1", "2", "--whole", "--one", "0", "--bpm", "120"]
    monkeypatch.setattr("sys.argv", [*said, "--to", str(score)])
    assert cli.main() == 0
    out = capsys.readouterr().out
    assert "bars 1 to 2" in out
    assert "all" in out
    assert "C4 E4 G4 C5 | F4 A4 C5 A4" in out
    again = midi.read(score)
    assert [n.pitch for n in again.tracks["all"].notes][:4] == [60, 64, 67, 72]


def test_each_part_of_a_band_has_its_own_line(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    song = tmp_path / "band.flac"
    parts = {
        "drums": [],
        "bass": [(0.75, 1.4, 36)],
        "voice": [(1.25, 0.9, 72)],
        "rest": [(0.75, 1.4, 64)],
    }
    save(song, np.zeros((2, 5 * RATE), np.float32) + 0.1)
    four = np.stack([laid(some, 5)[0] for some in (parts[name] for name in apart.PARTS)])
    found = heard(2)
    here = hear.Sound(four.sum(0, keepdims=True), four, "sings")
    monkeypatch.setattr(dictation, "barred", lambda *_: (found, None, None))
    monkeypatch.setattr(dictation, "sound", lambda *_: here)
    score = dictation.take(song)
    assert {name: [n.pitch for n in t.notes] for name, t in score.tracks.items()} == {
        "voice": [72], "rest": [64], "bass": [36],
    }  # fmt: skip
    # Without anybody who sings, what was taken for a voice plays with the rest.
    here = hear.Sound(here.audio, four)
    score = dictation.take(song)
    assert {name: [n.pitch for n in t.notes] for name, t in score.tracks.items()} == {
        "rest": [64, 72], "bass": [36],
    }  # fmt: skip
