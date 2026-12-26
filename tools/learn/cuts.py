"""Learns to see a cut, from films whose shots people marked: the BBC Planet Earth dataset, by
Lorenzo Baraldi and others, CC BY 4.0, https://zenodo.org/records/14865504

uv run python tools/learn/cuts.py FOLDER

FOLDER holds pairs of `bbc_NN.mp4` and `NN_Name.txt`. The first half of them teaches, and the exam
is on the others. A film of nature is calm, so its shots are also edited here as those of a trailer:
faster, shaken, shorter, through the black, or melting into each other, and it is known where.

It leaves `src/levare/data/cuts.npz`: a logit over `eyes.signs`.
"""

import sys
from itertools import pairwise
from pathlib import Path
from random import Random
from typing import Any

import numpy as np
from scipy.optimize import minimize

from levare import eyes

type Table = Any

NEAR = 0.2  # seconds that a cut may be found away from where it is


def marked(path: Path) -> list[tuple[int, int]]:
    """The last frame of each shot and the first of the next one."""
    shots = [tuple(map(int, line.split())) for line in path.read_text().splitlines() if line]
    return [(end, start) for (_, end), (start, _) in pairwise(shots)]


def edited(seen: Table, true: list[tuple[int, int]], many: int, luck: Random) -> Any:
    """A film made of pieces of the shots of another one, and where each of them begins."""
    shots = [(start, end) for (_, start), (end, _) in pairwise(true) if end - start > 30]
    out: list[Table] = []
    marks: list[tuple[int, int]] = []
    now = 0
    for _ in range(many):
        first, last = luck.choice(shots)
        speed = luck.choice((1, 1, 2, 3, 5))
        long = min(round(luck.lognormvariate(3.4, 0.7)) + 7, (last - first) // speed)
        at = luck.randrange(first, last - long * speed + 1)
        piece = seen[at : at + long * speed : speed].astype(np.float32)
        if luck.random() < 0.3:
            shake = [(luck.randint(-2, 2), luck.randint(-3, 3)) for _ in piece]
            square = piece.reshape(-1, eyes.HIGH, eyes.WIDE, 3)
            rolled = [np.roll(p, s, (0, 1)) for p, s in zip(square, shake, strict=True)]
            piece = np.stack(rolled).reshape(len(piece), -1)
        piece *= luck.uniform(0.5, 1.2)
        how = luck.random()
        if out and how < 0.15:
            fade = luck.randint(4, 24)
            black = np.zeros((luck.randint(3, 20), piece.shape[1]), np.float32)
            rise = min(fade, len(piece) // 2)
            piece[:rise] *= np.linspace(0, 1, rise, endpoint=False)[:, None]
            tail = min(luck.randint(1, 24), len(out[-1]) // 2)
            out[-1][-tail:] *= np.linspace(1, 0, tail)[:, None]
            out.append(black)
            now += len(black)
            marks.append((now - 1, now + 1))
        elif out and how < 0.3:
            melt = min(luck.randint(5, 24), len(piece) // 2, len(out[-1]) // 2)
            share = np.linspace(0, 1, melt + 2)[1:-1, None]
            piece[:melt] = piece[:melt] * share + out[-1][-melt:] * (1 - share)
            out[-1] = out[-1][:-melt]
            now -= melt
            marks.append((now - 1, now + melt))
        elif out:
            marks.append((now - 1, now))
        out.append(piece)
        now += len(piece)
    return np.concatenate(out).clip(0, 255).astype(np.uint8), marks


def fit(signs: Table, right: Table, weight: Table, pull: float = 1e-7) -> Table:
    middle, spread = signs.mean(0), signs.std(0) + 1e-9
    middle[-1], spread[-1] = 0, 1
    scaled = (signs - middle) / spread

    def cost(weights: Table) -> tuple[float, Table]:
        score = scaled @ weights
        loss = np.logaddexp(0, score) - right * score
        slope = scaled.T @ (weight * (1 / (1 + np.exp(-score)) - right))
        whole = weight.sum()
        return (
            weight @ loss
        ) / whole + pull * weights @ weights, slope / whole + 2 * pull * weights

    found = minimize(cost, np.zeros(signs.shape[1]), jac=True, method="L-BFGS-B").x / spread
    found[-1] -= (middle * found)[:-1].sum()
    return found


def fair(found: Table, rate: float, true: list[tuple[int, int]]) -> tuple[float, float, float]:
    """How many of the marked ones are found, how many of the found are marked, and both in one."""
    spans = np.array(true) / rate + np.array([-NEAR, NEAR])
    near = (found[:, None] >= spans[:, 0]) & (found[:, None] <= spans[:, 1])
    got, right = near.any(0).mean(), near.any(1).mean() if len(found) else 0.0
    return float(got), float(right), float(2 * got * right / max(got + right, 1e-9))


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    films = []
    for path in sorted(folder.glob("bbc_??.mp4")):
        kept = path.with_suffix(".npz")
        if not kept.exists():
            seen, pace = eyes.frames(path)
            np.savez(kept, seen=seen, rate=pace)
        with np.load(kept) as said:
            seen, pace = said["seen"], float(said["rate"])
        true = marked(next(folder.glob(f"{path.stem[-2:]}_*.txt")))
        made, marks = edited(seen, true, 600, Random(path.stem))
        films.append((path.stem, pace, true, eyes.signs(seen)))
        films.append((f"{path.stem} edited", pace, marks, eyes.signs(made)))
        print(path.stem, len(seen), "frames", pace, len(true), "cuts")
    teach = films[: (len(films) + 2) // 4 * 2]
    rows: list[Table] = []
    right: list[Table] = []
    weight: list[Table] = []
    for *_, true, signs in teach:
        truth, count = np.zeros(len(signs)), np.ones(len(signs))
        for end, start in true:
            if start - end == 1:
                # The marks of some films are late by a frame. What changes the most is the cut.
                near = max(0, start - 2)
                truth[near + int(np.argmax(signs[near : start + 3, 0]))] = 1
            else:
                count[max(0, end - 1) : start + 2] = 0
                truth[(end + start + 1) // 2] = count[(end + start + 1) // 2] = 1
        rows.append(signs)
        right.append(truth)
        weight.append(count)
    weights = fit(np.concatenate(rows), np.concatenate(right), np.concatenate(weight))
    # As many are missed as are made up.
    weights[-1] -= max(np.arange(-4, 4, 0.25), key=lambda least: sum(
        fair(eyes.peaks(signs @ weights - least) / pace, pace, true)[2]
        for _, pace, true, signs in teach
    ))  # fmt: skip
    print(dict(zip(eyes.NAMES, weights.round(2).tolist(), strict=True)))
    for name, pace, true, signs in films:
        got, sure, both = fair(eyes.peaks(signs @ weights) / pace, pace, true)
        print(
            f"{name} finds {got:.1%} of {len(true)}, "
            f"and {sure:.1%} of what it finds is there: {both:.3f}"
        )
    np.savez_compressed(eyes.DATA, cuts=weights.astype(np.float32))
