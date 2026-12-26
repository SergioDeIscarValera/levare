"""Draws tunes with `levare.rhythm` and counts in them what was counted in the tunes of people: how
much falls between the beats, how much comes just before a bar and holds over it, and how the waits
from one note to the next are shared out.

uv run python evals/rhythms_are_sung.py
"""

import sys
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction
from itertools import pairwise

import numpy as np

from levare.rhythm import BEAT, DATA, LONGEST, WAITS, ahead_of, rhythm

FORMS = ("abac abad", "abab acad", "aabc aabd", "abcd abce")
SAME = 0.15  # of the waits may be others, and of the notes be somewhere else


def drawn(style: str, beats: int, seeds: range) -> np.ndarray:
    """[place in the bar, wait] of many tunes, as `rhythms.npz` has them of people."""
    bar, seen = beats * BEAT, np.zeros((beats * BEAT, len(WAITS)))
    for seed in seeds:
        for form in FORMS:
            for busy in (2, 5, 8):
                starts, at = [], Fraction(0)
                for word in rhythm(form, style, busy, beats, seed).replace("|", " ").split():
                    name, _, long = word.partition(":")
                    starts += [int(at * BEAT)] if name == "_" else []
                    at += Fraction(long)
                for a, b in pairwise(starts):
                    wait = min(b - a, LONGEST)
                    seen[a % bar, int(np.argmin(np.abs(np.array(WAITS) - wait)))] += 1
    return seen


def main() -> bool:
    good = True
    with np.load(DATA) as kept, ProcessPoolExecutor() as hands:
        for style, beats in (("pop", 4), ("folk", 4), ("folk", 3), ("jazz", 4)):
            people = kept[f"{style}{beats}"].sum((0, 2)).astype(float)
            people /= people.sum()
            bar, some = beats * BEAT, [range(at, at + 2) for at in range(0, 16, 2)]
            ours = np.sum(list(hands.map(drawn, [style] * 8, [beats] * 8, some)), axis=0)
            ours /= ours.sum()
            places = np.arange(bar)
            said = []
            for name, where in (
                ("between beats", places % BEAT > 0),
                ("before the bar", ahead_of(bar)),
            ):
                a, b = (float(table[where].sum()) for table in (people, ours))
                good &= abs(a - b) < SAME
                said.append(f"{name} {b:.1%}, people {a:.1%}")
            other = float(np.abs(people.sum(0) - ours.sum(0)).sum() / 2)
            good &= other < SAME
            print(f"{style:4} in {beats}: {'; '.join(said)}; {other:.0%} of the waits are others")
    return good


if __name__ == "__main__":
    sys.exit(not main())
