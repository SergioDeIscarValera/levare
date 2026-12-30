"""Many short pieces in one song: a win, a miss and a prize for a game, stings for a film.

Each section is a piece of its own, played by one band and mixed as one record. If they followed
each other as they are written, what rings at the end of one would sound under the next, and a cut
would take it from both. So the band stops after each one until the room is quiet. Then the silence
goes, and each piece comes out with all of its tail.
"""

import json
from bisect import bisect_right
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field, replace
from typing import Any, ClassVar

import numpy as np

from levare.dsp import Audio, settled
from levare.engine import LEAD_IN, RATE
from levare.errors import LevareError
from levare.files import named
from levare.loudness import loudness
from levare.rounds import RINGS, reached
from levare.score import Note, Points, Song, Track

QUIET = 60.0  # dB under the loudest moment of a piece: nothing is left of it there
LOOK = RATE // 100  # samples of a look at how loud it still is
FADE = 0.05  # seconds in which the last of a tail goes
CUT = 1.5  # seconds, where it still rings when the next piece begins
TOLD = 40.0  # dB: what is cut nearer to the loudest than this is told
REST = 0.5  # seconds of silence between two of them in the file that has them all


@dataclass
class Apart(Song):
    """A song whose sections wait for each other. Its beats are the ones that were written, and the
    clock jumps where a section begins."""

    written: Song = field(default_factory=lambda: Song("", 120))
    starts: list[float] = field(default_factory=list)  # the second where each section begins

    leads: ClassVar[float] = 0.0  # nobody hears a fader on its way to the next piece

    def _part(self, beat: float) -> int:
        """The section that a beat is in. What comes before the first one goes with it."""
        return max(0, bisect_right([at for _, at in self.sections], beat + 1e-6) - 1)

    def _wait(self, part: int) -> float:
        """How much later than written a section is played."""
        return self.starts[part] - self.written.seconds(self.sections[part][1])

    def _until(self, part: int) -> float:
        """The beat where a section ends, and nowhere for the last one."""
        return self.sections[part + 1][1] if part + 1 < len(self.sections) else float("inf")

    def seconds(self, beat: float) -> float:
        return self.written.seconds(beat) + self._wait(self._part(beat))

    def spans(self) -> list[tuple[float, float]]:
        """Without the silence that was put in: nobody is louder or softer for it."""
        return [
            (at, at + end - start)
            for at, (start, end) in zip(self.starts, self.written.spans(), strict=True)
        ]

    def lasts(self, note: Note) -> float:
        return self.written.lasts(note)

    def played(self, track: Track) -> list[tuple[float, float, int, int]]:
        out = []
        by = [list[Note]() for _ in self.sections]
        for note in track.notes:
            by[self._part(note.start)].append(note)
        for part, notes in enumerate(by):
            wait, first = self._wait(part), self.starts[part]
            # A note may go on after its section, and has to leave time to die away.
            last = self.starts[part + 1] - RINGS / 2 if part + 1 < len(self.starts) else np.inf
            for on, off, key, velocity in self.written.played(replace(track, notes=notes)):
                begin = max(first, on + wait)
                out.append((begin, max(begin + 0.02, min(off + wait, last)), key, velocity))
        return out

    def timed(self, points: Points) -> Points:
        out: list[tuple[float, float]] = []
        for part, (_, beat) in enumerate(self.sections):
            wait, until = self._wait(part), self._until(part)
            out.append((self.starts[part], reached(points, beat)))
            out += [(self.written.seconds(at) + wait, level)
                    for at, level in points if beat < at < until]  # fmt: skip
            if part + 1 < len(self.sections):
                level = _before(points, until)
                out.append((self.written.seconds(until) + wait, level))
                out.append((self.starts[part + 1] - 0.005, level))
        return out


def _before(points: Points, beat: float) -> float:
    """Where a curve had got to at a beat, if it jumps there: `reached`, from the other side."""
    return reached([(-at, level) for at, level in reversed(points)], -beat)


def apart(song: Song) -> Apart:
    """The song with as much silence after each section as the longest tail needs."""
    if not song.sections:
        raise LevareError('each section is a cue: song.form(("win", 2), ("miss", 1)) makes them')
    lost = [name for name, many in _counted(named(name) for name, _ in song.sections) if many > 1]
    if lost:
        raise LevareError(f"two cues would be the file {lost[0]}: give each a name of its own")
    beats = [beat for _, beat in song.sections]
    starts = [song.seconds(beat) + RINGS * part for part, beat in enumerate(beats)]
    return Apart(
        song.title, song.bpm, song.key, song.beats_per_bar, song.tempo, song.sections,
        song.tracks, song.sources, song.end, song, starts, silences=song.silences,
    )  # fmt: skip


