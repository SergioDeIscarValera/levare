"""Learns what a tune looks like on paper, so that `levare hum` can tell what somebody meant: which
note follows which in a key, which rhythms people write and where in the bar, and what gives a bar
line away. From the tunes that `corpora.py` leaves, and it says how well it does on others.

uv run python tools/learn/humming.py TUNES.JSON
"""

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

import numpy as np
from scipy.optimize import minimize
from scipy.special import logsumexp

from levare import hum

type Table = Any

HANDS = 8
BARS = 10  # of a tune in each phrase


def metre(tune: dict[str, Any]) -> int | None:
    kind = (4 if tune["beats"] == 2 else tune["beats"], tune.get("pulse", 1))
    return hum.METERS.index(kind) if kind in hum.METERS and tune["style"] != "jazz" else None


def weight(tune: dict[str, Any]) -> float:
    """A song counts for less: there are more of them, and they are longer."""
    return 1.0 if tune["style"] == "folk" else 0.35


def sixteenths(tune: dict[str, Any]) -> tuple[Table, Table]:
    notes = sorted({round(4 * at): pitch for at, _, pitch, *_ in tune["notes"]}.items())
    return np.array([at for at, _ in notes]), np.array([pitch for _, pitch in notes])


def bits(table: Table) -> Table:
    return -np.log(table / table.sum(-1, keepdims=True))


def counts(tunes: list[dict[str, Any]]) -> dict[str, Table]:
    step, first, last = np.full((2, 12, 12), 0.5), np.ones((2, 12)), np.ones((2, 12))
    leap = np.ones(27)
    go = [np.zeros((size, hum.STEPS + 1)) for size in hum.PLACES]
    begin = [np.ones(size) for size in hum.PLACES]
    for tune in tunes:
        (tonic, minor), much = tune["key"], weight(tune)
        at, pitch = sixteenths(tune)
        degree, gaps = (pitch - tonic) % 12, np.diff(at)
        breath = np.flatnonzero(gaps >= 6)
        np.add.at(step, (minor, degree[:-1], degree[1:]), much)
        np.add.at(leap, np.clip(np.diff(pitch), -13, 13) + 13, much)
        np.add.at(first, (minor, degree[np.r_[0, breath + 1]]), much)
        np.add.at(last, (minor, degree[np.r_[breath, len(degree) - 1]]), much)
        which = metre(tune)
        size = hum.PLACES[which or 0]
        if which is not None:
            np.add.at(go[which], (at[:-1] % size, np.minimum(gaps, hum.STEPS)), much)
            np.add.at(begin[which], at[np.r_[0, breath + 1]] % size, much)
    out = {"step": bits(step), "first": bits(first), "last": bits(last), "leap": bits(leap)}
    for i, (table, start) in enumerate(zip(go, begin, strict=True)):
        usual = table.sum(0) + 1
        table += 8 * usual / usual.sum()
        table[:, 0] = 1e-6
        out |= {f"go{i}": bits(table), f"begin{i}": bits(start)}
    return out


def phrase(tune: dict[str, Any], seed: int) -> tuple[Table, Table, int, float] | None:
    """Some bars of a tune from where a phrase begins to where another ends, at some tempo."""
    chance = np.random.default_rng(seed)
    at, pitch = sixteenths(tune)
    breaths = np.flatnonzero(np.diff(at) >= 6) + 1
    start = int(chance.choice([0, *breaths]))
    ends = [end for end in [*breaths, len(at)] if at[end - 1] < at[start] + 16 * BARS]
    inside = (np.arange(len(at)) >= start) & (np.arange(len(at)) < max([0, *ends]))
    bpm = float(np.clip(100 * 2 ** chance.normal(0, 0.35), 55, 190))
    place = int(at[start] % hum.PLACES[metre(tune) or 0])
    return (at[inside], pitch[inside], place, bpm) if inside.sum() >= 12 else None


def singing(said: tuple[dict[str, Any], int]) -> tuple[Table, Table, Table, int, float] | None:
    """A phrase as somebody would sing it: off the key and more off at the end, off the beat, in a
    tempo that drifts. With what was written: its sixteenths, its pitches, where it begins in the
    bar and how fast it went."""
    tune, seed = said
    found = phrase(tune, seed)
    if found is None:
        return None
    at, pitch, place, bpm = found
    chance, many = np.random.default_rng(seed + 1), len(at)
    beat = 60 / bpm * np.exp(np.cumsum(chance.normal(0, 0.008, at[-1] - at[0] + 1)))
    begins = np.r_[0, np.cumsum(beat / 4)][at - at[0]] + chance.normal(0, 0.035, many)
    off = chance.uniform(-0.5, 0.5) + np.cumsum(chance.normal(0, 0.05, many))
    sung = np.stack([begins, begins + 0.2, pitch + off + chance.normal(0, 0.3, many)], 1)
    return sung, at, pitch, place, float(60 / np.median(beat))


def right(way: hum.Way, tune: dict[str, Any], place: int, bpm: float) -> bool:
    pace = abs(np.log2(60 / np.median(way.pace) / bpm))
    return bool(way.meter == metre(tune) and way.place == place and pace < 0.1)


