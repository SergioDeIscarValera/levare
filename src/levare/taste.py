"""What people sing, play and write: how likely each note and each chord is, in bits.

The weights were learnt from half a million notes and twenty thousand phrases of chords, by the
scripts in `tools/learn`. A choice that everybody would make costs little; one that nobody has made
costs a lot. A model is a sum of weights for what is true of a choice, and the chance of a choice
is that sum over all the others: so everything here is a table that the solver can add up.
"""

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import NDArray

from levare.score import CHORDS, COUNTED, STEPS

type Table = NDArray[Any]

DATA = Path(__file__).parent / "data" / "taste.npz"
STYLES = ("folk", "pop", "jazz")
LINES = (*STYLES, "walk")  # and a bass that walks, which has no chords of its own to propose
USUAL = {
    "folk": 2.2,
    "pop": 2.4,
    "jazz": 3.3,
    "walk": 2.7,
}  # bits for each note of tunes it never saw
SCALES = {
    "major": (0, 2, 4, 5, 7, 9, 11), "minor": (0, 2, 3, 5, 7, 8, 10, 11),
    "dorian": (0, 2, 3, 5, 7, 9, 10), "phrygian": (0, 1, 3, 5, 7, 8, 10),
    "lydian": (0, 2, 4, 6, 7, 9, 11), "mixolydian": (0, 2, 4, 5, 7, 9, 10),
    "aeolian": (0, 2, 3, 5, 7, 8, 10), "locrian": (0, 1, 3, 5, 6, 8, 10),
    "harmonic minor": (0, 2, 3, 5, 7, 8, 11), "melodic minor": (0, 2, 3, 5, 7, 9, 11),
    "phrygian dominant": (0, 1, 4, 5, 7, 8, 10), "blues": (0, 3, 5, 6, 7, 10),
    "major pentatonic": (0, 2, 4, 7, 9), "minor pentatonic": (0, 3, 5, 7, 10),
    "whole tone": (0, 2, 4, 6, 8, 10), "octatonic": (0, 1, 3, 4, 6, 7, 9, 10),
    "chromatic": tuple(range(12)),
}  # fmt: skip

# What is looked at in a note, and in how many ways each can be.
SHAPES = {
    "role": (4, 2, 6),  # how strong the beat is, if it is long, and what it is in the chord
    "degree": (2, 12),  # what it is in the key, major or minor
    "close": (2, 12),  # the same, when it is the last one
    "height": (25,),  # semitones from the middle of the part
    "interval": (27,),  # from the one before, and which way
    "resolve": (3, 4),  # where a note from outside the chord goes
    "land": (3, 2, 2),  # what a leap lands on, and on which beat
    "turn": (7, 7),  # one interval after another
    "back": (2,),  # a return to the one before the last
}
WALKS = {
    "under": (4, 3, 12),  # how many notes into its chord, which third that has, and what over it
    "ahead": (3, 12),  # the last three before a chord, and what they are over its root
}


# The same for a chord. The choices are the twelve roots, counted from the tonic, by the kinds.
KINDS = tuple(kind for kind in CHORDS if kind not in COUNTED)
FAMILIES = ("major", "minor", "seventh", "diminished", "augmented", "suspended", "bare")
FAMILY = np.array(
    [
        6 if kind == "5" else 5 if "sus" in kind else 4 if kind == "aug" else 3 if 3 in steps
        and 6 in steps else 1 if 3 in steps else 2 if 10 in steps else 0
        for kind, steps in ((kind, CHORDS[kind]) for kind in KINDS)
    ]
)  # fmt: skip
MOVES = {
    "home": (2, 12, 7),  # what it is in the key
    "kind": (2, 12, len(KINDS)),  # and how it is dressed
    "stay": (4, 2),  # if it is the one before, by the strength of the beat
    "motion": (7, 7, 12),  # from one family to another, and how far the root goes
    "path": (2, 12, 12),  # from one step of the key to another
    "loop": (2,),  # a return to the one before the last
    "place": (2, 4, 12, 7),  # what it is in the key, in each bar of four
    "last": (2, 12, 7),  # what closes the phrase
    "cadence": (2, 12, 12),  # and from where
}


@dataclass(frozen=True)
class Key:
    tonic: int
    name: str
    scale: tuple[int, ...]
    letter: str  # how the tonic is written

    @property
    def minor(self) -> int:
        return int(3 in self.scale and 4 not in self.scale)


def key(said: str) -> Key:
    """'E minor', 'F# dorian' or 'C', which is major."""
    tonic, _, mode = said.strip().partition(" ")
    mode = mode.strip().lower() or "major"
    if mode not in SCALES or tonic[:1].lower() not in STEPS or tonic[1:].strip("#b"):
        raise ValueError(f"not a key: {said!r}. A tonic and one of: {', '.join(SCALES)}")
    root = (STEPS[tonic[0].lower()] + tonic.count("#") - tonic[1:].count("b")) % 12
    return Key(root, mode, SCALES[mode], tonic[0].upper() + tonic[1:])


