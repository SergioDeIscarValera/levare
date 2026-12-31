"""The score: tracks of notes in beats, written out as MIDI in real time."""

import bisect
import io
import itertools
import math
import re
import zlib
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field, replace
from functools import lru_cache
from typing import Any, ClassVar

import mido

STEPS = {"c": 0, "d": 2, "e": 4, "f": 5, "g": 7, "a": 9, "b": 11}
NAMES = ["C", "C#", "D", "Eb", "E", "F", "F#", "G", "G#", "A", "Bb", "B"]
CHORDS = {
    "": (0, 4, 7), "m": (0, 3, 7), "5": (0, 7), "6": (0, 4, 7, 9), "m6": (0, 3, 7, 9),
    "7": (0, 4, 7, 10), "maj7": (0, 4, 7, 11), "m7": (0, 3, 7, 10), "mmaj7": (0, 3, 7, 11),
    "dim": (0, 3, 6), "dim7": (0, 3, 6, 9), "m7b5": (0, 3, 6, 10), "aug": (0, 4, 8),
    "sus2": (0, 2, 7), "sus4": (0, 5, 7), "7sus4": (0, 5, 7, 10), "add9": (0, 4, 7, 14),
    "madd9": (0, 3, 7, 14), "9": (0, 4, 7, 10, 14), "maj9": (0, 4, 7, 11, 14),
    "m9": (0, 3, 7, 10, 14), "7b9": (0, 4, 7, 10, 13), "7#9": (0, 4, 7, 10, 15),
    "13": (0, 4, 7, 10, 14, 21), "m11": (0, 3, 7, 10, 14, 17),
    "9sus4": (0, 5, 7, 10, 14), "13sus4": (0, 5, 7, 10, 14, 21), "69": (0, 4, 7, 9, 14),
    "m69": (0, 3, 7, 9, 14), "maj13": (0, 4, 7, 11, 14, 21), "m13": (0, 3, 7, 10, 14, 21),
    "7b5": (0, 4, 6, 10), "7#5": (0, 4, 8, 10), "7#11": (0, 4, 7, 10, 18),
    "maj7#11": (0, 4, 7, 11, 18), "7b13": (0, 4, 7, 10, 20),
}  # fmt: skip
# What people do was counted with fewer kinds. These go by the nearest of those.
COUNTED = {
    "9sus4": "7sus4", "13sus4": "7sus4", "69": "6", "m69": "m6", "maj13": "maj9", "m13": "m11",
    "7b5": "7", "7#5": "7", "7#11": "9", "maj7#11": "maj7", "7b13": "7",
}  # fmt: skip
type Pitches = int | str | Sequence[int | str]
type Events = list[tuple[float, mido.Message]]  # each with its second
type Points = Sequence[tuple[float, float]]  # of a curve: a beat, or a second, and its value

VOLUME = 7  # the control that every player obeys, 100 if nobody touches it
PEDAL = 64  # the one of the right foot of a pianist, down from 64
USUAL, MOST = 2, 24  # semitones: where a wheel goes when nobody says, and where none goes past
ON, STAYS = 0.25, 0.1  # semitones from a note that are that note, and seconds for it to be one
ORNAMENTS = "tmcrgk"  # the letters of `levare.graces`
STROKES = "D d U u x b a 1 2 3 4 5 6 . -"  # of the right hand, in `Track.strums`
HARD = {"D": 0, "d": 14, "U": 8, "u": 20, "x": 16, "b": 6, "a": 10}  # how much softer each one is
PLUCKED = 8  # and one string alone, that a finger takes
FINE = 4  # steps in each semitone of a bend, at least: fewer are heard as steps
REACH = 101, 100, 6  # the controls that say it: which setting, in two parts, and its value
TICKS = 9600  # to the second: MIDI is written at 60 bpm, so a tick is a tenth of a millisecond


def pitch(name: int | str) -> int:
    """'C4' is 60. A number passes as it is."""
    if isinstance(name, int):
        return name
    found = re.fullmatch(r"([A-Ga-g])([#b]*)(-?\d)", name)
    if not found:
        marked = re.fullmatch(r"([A-Ga-g][#b]*-?\d)(\D+)", name)
        said = f", as {marked[1]}:1{marked[2]}" if marked else ""
        raise ValueError(f"not a note: {name}" + (said and f". A mark goes after a length{said}"))
    step, marks, octave = found.groups()
    return STEPS[step.lower()] + marks.count("#") - marks.count("b") + 12 * (int(octave) + 1)


