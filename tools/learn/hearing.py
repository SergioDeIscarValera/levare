"""Learns what a beat, a bar, a chord, a key and a tune look like, from recordings whose score is
known: the ones that `band.py` leaves. Each thing is a conditional logit, over one choice or over a
whole chain of them, and each has one best answer.

uv run python tools/learn/hearing.py TUNES.JSON FOLDER [FOLDER OF OTHERS, TO BE EXAMINED ON]

With a dash in place of the first two it learns nothing, and takes the exam with what it knows.
"""

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from pathlib import Path
from typing import Any

import numpy as np
from scipy import signal
from scipy.optimize import minimize
from scipy.special import logsumexp

from levare import hear
from levare.dsp import middle
from levare.engine import RATE
from levare.files import load
from levare.lattice import Lattice
from levare.score import CHORDS, chord
from levare.tones import (
    LONG,
    SHORT,
    SLOW,
    between,
    explained,
    folded,
    gathered,
    onsets,
    pitches,
)  # fmt: skip

type Table = Any

HANDS = 6
# The chords that are not told apart, by the one that they are heard as.
NEAR = {
    **{"6": "", "add9": "", "9": "7", "13": "7", "7b9": "7", "7#9": "7", "maj9": "maj7"},
    **{"m9": "m7", "m11": "m7", "madd9": "m", "m6": "m", "mmaj7": "m", "dim7": "dim"},
    **{"7sus4": "sus4"},
}
WEIGHTS: dict[str, Table] = {}


def each(job: Any, rows: list[Any]) -> list[Any]:
    """The job on all the rows, several at a time, with the weights that there are now."""
    with ProcessPoolExecutor(HANDS, get_context("fork")) as hands:
        return list(hands.map(job, rows, chunksize=2))


# One choice out of many.


def choose(rows: list[tuple[Table, Table]], pull: float = 1e-3) -> Table:
    """The weights that make the right choices likely. A row is (choices, signs) and which are
    right."""
    signs = np.stack([signs for signs, _ in rows])
    right = np.stack([right for _, right in rows])
    spread = signs.std((0, 1)) + 1e-6
    signs = signs / spread

    def cost(weights: Table) -> tuple[float, Table]:
        score = signs @ weights
        all_, good = logsumexp(score, 1), logsumexp(np.where(right, score, -np.inf), 1)
        chance = np.exp(score - all_[:, None])
        chance -= np.where(right, np.exp(score - good[:, None]), 0)
        slope = np.einsum("nc,ncs->s", chance, signs) / len(rows)
        return (all_ - good).mean() + pull * weights @ weights, slope + 2 * pull * weights

    return minimize(cost, np.zeros(len(spread)), jac=True, method="L-BFGS-B").x / spread


# A chain of them.


def chain(alone: Table, kinds: Table, pairs: Table) -> tuple[float, Table, Table]:
    """The logarithm of the whole, how likely each choice is at each step, and how often each pair
    of them is taken for each kind of step. All in scores, not in costs."""
    many = len(alone)
    top = alone.max(1, keepdims=True)
    here, move = np.exp(alone - top), np.exp(pairs)
    forth, back = np.empty_like(here), np.empty_like(here)
    whole, scale = float(top.sum()), np.empty(many)
    forth[0] = here[0]
    for t in range(many):
        if t:
            forth[t] = (forth[t - 1] @ move[kinds[t]]) * here[t]
        scale[t] = forth[t].sum()
        forth[t] /= scale[t]
    whole += float(np.log(scale).sum())
    back[-1] = 1
    taken = np.zeros_like(pairs)
    for t in range(many - 1, 0, -1):
        ahead = here[t] * back[t] / scale[t]
        taken[kinds[t]] += np.outer(forth[t - 1], ahead)
        back[t - 1] = move[kinds[t]] @ ahead
    return whole, forth * back, taken * move


