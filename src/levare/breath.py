"""Breath: how players move a line that is written flat, measured on people, in small tables.

A score says which notes. A player adds where each phrase grows and dies, which notes lean, how
long each one is held before the next, how late it falls and when it starts to shake. Every number
of `breathe` comes from `tools/learn/breath.py`: solos of the Weimar Jazz Database for "jazz", and
the melodies of POP909 as they were played for "song". Those of `bow` come from
`tools/learn/bow.py`: 2148 notes held by strings and winds in the clips of OpenMIC-2018.
"""

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any

import numpy as np

from levare.errors import LevareError
from levare.score import VOLUME, Note, Song, Track

type Row = Any  # an array of one number for each note
type Curve = tuple[tuple[float, float], ...]

AROUND = 25  # notes: loud and high are against the ones around


@dataclass(frozen=True)
class Style:
    """Decibels, but for the last three."""

    high: float  # for an octave over the notes around
    long: float  # for twice the length
    grow: float  # from the first note of a phrase to its last
    arch: float  # in the middle of the phrase, over its ends
    first: float
    last: float
    peak: float  # a note over both of its neighbours
    valley: float  # and one under both
    wide: float  # how much more a player moves than these can tell
    leap: float  # how much of its length a note keeps before a leap, against a step
    again: float  # and before the same note
    late: Curve = ((120, 0),)  # (bpm, ms): how late what falls on the beat comes


STYLES = {
    "song": Style(
        *(1.11, 0.26, 0.05, 0.10, 0.51, -0.18, -0.09, -0.16),
        *(3.5, 1.0, 0.87),
    ),
    "jazz": Style(
        *(2.46, 0.38, -1.19, 0.12, 0.56, -1.12, 0.31, -1.26),
        *(2.0, 0.95, 0.86),
        late=((80, 23), (120, 26), (160, 22), (200, 16), (260, 5)),
    ),
}

# Where a phrase ends, by what there is after a note: a rest, or the next note at once. In powers of
# two of a beat, and the leap in octaves.
RESTED = {"rest": 2.18, "wait": -0.56, "longer": 1.59, "leap": 1.57, "long": 0.28, "bias": -2.21}
JOINED = {"wait": 1.62, "longer": 1.26, "leap": 2.33, "bias": -4.18}

SWINGS = ((80, 1.34), (120, 1.57), (160, 1.65), (200, 1.57), (260, 1.23))  # (bpm, long to short)

SHAKE = 0.35  # seconds: nobody shakes a shorter note
LONG = 0.7  # seconds: and longer than this, all of them here do
RATE = 5.2  # shakes in a second
DEPTH = 0.4  # semitones each way
AIR = 0.12  # seconds between two phrases with no rest

# What the arm does inside a note, in dB. Before a rest it dies, a little from its first moment and
# the rest in the last third of a second. After one, a bow comes in from under and grows.
DIES, GOES, GOING = -4, -9, 0.35  # over the note, at its end, and in how many seconds
GROWS: Curve = ((0, -5.5), (0.4, -2.5), (1.2, 0))  # by the seconds gone
HELD, OPENS = 0.5, 0.8  # seconds: what is shorter neither dies nor grows
REST = 0.15  # seconds: less than this is how a note is struck again, or a quick breath


def swinging(bpm: float) -> float:
    """Long to short of a pair of eighths, as soloists play it at that speed: for `swing=`."""
    return _on(SWINGS, bpm)


def _on(curve: Curve, x: float) -> float:
    return float(np.interp(x, [a for a, _ in curve], [b for _, b in curve]))


def breathe(
    song: Song,
    *names: str,
    style: str = "song",
    much: float = 1.0,
    shakes: bool | float = False,
    only: tuple[float, float] | None = None,
) -> None:
    """Plays the lines of those tracks as people do: the strength of each note, how it joins the
    next and, in jazz, how late it falls. What is written stays: no accent gets
    softer, and no ghost louder.

    `much` 0 is as written, 1 as wide as a player, 2 a ham. `shakes` adds vibrato to long notes:
    for one voice at a time, in a synth or a sample that holds still. True is that of a singer, 40
    cents each way, and 0.4 is less than half of it. Once for each track, when all of its notes are
    in it. `only` is from which beat to which one, for what was written afterwards in a piece that
    breathes already."""
    if style not in STYLES:
        raise LevareError(f"no style called {style}: there are {', '.join(STYLES)}")
    for track in _named(song, names):
        with _alone(track, only):
            if track.notes:
                _breathe(song, track, STYLES[style], much, float(shakes))


