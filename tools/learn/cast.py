"""Learns to name who plays, from two teachers.

OpenMIC-2018 is 20,000 pieces of ten seconds of real music, and people said of some instruments
whether they are there: https://zenodo.org/records/1432913. It has sixteen names, and nobody was
asked about the harp. `company.py` makes arrangements of one to six parts where all of them are
known: it has the names that are left, and teaches to tell two who play at once.

uv run python tools/learn/cast.py OPENMIC COMPANY

What a network trained on sound of every kind makes of ten seconds goes through two layers of
weights that give all the names at once. Three quarters of OpenMIC teach them, and the rest say how
good they are, as the authors of the collection split it.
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

SHORT = {"mallet_percussion": "mallets", "saxophone": "sax", "synthesizer": "synth"}
SHORT |= {"violin": "strings"}  # with the string sections
APART = {"bass", "cymbals", "drums", "voice"}  # `apart` has already taken them out
# How often each one plays in ten seconds of an arrangement: counted in 12,584 stretches of 4,500
# songs of the Lakh MIDI Dataset. General MIDI has no mandolin and no ukulele: those are a guess.
OFTEN = {
    "accordion": 0.017, "bagpipes": 0.004, "banjo": 0.01, "bassoon": 0.007, "bells": 0.007,
    "cello": 0.011, "choir": 0.214, "clarinet": 0.027, "electric guitar": 0.539,
    "electric piano": 0.153, "flute": 0.15, "guitar": 0.724, "harmonica": 0.029, "harp": 0.011,
    "harpsichord": 0.018, "horn": 0.034, "mallets": 0.089, "mandolin": 0.011, "oboe": 0.028,
    "organ": 0.15, "piano": 0.54, "sax": 0.152, "sitar": 0.005, "steelpan": 0.004,
    "strings": 0.398, "synth": 0.336, "timpani": 0.009, "trombone": 0.044, "trumpet": 0.061,
    "tuba": 0.012, "ukulele": 0.011,
}  # fmt: skip
HALF = 0.5  # how far it goes back to that from the lessons, where some play much more often
BETWEEN, STEPS, AT_ONCE = 128, 800, 1024
PACE, PULL, LEFT_OUT = 0.002, 0.3, 0.4


def learn(rows: Table, said: Table, tilt: Table, whose: Table) -> tuple[Table, ...]:
    """Two layers that make what was said the likeliest, and nothing where nobody knows. Four in
    ten of what comes in, and of what goes between, are left out at each step: it cannot lean on
    any of them. `tilt` is how much likelier each name is in the lessons of one kind than in music,
    and `whose` the kind of each row: what is learnt is what is left."""
    dice = np.random.default_rng(0)
    asked = (~np.isnan(said)).astype(np.float32)
    said = np.nan_to_num(said).astype(np.float32)

    def some(*shape: int) -> Table:
        return (dice.uniform(-1, 1, shape) / np.sqrt(shape[0])).astype(np.float32)

    all_of_it = [some(rows.shape[1], BETWEEN), np.zeros(BETWEEN, np.float32)]
    all_of_it += [some(BETWEEN, said.shape[1]), np.zeros(said.shape[1], np.float32)]
    going, wide = ([np.zeros_like(each) for each in all_of_it] for _ in range(2))
    for step in range(1, STEPS + 1):
        here = dice.integers(0, len(rows), AT_ONCE)
        first, lean, last, bias = all_of_it
        seen = rows[here] * (dice.random((AT_ONCE, rows.shape[1]), np.float32) > LEFT_OUT)
        seen /= 1 - LEFT_OUT
        between = seen @ first + lean
        on = (between > 0) & (dice.random(between.shape, np.float32) > LEFT_OUT)
        between = between * on / (1 - LEFT_OUT)
        chances = 1 / (1 + np.exp(-(between @ last + bias + tilt[whose[here]])))
        off = (chances - said[here]) * asked[here] / asked[here].sum()
        back = off @ last.T * on / (1 - LEFT_OUT)
        slopes = seen.T @ back, back.sum(0), between.T @ off, off.sum(0)
        pace = PACE * (1 + np.cos(np.pi * step / STEPS)) / 2
        for i, slope in enumerate(slopes):
            going[i] = 0.9 * going[i] + 0.1 * slope
            wide[i] = 0.999 * wide[i] + 0.001 * slope**2
            by = going[i] / (1 - 0.9**step) / (np.sqrt(wide[i] / (1 - 0.999**step)) + 1e-8)
            kept = 1 - pace * PULL if i in (0, 2) else 1.0
            all_of_it[i] = all_of_it[i] * kept - pace * by.astype(np.float32)
    return tuple(all_of_it)


def logit(share: Table) -> Table:
    return np.log(share / (1 - share))


def share(said: Table) -> Table:
    """In how many of the lessons each one plays, and in half of them where nobody was asked."""
    asked = (~np.isnan(said)).sum(0)
    there = np.nansum(said, 0)
    return np.where(asked > 0, np.clip(there / np.maximum(asked, 1), 0.01, 0.99), 0.5)


def precision(said: Table, found: Table) -> float:
    """The mean of how many are right among the first so many, at each one that is there."""
    right = said[np.argsort(-found)]
    return float((np.cumsum(right) / np.arange(1, len(right) + 1))[right > 0].mean())


def with_names(rows: Table) -> Table:
    """What the network makes of each piece, and beside it how likely it finds its own names."""
    own = np.stack([cast._said(row)[cast.PLAYED] for row in rows])
    return np.concatenate([rows, own], 1).astype(np.float32)


def real(folder: Path, kept: Path, names: list[str]) -> tuple[Table, Table, Table]:
    """The pieces of OpenMIC, what was said of each, and which of them teach. What the network makes
    of them takes half an hour, so it is `kept`."""
    told: dict[str, dict[str, float]] = defaultdict(dict)
    with (folder / "openmic-2018-aggregated-labels.csv").open() as file:
        for row in csv.DictReader(file):
            name = SHORT.get(row["instrument"], row["instrument"])
            told[row["sample_key"]][name] = float(row["relevance"])
    keys = sorted(told)
    pieces = [keys[i : i + 200] for i in range(0, len(keys), 200)]

    def features(which: str) -> Table:
        paths = (folder / "audio" / key[:3] / f"{key}.ogg" for key in pieces[int(which)])
        return np.stack([cast.heard(load(path)).mean(1) for path in paths])

    if not kept.exists():
        made = aside(features, map(str, range(len(pieces))), 10)
        np.save(kept, np.concatenate([some for _, some in made]))
    rows = np.load(kept)
    said = np.array([[told[key].get(name, np.nan) for name in names] for key in keys])
    said = np.where(np.isnan(said) | (said == 0.5), np.nan, said > 0.5)
    taught = set((folder / "partitions" / "split01_train.csv").read_text().split())
    return with_names(rows), said, np.array([key in taught for key in keys])


def main(openmic: Path, company: Path) -> None:
    made = [np.load(path) for path in sorted(company.glob("company-*.npz"))]
    mixes = with_names(np.concatenate([each["rows"] for each in made]).astype(np.float32))
    known = made[0]["names"].tolist()
    with (openmic / "openmic-2018-aggregated-labels.csv").open() as file:
        asked = {row["instrument"] for row in csv.DictReader(file)} - APART
    names = sorted({*known, *(SHORT.get(name, name) for name in asked)})
    # General MIDI has no ukulele, so there is none in a mix.
    there = np.zeros((len(mixes), len(names)), np.float32)
    there[:, [names.index(name) for name in known]] = np.concatenate([m["said"] for m in made])
    there[there < 0] = np.nan
    rows, said, teach = real(openmic, company / "openmic.npy", names)
    all_rows = np.concatenate([rows[teach], mixes])
    middle, wide = all_rows.mean(0), all_rows.std(0) + 0.05
    lessons = said[teach], there
    often = logit(np.array([OFTEN[name] for name in names]))
    tilt = np.stack([HALF * (logit(share(each)) - often) for each in lessons])
    whose = np.repeat([0, 1], [len(each) for each in lessons])
    all_of_it = (all_rows - middle) / wide, np.concatenate(lessons)
    first, lean, last, bias = learn(*all_of_it, tilt.astype(np.float32), whose)
    lean, first = lean - middle / wide @ first, first / wide[:, None]
    found = np.maximum(rows @ first + lean, 0) @ last + bias
    each = []
    for i, name in enumerate(names):
        judged = ~teach & ~np.isnan(said[:, i])
        if judged.any():
            each.append(precision(said[judged, i], found[judged, i]))
            print(f"{name:20}{each[-1]:5.0%} of {judged.sum()}")
    print(f"{'all of them':20}{np.mean(each):5.1%}")
    kept = {"first": first, "lean": lean, "last": last, "bias": bias}
    kept = {name: table.astype(np.float16 if table.ndim > 1 else np.float32)
            for name, table in kept.items()}  # fmt: skip
    np.savez_compressed(cast.DATA, names=np.array(names), **kept)


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
