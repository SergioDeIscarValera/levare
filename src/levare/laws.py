"""What a melody has to obey. Each law says it twice, and the two never share a line of code:

- `bind` writes it into the tables of the solver, before there is a melody;
- `kept` looks at a finished melody, note by note, as a person would with the score in hand.

The solver is fast and clever; `kept` is short and plain. Nothing leaves `clay.mould` without its
approval, so a mistake in the solver is an error that is heard of and never a wrong note.
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field, fields, is_dataclass
from itertools import pairwise
from typing import Any

import numpy as np
from numpy.typing import NDArray

from levare.lattice import NEVER, Lattice, Memory
from levare.score import CHORDS, NAMES, STEPS
from levare.taste import Key, roles, strength

type Table = NDArray[Any]


@dataclass
class Frame:
    """The melody before its notes: when each one falls, over what, and which ones it may be."""

    key: Key
    beats: float  # in a bar
    starts: list[float]
    longs: list[float]
    chords: list[tuple[int, str] | None]  # root and kind, under each note
    choices: list[Table]
    alone: list[Table] = field(default_factory=list)
    pairs: list[Table | None] = field(default_factory=list)
    triples: list[Table | None] = field(default_factory=list)
    memory: Memory | None = None

    def __post_init__(self) -> None:
        self.alone = [np.zeros(len(choice)) for choice in self.choices]
        self.pairs = [None] * len(self)
        self.triples = [None] * len(self)

    def __len__(self) -> int:
        return len(self.starts)

    def bar(self, note: int) -> int:
        """Which bar a note is in, counted from 1. What comes before the first is bar 0."""
        return int((self.starts[note] + 1e-6) // self.beats) + 1

    def beat(self, note: int) -> float:
        """Where in its bar, counted from 1."""
        return round((self.starts[note] + 1e-6) % self.beats + 1, 3)

    def bars(self) -> int:
        return self.bar(len(self) - 1)

    def tones(self, note: int) -> set[int]:
        """The notes of the chord under it, from 0 to 11."""
        under = self.chords[note]
        return {(under[0] + step) % 12 for step in CHORDS[under[1]]} if under else set()

    def unrest(self, note: int, pitches: Table) -> Table:
        """How far from rest each pitch would be there, from 0 to 9."""
        root, kind = self.chords[note] or (self.key.tonic, "")
        what = roles(root, kind, self.key)
        return np.array([0, 3, 1.5, 5, 6.5, 9])[what[np.asarray(pitches) % 12]]

    def roles(self, note: int) -> Table:
        root, kind = self.chords[note] or (None, "")
        return roles(root, kind, self.key)

    # What a law adds. Costs are in bits, and `forbid` takes what is true of the wrong ones.

    def cost(self, note: int, bits: Table) -> None:
        self.alone[note] = self.alone[note] + bits

    def pair(self, note: int, bits: Table) -> None:
        old = self.pairs[note]
        self.pairs[note] = bits if old is None else old + bits

    def triple(self, note: int, bits: Table) -> None:
        old = self.triples[note]
        self.triples[note] = bits if old is None else old + bits

    def forbid(self, note: int, wrong: Table) -> None:
        bits = np.where(wrong, NEVER, 0.0)
        (self.cost, self.pair, self.triple)[bits.ndim - 1](note, bits)

    def remember(self, memory: Memory) -> None:
        self.memory = memory if self.memory is None else self.memory.beside(memory)

    def lattice(self) -> Lattice:
        return Lattice(self.alone, self.pairs, self.triples, self.memory)


class Law:
    """What a melody must do. `soft` ones only pull: they are never broken."""

    soft = False

    def __repr__(self) -> str:
        """As it was written: only what is not as usual."""
        known: tuple[Any, ...] = fields(self) if is_dataclass(self) else ()
        said = [
            f"{each.name}={getattr(self, each.name)!r}"
            for each in known
            if getattr(self, each.name) != each.default
        ]
        return f"{type(self).__name__}({', '.join(said)})"

    def bind(self, frame: Frame) -> None:
        raise NotImplementedError

    def kept(self, frame: Frame, notes: Sequence[int]) -> bool:
        raise NotImplementedError


@dataclass(frozen=True, repr=False)
class InKey(Law):
    """Only notes of the key, and of the chord of the moment."""

    def _good(self, frame: Frame, note: int) -> set[int]:
        return {(frame.key.tonic + step) % 12 for step in frame.key.scale} | frame.tones(note)

    def bind(self, frame: Frame) -> None:
        for i, choice in enumerate(frame.choices):
            frame.forbid(i, ~np.isin(choice % 12, list(self._good(frame, i))))

    def kept(self, frame: Frame, notes: Sequence[int]) -> bool:
        return all(note % 12 in self._good(frame, i) for i, note in enumerate(notes))


@dataclass(frozen=True, repr=False)
class Resolves(Law):
    """A note that is neither of the chord nor of the key passes: it is short, and goes on by a step
    to one that is."""

    def bind(self, frame: Frame) -> None:
        for i, choice in enumerate(frame.choices):
            strange = frame.roles(i)[choice % 12] == 5
            frame.forbid(i, strange & (self._stays(frame, i)))
            if i:
                last = frame.choices[i - 1][:, None]
                was = frame.roles(i - 1)[last % 12] == 5
                size = abs(choice - last)
                frame.forbid(i, was & (strange | (size == 0) | (size > 2)))

    @staticmethod
    def _stays(frame: Frame, note: int) -> bool:
        """It lasts a beat, or nothing comes right after it."""
        end = frame.starts[note] + frame.longs[note]
        last = note + 1 == len(frame) or frame.starts[note + 1] > end + 0.01
        return last or frame.longs[note] >= 1

    def kept(self, frame: Frame, notes: Sequence[int]) -> bool:
        def home(i: int) -> bool:
            scale = {(frame.key.tonic + step) % 12 for step in frame.key.scale}
            return notes[i] % 12 in scale | frame.tones(i)

        return all(
            home(i)
            or (not self._stays(frame, i) and home(i + 1) and 0 < abs(notes[i + 1] - notes[i]) < 3)
            for i in range(len(notes))
        )


class OnChord(Law):
    """On these beats, a note of the chord."""

    def __init__(self, *beats: float) -> None:
        self.beats = beats or (1.0,)

    def __repr__(self) -> str:
        return f"OnChord({', '.join(f'{beat:g}' for beat in self.beats)})"

    def bind(self, frame: Frame) -> None:
        for i, choice in enumerate(frame.choices):
            if frame.beat(i) in self.beats and frame.chords[i]:
                frame.forbid(i, ~np.isin(choice % 12, list(frame.tones(i))))

    def kept(self, frame: Frame, notes: Sequence[int]) -> bool:
        return all(
            note % 12 in frame.tones(i)
            for i, note in enumerate(notes)
            if frame.beat(i) in self.beats and frame.chords[i]
        )


class Arrives(Law):
    """Where a chord comes in, a note of it."""

    def _new(self, frame: Frame) -> list[int]:
        before = [None, *frame.chords[:-1]]
        return [i for i, now in enumerate(frame.chords) if now and now != before[i]]

    def bind(self, frame: Frame) -> None:
        for i in self._new(frame):
            frame.forbid(i, ~np.isin(frame.choices[i] % 12, list(frame.tones(i))))

    def kept(self, frame: Frame, notes: Sequence[int]) -> bool:
        return all(notes[i] % 12 in frame.tones(i) for i in self._new(frame))


@dataclass(frozen=True, repr=False)
class Leaps(Law):
    """No jump over so many semitones, and after one over `back` a step the other way."""

    most: int = 12
    back: int = 7

    def bind(self, frame: Frame) -> None:
        for i in range(1, len(frame)):
            last, note = frame.choices[i - 1][:, None], frame.choices[i]
            frame.forbid(i, abs(note - last) > self.most)
            if i > 1:
                jump = last - frame.choices[i - 2][:, None, None]
                answer = (note - last) * -np.sign(jump)
                frame.forbid(i, (abs(jump) > self.back) & ((answer < 1) | (answer > 2)))

    def kept(self, frame: Frame, notes: Sequence[int]) -> bool:
        jumps = [b - a for a, b in pairwise(notes)]
        for jump, after in pairwise(jumps):
            if jump > self.back and after not in (-1, -2):
                return False
            if jump < -self.back and after not in (1, 2):
                return False
        return all(abs(jump) <= self.most for jump in jumps)


@dataclass(frozen=True, repr=False)
class Peak(Law):
    """The highest note sounds once, and in that bar if one is said."""

    bar: int | None = None

    def bind(self, frame: Frame) -> None:
        heights = np.unique(np.concatenate(frame.choices))
        # What is known: nothing yet, or (the highest so far, whether it is a peak as asked).
        count = 2 * len(heights) + 1
        top = np.concatenate([[-1], np.repeat(np.arange(len(heights)), 2)])
        steps = []
        for i, choice in enumerate(frame.choices):
            new = np.searchsorted(heights, choice)
            good = self.bar in (None, frame.bar(i))
            here = np.arange(count)[:, None] * np.ones(len(choice), int)
            here = np.where(new > top[:, None], 2 * new + 1 + good, here)
            here = np.where(new == top[:, None], 2 * new + 1, here)
            steps.append(here[:, None, :])
        ends = np.arange(count) % 2 == 0
        ends[0] = False
        frame.remember(Memory(count, steps, ends))

    def kept(self, frame: Frame, notes: Sequence[int]) -> bool:
        where = [i for i, note in enumerate(notes) if note == max(notes)]
        return len(where) == 1 and self.bar in (None, frame.bar(where[0]))


@dataclass(frozen=True, repr=False)
class Repeats(Law):
    """The same note no more than so many times running."""

    most: int = 2

    def bind(self, frame: Frame) -> None:
        steps = []
        for i, choice in enumerate(frame.choices):
            last = frame.choices[i - 1][:, None] if i else np.array([[-1]])
            same = (choice == last)[None]
            runs = np.arange(self.most)[:, None, None]
            after = np.where(same, np.where(runs + 1 < self.most, runs + 1, -1), 0)
            steps.append(after)
        frame.remember(Memory(self.most, steps, np.ones(self.most, bool)))

    def kept(self, frame: Frame, notes: Sequence[int]) -> bool:
        return not any(
            len(set(notes[i : i + self.most + 1])) == 1 for i in range(len(notes) - self.most)
        )


@dataclass(frozen=True, repr=False)
class Row(Law):
    """No note comes back, in any octave, until all twelve have sounded."""

    def bind(self, frame: Frame) -> None:
        full = 2**12
        steps = []
        for i, choice in enumerate(frame.choices):
            bit = 1 << (choice % 12)
            heard = np.zeros((full, 1), int) if i % 12 == 0 else np.arange(full)[:, None]
            steps.append(np.where(heard & bit, -1, heard | bit)[:, None, :])
        frame.remember(Memory(full, steps, np.ones(full, bool)))

    def kept(self, frame: Frame, notes: Sequence[int]) -> bool:
        rows = [notes[i : i + 12] for i in range(0, len(notes), 12)]
        return all(len({note % 12 for note in row}) == len(row) for row in rows)


@dataclass(frozen=True, repr=False)
class Against(Law):
    """Good company for another line: no clash on a strong beat and no semitone on any, no parallel
    fifths or octaves, and each on its side unless `crossing`. `strict` is the school: on a strong
    beat only thirds, sixths, fifths and octaves. `line` is as `Track.line` takes it."""

    line: str
    crossing: bool = False
    strict: bool = False

    def _bad(self, when: float, beats: float) -> tuple[int, ...]:
        """The distances that are not good at a moment, without their octaves."""
        if strength(when, beats) > 1:
            return (1, 2, 5, 6, 10, 11) if self.strict else (1, 6, 11)
        return (1, 11) if abs(when - round(when)) < 0.01 else ()

    def _heard(self) -> list[tuple[float, float, list[int]]]:
        from levare.score import Track

        track = Track("other", None).line(0, self.line, gate=1)
        found: dict[tuple[float, float], list[int]] = {}
        for note in track.notes:
            found.setdefault((note.start, note.start + note.length), []).append(note.pitch)
        return [(a, b, sorted(notes)) for (a, b), notes in sorted(found.items())]

    def _met(self, frame: Frame) -> list[tuple[list[tuple[float, list[int]]], list[int]]]:
        """For each note, what the other plays while it lasts, and just before it."""
        heard = self._heard()
        out = []
        for start, long in zip(frame.starts, frame.longs, strict=True):
            during = [
                (max(a, start), notes)
                for a, b, notes in heard
                if a < start + long - 0.01 and b > start + 0.01
            ]
            before = [notes for a, b, notes in heard if a < start - 0.01 and b > start - 0.02]
            out.append((during, before[-1] if before else []))
        return out

    def _below(self, frame: Frame) -> bool:
        """Whether the other is the lower one."""
        mine = float(np.mean([choice.mean() for choice in frame.choices]))
        return float(np.mean([n for _, _, notes in self._heard() for n in notes] or [0])) < mine

    def bind(self, frame: Frame) -> None:
        met, below = self._met(frame), self._below(frame)
        for i, (during, before) in enumerate(met):
            note = frame.choices[i]
            for when, notes in during:
                for other in notes:
                    bad = self._bad(when, frame.beats)
                    frame.forbid(i, np.isin(abs(note - other) % 12, bad))
                    if not self.crossing:
                        frame.forbid(i, note <= other if below else note >= other)
            now = during[0][1] if during and during[0][0] <= frame.starts[i] + 0.01 else []
            if i and len(now) == len(before):
                last = frame.choices[i - 1][:, None]
                for a, b in zip(before, now, strict=True):
                    if a != b:
                        same = (abs(last - a) % 12 == abs(note - b) % 12) & (note != last)
                        frame.forbid(i, same & np.isin(abs(note - b) % 12, (0, 7)))

    def kept(self, frame: Frame, notes: Sequence[int]) -> bool:
        heard, below = self._heard(), self._below(frame)

        def other(when: float) -> list[int]:
            return next((held for a, b, held in heard if a <= when < b), [])

        for i, note in enumerate(notes):
            start = frame.starts[i]
            for a, b, held in heard:
                on = max(a, start)
                if min(b, start + frame.longs[i]) - on <= 0.01:
                    continue
                bad = self._bad(on, frame.beats)
                if any(abs(note - n) % 12 in bad for n in held):
                    return False
                if not self.crossing and any((n >= note) if below else (n <= note) for n in held):
                    return False
            then, now = other(start - 0.015), other(start + 0.005)
            if i and note != notes[i - 1] and len(then) == len(now):
                for a_, b_ in zip(then, now, strict=True):
                    gaps = {abs(notes[i - 1] - a_) % 12, abs(note - b_) % 12}
                    if a_ != b_ and gaps in ({0}, {7}):
                        return False
        return True


class Height(Law):
    """Pulls each bar to a height, a digit for each: 0 the bottom of the range, 9 the top."""

    soft = True

    def __init__(self, digits: str, pull: float = 1.0) -> None:
        self.digits, self.pull = digits.replace(" ", ""), pull

    def __repr__(self) -> str:
        return f"Height({self.digits!r})"

    def bind(self, frame: Frame) -> None:
        low = min(int(choice.min()) for choice in frame.choices)
        high = max(int(choice.max()) for choice in frame.choices)
        for i, choice in enumerate(frame.choices):
            digit = self.digits[max(0, min(len(self.digits), frame.bar(i)) - 1)]
            wanted = low + (high - low) * int(digit) / 9
            frame.cost(i, self.pull * ((choice - wanted) / 3) ** 2)

    def kept(self, frame: Frame, notes: Sequence[int]) -> bool:
        return True


class Tension(Law):
    """Pulls each bar to rest or to unrest, a digit for each: 0 sits on the roots of the chords, 5
    on their far notes, 9 on what belongs to no chord."""

    soft = True

    def __init__(self, digits: str, pull: float = 1.0) -> None:
        self.digits, self.pull = digits.replace(" ", ""), pull

    def __repr__(self) -> str:
        return f"Tension({self.digits!r})"

    def bind(self, frame: Frame) -> None:
        for i, choice in enumerate(frame.choices):
            digit = self.digits[max(0, min(len(self.digits), frame.bar(i)) - 1)]
            frame.cost(i, self.pull * ((frame.unrest(i, choice) - int(digit)) / 3) ** 2)

    def kept(self, frame: Frame, notes: Sequence[int]) -> bool:
        return True


@dataclass(frozen=True, repr=False)
class Near(Law):
    """Pulls to the notes of another line that start at the same moments."""

    notes: tuple[tuple[float, int], ...]
    keep: float = 3.0
    soft = True

    def bind(self, frame: Frame) -> None:
        wanted = dict(self.notes)
        for i, choice in enumerate(frame.choices):
            if frame.starts[i] in wanted:
                far = abs(choice - wanted[frame.starts[i]])
                frame.cost(i, self.keep * np.where(far == 0, 0, 1 + far / 6))

    def kept(self, frame: Frame, notes: Sequence[int]) -> bool:
        return True


@dataclass(frozen=True, repr=False)
class Echo(Law):
    """Bars that are other bars again: `steps` of the key higher, upside down or backwards. It ties
    notes that are far from each other, so it is the solver that reads it and there is no `bind`."""

    bar: int
    of: int
    steps: int = 0
    bars: int = 1
    upside_down: bool = False
    backwards: bool = False

    def pairs(self, frame: Frame) -> list[tuple[int, int]]:
        """(the note, the one that it answers)"""

        def inside(first: int) -> list[int]:
            return [i for i in range(len(frame)) if first <= frame.bar(i) < first + self.bars]

        mine, its = inside(self.bar), inside(self.of)
        if len(mine) != len(its) or not mine:
            raise ValueError(
                f"{self}: the {len(mine)} notes of bar {self.bar} cannot answer the {len(its)} of"
                f" bar {self.of}. Both need the same rhythm, and a bar has {self._beats(frame)}"
            )
        return list(zip(mine, its[::-1] if self.backwards else its, strict=True))

    def _beats(self, frame: Frame) -> str:
        return f"{frame.beats:g} beats here: `beats=3` for a waltz"

    def image(self, frame: Frame, note: int, first: int) -> int | None:
        """What answers a note. Upside down, the mirror is the first note of what is answered."""
        place = degree(frame.key, note)
        if self.upside_down:
            mirror = degree(frame.key, first)
            place = None if place is None or mirror is None else 2 * mirror - place
        return None if place is None else undegree(frame.key, place + self.steps)

    def bind(self, frame: Frame) -> None:
        self.pairs(frame)

    def kept(self, frame: Frame, notes: Sequence[int]) -> bool:
        first = notes[min(its for _, its in self.pairs(frame))]
        return all(
            notes[mine] == self.image(frame, notes[its], first) for mine, its in self.pairs(frame)
        )


@dataclass(frozen=True, repr=False)
class Canon(Law):
    """The line goes well with itself, `later` beats after and so many steps of the key higher.
    Each note answers for one that is a bar away, so the solver goes bar by bar."""

    later: float = 4
    steps: int = 0
    strict: bool = True

    def follower(self, frame: Frame, notes: Sequence[int]) -> str | None:
        """What the second voice has to play, or None if a note has no place in the key."""
        said, at = [], 0.0
        for start, long, note in zip(frame.starts, frame.longs, notes, strict=False):
            if start + self.later > at:
                said.append(f"-:{start + self.later - at:g}")
            place = degree(frame.key, note)
            if place is None:
                return None
            image = undegree(frame.key, place + self.steps)
            said.append(f"{NAMES[image % 12]}{image // 12 - 1}:{long:g}")
            at = start + self.later + long
        return " ".join(said)

    def company(self, frame: Frame, notes: Sequence[int]) -> Against:
        return Against(self.follower(frame, notes) or "-", crossing=True, strict=self.strict)

    def _under(self, frame: Frame, note: int) -> set[int] | None:
        """The chord when the second voice comes to this note, if that is the one of a bar."""
        when = frame.starts[note] + self.later
        now = [i for i, start in enumerate(frame.starts) if start <= when + 0.01]
        strong = strength(when, frame.beats) == 3
        return frame.tones(now[-1]) or None if strong and when <= frame.starts[-1] else None

    def bind(self, frame: Frame) -> None:
        for i, choice in enumerate(frame.choices):
            places = [degree(frame.key, int(note)) for note in choice]
            frame.forbid(i, np.array([place is None for place in places]))
            if under := self._under(frame, i):
                images = [undegree(frame.key, (place or 0) + self.steps) % 12 for place in places]
                frame.forbid(i, ~np.isin(images, list(under)))

    def kept(self, frame: Frame, notes: Sequence[int]) -> bool:
        if self.follower(frame, notes) is None:
            return False
        for i, note in enumerate(notes):
            image = undegree(frame.key, (degree(frame.key, note) or 0) + self.steps)
            if (under := self._under(frame, i)) and image % 12 not in under:
                return False
        return self.company(frame, notes).kept(frame, notes)


def degree(key: Key, note: int) -> int | None:
    """How many steps of the key a note is from the lowest tonic there is."""
    scale = _seven(key)
    octave, step = divmod(note - key.tonic, 12)
    return octave * len(scale) + scale.index(step) if step in scale else None


def undegree(key: Key, place: int) -> int:
    scale = _seven(key)
    octave, step = divmod(place, len(scale))
    return key.tonic + 12 * octave + scale[step]


def _seven(key: Key) -> tuple[int, ...]:
    """The scale to climb by: the minor has one seventh here and not two."""
    return tuple(step for step in key.scale if key.name != "minor" or step != 11)


def classes(name: str) -> int:
    """'F#' is 6."""
    return (STEPS[name[0].lower()] + name.count("#") - name[1:].count("b")) % 12


type Relation = Callable[[Table, Table], Table]
RELATIONS: dict[str, Relation] = {
    "^": lambda last, note: note > last,
    "v": lambda last, note: note < last,
    "^^": lambda last, note: note > last + 2,
    "vv": lambda last, note: note < last - 2,
    "=": lambda last, note: note == last,
}