def roles(root: int | None, kind: str, inside: Key) -> Table:
    """What each of the twelve notes is over a chord: its root 0, third 1, fifth 2, another of its
    notes 3, a note of the key 4 or a stranger 5."""
    out = np.full(12, 5)
    out[[(inside.tonic + step) % 12 for step in inside.scale]] = 4
    if root is not None:
        for step in reversed(CHORDS[kind]):
            what = {0: 0, 3: 1, 4: 1, 6: 2, 7: 2, 8: 2}.get(step, 3)
            out[(root + step) % 12] = what
    return out


def strength(at: float, beats: float = 4, pulse: float = 1) -> int:
    """How strong a moment of the bar is: 3 on the one, 2 halfway, 1 on a beat, 0 off it."""
    place = at % beats
    if min(place, beats - place) < 0.01:
        return 3
    if abs(place - (pulse if pulse > 1 else 2)) < 0.01 and beats != 3 * (pulse == 1):
        return 2
    return int(abs(place / pulse - round(place / pulse)) < 0.01)


# Each function says which cell of each table a choice falls in. They take numbers or arrays that
# go together, so the same lines teach the weights and use them.


def alone(where: Any, note: Any, middle: Any) -> dict[str, tuple[Any, ...]]:
    degree = (note - where.tonic) % 12
    return {
        "role": (where.strength, where.long, where.roles[..., note % 12]),
        "degree": (where.minor, degree),
        "height": (np.clip(note - middle, -12, 12) + 12,),
    }


def closing(where: Any, note: Any) -> dict[str, tuple[Any, ...]]:
    return {"close": (where.minor, (note - where.tonic) % 12)}


def after(where: Any, last: Any, last_role: Any, note: Any) -> dict[str, tuple[Any, ...]]:
    step = note - last
    size = np.abs(step)
    outside = np.where(last_role < 4, 0, last_role - 3)
    role = where.roles[..., note % 12]
    return {
        "interval": (np.clip(step, -13, 13) + 13,),
        "resolve": (outside, np.minimum(size, 3)),
        "land": (np.digitize(size, (3, 5)), (role < 4) * 1, (where.strength > 1) * 1),
    }


def walking(where: Any, note: Any) -> dict[str, tuple[Any, ...]]:
    """A bass knows which chord it is under, for how long, and which one comes. Where none does,
    `left` is -1."""
    return {
        "under": (np.minimum(where.since, 3), where.third, (note - where.root) % 12),
        "ahead": (where.left, (note - where.then) % 12),
    }


def turning(before: Any, last: Any, note: Any) -> dict[str, tuple[Any, ...]]:
    return {
        "turn": (_turn(last - before), _turn(note - last)),
        "back": ((note == before) * 1,),
    }


def moves(
    minor: Any, strong: Any, bar: Any, closes: Any, before: Any, last: Any, chord: Any
) -> dict[str, tuple[Any, ...]]:
    """The cells for a chord after two others. A chord is its root from the tonic by its kind. What
    speaks of the last chord falls in cell -1 of its first axis when the phrase does not close."""
    (root, kind), (from_, was) = divmod(chord, len(KINDS)), divmod(last, len(KINDS))
    family, old = FAMILY[kind], FAMILY[was]
    return {
        "home": (minor, root, family),
        "kind": (minor, root, kind),
        "stay": (strong, (chord == last) * 1),
        "motion": (old, family, (root - from_) % 12),
        "path": (minor, from_, root),
        "loop": (((chord == before) & (chord != last)) * 1,),
        "place": (minor, bar % 4, root, family),
        "last": (np.where(closes, minor, -1), root, family),
        "cadence": (np.where(closes, minor, -1), from_, root),
    }


def _turn(step: Any) -> Any:
    """A leap down, a third down, a step down, the same, and up as well."""
    return np.digitize(step, (-4, -2, 0, 1, 3, 5))


@lru_cache(maxsize=1)
def _kept() -> dict[str, Table]:
    with np.load(DATA) as kept:
        return {name: kept[name] for name in kept.files}


def weights(style: str) -> dict[str, Table]:
    if style not in LINES:
        raise ValueError(f"no such style: {style!r}. There are {', '.join(LINES)}")
    return {
        name: _kept()[f"{style}/{name}"]
        for name in (*SHAPES, *(WALKS if style == "walk" else MOVES))
    }


def third(kind: str) -> int:
    """Which third a chord has: 0 a major one or none, 1 a minor one, 2 a minor one with a low
    fifth."""
    return 0 if 3 not in CHORDS[kind] else 1 + (6 in CHORDS[kind])