def follow(rows: list[Any], one: Any, size: int, pull: float, start: Table | None = None) -> Table:
    """The weights of a chain. `one` says, for a row and the weights, its cost and its slope."""
    fork = get_context("fork")
    with ProcessPoolExecutor(HANDS, fork, _keep, (rows, one)) as hands:

        def cost(weights: Table) -> tuple[float, Table]:
            parts = hands.map(_part, [(weights, i) for i in range(HANDS)])
            value, slope, many = (sum(x) for x in zip(*parts, strict=True))
            return value / many + pull * weights @ weights, slope / many + 2 * pull * weights

        begin = np.zeros(size) if start is None else start
        found = minimize(cost, begin, jac=True, method="L-BFGS-B", options={"maxiter": 80})
    print(f"   {found.nit} rounds, {found.fun:.3f} nats a step")
    return found.x


JOB: tuple[list[Any], Any] = ([], None)


def _keep(rows: list[Any], one: Any) -> None:
    global JOB
    JOB = (rows, one)


def _part(said: tuple[Table, int]) -> tuple[float, Table, int]:
    weights, hand = said
    value, slope, many = 0.0, np.zeros(len(weights)), 0
    for row in JOB[0][hand::HANDS]:
        a, b, c = JOB[1](row, weights)
        value, slope, many = value + a, slope + b, many + c
    return value, slope, many


def one_chord(row: Any, weights: Table) -> tuple[float, Table, int]:
    signs, right, kinds, bits = row
    body, turn = weights[:-4].reshape(len(hear.HEARD), -1), weights[-4:]
    alone = (signs @ body.T).reshape(len(signs), -1)
    moved = ~np.eye(len(bits), dtype=bool)
    pairs = -np.stack([(turn[i] + turn[3] * bits) * moved for i in range(3)])
    all_, often, taken = chain(alone, kinds, pairs)
    good, often_, taken_ = chain(np.where(right, alone, -60.0), kinds, pairs)
    off, moves = (often - often_).reshape(len(signs), 12, -1), taken - taken_
    slope = np.einsum("trk,trs->ks", off, signs).reshape(-1)
    turns = [-(moves[i] * moved).sum() for i in range(3)] + [-(moves.sum(0) * bits * moved).sum()]
    return all_ - good, np.r_[slope, turns], len(signs)


def one_tune(row: Any, weights: Table) -> tuple[float, Table, int]:
    signs, right, times = row
    kinds, moved = hear.steps()
    many = kinds.max() + 1
    body, step, when = weights[: -many - 3], weights[-many - 3 : -3], weights[-3:]
    pairs = np.stack([step[kinds] + when[i] * moved for i in range(3)])
    alone = signs @ body
    all_, often, taken = chain(alone, times, pairs)
    good, often_, taken_ = chain(np.where(right, alone, -60.0), times, pairs)
    moves = taken - taken_
    slope = np.einsum("tc,tcs->s", often - often_, signs)
    steps = np.bincount(kinds.ravel(), moves.sum(0).ravel(), many)
    return all_ - good, np.r_[slope, steps, [(m * moved).sum() for m in moves]], len(signs)


# What there is to learn from.


def begun(path: Path) -> dict[str, Any]:
    said = json.loads(path.read_text())
    mono = signal.resample_poly(middle(load(path.with_suffix(".flac"))), 1, SLOW)
    mono = mono.astype(np.float32)
    begins = onsets(mono)
    _, wide, _ = pitches(mono, LONG, 480)
    _, narrow, _ = pitches(mono, SHORT, 240)
    looks = hear.speeds(begins)
    said["looks"] = looks[: int(said["seconds"][-1])].mean(0)
    kept = {"begins": begins, "wide": wide.astype(np.float16)}
    return said | kept | {"narrow": narrow.astype(np.float16), "path": str(path)}