def spelled(step: int, minor: int = 0) -> str:
    """How the key on one of the twelve notes is written: with fewer marks, and none twice."""
    return NAMES[step] if minor else {"C#": "Db", "G#": "Ab"}.get(NAMES[step], NAMES[step])


def parted(name: str) -> tuple[str, str]:
    """The root of a chord and its kind: 'F#m7' is F# and m7."""
    found = re.fullmatch(r"([A-Ga-g](?:#+|b+)?)([^/]*)(/.*)?", name)
    if not found or found[2] not in CHORDS:
        raise ValueError(f"not a chord: {name!r}. The kinds are {', '.join(CHORDS)}")
    return found[1], found[2]


def chord(name: str, octave: int = 3) -> list[int]:
    """'F#m7' or 'C/E', from its root in that octave. A slash bass goes an octave below."""
    root, kind = parted(name)
    bass = name.partition("/")[2]
    notes = [pitch(f"{root}{octave}") + step for step in CHORDS[kind]]
    return ([pitch(f"{bass}{octave - 1}")] if bass else []) + notes


SPARED = 0, 7, 2, 5, 6, 9, 11, 10  # semitones over the root, from who is missed the least


def voiced(
    name: str,
    near: Sequence[int | str] | int | str,
    low: int | str = 48,
    high: int | str = 76,
    wide: bool = False,
    most: int = 0,
) -> list[int]:
    """The inversion of the chord that moves least from the one before, `near`: `[]` the first time,
    or a pitch to be around. It stays from `low` to `high`, "C3" or 48. `wide` spreads it: the
    second, the third or both the second and the fourth from the top go an octave down where that
    parts notes that rub. Closed, a thirteenth is six notes of the scale side by side. With no more
    than `most` notes it leaves out who says least of it, where a bass has the root already."""
    low, high = pitch(low), pitch(high)
    around = [pitch(near)] if isinstance(near, int | str) else sorted(map(pitch, near))
    root, *over = chord(name.partition("/")[0])
    steps = {(note - root) % 12 for note in over} | {0}
    for least in SPARED if most else ():
        if len(steps) > most:
            steps.discard(least)
    classes = sorted((root + step) % 12 for step in steps)
    options = []
    for start in range(low, low + 12):
        notes: list[int] = []
        at = start
        while len(notes) < len(classes):
            if at % 12 in classes and at % 12 not in {n % 12 for n in notes}:
                notes.append(at)
            at += 1
        if notes[-1] <= high:
            options.append(notes)
    if wide:
        drops = [d for d in ((2,), (3,), (2, 4)) if max(d) <= len(classes)]
        for top in range(low, high - 11):  # closed and over the reach, a drop may bring it in
            close = [at for at in range(top, top + 12) if at % 12 in classes]
            for drop in drops:
                spread = sorted(at - 12 * (len(close) - i in drop) for i, at in enumerate(close))
                if low <= spread[0] and spread[-1] <= high:
                    options.append(spread)
    if not options:
        raise ValueError(f"no way to spread {name} between {low} and {high}: give it an octave")
    target = around or [(low + high) // 2]

    def cost(notes: list[int]) -> float:
        middle = abs(sum(notes) / len(notes) - sum(target) / len(target))
        moves = sum(min(abs(n - t) for t in target) for n in notes)
        if most:  # few notes, and all of them heard
            return middle + (moves if around else 0) + 4 * _rubs(notes)
        return moves + middle + (_rubs(notes) if wide else 0)

    return min(options, key=cost)


def _rubs(notes: list[int]) -> float:
    """What a voicing costs for its notes that are too near: three inside a major third, two that
    are a semitone apart, or a semitone and an octave, and any two that are low and close."""
    three = sum(c - a <= 4 for a, c in zip(notes, notes[2:], strict=False))
    apart = [b - a for a, b in itertools.combinations(notes, 2)]
    deep = sum(b - a < 5 and a < 50 for a, b in itertools.pairwise(notes))
    return 6 * three + 2 * apart.count(1) + 5 * apart.count(13) + 3 * deep


def lasts(said: str) -> float:
    """The beats that a word of a line lasts, `1.5` or `1/3`, whatever its marks. Nothing is one."""
    over, _, under = said.rstrip(f"!?~{ORNAMENTS}").partition("/")
    return float(over or 1) / float(under or 1)


def loose(who: str, wide: int) -> int:
    """Something from -wide to wide, always the same for the same words: no two strokes of a hand
    are as hard, and a song rendered again is the same song."""
    return zlib.crc32(who.encode()) % (2 * wide + 1) - wide


def _whole(beat: float) -> float:
    """Three thirds of a beat are one, and not a hair less."""
    near = round(beat * 960) / 960
    return near if abs(near - beat) < 1e-9 else beat


@dataclass
class Note:
    start: float
    length: float
    pitch: int
    velocity: int
    shift: float = 0.0  # milliseconds, on top of the feel of the track
    mark: int = 0  # 1 is an accent and -1 a ghost, as they were written


@dataclass
class Track:
    name: str
    instrument: object
    late: float = 0.0  # milliseconds behind the beat, all of it: a feel, not a jitter
    swing: float = 1.0  # long to short of a pair of eighths: 1 straight, 2 a triplet
    grid: float = 1.0  # beats a swung pair lasts: 1 swings eighths, 0.5 sixteenths
    notes: list[Note] = field(default_factory=list)
    controls: list[tuple[float, int, float]] = field(default_factory=list)
    bends: list[tuple[float, float]] = field(default_factory=list)
    lines: list[float] = field(default_factory=list)  # the beats where a line drew its bars
    tied: dict[int, tuple[float, Note]] = field(default_factory=dict, repr=False)  # till what beat
    song: "Song | None" = field(default=None, repr=False, compare=False)  # whose clock it goes by
    graced: bool = False  # it has ornaments, that go by when a note is heard
    piece: str = ""  # of a drum kit, if that is what it plays and its sound is of no kit

    def note(
        self,
        start: float,
        what: Pitches,
        length: float,
        velocity: float = 90,
        shift: float = 0.0,
    ) -> "Track":
        if start < -0.1:
            raise ValueError(
                f"{self.name}: beat {start:g} is before the piece begins: what leads into its first"
                ' beat asks for a bar of its own before it, `song.form(("upbeat", 1), ...)`'
            )
        for each in [what] if isinstance(what, int | str) else what:
            level = max(1, min(127, round(velocity)))
            self.notes.append(Note(start, length, pitch(each), level, shift))
        return self

    def line(
        self,
        start: float,
        text: str,
        velocity: float = 90,
        gate: float | None = None,
        accent: float = 8,
        up: int = 0,
    ) -> "Track":
        """'E4:1 G4:.5 -:.5 A4:1!' : note:beats, '-' rests, '!' accents, '?' ghosts, '~' ties on: to
        another pitch the two touch, and to the same one it is one note, held, from a line to the
        next one too. A note sounds for `gate` of its beats: 0.95, and all of them in a record. All
        of it goes `up` so many semitones, or down.

        A letter after the beats is an ornament, `D5:1t`: `t` a trill, `m` a mordent, `c` a cut, a
        flick of the note above where it begins, `r` a roll, `g` reached from below, `k` a sob, that
        breaks it off upwards. The note beside it is one that the line has, or a tone away."""
        at = start
        graced: list[tuple[Note, str]] = []
        if gate is None:
            gate = 1.0 if getattr(self.instrument, "pressed", False) else 0.95
        for word in text.replace("|", " | ").split():
            if word == "|":
                self.lines.append(at)
                continue
            name, _, rest = word.partition(":")
            try:
                beats = lasts(rest)
            except (ValueError, ZeroDivisionError):
                raise ValueError(
                    f"{self.name}: no beats in {word!r}, beat {at - start:g} of its line: a note is"
                    " D4:1.5, its marks after it, and a space before the next one"
                ) from None
            if name != "-":
                level = velocity + accent * rest.count("!") - 35 * rest.count("?")
                long = beats * (1.02 if "~" in rest else gate)
                for key in (pitch(one) + up for one in name.split("+")):
                    until, held = self.tied.get(key, (-1.0, None))
                    if (
                        held
                        and abs(until - at) < 0.001
                        and any(held is n for n in self.notes[::-1])
                    ):
                        held.length = at - held.start + long
                    else:
                        held = self.note(at, key, long, level).notes[-1]
                        held.mark = ("!" in rest) - ("?" in rest)
                        if any(letter in rest for letter in ORNAMENTS):
                            graced.append((held, rest))
                    if "~" in rest:
                        self.tied[key] = at + beats, held
            at = _whole(at + beats)
        if graced and self.instrument is not None:
            from levare.graces import grace

            names = [word.partition(":")[0] for word in text.replace("|", " ").split()]
            scale = {
                (pitch(key) + up) % 12 for name in names if name != "-" for key in name.split("+")
            }
            for note, marks in graced:
                grace(self, note, marks, scale)
            self.graced = True
        return self

    def pace(self, beat: float) -> float:
        """The tempo at a beat, or 120 if no song is around it."""
        return self.song.pace(beat) if self.song else 120.0

    def strum(
        self,
        start: float,
        notes: Sequence[int | str],
        length: float,
        velocity: float = 85,
        ms: float = 16.0,
        up: bool = False,
    ) -> "Track":
        """Strings one after another; the later ones a little softer."""
        for index, each in enumerate(sorted(map(pitch, notes), reverse=up)):
            self.note(start, each, length, velocity - 2 * index, shift=index * ms / len(notes) * 2)
        return self

    def strums(
        self,
        start: float,
        chords: Sequence[Sequence[int | str]],
        text: str,
        step: float = 0.5,
        velocity: float = 90,
        ms: float = 16.0,
    ) -> "Track":
        """The right hand of a guitar, a mark for each `step`: `D` a stroke down over all the
        strings, `d` a plain one over the four thin ones, `U` and `u` up, `x` damped, `b` the lowest
        string alone and `a` the next one, `.` lets it ring and `-` stops it. `1` to `6` is one
        string alone, `1` the highest note of the chord, that rings until it is plucked again:
        `"32153215"` is a roll of banjo. A chord for each bar, and the bars of the text, that `|`
        parts, go round over them: `strums(0, [G, C], "b.dua.du")` is a country guitar."""
        bars = ["".join(bar.split()) for bar in text.strip(" |").split("|")]
        if (wrong := {*"".join(bars)} - {*STROKES}) or not all(bars):
            said = f"no stroke is {' '.join(sorted(wrong))}" if wrong else "a bar has no strokes"
            raise ValueError(f"{self.name}: {said}: they are {STROKES}")
        beat = start
        for index, chord in enumerate(chords):
            bar, keys = bars[index % len(bars)], sorted(map(pitch, chord))
            for at, mark in enumerate(bar):
                if mark in ".-":
                    continue
                now = beat + at * step
                rest = bar[at + 1 :]
                long = step * (1 + len(rest) - len(rest.lstrip("."))) * 0.98
                # Never twice as hard: a hand is not a machine, and in time it is one.
                hard = (
                    velocity
                    - HARD.get(mark, PLUCKED)
                    + zlib.crc32(f"{self.name}{now}".encode()) % 7
                    - 3
                )
                if mark.isdecimal():
                    long = step * (1 + min(rest.find(end) % (len(rest) + 1) for end in (mark, "-")))
                    self.note(now, keys[-min(int(mark), len(keys))], long * 0.98, hard)
                elif mark in "ba":
                    self.note(now, keys[min("ba".index(mark), len(keys) - 1)], long, hard)
                else:  # on its way back, and when it is light, the hand takes the thin strings
                    many = {"D": 0, "u": -3}.get(mark, -4)
                    long = 0.06 if mark == "x" else long
                    self.strum(now, keys[many:], long, hard, ms, up=mark in "Uu")
            beat += len(bar) * step
        return self

    def swung(self, beat: float) -> float:
        """Where a beat that is written falls."""
        pair, inside = divmod(beat, self.grid)
        half, long = self.grid / 2, self.grid * self.swing / (self.swing + 1)
        if inside <= half:
            return pair * self.grid + inside * long / half
        return pair * self.grid + long + (inside - half) * (self.grid - long) / half

    def control(self, number: int, *points: tuple[float, float]) -> "Track":
        """A curve through (beat, value) points, a step every sixteenth of a beat."""
        for (a, x), (b, y) in itertools.pairwise(points):
            steps = max(1, round((b - a) * 16))
            self.controls += [
                (a + (b - a) * i / steps, number, x + (y - x) * i / steps) for i in range(steps)
            ]
        self.controls.append((points[-1][0], number, points[-1][1]))
        return self

    def pedal(self, *beats: float) -> "Track":
        """The right foot of a pianist: down at the first beat, changed at each of the next ones and
        up at the last. At a change it lets the old chord go as the new one is struck, and is down
        again a moment later, so that nothing is cut and nothing is smeared."""
        if len(beats) < 2 or any(b <= a for a, b in itertools.pairwise(beats)):
            raise ValueError(f"{self.name}: a pedal takes the beat it goes down, and later ones")
        for a, b in itertools.pairwise(beats):
            self.controls += [(a, PEDAL, 0), (a + min(0.15, (b - a) / 3), PEDAL, 127)]
        self.controls.append((beats[-1], PEDAL, 0))
        return self

    @property
    def wide(self) -> int:
        """How far its wheel has to go, in semitones: what is usual, or what its bends ask for."""
        return max([USUAL, *(math.ceil(abs(semitones)) for _, semitones in self.bends)])

    @property
    def sounding(self) -> list[Note]:
        """Its notes as they are heard: one that a bend leaves on another for a while is that one
        from there on. A shake, a slide and a quarter of a tone leave it where it was."""
        if not self.bends:
            return self.notes
        curve, out = sorted(self.bends, key=lambda one: one[0]), list[Note]()
        beats = [beat for beat, _ in curve]
        for note in self.notes:
            first = bisect.bisect_right(beats, note.start + 1e-6) - 1
            last = bisect.bisect_left(beats, note.start + note.length)
            inside = [(max(at, note.start), by) for at, by in curve[max(0, first) : last]]
            if not inside or inside[0][0] > note.start:
                inside.insert(0, (note.start, 0.0))
            runs: list[tuple[float, float, int]] = []  # where it stays, until when, and how far
            ends = [at for at, _ in inside[1:]] + [note.start + note.length]
            for (at, by), end in zip(inside, ends, strict=True):
                near = round(by)
                if abs(by - near) > ON:
                    continue
                if runs and runs[-1][2] == near and at - runs[-1][1] < 1e-6:
                    runs[-1] = (runs[-1][0], end, near)
                else:
                    runs.append((at, end, near))
            stays = [one for one in runs if (one[1] - one[0]) * 60 / self.pace(one[0]) >= STAYS]
            if len({by for _, _, by in stays}) < 2 and (not stays or not stays[0][2]):
                out.append(note)
                continue
            begins = [note.start, *(at for at, _, _ in stays[1:])]
            for at, end, (_, _, by) in zip(
                begins, [*begins[1:], note.start + note.length], stays, strict=True
            ):
                out.append(replace(note, start=at, length=end - at, pitch=note.pitch + by))
        return out

    @property
    def reach(self) -> list[mido.Message]:
        """What tells a synth how far its wheel goes: the setting, which is the zero, and that."""
        return [mido.Message("control_change", control=control, value=value)
                for control, value in zip(REACH, (0, 0, self.wide), strict=True)]  # fmt: skip

    def bend(self, *points: tuple[float, float]) -> "Track":
        """A curve of (beat, semitones), that stays where the last one leaves it. What there was
        in its place, as the shakes of a player, gives way to it."""
        if back := [(a, b) for (a, _), (b, _) in itertools.pairwise(points) if b < a]:
            a, b = back[0]
            raise ValueError(
                f"{self.name}: a bend goes from each beat to a later one, not from {a:g} to {b:g}"
            )
        if any(abs(semitones) > MOST for _, semitones in points):
            raise ValueError(f"{self.name}: a bend goes {MOST} semitones at most, up or down")
        begin, end = points[0][0], points[-1][0]
        self.bends = [(beat, x) for beat, x in self.bends if not begin <= beat <= end]
        for (a, x), (b, y) in itertools.pairwise(points):
            steps = max(1, round((b - a) * 48), round(abs(y - x) * FINE))
            self.bends += [(a + (b - a) * i / steps, x + (y - x) * i / steps) for i in range(steps)]
        self.bends.append(points[-1])
        return self

    def scoop(self, *beats: float, by: float = -1, over: float = 0.12) -> "Track":
        """The notes that begin there are reached from below: a finger, or a lip, that arrives."""
        for beat in beats:
            self.bend((beat - 0.01, by), (beat + over, 0))
        return self

    def shake(self, *beats: float, by: float = 1.6, every: float = 0.46) -> "Track":
        """The notes that begin there tremble up and back, wider as they go, a turn for each so many
        beats: a lip that shakes a held note at the top of a chorus. The first of a section does it
        and the others stay still."""
        for beat in beats:
            long = [n.length for n in self.notes if abs(n.start - beat) < 0.02]
            if not long or min(long) < 1:
                raise ValueError(f"{self.name}: no note of a beat or more begins on {beat:g}")
            still = beat + min(0.5, min(long) / 4)
            turns = int((beat + min(long) - 0.05 - still) / every)
            way = [(still + turn * every, by * min(1, 0.4 + turn / 4)) for turn in range(turns)]
            tops = [point for at, up in way for point in ((at, 0.0), (at + every / 2, up))]
            self.bend(*tops, (still + turns * every, 0))
        return self

    def fall(self, *beats: float, by: float = -6, over: float = 1) -> "Track":
        """The notes that begin there drop off their end, as a horn section lets go of them: slowly
        and then fast, and softer as they go, for so many beats if nothing comes before."""
        for beat in beats:
            here = [n for n in self.notes if abs(n.start - beat) < 0.02]
            if not here:
                raise ValueError(f"{self.name}: no note begins on beat {beat:g}, to fall off")
            after = min((n.start for n in self.notes if n.start > beat + 0.02), default=math.inf)
            start = max(beat + 0.05, max(n.start + n.length for n in here) - over / 2)
            end = min(start + over, after - 0.06)
            if end <= start:
                raise ValueError(f"{self.name}: no room to fall off beat {beat:g} before the next")
            for note in here:
                note.length = end - note.start
            back = min(end + 2, after - 0.04)  # the wheel goes back when nobody hears it
            way = [i / 8 for i in range(9)]
            self.bend(*((start + (end - start) * x, by * x**2) for x in way), (back, by))
            self.bend((back + 0.01, 0))
            level = next(
                (v for b, c, v in reversed(self.controls) if c == VOLUME and b <= start), 100
            )
            self.control(VOLUME, *((start + (end - start) * x, level * (1 - 0.7 * x)) for x in way))
            self.control(VOLUME, (back, level))
        return self

    def copy(self, start: float, end: float, to: float | Sequence[float]) -> "Track":
        """What sounds from start to end, again at each beat of `to`: how a motif comes back."""
        for at in [to] if isinstance(to, int | float) else to:
            move = at - start
            self.notes += [
                replace(n, start=n.start + move) for n in list(self.notes) if start <= n.start < end
            ]
            self.controls += [
                (b + move, c, v) for b, c, v in list(self.controls) if start <= b < end
            ]
            self.bends += [(b + move, v) for b, v in list(self.bends) if start <= b < end]
        return self


@dataclass
class Song:
    title: str
    bpm: float
    key: str = ""
    beats_per_bar: int = 4
    tempo: list[tuple[float, float]] = field(default_factory=list)  # (beat, bpm) steps, after bpm
    sections: list[tuple[str, float]] = field(default_factory=list)  # (name, first beat)
    tracks: dict[str, Track] = field(default_factory=dict)
    sources: set[str] = field(default_factory=set)  # libraries used besides the instruments
    end: float = 0.0  # the beat the music ends on, before its tail
    # (beat, beats) where nothing at all is heard, not even a tail.
    silences: list[tuple[float, float]] = field(default_factory=list, kw_only=True)
    # (beat, beats) that were opened there since it was written, or taken out when they are under 0.
    sewn: list[tuple[float, float]] = field(default_factory=list, kw_only=True)
    gone: set[str] = field(default_factory=set, kw_only=True)  # the sections that a cut took out
    # The clock as it was worked out last: from which tempo, where each step begins, and the
    # seconds before it. It is asked for every note, and in a rubato it has hundreds of steps.
    _clock: tuple[Any, ...] = field(default=(None,), init=False, repr=False, compare=False)

    def track(
        self,
        name: str,
        instrument: object,
        late: float = 0.0,
        swing: float = 1.0,
        grid: float = 1.0,
    ) -> Track:
        self.tracks[name] = Track(name, instrument, late, swing, grid, song=self)
        return self.tracks[name]

    def bar(self, number: float) -> float:
        """The first beat of a bar, counted from 1."""
        return (number - 1) * self.beats_per_bar

    def before(self, beat: float) -> float | None:
        """Where what is now on a beat was before the piece was made shorter or longer. None if it
        is new."""
        for at, beats in reversed(self.sewn):
            if beat < at - 1e-6:
                continue
            if beat < at + beats - 1e-6:
                return None
            beat -= beats
        return beat

    def form(self, *sections: tuple[str, int]) -> dict[str, int]:
        """Lays the sections out by their bars and returns the first beat of each."""
        if self.sections:
            raise ValueError(
                "the form is laid out: `alter.widen` opens room for a section more, `alter.cut`"
                " takes bars out"
            )
        at, first = 0, dict[str, int]()
        for name, bars in sections:
            if name in first:
                raise ValueError(f"two sections are called {name!r}: give each a name of its own")
            first[name] = at
            at += bars * self.beats_per_bar
        self.sections.extend(first.items())
        self.end = at
        return first

    def pace(self, beat: float) -> float:
        """The tempo at a beat."""
        now = self.bpm
        for at, bpm in sorted(self.tempo):
            if at > beat + 1e-6:
                break
            now = bpm
        return now

    def ritard(self, start: float, end: float, to: float = 0.6) -> None:
        """Slows down to `to` of the tempo, the way a runner comes to a stop, which is how players
        end a piece. After `end` the tempo is the one before: to stay slow, `end` is the last beat
        that is heard."""
        # Friberg and Sundberg, 1999: the speed falls with the cube root of the way that is left.
        self._bent(start, end, lambda x: (1 + (to**3 - 1) * x) ** (1 / 3))

    def hurry(self, start: float, end: float, to: float = 1.3) -> None:
        """Runs away: from the tempo at `start` to `to` times that, a little more in every beat, and
        it stays there, as a dance that nobody can stop."""
        fast = self.pace(start) * to
        self._bent(start, end, lambda x: 1 + (to - 1) * x)
        self.tempo = [one for one in self.tempo if abs(one[0] - end) > 1e-6] + [(end, fast)]

    def hold(self, beat: float, beats: float = 1, times: float = 2) -> None:
        """A fermata: those beats last so many times as long."""
        self._bent(beat, beat + beats, lambda x: 1 / times)

    def sway(self, start: float, end: float, every: float = 16, much: float = 0.06) -> None:
        """Rubato: each phrase of `every` beats leaves slowly, runs in the middle and settles."""
        at = start
        while at < end - 1e-6:
            # An arch over a mean of nothing, so that the piece lasts as long as before.
            self._bent(at, min(at + every, end), lambda x: 1 + much * (6 * x * (1 - x) - 1))
            at += every

    def _bent(self, start: float, end: float, turn: Callable[[float], float]) -> None:
        after = self.pace(end)
        many = max(1, round((end - start) * 4))
        beats = [start + (end - start) * i / many for i in range(many)]
        beats = sorted({*beats, *(at for at, _ in self.tempo if start < at < end)})
        steps = [
            (at, self.pace(at) * turn(((at + then) / 2 - start) / (end - start)))
            for at, then in zip(beats, [*beats[1:], end], strict=True)
        ]
        self.tempo = [t for t in sorted(self.tempo) if not start - 1e-6 <= t[0] <= end + 1e-6]
        self.tempo += [*steps, (end, after)]

    def _timed(self) -> tuple[list[tuple[float, float]], list[float], list[float]]:
        """The steps of the tempo, the beat where each begins and the seconds before it."""
        if self._clock[0] != (self.bpm, self.tempo):
            steps = sorted(self.tempo)
            if not steps or steps[0][0] > 0:
                steps = [(0.0, self.bpm), *steps]
            longs = [(b - a) * 60 / bpm for (a, bpm), (b, _) in itertools.pairwise(steps)]
            before = [sum(longs[:many]) for many in range(len(steps))]
            self._clock = (self.bpm, [*self.tempo]), steps, [at for at, _ in steps], before
        return self._clock[1:]

    def beat(self, second: float) -> float:
        """The beat that sounds then: `seconds` the other way round."""
        steps, now = self._timed()[0], 0.0
        for (at, bpm), (then, _) in itertools.pairwise([*steps, (float("inf"), 0)]):
            long = (then - at) * 60 / bpm
            if second < now + long:
                return at + (second - now) * bpm / 60
            now += long
        return steps[-1][0]

    def seconds(self, beat: float) -> float:
        steps, starts, before = self._timed()
        last = max(0, bisect.bisect_right(starts, beat) - 1)
        return before[last] + (beat - steps[last][0]) * 60 / steps[last][1]

    def lasts(self, note: Note) -> float:
        """The seconds that a note is held."""
        return self.seconds(note.start + note.length) - self.seconds(note.start)

    # What a `Round` answers in another way, because a part of it is heard again after its end, and
    # an `Apart`, whose sections wait for each other.

    @property
    def seen(self) -> "Song":
        """The song that an effect is given, whose beats are the ones that were written for it."""
        return self

    leads: ClassVar[float] = 1.0  # beats before a section when a fader goes towards it

    @property
    def stops(self) -> float:
        """The beat that it is played to."""
        return self.end

    def spans(self) -> list[tuple[float, float]]:
        """From which second to which each section goes, or all of it where there are none."""
        edges = [*([beat for _, beat in self.sections] or [0.0]), self.end]
        return [*itertools.pairwise(self.seconds(beat) for beat in edges)]

    def along(self, points: Points) -> Points:
        """The (beat, value) points of a curve, for as long as it is played."""
        return points

    def timed(self, points: Points) -> Points:
        """The same curve in seconds."""
        return [(self.seconds(beat), value) for beat, value in self.along(points)]

    def repeated(self, beats: Sequence[float]) -> Sequence[float]:
        """The beats where something happens that was asked for at some."""
        return beats

    def played(self, track: Track) -> list[tuple[float, float, int, int]]:
        """(on, off, pitch, velocity) in seconds, with the feel applied and no pitch over itself."""
        swung = track.swung
        out: dict[int, list[list[float]]] = {}
        for note in sorted(track.notes, key=lambda n: (n.start, n.shift)):
            wait = (track.late + note.shift) / 1000
            on = max(0.0, self.seconds(swung(note.start)) + wait)
            off = max(on + 0.02, self.seconds(swung(note.start + note.length)) + wait)
            same = out.setdefault(note.pitch, [])
            if same and same[-1][1] > on - 0.002:
                same[-1][1] = max(same[-1][0] + 0.005, on - 0.002)
            same.append([on, off, note.velocity])
        return sorted((a, b, key, int(v)) for key, all_ in out.items() for a, b, v in all_)

    def rings(self, track: Track) -> list[tuple[float, float, int]]:
        """(on, off, pitch) in seconds of what is heard: under the pedal a note that is let go rings
        until the foot comes up."""
        late, down, feet = track.late / 1000, None, list[tuple[float, float]]()
        for beat, number, value in sorted(track.controls, key=lambda one: one[0]):
            if number == PEDAL and (value >= 64) != (down is not None):
                now = self.seconds(beat) + late
                if down is not None:
                    feet.append((down, now))
                down = now if down is None else None
        if down is not None:
            feet.append((down, math.inf))
        downs, out = [a for a, _ in feet], []
        for on, off, key, _ in self.played(track):
            at = bisect.bisect_right(downs, off) - 1
            out.append((on, max(off, feet[at][1]) if at >= 0 else off, key))
        return out

    def hands(self, name: str, *names: str) -> Track:
        """The hands of one player on one instrument: tracks that were written, and that breathed,
        each on its own, joined in one, `name`, in the place of the first. It keeps the instrument
        and the pedal of the first. Two tracks are two pianos, and the same string of both beats."""
        if missing := [one for one in names if one not in self.tracks]:
            raise ValueError(f"no track called {', '.join(missing)}: {', '.join(self.tracks)}")
        if len(names) < 2 or (name in self.tracks and name not in names):
            raise ValueError(f"{name}: a name of its own, and the tracks that are its hands")
        whole = [self.tracks[one] for one in names]
        first = whole[0]
        if bent := [one.name for one in whole if one.bends]:
            raise ValueError(f"{', '.join(bent)}: a wheel would bend the notes of the other hand")
        notes = []
        for track in whole:
            for note in track.notes:
                a, b = track.swung(note.start), track.swung(note.start + note.length)
                wait = note.shift + track.late - first.late
                notes.append(replace(note, start=a, length=b - a, shift=wait))
        notes.sort(key=lambda note: (note.start, note.pitch))
        joined = replace(
            first, name=name, swing=1.0, notes=notes, tied={},
            lines=[beat for track in whole for beat in track.lines],
            graced=any(track.graced for track in whole),
        )  # fmt: skip
        self.tracks = {
            (name if one == names[0] else one): (joined if one == names[0] else track)
            for one, track in self.tracks.items()
            if one not in names[1:]
        }
        return joined

    def events(self, track: Track) -> Events:
        found = []
        # A pedal and a wheel say few things thousands of times, and nobody changes what they said.
        say = lru_cache(maxsize=None)(mido.Message)
        for on, off, key, velocity in self.played(track):
            found.append((on, 2, say("note_on", note=key, velocity=velocity)))
            found.append((off, 0, say("note_off", note=key)))
        late = track.late / 1000
        for beat, number, value in track.controls:
            level = max(0, min(127, round(value)))
            message = say("control_change", control=number, value=level)
            found.append((max(0, self.seconds(beat) + late), 1, message))
        wide = track.wide  # it goes over all of the bends, so it is asked once
        for beat, semitones in track.bends:
            wheel = max(-8192, min(8191, round(semitones / wide * 8192)))
            found.append((max(0, self.seconds(beat) + late), 1, say("pitchwheel", pitch=wheel)))
        return [(at, message) for at, _, message in sorted(found, key=lambda e: e[:2])]

    def midi(
        self,
        track: Track,
        first: Sequence[mido.Message] = (),
        events: Events | None = None,
    ) -> bytes:
        file = mido.MidiFile(type=0, ticks_per_beat=TICKS)
        lane = mido.MidiTrack([mido.MetaMessage("set_tempo", tempo=1_000_000)])
        file.tracks.append(lane)
        lane.extend(first)
        now = 0
        for at, message in events or self.events(track):
            tick = round(at * TICKS)
            lane.append(message.copy(skip_checks=True, time=tick - now))
            now = tick
        out = io.BytesIO()
        file.save(file=out)
        return out.getvalue()


def ranged(bars: list[int]) -> str:
    """Numbers in a row as the first and the last of them: 3-6, 9."""
    rows: list[list[int]] = []
    for bar in bars:
        if rows and bar == rows[-1][1] + 1:
            rows[-1][1] = bar
        else:
            rows.append([bar, bar])
    return ", ".join(f"{a}" if a == b else f"{a}-{b}" for a, b in rows)
