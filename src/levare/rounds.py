"""Music that goes round for ever: a game, a web page, a stream that waits.

A loop that is cut from bar to bar clicks, or loses what still rang at its end. So here the band
gets to the end of the loop and goes on, with its first bars again, under what was still ringing.
By then both turns sound the same, and that is where the jump is hidden: far from the bar line,
from the notes that somebody plays a little early, and from the last chord of the introduction.
"""

import itertools
from collections.abc import Sequence
from dataclasses import dataclass, replace
from typing import Any

import numpy as np

from levare.dsp import Audio
from levare.engine import RATE
from levare.errors import LevareError
from levare.loudness import loudness
from levare.mix import Desk
from levare.score import Events, Points, Song, Track
from levare.tape import whole

RINGS = 6.0  # seconds: what sounded before has died away by then
SOON = 0.05  # beats: a fader that is somewhere else in the next turn gets there in so much
FOLD = 0.02  # seconds that one turn takes to give way to the other
LEAST, FURTHEST = 0.1, 1.1  # seconds before the jump where that may be
AFTER = 0.5  # seconds that go on after the jump, for a player that is late
ALIKE = 1.5  # LU that one turn may be louder than the other where they meet


@dataclass
class Round(Song):
    """A song whose last sections go round. Its notes are written once, and who plays it hears the
    first bars of the loop again after its end."""

    first: float = 0.0  # the beat that it goes back to
    more: float = 0.0  # beats that are played again

    @property
    def stops(self) -> float:
        return self.end + self.more

    def seconds(self, beat: float) -> float:
        if beat <= self.end:
            return super().seconds(beat)
        again = super().seconds(self.first + beat - self.end) - super().seconds(self.first)
        return super().seconds(self.end) + again

    def events(self, track: Track) -> Events:
        turn = replace(
            track, notes=[*track.notes], controls=[*track.controls], bends=[*track.bends]
        )
        # What a foot or a wheel had been left at when the loop began, it is left at again.
        for number in {number for _, number, _ in track.controls}:
            if held := [c for c in track.controls if c[1] == number and c[0] <= self.first]:
                turn.controls.append((self.end, number, max(held, key=lambda c: c[0])[2]))
        if track.bends:
            held_ = [b for b in track.bends if b[0] <= self.first]
            turn.bends.append((self.end, max(held_, key=lambda b: b[0])[1] if held_ else 0.0))
        return super().events(turn.copy(self.first, self.first + self.more, self.end))

    def along(self, points: Points) -> Points:
        turn = self.end - self.first
        last = self.first + self.more
        return [
            *(point for point in points if point[0] < self.end - SOON),
            (self.end - SOON, reached(points, self.end - SOON)),
            (self.end, reached(points, self.first)),
            *((beat + turn, value) for beat, value in points if self.first < beat < last),
            (self.stops, reached(points, last)),
        ]

    def repeated(self, beats: Sequence[float]) -> Sequence[float]:
        turn, last = self.end - self.first, self.first + self.more
        return [*beats, *(beat + turn for beat in beats if self.first <= beat < last)]


def reached(points: Points, beat: float) -> float:
    """Where a curve is at a beat, and where it goes on from if it jumps there."""
    for (a, x), (b, y) in itertools.pairwise(points):
        if a <= beat < b:
            return x + (y - x) * (beat - a) / (b - a)
    return points[0][1] if beat < points[0][0] else points[-1][1]


