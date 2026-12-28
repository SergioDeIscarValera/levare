from pathlib import Path

import numpy as np
import pytest
import soundfile

from levare import hear
from levare.cli import main
from levare.engine import RATE
from levare.errors import LevareError
from levare.notes import Played
from levare.score import Song, chord, pitch
from levare.tones import FRAMES, LONG, between, onsets, pitches, slowed

CHORDS = ["Em", "C", "G", "D"] * 4 + ["Am", "Bm", "C", "D"] * 2 + ["Em", "C", "G", "D"] * 2
TUNE = [
    "B4",
    "G4",
    "E4",
    "E4",
    "C5",
    "G4",
    "E4",
    "G4",
    "B4",
    "D5",
    "B4",
    "G4",
    "A4",
    "F#4",
    "D4",
    "D4",
]


def sung() -> list[int]:
    """The tune, a note for each beat."""
    out = []
    for bar, name in enumerate(CHORDS):
        known = CHORDS[bar % 4] == name
        out += [pitch(TUNE[bar % 4 * 4 + i]) if known else chord(name, 4)[i % 3] for i in range(4)]
    return out


def tone(note: int, seconds: float, loud: float = 0.1) -> np.ndarray:
    """A plucked string, more or less: overtones that fade."""
    t = np.arange(int(seconds * RATE)) / RATE
    wave = sum(
        0.6**k * np.sin(2 * np.pi * 440 * 2 ** ((note - 69) / 12) * k * t) for k in range(1, 7)
    )
    return np.asarray(loud * wave * np.exp(-1.5 * t) * np.minimum(1, t * 200))


@pytest.fixture(scope="module")
def piece() -> np.ndarray:
    """Thirty-two bars at 100: chords, a bass, a tune on every beat and a click that keeps time."""
    beat = 0.6
    out = np.zeros(int((len(CHORDS) * 4 * beat + 2) * RATE))

    def put(at: float, wave: np.ndarray) -> None:
        start = int(at * beat * RATE)
        out[start : start + len(wave)] += wave

    noise = np.random.default_rng(1).normal(size=2400) * np.exp(-np.arange(2400) / 400)
    for bar, name in enumerate(CHORDS):
        for note in chord(name):
            put(bar * 4, tone(note, 4 * beat, 0.05))
        put(bar * 4, tone(chord(name)[0] - 12, 4 * beat, 0.15))
        for i in range(4):
            put(bar * 4 + i, 0.05 * noise)
            note = (
                pitch(TUNE[(bar % 4) * 4 + i]) if CHORDS[bar % 4] == name else chord(name, 4)[i % 3]
            )
            put(bar * 4 + i, tone(note, beat, 0.2))
    return np.stack([out, out]).astype(np.float32)


@pytest.fixture(scope="module")
def heard(piece: np.ndarray) -> hear.Heard:
    return hear.hear(Path("piece.wav"), piece)


def test_hears_the_beat_and_the_bars(heard: hear.Heard) -> None:
    assert heard.bpm == pytest.approx(100, rel=0.01)
    assert (heard.meter, heard.bars) == (4, 32)
    assert heard.beats[heard.first] == pytest.approx(0, abs=0.05)


def test_who_knows_where_a_bar_begins_can_say_it(piece: np.ndarray) -> None:
    told = hear.hear(Path("piece.wav"), piece, one=1.2)
    assert np.abs(told.beats[told.first :: told.meter] - 1.2).min() < 0.05
    assert told.bpm == pytest.approx(100, rel=0.01)


def test_the_score_of_a_piece_has_its_beats_however_its_tempo_goes(piece: np.ndarray) -> None:
    score = Song("piece", 100)
    score.ritard(60, 80, to=0.8)
    told = hear.hear(Path("piece.wav"), piece, score=score)
    assert (told.meter, told.first, told.sure, told.others) == (4, 0, 1, ())
    assert told.beats == pytest.approx([score.seconds(beat) for beat in range(len(told.beats))])
    assert told.beats[-1] < piece.shape[1] / RATE <= score.seconds(len(told.beats))
    assert told.harmony(1, 4) == "Em | C | G | D"


