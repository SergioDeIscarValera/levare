"""A salsa band, on its side of the clave."""

import pytest

from levare.clave import montuno, percussion, tumbao
from levare.drums import Drums, kit
from levare.engine import Sfz
from levare.errors import LevareError
from levare.score import Song, chord, pitch

CHORDS = "Gm7 | Cm7 | F7 | Bbmaj7"
SIDES = {3: (0, 1.5, 3), 2: (1, 2)}


def struck(part: str, side: int, bars: int = 4) -> dict[str, list[float]]:
    """When each piece is struck."""
    song = Song("hands", 184)
    percussion(Drums(song, "jazz-full"), 8, bars, part, side)
    out: dict[str, list[float]] = {}
    for track in song.tracks.values():
        for note in track.notes:
            out.setdefault(kit(track)[note.pitch], []).append(note.start - 8)
    return out


@pytest.mark.parametrize("side", [3, 2])
def test_the_clave_never_turns_round(side: int) -> None:
    other = 5 - side
    wanted = [
        bar * 4 + at
        for bar in range(4)
        for at in SIDES[side if bar % 2 == 0 else other]
    ]  # fmt: skip
    assert struck("tune", side)["claves"] == wanted
    # The low drum answers on the side of three alone.
    low = {beat // 4 % 2 for beat in struck("chorus", side)["conga_low"]}
    assert low == {0 if side == 3 else 1}


def test_the_shell_of_the_timbales_is_the_one_that_is_written_everywhere() -> None:
    # The first of the four timbale patterns of the Wikipedia, in its side of three and of two.
    shell = [0, 1, 1.5, 2.5, 3.5, 4, 5, 6, 6.5, 7.5]
    assert struck("tune", 3, 2)["sidestick"] == shell


def test_a_chorus_has_the_two_bells_and_no_stroke_is_as_hard_as_the_next() -> None:
    chorus = struck("chorus", 3)
    assert {"cowbell", "bell", "guiro"} <= set(chorus)
    assert "sidestick" not in chorus
    song = Song("hands", 184)
    percussion(Drums(song, "jazz-full"), 0, 8)
    slaps = [
        n.velocity for n in song.tracks["percussion"].notes if n.pitch == 62 and n.start % 4 == 1
    ]
    assert len(set(slaps)) > 4
    assert all(note.start * 2 == round(note.start * 2) for note in song.tracks["percussion"].notes)


def test_the_bass_is_not_on_the_one_and_says_the_chord_that_comes() -> None:
    song = Song("bass", 184)
    bass = song.track("bass", Sfz("bass"))
    tumbao(bass, 0, CHORDS, then="D7")
    starts = [note.start for note in bass.notes]
    assert starts == [0, 1.5, 3, 5.5, 7, 9.5, 11, 13.5, 15]
    roots = [note.pitch % 12 for note in bass.notes if note.start % 4 == 3]
    assert roots == [pitch(f"{name}1") % 12 for name in ("C", "F", "Bb", "D")]
    held = [note for note in bass.notes if note.start == 3]
    assert held[0].start + held[0].length > 4
    assert min(note.pitch for note in bass.notes) >= pitch("E1")


def test_a_busy_bass_walks_into_every_other_bar() -> None:
    song = Song("bass", 184)
    bass = song.track("bass", Sfz("bass"))
    tumbao(bass, 0, CHORDS, busy=True)
    assert [note.start for note in bass.notes if 7 <= note.start <= 8] == [7, 7.5, 8]


@pytest.mark.parametrize("side", [3, 2])
def test_a_montuno_agrees_with_the_clave_and_with_its_chords(side: int) -> None:
    song = Song("piano", 184)
    piano = song.track("piano", Sfz("piano"))
    montuno(piano, 0, CHORDS, side)
    starts = sorted({note.start for note in piano.notes})
    three, two = [0.5, 1.5, 2.5, 3.5], [0, 1, 1.5, 2.5, 3.5]
    first, second = (three, two) if side == 3 else (two, three)
    assert [beat for beat in starts if beat < 8] == [*first, *(beat + 4 for beat in second)]
    names = CHORDS.split(" | ")
    for note in piano.notes:
        bar = int((note.start + 0.5) // 4) % 4  # the last eighth is of the chord that comes
        assert note.pitch % 12 in {key % 12 for key in chord(names[bar])}
    tops = [max(n.pitch for n in piano.notes if n.start == beat) for beat in starts]
    assert max(tops) - min(tops) <= 19


def test_what_a_salsa_does_not_have_is_said() -> None:
    song = Song("hands", 184)
    with pytest.raises(LevareError, match="tune, chorus, solo"):
        percussion(Drums(song), 0, 4, "verse")
    with pytest.raises(LevareError, match="side of 3 or on its side of 2"):
        percussion(Drums(song), 0, 4, side=1)
