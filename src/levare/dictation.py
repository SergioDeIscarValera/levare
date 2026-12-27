"""Takes a recording down as a score: a part for each thing that `apart` tells from the others, with
the notes of `notes` in the beats and the bars of `hear`. Whoever looks at it sees a `Song`, as if
it had been written here."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np

from levare import apart, notes
from levare.dsp import Audio
from levare.files import taped
from levare.hear import SILENT, Heard, hear, loudest
from levare.notes import Played
from levare.score import Note, Song, Track

type Table = Any

FOUR, THREE = 4, 3  # parts of a beat that somebody writes in
RARE = 0.25  # how much better a beat has to go in three, as a share of one part, to be written so
OFTEN = 0.25  # of its beats, the ones that have to
SHORT = 1 / 8  # of a beat: the shortest that a note is written


def take(
    path: Path,
    one: float | None = None,
    bpm: float | None = None,
    whole: bool = False,
    say: Callable[[str], object] = lambda _: None,
) -> Song:
    """The score of a recording. With `whole` it is one part, for who plays alone: a stem, or
    somebody at a piano. `one` and `bpm` are those of `hear`."""
    audio = taped(path)
    found = hear(path, audio, one, bpm, whole, say)
    song = Song(path.stem, found.bpm, f"{found.key.letter} {found.key.name}", found.meter)
    song.sections = [(letter, (bar - 1.0) * found.meter) for letter, bar in found.sections]
    for name, some in _parts(found, path, audio, say):
        written(song.track(name, None), notes.played(some), found)
    song.end = float(found.bars * found.meter)
    return song


def _parts(
    found: Heard, path: Path, audio: Audio, say: Callable[[str], object]
) -> list[tuple[str, Audio]]:
    """Who has notes: the drums have none, nor who can hardly be heard."""
    if found.whole:
        return [("all", audio)]
    parts = apart.apart(audio, say, path)
    names: dict[str, tuple[str, ...]] = {"rest": ("rest", "voice"), "bass": ("bass",)}
    if found.voice:
        names = {"voice": ("voice",), "rest": ("rest",), "bass": ("bass",)}
    some = {name: apart.only(parts, *those) for name, those in names.items()}
    floor = loudest(parts) * 10 ** (-SILENT / 10)
    return [(name, one) for name, one in some.items() if loudest(one) > floor]


def written(track: Track, some: list[Played], found: Heard) -> None:
    """Notes in seconds as notes of a score: each where somebody would have written it, and how far
    from there it was played as its `shift`. What sounds before the first bar is left out."""
    count = np.arange(len(found.beats)) - found.first
    # A beat before the first and after the last are as long as the one beside them.
    lines = np.r_[2 * found.beats[0] - found.beats[1], found.beats]
    lines = np.r_[lines, 2 * lines[-1] - lines[-2]]
    count = np.r_[count[0] - 1, count, count[-1] + 1]
    begins = np.interp([note.begins for note in some], lines, count)
    ends = np.interp([note.ends for note in some], lines, count)
    pace = 60_000 / found.bpm  # milliseconds in a beat
    for note, at, end, place in zip(some, begins, ends, _places(begins), strict=True):
        if -1e-6 <= place < found.bars * found.meter:
            long = max(SHORT, float(end - at))
            off = float(at - place) * pace
            track.notes.append(Note(abs(float(place)), long, note.pitch, note.hard, off))
    track.notes.sort(key=lambda note: (note.start, note.pitch))


def _places(begins: Table) -> Table:
    """The nearest quarter of a beat of each note. The nearest third in the beats that go better in
    three, if they are many of those where it can be told: one alone is a hand that was late."""
    if not len(begins):
        return begins
    places = [np.round(begins * parts) / parts for parts in (FOUR, THREE)]
    off = [np.abs(begins - some) for some in places]
    beat = np.floor(begins + 0.1).astype(int)
    beat -= beat.min()
    many, four, three = (np.bincount(beat, weights) for weights in (None, *off))
    told = np.bincount(beat, np.abs(begins - np.round(begins)) > 0.1) > 0
    better = told & (three < four - RARE / 12 * many)
    if better.sum() < OFTEN * told.sum():
        better[:] = False
    return np.where(better[beat], places[1], places[0])