def counted(said: dict[str, Any]) -> dict[str, Any]:
    """The ways to count what was heard, and which of them, with which bars, are right."""
    beats = hear.pulse(said["begins"])
    times = np.arange(len(said["wide"])) * 480 * SLOW / RATE
    ways = hear.countings(said["begins"], beats, said["wide"].astype(np.float32), times)
    right = []
    for grid, *_ in ways:
        at = written(said, grid)
        inside = np.flatnonzero((at > -0.3) & (at < 90))
        off = float(np.median(np.abs(at - np.round(at))[inside]))
        pace = abs(np.log2(60 / np.median(np.diff(grid)) / said["bpm"]))
        for meter, first in hear.METERS:
            on = np.round(at[inside[(inside - first) % meter == 0]]).astype(int)
            fair = meter == said["meter"] and off < 0.08 and pace < 0.05
            right.append(bool(fair and (on % meter == 0).mean() > 0.8))
    return {"ways": ways, "right": np.array(right)}


def bar_row(said: dict[str, Any]) -> Any:
    signs = [hear.downbeats(said["begins"], *way) for way in said["ways"]]
    return np.concatenate(signs), said["right"]


def sung(said: dict[str, Any]) -> Table:
    times = np.arange(len(said["narrow"])) * 240 * SLOW / RATE
    edges = between(said["beats"][said["first"] :], 4, said["half"])
    return explained(gathered(said["narrow"].astype(np.float32), times, edges), SHORT)


def written(said: dict[str, Any], moments: Table) -> Table:
    """The beat of the score at each of those seconds."""
    return np.interp(moments, said["seconds"], np.arange(len(said["seconds"])), left=-1, right=1e6)


def quartered(said: dict[str, Any], beats: Table) -> Table:
    """The beat of the score in the middle of each quarter of those beats. As it is written: a swing
    is something that is done to it."""
    edges = between(written(said, beats), 4)
    return (edges[:-1] + edges[1:]) / 2


def chord_row(said: dict[str, Any]) -> Any:
    first, beats = said["first"], said["beats"]
    edges = between(beats[first:], 1)
    at = written(said, (edges[:-1] + edges[1:]) / 2)
    last = said["chords"][-1][1]
    keep = (at >= 0) & (at < last)
    right = np.ones((len(at), len(hear.CHOICES)), bool)
    for a, b, root, kind in said["chords"]:
        kind = NEAR.get(kind, kind)
        here = (at >= a) & (at < b)
        if kind in hear.HEARD:
            right[here] = np.array([c == (root, kind) for c in hear.CHOICES])
        elif kind is not None:
            right[here] = np.array([c[0] == root for c in hear.CHOICES])
    signs = hear.chords(said["notes"][first:])
    kinds = np.array([hear.turned(i % said["count"], said["count"]) for i in range(len(at))])
    bits = np.where(np.eye(len(hear.CHOICES), dtype=bool), 0, hear.usual(*said["key"]))
    return signs[: len(at)][keep], right[keep], kinds[keep], bits


def tune_row(said: dict[str, Any]) -> Any:
    at = quartered(said, said["beats"][said["first"] :])
    end = max(a + n for a, n, *_ in said["melody"])
    keep = (at >= 0) & (at < end)
    true = np.full(len(at), len(hear.SUNG))
    for a, n, pitch, _ in sorted(said["melody"]):
        inside = hear.SUNG[0] <= pitch <= hear.SUNG[-1]
        true[(at >= a) & (at < a + n)] = pitch - hear.SUNG[0] if inside else -1
    right = np.arange(len(hear.SUNG) + 1) == true[:, None]
    right[true < 0] = True
    times = np.array([0, 2, 1, 2])[np.arange(len(at)) % 4]
    return hear.singing(said["quarters"])[keep], right[keep], times[keep]


