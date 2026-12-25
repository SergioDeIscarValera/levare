"""Learns where chords go, from `changes.json` and from the chords under `tunes.json`.

uv run python tools/learn/chords.py FOLDER
"""

import json
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

import numpy as np
from scipy.optimize import minimize

from levare import taste
from levare.taste import FAMILY, KINDS, MOVES, STYLES

MOST = 60_000  # chords of each style
type Phrase = list[tuple[int, int, int, int, int]]  # minor, strength, bar, closes, chord


def phrase(chords: list[Any], tonic: int, minor: int, beats: float, bars: int) -> Phrase:
    """A chord for each bar and each change."""
    out, held, moves = [], None, {float(at): (root, kind) for at, root, kind in chords}
    for at in sorted({*moves, *(bar * beats for bar in range(bars))}):
        held = moves.get(at, held)
        if held and at < bars * beats:
            chord = (held[0] - tonic) % 12 * len(KINDS) + KINDS.index(held[1])
            out.append((minor, taste.strength(at, beats), int(at // beats), 0, chord))
    return [*out[:-1], (*out[-1][:3], 1, out[-1][4])] if out else []


def songs(folder: Path, style: str) -> list[list[Phrase]]:
    out = []
    for tune in json.loads((folder / "tunes.json").read_text()):
        if tune["style"] == style and tune["chords"]:
            (tonic, minor), beats = tune["key"], tune["beats"]
            size = 8 * beats
            whole = max(at for at, *_ in tune["chords"])
            parts = []
            for start in np.arange(0, whole + 0.1, size):
                inside = [[a - start, r, k] for a, r, k in tune["chords"] if 0 <= a - start < size]
                parts.append(phrase(inside, tonic, minor, beats, 8))
            out.append(parts)
    if style == "pop":
        for song in json.loads((folder / "changes.json").read_text()):
            home = Counter(
                int(FAMILY[KINDS.index(kind)] == 1)
                for part in song["phrases"]
                for _, root, kind in part["chords"]
                if root == song["tonic"]
            )
            minor = int(home[1] > home[0])
            out.append(
                [
                    phrase(part["chords"], song["tonic"], minor, song["beats"], part["bars"])
                    for part in song["phrases"]
                ]
            )
    return out


def rows(parts: list[Phrase]) -> list[tuple[int, ...]]:
    out: list[tuple[int, ...]] = []
    for part in parts:
        for two, one, (minor, strong, bar, closes, chord) in zip(
            part, part[1:], part[2:], strict=False
        ):
            out.append((minor, strong, bar % 4, closes, two[-1], one[-1], chord))
    return out


def cells(contexts: Any) -> Any:
    minor, strong, bar, closes, before, last = (column[:, None] for column in contexts.T)
    chords = np.arange(12 * len(KINDS))
    base, out = 0, []
    for name, index in taste.moves(minor, strong, bar, closes, before, last, chords).items():
        shape = MOVES[name]
        *all_, _ = np.broadcast_arrays(*index, minor * chords)
        silent = all_[0] < 0
        flat = np.ravel_multi_index([np.maximum(i, 0) for i in all_], shape) + base
        out.append(np.where(silent, -1, flat).astype(np.int32))
        base += int(np.prod(shape))
    return np.stack(out)


def bits(weights: Any, index: Any, true: Any, times: Any) -> tuple[float, Any]:
    padded = np.append(weights, 0.0)
    score = padded[index].sum(0)
    score -= score.max(1, keepdims=True)
    chance = np.exp(score)
    chance /= chance.sum(1, keepdims=True)
    row, size = np.arange(len(true)), len(padded)
    slope, spread = np.zeros(size), (chance * times[:, None]).ravel()
    for feature in index:
        slope += np.bincount(feature.ravel() % size, spread, size)
        slope -= np.bincount(feature[row, true] % size, times, size)
    whole = times.sum()
    cost = -float((np.log2(chance[row, true] + 1e-300) * times).sum() / whole)
    return cost, slope[:-1] / whole / np.log(2)


def table(lines: list[tuple[int, ...]]) -> tuple[Any, Any, Any]:
    """Each different line once, and how many times it was there."""
    found, times = np.unique(np.array(lines), axis=0, return_counts=True)
    return cells(found[:, :-1]), found[:, -1], times.astype(float)


def study(folder: Path, style: str) -> tuple[str, dict[str, Any]]:
    dice = np.random.default_rng(1)
    mine = songs(folder, style)
    order = dice.permutation(len(mine))
    cut = len(mine) // 10
    fresh = [row for i in order[:cut] for row in rows(mine[i])]
    seen = [row for i in order[cut:] for row in rows(mine[i])]
    seen = [seen[i] for i in dice.permutation(len(seen))[:MOST]]
    train, test = table(seen), table(fresh)

    def cost(weights: Any) -> tuple[float, Any]:
        value, slope = bits(weights, *train)
        return value + 1e-4 * float(weights @ weights), slope + 2e-4 * weights

    size = sum(int(np.prod(shape)) for shape in MOVES.values())
    start = np.zeros(size)
    weights = minimize(cost, start, jac=True, method="L-BFGS-B", options={"maxiter": 120}).x
    # What a plain table of pairs would say, for comparison.
    pairs = Counter((row[-2], row[-1]) for row in seen)
    firsts = Counter(row[-2] for row in seen)
    alone = Counter(row[-1] for row in seen)
    plain = np.mean(
        [
            -np.log2(
                (pairs[row[-2], row[-1]] + 5 * (alone[row[-1]] + 0.1) / (len(seen) + 28.8))
                / (firsts[row[-2]] + 5)
            )
            for row in fresh
        ]
    )
    said = (
        f"{style}: {len(seen)} chords. Bits for each chord of songs never seen: any chord "
        f"{np.log2(12 * len(KINDS)):.2f}, a table of pairs {plain:.2f}, "
        f"all {bits(weights, *test)[0]:.2f}"
    )
    kept, base = {}, 0
    for name, shape in MOVES.items():
        count = int(np.prod(shape))
        kept[f"{style}/{name}"] = weights[base : base + count].reshape(shape).astype(np.float16)
        base += count
    return said, kept


def main(folder: Path) -> None:
    known = dict(np.load(taste.DATA)) if taste.DATA.exists() else {}
    with ProcessPoolExecutor(len(STYLES)) as pool:
        for said, kept in pool.map(study, [folder] * len(STYLES), STYLES):
            print(said, flush=True)
            known |= kept
    np.savez_compressed(taste.DATA, **known)
    print(taste.DATA, taste.DATA.stat().st_size, "bytes")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
