"""Counts how people place the notes of a tune in time, for `levare.rhythm`.

uv run python tools/learn/rhythms.py FOLDER

FOLDER is where `corpora.py` left `tunes.json`. One tune in ten is not counted: what each note of
those costs, in bits, is said at the end. It leaves `src/levare/data/rhythms.npz`.
"""

import json
import sys
from pathlib import Path
from typing import Any

import numpy as np

from levare.rhythm import BARS, BEAT, BREATH, DATA, GRIDS, LONGEST, WAITS, context, smooth

type Table = Any

METRES = (("folk", 3), ("folk", 4), ("pop", 4), ("jazz", 4))


def placed(tune: dict[str, Any]) -> tuple[list[int], list[int]]:
    """When each note begins, in steps, and how many of them it sounds."""
    starts: list[int] = []
    longs: list[int] = []
    beats: dict[int, list[float]] = {}
    for at, *_ in tune["notes"]:
        beats.setdefault(int(at + 0.04), []).append(BEAT * (at - int(at + 0.04)))
    threes = {beat for beat, some in beats.items() if off(some, GRIDS[1]) < off(some, GRIDS[0])}
    for at, long, *_ in tune["notes"]:
        beat = int(at + 0.04)
        grid = (*GRIDS[beat in threes], BEAT)
        step = beat * BEAT + min(grid, key=lambda place: abs(place - BEAT * (at - beat)))
        if not starts or step > starts[-1]:
            starts.append(step)
            longs.append(max(1, round(long * BEAT)))
    return starts, longs


def off(some: list[float], grid: tuple[int, ...]) -> float:
    return sum(min(abs(place - each) for place in (*grid, BEAT)) for each in some)


def counts(tunes: list[dict[str, Any]], bar: int) -> tuple[Table, Table, Table]:
    seen = np.zeros((BARS, bar, len(WAITS) + 1, len(WAITS)))
    rings, first = np.full((len(WAITS), 12), 0.1), np.zeros(bar)
    for tune in tunes:
        starts, longs = placed(tune)
        for i, where in enumerate(context(starts, bar)[:-1]):
            wait = min(starts[i + 1] - starts[i], LONGEST)
            index = int(np.argmin(np.abs(np.array(WAITS) - wait)))
            seen[where][index] += 1
            first[starts[i + 1] % bar] += wait >= BREATH
            rings[index, min(11, max(0, round(12 * longs[i] / wait) - 1))] += 1
    return seen, rings, first


def cost(tunes: list[dict[str, Any]], chance: Table, bar: int) -> float:
    bits = []
    for tune in tunes:
        starts, _ = placed(tune)
        for i, where in enumerate(context(starts, bar)[:-1]):
            wait = min(starts[i + 1] - starts[i], LONGEST)
            bits.append(-np.log2(chance[where][int(np.argmin(np.abs(np.array(WAITS) - wait)))]))
    return float(np.mean(bits))


def main(folder: Path) -> None:
    every = json.loads((folder / "tunes.json").read_text())
    out = {}
    for style, beats in METRES:
        some = [t for t in every if t["style"] == style and t["beats"] == beats]
        some = [t for t in some if t.get("pulse", 1) == 1]
        test, train = some[::10], [t for i, t in enumerate(some) if i % 10]
        bar, name = beats * BEAT, f"{style}{beats}"
        seen, rings, first = counts(train, bar)
        plain = seen.sum((0, 1, 2)) + 0.5
        flat = np.broadcast_to(plain / plain.sum(), seen.shape)
        print(name, len(some), "tunes, bits a note:", round(cost(test, smooth(seen), bar), 2),
              "and", round(cost(test, flat, bar), 2), "without looking where it is")  # fmt: skip
        busy = [len(placed(t)[0]) / len({s // bar for s in placed(t)[0]}) for t in some]
        seen, rings, first = counts(some, bar)
        out[name] = seen.astype(np.uint16)
        out[f"{name} rings"] = rings.astype(np.float32)
        out[f"{name} first"] = first.astype(np.float32)
        out[f"{name} busy"] = np.quantile(busy, np.arange(1, 10) / 10).astype(np.float32)
    np.savez_compressed(DATA, **out)
    print(DATA.stat().st_size, "bytes")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