def bow(
    song: Song,
    *names: str,
    much: float = 1.0,
    blown: bool = False,
    only: tuple[float, float] | None = None,
) -> None:
    """What the right arm does inside the held notes of those tracks: the first of a phrase comes
    in from under and grows, and the last one dies away in place of being let go. `blown` is for
    winds and brass: they come in at once, and die the same. Once for each track, after `breathe`:
    it is written on the volume of the player, so a note whose volume moves already is left. `only`
    is as in `breathe`."""
    for track in _named(song, names):
        with _alone(track, only):
            _bow(song, track, much, blown)


@contextmanager
def _alone(track: Track, only: tuple[float, float] | None) -> Iterator[None]:
    """The track with its notes from one beat to another, and no other, for a while."""
    every = track.notes
    if only:
        track.notes = [note for note in every if only[0] <= note.start + 1e-6 < only[1]]
    try:
        yield
    finally:
        track.notes = every


def _named(song: Song, names: tuple[str, ...]) -> list[Track]:
    for name in names:
        if name not in song.tracks:
            raise LevareError(f"no track called {name}: there are {', '.join(song.tracks)}")
    return [song.tracks[name] for name in names if song.tracks[name].notes]


def _bow(song: Song, track: Track, much: float, blown: bool) -> None:
    # What sounds with no hole in it, in seconds: when it begins, when its last note does, its end,
    # and the end of its first one.
    heard = sorted((song.seconds(n.start), song.seconds(n.start + n.length)) for n in track.notes)
    runs: list[list[float]] = []
    for on, off in heard:
        if runs and on < runs[-1][2] + REST:
            run = runs[-1]
            run[3] = min(run[3], on) if on > run[0] + 0.02 else max(run[3], off)
            run[1] = max(run[1], on)
            run[2] = max(run[2], off)
        else:
            runs.append([on, on, off, off])
    low = False
    moved = [song.seconds(beat) for beat, number, _ in track.controls if number == VOLUME]
    for begin, last, end, first in runs:
        if low:  # what is left of the last note is over by now
            track.controls.append((song.beat(begin - 0.02), VOLUME, 100))
            low = False
        opens, dies = not blown and first - begin >= OPENS, end - last >= HELD
        if not (opens or dies) or any(begin - 0.05 <= at <= end for at in moved):
            continue
        times = np.append(np.arange(begin, end, 0.02), end)
        level = np.array([_on(GROWS, at - begin) if opens else 0.0 for at in times])
        if dies:
            done = np.clip((times - last) / (end - last), 0, 1)
            level += DIES * done + GOES * np.clip(1 - (end - times) / GOING, 0, 1) ** 2
        # Every player gives its volume 40 dB for ten times the number.
        track.controls += [
            (song.beat(float(at)), VOLUME, float(value))
            for at, value in zip(times, 100 * 10 ** (much * level / 40), strict=True)
        ]
        low = dies


def phrases(starts: Row, lengths: Row, pitches: Row) -> Row:
    """Which phrase each note of a tune belongs to, from 0."""
    return np.concatenate([[0], np.cumsum(closing(starts, lengths, pitches)[:-1])])


def closing(starts: Row, lengths: Row, pitches: Row) -> Row:
    """Which notes of a tune are the last of a phrase."""
    many = len(starts)
    if many < 2:
        return np.ones(many, bool)
    wait = np.append(np.diff(starts), 9.0)
    rest = np.maximum(wait - lengths, 0)

    def size(beats: Row) -> Row:
        return np.log2(np.clip(beats, 0.06, 8))

    around = (size(np.append(wait[0], wait[:-1])) + size(np.append(wait[1:], wait[-1]))) / 2
    signs = {
        "rest": size(rest + 0.06),
        "wait": size(wait),
        "longer": size(wait) - around,
        "leap": np.append(np.minimum(np.abs(np.diff(pitches)), 12), 0) / 12,
        "long": rest > 0.5,
        "bias": 1.0,
    }
    rested, joined = (sum(w * signs[n] for n, w in row.items()) for row in (RESTED, JOINED))
    # Notes that are all held for the same share of their time were written, not played: there the
    # share says nothing of where a phrase ends.
    share = np.round(1 - rest / wait, 2)
    usual = np.median(share)
    flat = usual > 0.7 and np.mean(share == usual) > 0.4
    odds = np.where(flat & (share >= usual) | (rest <= 0), joined, rested)
    odds[-1] = 1
    return odds > 0