def test_says_how_sure_it_is_and_what_else_it_could_be(piece: np.ndarray) -> None:
    told = hear.hear(Path("piece.wav"), piece)
    assert 0 < told.sure <= 1
    assert told.sure + sum(other.chance for other in told.others) <= 1.001
    told.others = (hear.Count(0.2, 50, 4, 1.21),)
    assert "20%  50 bpm, 4/4, bar 1 at 1.21 s: --bpm 50 --one 1.21" in told.told()


def test_who_knows_the_tempo_can_say_it(piece: np.ndarray) -> None:
    assert hear.hear(Path("piece.wav"), piece, bpm=51).bpm == pytest.approx(50, rel=0.01)
    assert hear.hear(Path("piece.wav"), piece, bpm=98).bpm == pytest.approx(100, rel=0.01)


def test_a_tempo_that_goes_and_comes_back_for_little_is_one() -> None:
    there, off = 29, 9  # 144, and the 108 of a tune in pairs over a drum in threes
    path = np.repeat([there, off, there, off, there], 20)
    fits = np.full((100, hear.STEPS), -20.0)
    fits[:, there] = -3.0
    fits[np.arange(100), path] = 0.0
    assert (hear._steady(fits, path) == there).all()
    fits[:, there] = np.where(
        path == there, 0.0, -9.0
    )  # but it is another one where it is so clear
    assert (hear._steady(fits, path) == path).all()
    once = np.repeat([there, off], 50)
    fits[:] = -20.0
    fits[np.arange(100), once] = 0.0
    assert (hear._steady(fits, once) == once).all()


def test_who_plays_to_a_click_does_not_slip_half_a_beat() -> None:
    """An introduction that is all syncopation was followed between its beats."""
    long = 60 / 116
    true = np.arange(180) * long
    human = true + np.random.default_rng(1).normal(0, 0.006, len(true))
    slipped = np.r_[human[:18] + long / 2, human[19:]]
    found = hear.clicked(slipped)
    assert len(found) == len(true)
    assert np.abs(found - true).max() < 0.03
    # In the middle too, and where it slips by one beat less.
    middle = np.r_[human[:80], human[80:96] + long / 2, human[97:]]
    assert np.abs(hear.clicked(middle) - true).max() < 0.03


def test_who_slows_down_is_left_alone() -> None:
    steady = np.arange(120) * 0.5
    ritard = steady[-1] + np.cumsum(np.linspace(0.5, 1.1, 12))
    played = np.r_[steady, ritard]
    assert np.array_equal(hear.clicked(played), played)
    free = np.cumsum(0.5 + 0.06 * np.sin(np.arange(200) / 9))
    assert np.array_equal(hear.clicked(free), free)
    assert len(hear.clicked(steady[:20])) == 20


def test_a_bar_may_begin_with_the_file(piece: np.ndarray) -> None:
    """The first beat of the other half of a pulse was looked for a beat too late, and the right
    count was not even among the ones that were offered."""
    mono = slowed(piece)
    begins = onsets(mono)
    _, spectrum, times = pitches(mono, LONG, 480)
    ways = hear.countings(begins, np.arange(0.3, 70, 0.6), spectrum, times)
    assert ways[1][0][0] == pytest.approx(0, abs=0.01)
    assert ways[0][0][0] == pytest.approx(0.3, abs=0.01)
    odds = [hear._counted(begins, spectrum, times, at, None, None)[-1] for at in (0.0, 50.0)]
    first, later = (sum(o.chance for o in some if o.one < 0.08) for some in odds)
    assert first > later


def test_hears_a_swing() -> None:
    beats = np.arange(0.5, 20, 0.5)
    begins = np.zeros((4, int(25 * FRAMES)), np.float32)
    for half, there in ((0.6, 0.6), (0.5, 0.5), (0.4, 0.4), (None, 0.5)):
        begins[:] = 0.1
        for beat in beats:
            begins[:, round(beat * FRAMES)] = 3
            if half:
                begins[:, round((beat + 0.5 * half) * FRAMES)] = 2
        assert hear.halved(begins, beats) == pytest.approx(there, abs=0.025)
    edges = between(beats, 4, 0.6)[:5] - 0.5
    assert edges == pytest.approx([0, 0.15, 0.3, 0.4, 0.5])