def learn(folder: Path, scores: Path) -> dict[str, Table]:
    hear.known = lambda: WEIGHTS  # type: ignore[assignment]
    paths = sorted(folder.glob("*.json"))
    songs = each(begun, paths)
    print(len(songs), "recordings")
    # Its double and its half will do: which one it is depends on the bars, and is asked later.
    apart = [np.log2(hear.SPEEDS / s["bpm"]) for s in songs]
    right = [np.abs(a - np.round(a)) < 0.03 for a in apart]
    WEIGHTS["speed"] = choose([(s["looks"], r) for s, r in zip(songs, right, strict=True)])
    for said, more in zip(songs, each(counted, songs), strict=True):
        said.update(more)
        # The chords and the tune are learnt with the bars that were written.
        best = int(np.argmax(said["right"]))
        said["beats"], said["notes"], said["half"] = said["ways"][best // len(hear.METERS)]
        said["count"], said["first"] = hear.METERS[best % len(hear.METERS)]
    good = [bool(s["right"].any()) for s in songs]
    print(f"   a pulse that can be counted right in {np.mean(good):.0%}")
    songs = [said for said, fine in zip(songs, good, strict=True) if fine]
    size = len(hear.HEARD) * hear.chords(songs[0]["notes"][:1]).shape[2] + 4
    chords = follow([chord_row(s) for s in songs], one_chord, size, 1e-4)
    WEIGHTS["chord"], WEIGHTS["turn"] = chords[:-4].reshape(len(hear.HEARD), -1), chords[-4:]
    rows = each(bar_row, songs)
    WEIGHTS["bars"] = choose(rows, 3e-3)
    good = [right[np.argmax(signs @ WEIGHTS["bars"])] for signs, right in rows]
    print(f"   beats and bars right in {np.mean(good):.0%}")
    for said, quarters in zip(songs, each(sung, songs), strict=True):
        said["quarters"] = quarters
    tunes = [tune_row(s) for s in songs]
    many = hear.steps()[0].max() + 1
    signs = tunes[0][0].shape[2]
    found = follow(tunes, one_tune, signs + many + 3, 1e-4)
    WEIGHTS["tune"], WEIGHTS["step"] = found[:signs], found[signs:-3]
    WEIGHTS["when"] = found[-3:]
    WEIGHTS["key"] = keys(songs, scores)
    return WEIGHTS


def keys(songs: list[dict[str, Any]], tunes: Path) -> Table:
    """The key is learnt from what the recordings hold and, since they are few, from the scores of
    all the tunes that there are."""
    rows = []
    for said in songs:
        notes = said["notes"][said["first"] :]
        alone = (hear.chords(notes) @ WEIGHTS["chord"].T).reshape(len(notes), -1)
        turns = hear.turns(len(notes), said["count"], *said["key"])
        path = np.array(Lattice(list(-alone), turns).best()[0])
        rows.append((folded(notes).sum(0), path, said["key"]))
    for tune in json.loads(tunes.read_text()):
        held, loud = list[int](), np.zeros(12)
        ends = [at for at, *_ in tune["chords"][1:]] + [tune["notes"][-1][0] + 1]
        for (at, root, kind), end in zip(tune["chords"], ends, strict=True):
            kind = NEAR.get(kind, kind)
            if kind in hear.HEARD and end > at:
                held += [hear.CHOICES.index((root, kind))] * max(1, round(end - at))
                loud[[(root + step) % 12 for step in CHORDS[kind]]] += end - at
        for _, long, pitch, *_ in tune["notes"]:
            loud[pitch % 12] += long
        if len(held) > 8:
            rows.append((loud, np.array(held), tune["key"]))
    signs = each(_key_row, [(loud, path) for loud, path, _ in rows])
    right = [np.array([list(one) == list(key) for one in hear.KEYS]) for *_, key in rows]
    weights = choose(list(zip(signs, right, strict=True)), 1e-4)
    good = [r[np.argmax(s @ weights)] for s, r in zip(signs, right, strict=True)]
    many = len(songs)
    print(f"   key right in {np.mean(good[:many]):.0%} of the recordings, "
          f"{np.mean(good[many:]):.0%} of {len(good) - many} scores")  # fmt: skip
    return weights


def _key_row(said: tuple[Table, Table]) -> Table:
    return hear.keys(*said)


# The exam.


def near(some: Table, others: Table, most: float = 0.07) -> float:
    """How well two rows of moments agree. Both the missed and the made up count."""
    gaps = np.abs(some[:, None] - others[None]) < most
    found, fair = gaps.any(0).mean(), gaps.any(1).mean()
    return float(2 * found * fair / max(found + fair, 1e-9))


def judged(path: Path) -> dict[str, float]:
    said = json.loads(path.read_text())
    ear = hear.hear(path.with_suffix(".flac"))
    end = max(a + n for a, n, *_ in said["melody"])
    seconds = np.array([t for i, t in enumerate(said["seconds"]) if i < end])
    beats = ear.beats[ear.beats < seconds[-1] + 0.1]
    downs = ear.beats[ear.first :: ear.meter]
    out = {
        "tempo": float(abs(np.log2(ear.bpm / said["bpm"])) < 0.05),
        "beats": near(beats, seconds),
        "bars": near(downs[downs < seconds[-1] + 0.1], seconds[:: said["meter"]]),
    }
    at = quartered(said, ear.beats[ear.first :])
    names, tune = [""] * len(at), np.zeros(len(at), int)
    for i, name in ear.chords:
        names[i * 4 :] = [name] * (len(at) - i * 4)
    for begin, long, high in ear.tune:
        tune[round(begin * 4) : round((begin + long) * 4)] = high
    roots, whole, sung, any_, hush = [], [], [], [], []
    for a, b, root, kind in said["chords"]:
        for i in np.flatnonzero((at >= a) & (at < min(b, end))).tolist():
            tones = chord(names[i])
            roots.append(tones[0] % 12 == root)
            if kind is not None and "sus" not in kind and kind != "5":
                third = (tones[1] - tones[0]) == 3
                whole.append(roots[-1] and third == (3 in CHORDS[kind]))
    true = np.zeros(len(at), int)
    for a, n, pitch, _ in sorted(said["melody"]):
        true[(at >= a) & (at < a + n)] = pitch
    for one, other in zip(true, tune, strict=True):
        if one:
            sung.append(one == other)
            any_.append(other > 0 and (one - other) % 12 == 0)
    inside = (at >= 0) & (at < end) & (true == 0)
    hush = tune[inside] == 0
    tonic, minor = said["key"]
    scale = (ear.key.tonic + 3 * ear.key.minor - tonic - 3 * minor) % 12 == 0
    out |= {"roots": np.mean(roots), "chords": np.mean(whole), "scale": float(scale)}
    out["key"] = float((ear.key.tonic, int(ear.key.minor)) == (tonic, minor))
    out |= {"tune": np.mean(sung), "octaves": np.mean(any_)}
    out["silence"] = float(hush.mean()) if inside.any() else np.nan
    return out


def exam(folder: Path) -> None:
    paths = sorted(folder.glob("*.json"))
    rows = each(judged, paths)
    print(" " * 10 + " ".join(f"{name:>7}" for name in rows[0]))
    for path, row in zip(paths, rows, strict=True):
        print(f"{path.stem:10}" + " ".join(f"{value:7.0%}" for value in row.values()))
    for style in ("pop", "folk", "jazz", ""):
        some = [row for path, row in zip(paths, rows, strict=True) if path.stem.startswith(style)]
        if some:
            means = [np.nanmean([row[name] for row in some]) for name in rows[0]]
            print(f"{style or 'all':10}" + " ".join(f"{value:7.0%}" for value in means))


if __name__ == "__main__":
    tunes, folder, *others = sys.argv[1:]
    if folder != "-":
        weights = learn(Path(folder), Path(tunes))
        kept = {name: value.astype(np.float32) for name, value in weights.items()}
        np.savez_compressed(hear.DATA, **kept)
        print({k: v.shape for k, v in kept.items()}, hear.DATA.stat().st_size, "bytes")
    for other in others:
        exam(Path(other))
