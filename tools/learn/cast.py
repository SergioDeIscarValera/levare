"""Learns to name who plays from OpenMIC-2018, 20,000 pieces of ten seconds that people listened to
and said, of some instruments, whether they are there: https://zenodo.org/records/1432913

uv run python tools/learn/cast.py FOLDER

What a network trained on sound of every kind makes of each piece is given a name by one layer of
weights, all the instruments at once. Three quarters of them teach it, and the rest say how good it
is, as the authors of the collection split them.
"""

import csv
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

import numpy as np

from levare import cast
from levare.aside import aside
from levare.files import load

type Table = Any

# The names it keeps, and how much of the time each one plays: counted in 1,474 songs of the Lakh
# MIDI Dataset, as the share of stretches of ten seconds where it has a note. The pieces of OpenMIC
# were chosen for what is in them, so half of those that somebody asked about a sax have one.
# General MIDI has no mandolin and no ukulele: those two are a guess.
OFTEN = {
    "accordion": ("accordion", 0.018),
    "banjo": ("banjo", 0.011),
    "cello": ("cello", 0.013),
    "clarinet": ("clarinet", 0.030),
    "flute": ("flute", 0.114),
    "guitar": ("guitar", 0.657),
    "mallet_percussion": ("mallets", 0.087),
    "mandolin": ("mandolin", 0.011),
    "organ": ("organ", 0.138),
    "piano": ("piano", 0.532),
    "saxophone": ("sax", 0.121),
    "synthesizer": ("synth", 0.270),
    "trombone": ("trombone", 0.039),
    "trumpet": ("trumpet", 0.050),
    "ukulele": ("ukulele", 0.011),
    "violin": ("strings", 0.348),  # with the string sections
}
PULL, STEPS, PACE = 0.03, 250, 0.02


def logit(share: Table) -> Table:
    return np.log(share / (1 - share))


def learn(rows: Table, said: Table) -> tuple[Table, Table]:
    """The weights that make what was said the likeliest, and nothing where nobody was asked."""
    asked = ~np.isnan(said)
    share = (asked / asked.sum(0)).astype(np.float32)
    said = np.nan_to_num(said).astype(np.float32)
    table = np.zeros((rows.shape[1] + 1, said.shape[1]), np.float32)
    rows = np.concatenate([rows, np.ones((len(rows), 1), np.float32)], 1)
    pull = np.full((len(table), 1), PULL, np.float32)
    pull[-1] = 0
    going, wide = np.zeros((2, *table.shape), np.float32)
    for step in range(1, STEPS + 1):
        off = (1 / (1 + np.exp(-(rows @ table))) - said) * share
        slope = rows.T @ off + pull * table
        going += 0.1 * (slope - going)
        wide += 0.001 * (slope**2 - wide)
        pace = PACE * min(1, 2 * (STEPS - step) / STEPS)
        table -= pace * going / (1 - 0.9**step) / (np.sqrt(wide / (1 - 0.999**step)) + 1e-8)
    return table[:-1], table[-1]


def precision(said: Table, found: Table) -> float:
    """The mean of how many are right among the first so many, at each one that is there."""
    right = said[np.argsort(-found)]
    return float((np.cumsum(right) / np.arange(1, len(right) + 1))[right > 0].mean())


def main(folder: Path) -> None:
    said: dict[str, dict[str, float]] = defaultdict(dict)
    with (folder / "openmic-2018-aggregated-labels.csv").open() as file:
        for row in csv.DictReader(file):
            said[row["sample_key"]][row["instrument"]] = float(row["relevance"])
    keys = sorted(said)
    pieces = [keys[i : i + 200] for i in range(0, len(keys), 200)]

    def features(which: str) -> Table:
        paths = (folder / "audio" / key[:3] / f"{key}.ogg" for key in pieces[int(which)])
        return np.stack([cast.heard(load(path)).mean(1) for path in paths])

    rows = np.concatenate([made for _, made in aside(features, map(str, range(len(pieces))), 8)])
    told = np.array([[said[key].get(name, np.nan) for name in OFTEN] for key in keys])
    told = np.where(np.isnan(told) | (told == 0.5), np.nan, told > 0.5)
    taught = set((folder / "partitions" / "split01_train.csv").read_text().split())
    teach = np.array([key in taught for key in keys])
    middle, wide = rows[teach].mean(0), rows[teach].std(0) + 0.05
    scale = 10 / np.sqrt(rows.shape[1]) / wide
    table, bias = learn(((rows - middle) * scale)[teach], told[teach])
    table = table * scale[:, None]
    bias = bias - middle @ table
    for i, name in enumerate(OFTEN):
        asked = ~teach & ~np.isnan(told[:, i])
        found = rows[asked] @ table[:, i]
        print(f"{name:20}{precision(told[asked, i], found):5.0%} of {asked.sum()}")
    names, often = zip(*OFTEN.values(), strict=True)
    bias = bias + logit(np.array(often)) - logit(np.nanmean(told[teach], 0))
    kept = {"weights": table.astype(np.float16), "bias": bias.astype(np.float32)}
    np.savez_compressed(cast.DATA, names=np.array(names), **kept)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
