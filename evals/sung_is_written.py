"""Listens to people who sing alone and compares what `levare hum` writes with what two people
wrote, note by note, and with how much those two agree. And with six tunes that everybody knows:
how much of the tune was meant, though it was not quite sung.

The voices are vocadito, 40 recordings, CC BY 4.0: https://zenodo.org/records/5578807

uv run python evals/sung_is_written.py FOLDER
"""

import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

import numpy as np
from scipy import signal
from scipy.optimize import linear_sum_assignment

from levare import hum
from levare.dsp import middle
from levare.files import load
from levare.tones import SLOW

type Table = Any

# In semitones from the first home note: some people sing them with other words, or stop before.
KNOWN = {
    25: "0 2 4 0 0 2 4 0 4 5 7 4 5 7 7 9 7 5 4 0 7 9 7 5 4 0 0 -5 0 0 -5 0",  # Frère Jacques
    14: "-5 -5 -3 -5 0 -1 -5 -5 -3 -5 2 0 -5 -5 7 4 0 -1 -1 -3 5 5 4 0 2 0",  # Happy Birthday
    20: "-5 0 0 2 0 -1 -3 -3 -3 2 2 4 2 0 -1 -5 -5 4 4 5 4 2 0 -3 -5 -5 -3 2 -1 0",  # We Wish You
    11: "0 0 0 -5 4 4 4 0 0 4 7 7 5 4 2 2 4 5 5 4 2 4 0 0 4 2 -5 -1 2 0",  # Clementine
    21: "7 7 7 7 7 7 7 0 3 7 5 5 5 5 5 5 5 -2 2 5 7 7 7 7 7 7 7 9 10 12 10 7 5 2 0 0 "
        "7 7 7 0 3 7 5 5 5 5 -2 2 5 7 7 7 7 9 10 12 10 7 5 2 0 0",  # Drunken Sailor
    12: "-5 0 -1 0 2 -3 2 0 -1 -3 -1 0 -5 0 -1 0 2 -3 2 0 -1 -3 -1 0",  # Love Me Tender
}  # fmt: skip


def alike(some: Table, others: Table, pitch: bool = True) -> float:
    """The notes that two lists share, as the F of both: within 50 ms, and half a semitone."""
    good = abs(np.subtract.outer(some[:, 0], others[:, 0])) <= 0.05
    if pitch:
        good &= abs(np.subtract.outer(some[:, 2], others[:, 2])) <= 0.5
    pairs = linear_sum_assignment(~good)
    return float(2 * good[pairs].sum() / (len(some) + len(others)))


def share(some: Table, tune: Table) -> float:
    """The notes of a tune that are there, in order, in whatever key."""
    best = 0.0
    for key in range(-14, 15):
        moved = tune + key + round(np.median(some) - np.median(tune))
        long = np.zeros((len(some) + 1, len(tune) + 1))
        for i, a in enumerate(some):
            for j, b in enumerate(moved):
                long[i + 1, j + 1] = max(long[i, j] + (a == b), long[i, j + 1], long[i + 1, j])
        best = max(best, float(2 * long[-1, -1] / (len(some) + len(tune))))
    return best


def one(path: Path) -> tuple[list[float], list[float]]:
    number = int(path.stem.rpartition("_")[2])
    slow = signal.resample_poly(middle(load(path)), 1, SLOW).astype(np.float32)
    sung = hum.notes(slow)
    two = []
    for who in "12":
        said = path.parents[1] / "Annotations" / "Notes" / f"{path.stem}_notesA{who}.csv"
        table = np.loadtxt(said, delimiter=",", ndmin=2)
        table[:, 1] = 69 + 12 * np.log2(table[:, 1] / 440)
        two.append(table[:, [0, 2, 1]])
    out = []
    for pitch in (True, False):
        out += [float(np.mean([alike(sung, other, pitch) for other in two]))]
        out += [alike(two[0], two[1], pitch)]
    if number not in KNOWN:
        return out, []
    tune = np.array(KNOWN[number].split(), int)
    return out, [share(np.round(sung[:, 2]), tune), share(hum.meant(sung)[0], tune)]


def main(folder: Path) -> bool:
    paths = sorted(folder.glob("**/Audio/vocadito_*.wav"))
    if not paths:
        print(f"no voices in {folder}")
        return False
    with ProcessPoolExecutor() as hands:
        rows = list(hands.map(one, paths))
    notes, people, begins, both = np.mean([row for row, _ in rows], 0)
    plain, meant = np.mean([known for _, known in rows if known], 0)
    print(f"{len(rows)} voices       levare  the two people")
    print(f"notes            {notes:.2f}    {people:.2f}")
    print(f"when they begin  {begins:.2f}    {both:.2f}")
    print(f"tunes that everybody knows: {plain:.0%} if rounded, {meant:.0%} as meant")
    return bool(notes > people - 0.03 and meant > plain + 0.1)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    sys.exit(not main(Path(sys.argv[1])))