def test_hears_the_key_and_the_chords(heard: hear.Heard) -> None:
    assert (heard.key.tonic, bool(heard.key.minor)) in ((4, True), (7, False))
    said = heard.harmony(1, 32).split(" | ")
    assert np.mean([a.startswith(b) for a, b in zip(said, CHORDS, strict=True)]) > 0.9


def test_hears_the_tune_and_writes_it_as_a_line(heard: hear.Heard) -> None:
    said = heard.melody(1, 4)
    assert said.count("|") == 3
    assert said.startswith("B4:1 G4:1 E4:2 |")


def test_hears_what_comes_back(heard: hear.Heard) -> None:
    letters = {bar: letter for letter, bar in heard.sections}
    assert 17 in letters
    assert 25 in letters
    assert letters[17] != letters[25] == letters[1]


def test_what_goes_over_a_bar_line_is_tied(heard: hear.Heard) -> None:
    chords, tune = [(0, "Em"), (6, "B7")], [(1.0, 4.5, 64)]
    long = hear.Heard(10, np.arange(9) / 2, 4, 0, 0.5, heard.key, 0, chords, tune, [("A", 1)], {})
    assert long.melody(1, 2) == "-:1 E4:3~ | E4:1.5 -:2.5"
    assert long.harmony(1, 2) == "Em | Em B7"


def test_a_tune_is_followed_where_it_is_there(piece: np.ndarray) -> None:
    song = Song("piece", 100)
    song.end = len(CHORDS) * 4
    track = song.track("lead", None)
    for beat, note in enumerate(sung()):
        if not 32 <= beat < 48:
            track.note(beat, note, 0.95)
    clear = hear.followed(song, track.notes, piece)
    assert clear[8:12] == [-1] * 4
    assert np.mean([digit for digit in clear if digit >= 0]) > 7
    # Another tune than the one that sounds is not there to be followed.
    for note_ in track.notes:
        note_.pitch += 6
    assert np.mean([digit for digit in hear.followed(song, track.notes, piece) if digit >= 0]) < 2


def test_the_command_tells_it(piece: np.ndarray, tmp_path: Path, monkeypatch, capsys) -> None:
    soundfile.write(tmp_path / "piece.wav", piece.T, RATE)
    monkeypatch.setattr("sys.argv", ["levare", "hear", str(tmp_path / "piece.wav")])
    assert main() == 0
    said = capsys.readouterr().out
    assert "100.0 bpm, 4/4" in said
    assert "chords  Em | C | G | D" in said


def test_silence_has_nothing_to_tell(tmp_path: Path, monkeypatch, capsys) -> None:
    soundfile.write(tmp_path / "none.wav", np.zeros((RATE * 8, 2)), RATE)
    monkeypatch.setattr("sys.argv", ["levare", "hear", str(tmp_path / "none.wav")])
    assert main() == 1
    assert "nothing sounds" in capsys.readouterr().err


def test_a_moment_is_too_little(tmp_path: Path) -> None:
    with pytest.raises(LevareError, match="less than 6 seconds"):
        hear.hear(tmp_path / "x.wav", np.ones((2, RATE), np.float32) * 0.1)


@pytest.mark.filterwarnings("error")
def test_what_has_a_bar_and_little_more_is_heard(piece: np.ndarray) -> None:
    assert hear.hear(Path("x.wav"), piece[:, : int(6.2 * RATE)]).bars < 3


def test_a_note_is_in_the_quarters_where_it_sounds_and_not_before_the_first() -> None:
    some = [Played(-1.0, -0.6, 60, 90), Played(-0.2, 0.3, 64, 90), Played(0.49, 1.0, 67, 127)]
    there = hear.struck(some, np.arange(9) / 4)
    assert not there[:, 60 - hear.LOW].any()
    assert np.flatnonzero(there[:, 64 - hear.LOW, 0]).tolist() == [0, 1]
    assert np.flatnonzero(there[:, 67 - hear.LOW, 0]).tolist() == [2, 3]
    assert np.flatnonzero(there[:, 67 - hear.LOW, 1]).tolist() == [2]