def rounded(song: Song, desk: Desk, loop: str | Sequence[str]) -> tuple[Round, Desk]:
    """The song up to the end of the sections in `loop`, that go round, and the desk for it."""
    names = [name for name, _ in song.sections]
    asked = [loop] if isinstance(loop, str) else [*loop]
    if lost := [name for name in asked if name not in names]:
        raise LevareError(
            f"no section called {', '.join(lost)} to go round. There are {names}"
            if names else 'a loop goes by sections: song.form(("loop", 8)) makes one'
        )  # fmt: skip
    places = [names.index(name) for name in asked]
    if not places or places != [*range(places[0], places[0] + len(places))]:
        raise LevareError(f"a loop is one section or some that follow each other, as in {names}")
    first, after = song.sections[places[0]][1], places[-1] + 1
    end = song.sections[after][1] if after < len(names) else song.end
    begin, more = song.seconds(first), 0.0
    while more < end - first and song.seconds(first + more) - begin < RINGS:
        more += song.beats_per_bar
    kept = {
        name: replace(
            track,
            notes=[note for note in track.notes if note.start < end - 1e-6],
            controls=[some for some in track.controls if some[0] < end - 1e-6],
            bends=[some for some in track.bends if some[0] < end - 1e-6],
        )
        for name, track in song.tracks.items()
    }
    out = Round(
        song.title, song.bpm, song.key, song.beats_per_bar,
        [step for step in song.tempo if step[0] < end - 1e-6],
        song.sections[:after], kept, song.sources, end, first, min(more, end - first),
    )  # fmt: skip
    here = [one for one in song.silences if one[0] < end - 1e-6]
    # And once more in the turn that comes after.
    again = [(end + at - first, beats) for at, beats in here if first <= at < first + more]
    out.silences = here + again
    gone = names[after:]
    return out, replace(
        desk,
        scenes={name: move for name, move in desk.scenes.items() if name not in gone},
        arc={name: move for name, move in desk.arc.items() if name not in gone},
        master=replace(desk.master, fade=None, length=None),
    )


@dataclass
class Seam:
    """Where a render jumps back, in samples."""

    start: int  # what is here
    stop: int  # sounds as what is here
    first: int  # where the first bar of the loop is, the second time
    fold: int  # how long before both of them the two turns are sewn
    louder: float  # LU that the second turn is over the first one there
    apart: float  # dB under the music: how much they differ

    def sew(self, audio: Audio) -> Audio:
        """The audio up to the jump and a little more, that is what comes after the other end."""
        audio, wide = whole(audio), round(FOLD * RATE)
        there, here = self.stop - self.fold, self.start - self.fold
        weight = np.linspace(0, 1, wide, dtype=np.float32)
        old, new = _cut(audio, there - wide, there), _cut(audio, here - wide, here)
        both = old * (1 - weight) + new * weight
        if audio.dtype != np.float32:
            both = np.rint(both)
        after = _cut(audio, here, self.start + round(AFTER * RATE))
        before = _cut(audio, 0, there - wide)
        return np.concatenate([before, both.astype(audio.dtype), after], axis=1)

    def turn(self, sewn: Audio) -> Audio:
        """One turn alone, from its first bar, whose end goes on in its beginning."""
        return np.concatenate(
            [sewn[:, self.first : self.stop], sewn[:, self.start : self.first]], axis=1
        )


def _cut(audio: Audio, start: int, stop: int) -> Any:
    """From one sample to another, with silence where there is no audio."""
    some = audio[:, max(0, start) : max(0, stop)]
    return np.pad(some, ((0, 0), (max(0, -start), max(0, stop - max(start, 0) - some.shape[1]))))


def seam(song: Round, made: Audio) -> Seam:
    """Where two turns of a render are most alike, a little before the jump."""
    long = round((song.seconds(song.end) - song.seconds(song.first)) * RATE)
    first = round(song.seconds(song.end) * RATE)
    stop = round(song.seconds(song.stops) * RATE)
    wide, reach = round(FOLD * RATE), round(FURTHEST * RATE)
    reach = min(reach, (stop - first) // 2)
    new, old = (whole(_cut(made, end - reach - wide, end)) for end in (stop, stop - long))
    lost, there = ((np.asarray(some, float) ** 2).sum(0).cumsum() for some in (new - old, old))
    folds = np.arange(min(round(LEAST * RATE), reach), reach + 1, wide // 4)
    ends = new.shape[1] - folds
    costs = lost[ends - 1] - lost[ends - wide]
    best = int(costs.argmin())
    near = there[ends[best] - 1] - there[ends[best] - wide]
    apart = 10 * np.log10((costs[best] + 1e-12) / (near + 1e-12))
    louder = loudness(new) - loudness(old)
    return Seam(
        stop - long, stop, first, int(folds[best]),
        float(louder) if np.isfinite(louder) else 0.0, float(apart),
    )  # fmt: skip
