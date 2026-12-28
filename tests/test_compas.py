"""Flamenco: everybody on the same compas."""

import numpy as np
import pytest

from levare import compas
from levare.engine import Sfz
from levare.errors import LevareError
from levare.score import Song, pitch


def struck(track, beats, times=1):
    """How hard each half of a beat is, on the mean of all the times round."""
    out = np.zeros(2 * beats)
    for note in track.notes:
        at = note.start % beats * 2
        if at == round(at):
            out[round(at)] = max(out[round(at)], note.velocity)
    return out


@pytest.mark.parametrize("palo", compas.PALOS)
def test_everybody_leans_on_the_accents_of_the_compas(palo):
    said = compas.PALOS[palo]
    rows = [*said.full, *said.holes, *said.strums.values(), said.low, said.slap]
    assert {len(row) for row in rows} == {2 * said.beats}
    song = Song("t", 180, beats_per_bar=said.beats)
    compas.palmas(song, 0, 2, palo)
    guitar = song.track("guitar", Sfz("any"))
    assert compas.rasgueo(guitar, 0, "A | Bb", palo, "A", velocity=90) == 2 * said.beats
    on = [round(2 * beat) for beat in said.accents]
    for track in (song.tracks["palmas"], guitar):
        hard = struck(track, said.beats)
        off = [i for i in range(2 * said.beats) if i not in on]
        assert hard[on].mean() > hard[off].mean() + 8, (palo, track)


def test_two_people_clap_and_neither_is_the_other():
    song = Song("t", 200, beats_per_bar=12)
    compas.palmas(song, 12, 1, "bulerias")
    one, two = song.tracks["palmas"], song.tracks["palmas 2"]
    assert all(note.start % 1 == 0 for note in one.notes)
    assert all(note.start % 1 == 0.5 for note in two.notes)
    assert one.instrument.controls != two.instrument.controls
    compas.palmas(song, 24, 1, "bulerias", "hits")
    late = [note.start - 24 for note in one.notes if note.start >= 24]
    assert late == [0, 3, 6, 8, 10]
    with pytest.raises(LevareError, match="bulerias, solea"):
        compas.palmas(song, 0, 1, "polka")


def test_a_string_that_is_struck_again_leaves_what_it_sounded():
    song = Song("t", 200, beats_per_bar=12)
    guitar = song.track("guitar", Sfz("any"))
    compas.rasgueo(guitar, 0, "Dm:3 C:3 Bb:4 A:2", capo=2, bpm=200)
    assert min(note.pitch for note in guitar.notes) == pitch("A2") + 2
    last = {}
    for note in sorted(guitar.notes, key=lambda one: one.start):
        if note.pitch in last and note.start > last[note.pitch].start:
            before = last[note.pitch]
            assert before.start + before.length <= note.start + 1e-6
        last[note.pitch] = note
    ends = [note for note in guitar.notes if note.start == 10]
    assert {note.pitch - 2 for note in ends} == {pitch(p) for p in ("A2", "E3", "A3", "C#4", "E4")}


def test_the_thumb_walks_under_a_note_that_never_stops():
    song = Song("t", 100, beats_per_bar=4)
    guitar = song.track("guitar", Sfz("any"))
    assert compas.tremolo(guitar, 4, "E5:2 -:1 F5:1", "A2 E3") == 8
    thumb = [(note.start, note.pitch) for note in guitar.notes if note.pitch < 60]
    assert thumb == [(4, 45), (5, 52), (6, 45), (7, 52)]
    tune = [note for note in guitar.notes if note.pitch > 60]
    assert len(tune) == 12
    assert {note.pitch for note in tune if note.start < 6} == {76}


def test_the_box_has_a_low_and_a_dry_edge():
    song = Song("t", 180, beats_per_bar=4)
    compas.cajon(song, 0, 1, "tangos", "light")
    keys = {note.pitch for note in song.tracks["cajon"].notes}
    assert keys == {60, 62}
