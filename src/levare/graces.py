"""The ornaments of a tune: a trill, a flick of a finger, a sob. Each goes by the clock and not by
the beat, because a finger is as fast in a slow air as in a dance.

What is blown or bowed does them inside one breath, so there the wheel moves and nothing is struck
again. What is struck, plucked or has keys plays them as notes.
"""

import re
from collections.abc import Collection
from dataclasses import replace
from typing import TYPE_CHECKING

from levare.errors import LevareError

if TYPE_CHECKING:
    from levare.score import Note, Track

FLICK = 0.045  # seconds that a finger is off its hole
MOVE = 0.012  # to go from one note to the other
WAIT = 0.09  # of the note alone, before a trill begins
TRILL = 0.092, 0.064  # each of its notes, the first ones and the last
SLIDE = 0.09  # to come up from below
SOB = 0.07  # what the voice breaks upwards in
HOLDS = 5  # the digit of `held` from which it is breath or bow that makes the sound
KEYED = re.compile(r"organ|accordion|harmonium|bandoneon|concertina|melodica", re.IGNORECASE)


def breathes(instrument: object) -> bool:
    """Whether its notes can move inside one breath or one bow."""
    from levare import atlas
    from levare.engine import Sfz, Surge

    if not isinstance(instrument, Sfz | Surge) or KEYED.search(instrument.name):
        return False
    try:
        place = atlas.of(instrument)
    except LevareError:  # it is not here
        return True
    return place is None or place.digits[list(atlas.TRAITS).index("held")] >= HOLDS


def beside(key: int, scale: Collection[int], way: int) -> int:
    """How far the next note is, up or down, of those that the line uses: a semitone or a tone."""
    return way * (1 if (key + way) % 12 in scale else 2)


def grace(track: "Track", note: "Note", marks: str, scale: Collection[int]) -> None:
    """Plays a note with its ornaments: `Track.line` says what each letter is."""
    second = track.pace(note.start) / 60  # beats in one
    long = note.length / second
    up, down = beside(note.pitch, scale, 1), beside(note.pitch, scale, -1)
    if "k" in marks:
        note.length *= 0.8 if long < 1 else 1 - 0.2 / long
        long = note.length / second
    # Where it goes, in seconds from its beginning, and for how long.
    away: list[tuple[float, float, int]] = []
    if "c" in marks:
        away.append((0, FLICK, up))
    if "m" in marks:
        away.append((min(0.055, long / 4), min(0.055, long / 4), up))
    if "r" in marks and long > 6 * FLICK:
        away += [(long / 3, FLICK, up), (2 * long / 3, FLICK, down)]
    if "t" in marks:
        at, turn = min(WAIT, long / 4), TRILL[0]
        while at + 2 * turn <= max(long - turn, 0.2 * long):
            away.append((at, turn, up))
            at += 2 * turn
            turn = max(TRILL[1], turn * 0.93)
    if not breathes(track.instrument):
        _struck(track, note, away, second)
        away = []
    curve = [(at + shift, by) for at, for_, step in away
             for shift, by in ((0, 0), (MOVE, step), (for_, step), (for_ + MOVE, 0))]  # fmt: skip
    if away and away[0][0] == 0:
        curve[:2] = [(0, up)]
    if "g" in marks:
        curve = [(0, -1), (SLIDE, 0), *(one for one in curve if one[0] > SLIDE)]
    if "k" in marks:
        curve = [one for one in curve if one[0] < long - SOB - MOVE]
        curve += [(long - SOB, 0), (long - SOB / 3, up + 1), (long, up + 1)]
    if curve:
        _wheel(track, note, [(at * second, by) for at, by in curve])


def _struck(
    track: "Track", note: "Note", away: list[tuple[float, float, int]], second: float
) -> None:
    """A note, the other, and the note again: each of them struck, and the others a little less."""
    end, now = note.start + note.length, note.start
    softer = max(1, note.velocity - 10)
    pieces: list[Note] = []
    for at, long, step in away:
        begin, back = note.start + at * second, note.start + (at + long) * second
        if begin > now:
            pieces.append(replace(note, start=now, length=begin - now))
        pieces.append(
            replace(note, start=begin, length=back - begin, pitch=note.pitch + step, mark=0)
        )
        now = back
    if not pieces:
        return
    pieces.append(replace(note, start=now, length=end - now))
    main = [one for one in pieces if one.pitch == note.pitch]
    for one in pieces:
        one.velocity = note.velocity if one is main[0] else softer
    # The note that was written is the last one, so that what ties to it finds it.
    note.start, note.length, note.velocity = now, end - now, main[-1].velocity
    track.notes[track.notes.index(note) : track.notes.index(note)] = pieces[:-1]


def _wheel(track: "Track", note: "Note", curve: list[tuple[float, float]]) -> None:
    """The wheel goes there and is back where it was for the next note."""
    before = max((one for one in track.bends if one[0] <= note.start + 1e-6), default=(0.0, 0.0))[1]
    points = [(note.start + at, before + by) for at, by in curve]
    if curve[0][0] == 0 and curve[0][1]:  # it is there before the note begins
        points[0] = (max(0.0, note.start - 0.01), before + curve[0][1])
        points.insert(1, (note.start, before + curve[0][1]))
    track.bend(*points)
    if curve[-1][1]:
        track.bend((note.start + note.length + 0.01, before))