def _counted(names: Iterable[str]) -> list[tuple[str, int]]:
    found = [*names]
    return [(name, found.count(name)) for name in dict.fromkeys(found)]


@dataclass
class Cue:
    name: str
    start: int  # where it was played, in samples
    stop: int  # where nothing is left of it
    place: int  # where it is in the file that has them all
    fade: int  # samples of its end that fade out
    lufs: float
    left: float  # dB under its loudest moment: what still rang where it ends

    @property
    def size(self) -> int:
        return self.stop - self.start

    def of(self, audio: Any) -> Audio:
        """What was played of it, or what a part played in it, with its end faded."""
        some = np.array(audio[:, self.start : self.stop])
        # A part may be shorter than the piece.
        some = settled(np.pad(some, ((0, 0), (0, self.size - some.shape[1]))))
        down = np.cos(np.linspace(0, np.pi / 2, self.fade, dtype=np.float32)) ** 2
        end = some[:, self.size - self.fade :] * down
        some[:, self.size - self.fade :] = end if some.dtype == np.float32 else np.rint(end)
        return some


def cut(song: Apart, made: Audio) -> list[Cue]:
    """Where each section begins and where the last of it is heard, in what was played."""
    size = made.shape[1]
    starts = [min(round(at * RATE), size) for at in song.starts]
    out, place = list[Cue](), 0
    for (name, _), start, end in zip(song.sections, starts, [*starts[1:], size], strict=True):
        if end < size:  # there a bow of the next one begins, to be in time for its beat
            end -= round(LEAD_IN * RATE)
        some = np.abs(made[:, start:end]).max(0) if end > start else np.zeros(1)
        looks = np.maximum.reduceat(some, np.arange(0, len(some), LOOK))
        if looks.max() < 1e-5:
            raise LevareError(f"nobody plays in {name}, and it is a cue: write it, or take it out")
        level = 20 * np.log10(looks / looks.max() + 1e-12)
        rings = (int(np.flatnonzero(level > -QUIET)[-1]) + 1) * LOOK
        whole = start + rings < end
        stop = min(end, start + rings + round(FADE * RATE))
        fade = min(round((FADE if whole else CUT) * RATE), (stop - start) // 2)
        left = -float(level[-3:].max()) if not whole else QUIET
        out.append(Cue(name, start, stop, place, fade, _loud(made[:, start:stop]), left))
        place += stop - start + round(REST * RATE)
    return out


def _loud(audio: Audio) -> float:
    """Its loudness, that of a stroke shorter than a second too."""
    return loudness(np.pad(audio, ((0, 0), (0, max(0, RATE - audio.shape[1])))))


def packed(cues: Sequence[Cue], audio: Any) -> Audio:
    """All of them in a file, one after another, with a short silence in between."""
    last = cues[-1]
    out = np.zeros((len(audio), last.place + last.size), audio.dtype)
    for cue in cues:
        out[:, cue.place : cue.place + cue.size] = cue.of(audio)
    return out


@dataclass
class Moved:
    """A part as it was played, to be looked at by the places of the file that has them all."""

    cues: Sequence[Cue]
    take: Any

    def __getitem__(self, key: tuple[slice, slice]) -> Any:
        rows, time = key
        cue = next(c for c in reversed(self.cues) if c.place <= time.start or c is self.cues[0])
        move = cue.start - cue.place
        return self.take[rows, max(0, time.start + move) : max(0, time.stop + move)]


def written(song: Apart, audio: Audio) -> Audio:
    """What was played without the silence that was put in, for whoever counts by the bars that were
    written."""
    spans = song.written.spans()
    out = np.zeros((len(audio), round(spans[-1][1] * RATE)), audio.dtype)
    for start, span in zip(song.starts, spans, strict=True):
        a, b = (round(at * RATE) for at in span)
        some = audio[:, round(start * RATE) :][:, : b - a]
        out[:, a : a + some.shape[1]] = some
    return out


def table(cues: Sequence[Cue]) -> str:
    """Where each one is and how loud, on a line each."""
    wide = max(len(cue.name) for cue in cues)
    return "\n".join(
        f"[cue] {cue.name:{wide}}  at {cue.place / RATE:7.3f} s, {cue.size / RATE:6.3f} s long,"
        f" {cue.lufs:5.1f} LUFS"
        for cue in cues
    )


def listed(cues: Sequence[Cue]) -> str:
    """The same for a program: seconds in the file that has them all, and LUFS."""
    return json.dumps(
        {
            cue.name: {
                "file": f"cues/{named(cue.name)}.ogg",
                "start": round(cue.place / RATE, 5),
                "length": round(cue.size / RATE, 5),
                "lufs": round(cue.lufs, 1),
            }
            for cue in cues
        },
        indent=2,
        ensure_ascii=False,
    )