def row(said: tuple[dict[str, Any], int]) -> tuple[Table, Table, float] | None:
    """What speaks for each way to count a phrase, and which way is the right one."""
    found = singing(said)
    if found is None:
        return None
    sung, _, _, place, bpm = found
    written, inside = hum.meant(sung)
    ways, signs = hum.countings(sung[:, 0], written, inside)
    good = np.array([right(way, said[0], place, bpm) for way in ways])
    if not good.any():
        return None
    return signs.astype(np.float32), good, weight(said[0])


def home(said: tuple[dict[str, Any], int]) -> tuple[Table, Table, float] | None:
    """What speaks for each key of a phrase, and which is the right one."""
    found = singing(said)
    if found is None:
        return None
    sung, _, pitch, *_ = found
    ways, keys = hum.in_each_key(sung)
    good = [
        [(tonic - np.median(path - pitch)) % 12, minor] == said[0]["key"]
        for (_, path), (tonic, minor) in zip(ways, keys, strict=True)
    ]
    signs = hum.homes(sung, ways, keys).astype(np.float32)
    return (signs, np.array(good), weight(said[0])) if any(good) else None


def choose(rows: list[tuple[Table, Table, float]], pull: float = 2e-3) -> Table:
    most = max(len(right) for _, right, _ in rows)
    signs = np.stack([np.pad(one, ((0, most - len(one)), (0, 0))) for one, *_ in rows])
    right = np.stack([np.pad(one, (0, most - len(one))) for _, one, _ in rows])
    there = np.arange(most) < np.array([len(one) for _, one, _ in rows])[:, None]
    much = np.array([much for *_, much in rows])
    much /= much.sum()
    spread = signs[there].std(0) + 1e-3
    signs /= spread.astype(np.float32)

    def cost(weights: Table) -> tuple[float, Table]:
        score = np.where(there, signs @ weights.astype(np.float32), -1e9)
        whole = logsumexp(score, 1)
        good = np.where(right, score, -1e9)
        some = logsumexp(good, 1)
        off = np.exp(score - whole[:, None]) - np.exp(good - some[:, None])
        off *= much[:, None]
        slope = off.reshape(-1).astype(np.float32) @ signs.reshape(-1, signs.shape[2])
        return float((much * (whole - some)).sum() + pull * weights @ weights), (
            slope + 2 * pull * weights
        )

    found = minimize(cost, np.zeros(len(spread)), jac=True, method="L-BFGS-B",
                     options={"maxiter": 120})  # fmt: skip
    return found.x / spread


# The exam: tunes that were not learnt from, as somebody would sing them.


def exam(said: tuple[dict[str, Any], int]) -> list[float] | None:
    tune, _ = said
    found = singing(said)
    if found is None:
        return None
    sung, at, pitch, place, bpm = found
    plain = np.round(sung[:, 2])
    written, inside = hum.meant(sung)
    moved = np.median(written - pitch)
    tonic, minor = tune["key"]
    ways = hum.counted(sung[:, 0], written, inside)
    good = [right(way, tune, place, bpm) for way in ways[:4]]
    steps = np.diff(at)
    return [
        float(np.mean(plain - pitch == np.median(plain - pitch))),
        float(np.mean(written - pitch == moved)),
        float((inside.tonic - moved) % 12 == tonic and inside.minor == minor),
        float(np.mean(ways[0].steps == steps * np.median(ways[0].steps / steps))),
        float(abs(np.log2(ways[0].said(sung).bpm / bpm)) < 0.1),
        float(good[0]),
        float(any(good)),
        ways[0].chance,
    ]


def keep(weights: dict[str, Table]) -> None:
    """Where each hand reads them: the next step of the lesson builds on the ones before."""
    np.savez_compressed(hum.DATA, **{k: v.astype(np.float16) for k, v in weights.items()})


def main(path: Path) -> None:
    tunes = [t for t in json.loads(path.read_text()) if len(t["notes"]) > 12]
    order = np.random.default_rng(0).permutation(len(tunes))
    fifth = len(tunes) // 5
    others, some = ([tunes[i] for i in part] for part in (order[:fifth], order[fifth:]))
    weights = counts(some)
    keep(weights)
    with ProcessPoolExecutor(HANDS) as hands:
        jobs = [(tune, i) for i, tune in enumerate(some) if metre(tune) is not None]
        weights["home"] = choose([one for one in hands.map(home, jobs, chunksize=20) if one])
    keep(weights)
    with ProcessPoolExecutor(HANDS) as hands:
        rows = [one for one in hands.map(row, jobs, chunksize=20) if one]
    weights["bars"] = choose(rows)
    keep(weights)
    print(f"{len(rows)} phrases, {hum.DATA.stat().st_size} bytes")
    with ProcessPoolExecutor(HANDS) as hands:
        jobs = [(tune, i) for i, tune in enumerate(others) if metre(tune) is not None][:240]
        marks = np.array([one for one in hands.map(exam, jobs, chunksize=10) if one])
    names = (
        "notes if rounded",
        "notes as meant",
        "key",
        "rhythm",
        "tempo",
        "bars",
        "in four",
        "sure",
    )
    print(
        f"{len(marks)} others: "
        + ", ".join(f"{n} {m:.0%}" for n, m in zip(names, marks.mean(0), strict=True))
    )


if __name__ == "__main__":
    main(Path(sys.argv[1]))