def leaned(starts: Row, lengths: Row, pitches: Row, style: Style) -> Row:
    """Decibels over or under what is written, for each note of a tune."""
    many = len(starts)
    phrase = phrases(starts, lengths, pitches)
    first = np.flatnonzero(np.diff(phrase, prepend=-1))
    sizes = np.bincount(phrase)
    place = (np.arange(many) - first[phrase]) / np.maximum(sizes[phrase] - 1, 1)
    reach = np.ones(min(AROUND, many))

    def over(values: Row) -> Row:
        mean = np.convolve(values, reach, "same") / np.convolve(np.ones(many), reach, "same")
        return values - mean[:many]

    up = np.diff(pitches, prepend=pitches[0])
    then = np.diff(pitches, append=pitches[-1])
    alone = sizes[phrase] == 1
    lean = (
        style.high * over(pitches) / 12
        + style.long * over(np.log2(np.clip(lengths, 0.05, 8)))
        + np.where(alone, 0, style.grow * place + style.arch * 4 * place * (1 - place))
        + style.first * (place == 0)
        + style.last * ((place == 1) & ~alone)
        + style.peak * ((up > 0) & (then < 0))
        + style.valley * ((up < 0) & (then > 0))
    )
    return style.wide * (lean - lean.mean())


def _breathe(song: Song, track: Track, style: Style, much: float, shakes: float) -> None:
    # What starts together moves together, and the highest of it is the line.
    chords: list[list[Note]] = []
    for note in sorted(track.notes, key=lambda n: (n.start, -n.pitch)):
        if chords and note.start < chords[-1][0].start + 0.02:
            chords[-1].append(note)
        else:
            chords.append([note])
    starts = np.array([c[0].start for c in chords])
    lengths = np.array([c[0].length for c in chords])
    pitches = np.array([c[0].pitch for c in chords], float)

    lean = much * leaned(starts, lengths, pitches, style)
    # The strength of a player and its decibels: 40 for ten times the velocity.
    gain = 10 ** (lean / 40)
    # An accent is not taken back, and a ghost does not speak up.
    marks = np.array([chord[0].mark for chord in chords])
    gain = np.where(marks > 0, np.maximum(gain, 1), np.where(marks < 0, np.minimum(gain, 1), gain))
    top = max(max(n.velocity for n in c) * g for c, g in zip(chords, gain, strict=True))
    gain *= min(1, 127 / top)

    ends = closing(starts, lengths, pitches)
    late = much * _on(style.late, song.bpm)
    for index, chord in enumerate(chords):
        for note in chord:
            note.velocity = max(1, min(127, round(note.velocity * gain[index])))
            if abs(note.start - round(note.start)) < 0.02:
                note.shift += late
        if index + 1 < len(chords):
            wait = starts[index + 1] - starts[index]
            step = abs(pitches[index + 1] - pitches[index])
            _joined(song, chord, wait, step, bool(ends[index]), style, much)
    if shakes:
        for index, chord in enumerate(chords):
            then = starts[index + 1] if index + 1 < len(chords) else chord[0].start + 9
            _shaken(song, track, chord[0], then, bool(ends[index]), much * shakes)


def _joined(
    song: Song, chord: list[Note], wait: float, step: float, end: bool, style: Style, much: float
) -> None:
    """How long a note is held when the next one comes right after it."""
    keep = 1.0 if 0 < step < 3 else style.again if step == 0 else style.leap
    here = chord[0].start
    most = wait
    if end:
        beat = song.seconds(here + wait) - song.seconds(here)
        most = wait * max(0.5, 1 - AIR * min(much, 1) / beat)
    for note in chord:
        if note.length > wait:
            continue  # tied, or held under the next: it was written so
        if note.length > 0.9 * wait:
            # To strike or bow again takes some time, and not a share of a long note.
            open_ = min(1 - keep, AIR / (song.seconds(here + note.length) - song.seconds(here)))
            note.length *= 1 - min(much, 1.5) * open_
        note.length = min(note.length, most)


def _shaken(song: Song, track: Track, note: Note, then: float, end: bool, much: float) -> None:
    """Vibrato: it waits, it opens, and it is over before the next note. One that is bent into
    trembles once it is there, and one that is bent away is let be."""
    until = min(note.start + note.length, then)
    here, away = max(
        ((beat, bent) for beat, bent in track.bends if note.start <= beat < until),
        default=(note.start, 0.0),
    )
    long = song.seconds(until) - song.seconds(here)
    if away or long < SHAKE or (long < LONG and not end):
        return
    wait = max(0.15, 0.3 * long)
    times = np.arange(0, long - wait, 0.01)
    if len(times) < 10:
        return
    open_ = np.minimum(times / min(0.6, long - wait), 1)
    shake = much * DEPTH * open_ * np.sin(2 * np.pi * RATE * times)
    beats = here + (until - here) * (wait + times) / long
    track.bends += [(float(b), float(s)) for b, s in zip(beats, shake, strict=True)]
    track.bends.append((float(min(until + 0.02, then - 0.001)), 0.0))
