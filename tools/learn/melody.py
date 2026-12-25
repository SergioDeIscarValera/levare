"""Learns what a likely note is from `tunes.json`: a conditional logit, which has one best answer.

uv run python tools/learn/melody.py FOLDER
"""

import json
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import numpy as np
from scipy.optimize import minimize

from levare import taste
from levare.score import NAMES
from levare.taste import SHAPES, STYLES

REACH = 18  # semitones each way that a note could have been
MOST = 160_000  # notes of each style
RNG = np.random.default_rng(1)


def rows(tune: dict[str, Any]) -> list[Any]:
    """A line for each note: where it falls, the two before it, and which one it was."""
    key = tune["key"]
    tonic, mode = NAMES[key[0]], ("major", "minor")[key[1]]
    inside = taste.key(f"{tonic} {mode}")
    notes, chords = tune["notes"], tune["chords"]
    middle = int(np.median([n[2] for n in notes]))
    out, held, index = [], taste.roles(None, "", inside), 0
    before = last = last_role = None
    for place, (at, long, high, *_) in enumerate(notes):
        while index < len(chords) and chords[index][0] <= at + 0.01:
            held = taste.roles(chords[index][1], chords[index][2], inside)
            index += 1
        if before is not None and abs(high - middle) <= REACH:
            strong = taste.strength(at, tune["beats"], tune.get("pulse", 1))
            final = place == len(notes) - 1
            out.append(
                (
                    held,
                    inside.tonic,
                    inside.minor,
                    strong,
                    int(long >= 1),
                    middle,
                    before,
                    last,
                    last_role,
                    int(final),
                    high,
                )
            )
        before, last, last_role = last, high, held[high % 12]
    return out


def cells(lines: list[Any]) -> tuple[Any, Any]:
    """The cell of each table that each choice would fall in: (features, notes, choices)."""
    held, tonic, minor, strong, long, middle, before, last, last_role, final, high = (
        np.array(column) for column in zip(*lines, strict=True)
    )
    choice = np.arange(-REACH, REACH + 1)
    notes = middle[:, None] + choice
    roles = np.take_along_axis(held, notes % 12, 1)

    class Roles:
        def __getitem__(self, _: Any) -> Any:
            return roles

    where = SimpleNamespace(
        roles=Roles(),
        tonic=tonic[:, None],
        minor=minor[:, None],
        strength=strong[:, None],
        long=long[:, None],
    )
    found = {
        **taste.alone(where, notes, middle[:, None]),
        **taste.after(where, last[:, None], last_role[:, None], notes),
        **taste.turning(before[:, None], last[:, None], notes),
    }
    base, out = 0, []
    for name, shape in SHAPES.items():
        if name == "close":
            index = np.ravel_multi_index(
                np.broadcast_arrays(minor[:, None], (notes - tonic[:, None]) % 12), shape
            )
            # One cell more, that says nothing, for the notes that close nothing.
            index = np.where(final[:, None] == 1, index + base, -1)
        else:
            index = (
                np.ravel_multi_index(np.broadcast_arrays(*found[name], notes)[:-1], shape) + base
            )
        out.append(index.astype(np.int32))
        base += int(np.prod(shape))
    return np.stack(out), high - middle + REACH


def bits(weights: Any, index: Any, true: Any) -> tuple[float, Any]:
    """The mean cost of what was played, and the slope of it over each weight."""
    padded = np.append(weights, 0.0)
    score = padded[index].sum(0)
    score -= score.max(1, keepdims=True)
    chance = np.exp(score)
    chance /= chance.sum(1, keepdims=True)
    count = np.arange(len(true))
    slope = np.zeros(len(padded))
    for feature in index:
        slope += np.bincount(feature.ravel() % len(padded), chance.ravel(), len(padded))
        slope -= np.bincount(feature[count, true] % len(padded), minlength=len(padded))
    return -float(np.log2(chance[count, true] + 1e-300).mean()), slope[:-1] / len(true) / np.log(2)


def learn(index: Any, true: Any, keep: Any = None, pull: float = 2e-4) -> Any:
    size = sum(int(np.prod(shape)) for shape in SHAPES.values())
    mask = np.ones(size) if keep is None else keep

    def cost(weights: Any) -> tuple[float, Any]:
        value, slope = bits(weights * mask, index, true)
        return value + pull * float(weights @ weights), slope * mask + 2 * pull * weights

    return (
        minimize(cost, np.zeros(size), jac=True, method="L-BFGS-B", options={"maxiter": 120}).x
        * mask
    )


def only(*names: str) -> Any:
    return np.concatenate([np.full(int(np.prod(s)), float(n in names)) for n, s in SHAPES.items()])


def main(folder: Path) -> None:
    tunes = json.loads((folder / "tunes.json").read_text())
    kept = {}
    for style in STYLES:
        mine = [tune for tune in tunes if tune["style"] == style]
        RNG.shuffle(mine)
        cut = len(mine) // 10
        seen = [row for tune in mine[cut:] for row in rows(tune)]
        fresh = [row for tune in mine[:cut] for row in rows(tune)][:20_000]
        seen = [seen[i] for i in RNG.permutation(len(seen))[:MOST]]
        index, true = cells(seen)
        test, truth = cells(fresh)
        weights = learn(index, true)
        key_only = bits(
            learn(index[:, :40_000], true[:40_000], only("degree", "height")), test, truth
        )[0]
        steps_only = bits(learn(index[:, :40_000], true[:40_000], only("interval")), test, truth)[0]
        full = bits(weights, test, truth)[0]
        print(
            f"{style}: {len(true)} notes. Bits for each note of tunes never seen: any note "
            f"{np.log2(2 * REACH + 1):.2f}, the key {key_only:.2f}, "
            f"the interval {steps_only:.2f}, all {full:.2f}",
            flush=True,
        )
        base = 0
        for name, shape in SHAPES.items():
            size = int(np.prod(shape))
            kept[f"{style}/{name}"] = weights[base : base + size].reshape(shape).astype(np.float32)
            base += size
    known = dict(np.load(taste.DATA)) if taste.DATA.exists() else {}
    np.savez_compressed(taste.DATA, **{**known, **kept})
    print(taste.DATA, taste.DATA.stat().st_size, "bytes")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
