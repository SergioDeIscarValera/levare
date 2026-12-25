"""A pianist for chords that are written: a passage that somebody played over others, and the way to
play it over these. The passages are accompaniments of the POP909 dataset."""

import itertools
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np

from levare.clay import changes, root
from levare.errors import LevareError
from levare.score import CHORDS, Track, pitch

type Table = Any

DATA = Path(__file__).parent / "data" / "pianists.npz"
BARS = 8  # in a passage
KINDS = list(CHORDS)
TRAITS = {
    "busy": "how many notes a bar has",
    "broken": "one key after another, and not all at once",
    "off": "how much comes off the beat",
    "held": "how long the keys stay down",
    "high": "where the hands are",
}
OTHER = 3.0  # semitones that it costs to give a finger another part of the chord
STRANGE = 5.0  # and one that is not of the chord


@dataclass(frozen=True)
class Passage:
    song: str
    bpm: float
    notes: Table  # sixteenth, length in eighths of a beat, pitch, velocity
    chords: Table  # sixteenth, root, which of KINDS


@dataclass(frozen=True)
class Take:
    """The passage that was chosen, and its digits: a place among all of them, as in the atlas."""

    song: str  # its number in the dataset
    bpm: float
    digits: dict[str, int]


def traits(one: Passage) -> Table:
    at, long, high, _ = one.notes.T
    together = np.bincount(at, minlength=16 * BARS)
    begins = np.flatnonzero(together)
    off = [(t % 4 != 0) * (1.0 if t + (4 - t % 4) not in begins else 0.5) for t in begins]
    waits = np.append(np.diff(begins), 16 * BARS - begins[-1])
    gap = dict(zip(begins.tolist(), waits.tolist(), strict=True))
    held = np.mean(
        [min(n / 2 / gap[t], 4) for t, n in zip(at.tolist(), long.tolist(), strict=True)]
    )
    return np.array([len(at), (together[begins] == 1).mean(), np.mean(off), held, np.median(high)])


@lru_cache(maxsize=1)
def everybody() -> tuple[list[Passage], Table]:
    with np.load(DATA) as kept:
        many, changes_ = np.cumsum(kept["many"])[:-1], np.cumsum(kept["changes"])[:-1]
        rows = zip(
            kept["song"], kept["bpm"], np.split(kept["notes"].astype(int), many),
            np.split(kept["chords"].astype(int), changes_), strict=True,
        )  # fmt: skip
        some = [
            Passage(f"{song:03d}", float(bpm), notes, chords) for song, bpm, notes, chords in rows
        ]
        edges = kept["edges"]
    digits = [
        [int(np.searchsorted(e, v)) for e, v in zip(edges.T, traits(p), strict=True)] for p in some
    ]
    return some, np.array(digits)


def accompany(
    track: Track,
    beat: float,
    chords: str,
    low: str | int = "A1",
    high: str | int = "C6",
    velocity: float = 74,
    take: int = 0,
    bpm: float = 0,
    **wishes: int,
) -> Take:
    """Plays those chords, in bars of four, with the hands of a pianist who played others.

    The passage is the one that comes nearest to the wishes, a digit each, `busy=3, broken=8`, and
    that changes its chords where these do. Every four or eight bars it goes on or comes again.
    `low` and `high` are the keys at the ends: from "C3" it is the right hand alone, for when there
    is a bass. `take` 1, 2... is the next nearest."""
    for wish in wishes:
        if wish not in TRAITS:
            raise LevareError(f"no wish called {wish}: there are {', '.join(TRAITS)}")
    said = [(round(4 * at), name) for at, name in changes(chords)]
    bars = max(1, sum(bool(bar.strip()) for bar in chords.split("|")))
    ends = [at for at, _ in said[1:]] + [16 * bars]
    some, digits = everybody()
    cost = np.array([_unlike(one, said, bars) for one in some])
    if bpm:
        cost += np.abs(np.log2(np.array([one.bpm for one in some]) / bpm))
    for wish, digit in wishes.items():
        cost += np.abs(digits[:, list(TRAITS).index(wish)] - digit) / 2
    index = int(np.argsort(cost, kind="stable")[take % len(some)])
    one, ends_ = some[index], (pitch(low), pitch(high))
    level = velocity / np.median(one.notes[:, 3])
    for (start, name), end in zip(said, ends, strict=True):
        for at, long, key, hard in _over(one, start, end, name, ends_):
            track.note(beat + at / 4, key, long / 4, min(127, float(hard * level)))
    return Take(one.song, one.bpm, dict(zip(TRAITS, digits[index].tolist(), strict=True)))


def _unlike(one: Passage, said: list[tuple[int, str]], bars: int) -> float:
    """How badly the changes of these chords fall for that passage, for each bar."""
    here = {at for at, _ in said}
    long = min(bars, BARS)
    there = {int(at) for at in one.chords[:, 0] if at < 16 * long}
    missed = sum(at % (16 * BARS) not in there for at in here if at % 16)
    return (
        float(missed * BARS / bars + 0.5 * len(there - {at for at in here if at < 16 * long}))
        / long
    )


def _over(
    one: Passage, start: int, end: int, name: str, reach: tuple[int, int]
) -> list[tuple[int, float, int, float]]:
    """What the passage does from one sixteenth to another, over that chord: (sixteenth, length in
    sixteenths, pitch, velocity)."""
    out = []
    turn = 16 * BARS
    # Its own chords cut the stretch in pieces: each finger has one meaning in each piece.
    cuts = [start]
    for lap in range(start // turn, (end - 1) // turn + 1):
        cuts += [lap * turn + int(at) for at in one.chords[:, 0] if start < lap * turn + at < end]
        cuts += [lap * turn] * (start < lap * turn)
    cuts = [*sorted(set(cuts)), end]
    for a, b in itertools.pairwise(cuts):
        first = a % turn
        at, long, key, hard = one.notes.T
        here = (at >= first) & (at < first + b - a)
        here &= (key >= reach[0] - 6) & (key <= reach[1] + 6)
        if not here.any():
            continue
        _, base, kind = one.chords[np.searchsorted(one.chords[:, 0], first, "right") - 1]
        fingers = np.unique(key[here])
        given = _fingered(fingers, int(base), KINDS[int(kind)], name, reach)
        for t, n, k, v in zip(at[here], long[here], key[here], hard[here], strict=True):
            to = given.get(int(k))
            if to is not None:
                now = a + int(t) - first
                # Nothing rings into the next chord of the piece.
                out.append((now, min(float(n) / 2, end - now + 0.2), to, float(v)))
    return out


def _part(interval: int) -> int:
    """What a note is to its chord: 0 the root, 1 the third, 2 the fifth, 3 the rest of it."""
    return {0: 0, 3: 1, 4: 1, 6: 2, 7: 2, 8: 2}.get(interval % 12, 3)


def _fingered(
    fingers: Table, base: int, kind: str, name: str, reach: tuple[int, int]
) -> dict[int, int]:
    """Where each finger goes, from the chord it played to this one. No finger crosses another, and
    all together they move as little as they can: it is a transport in one dimension, solved
    exactly. Each one keeps its part of the chord if that does not take it far."""
    tonic, own = root(name)
    tones = {(tonic + step) % 12: _part(step) for step in CHORDS[own]}
    bass = re.search(r"/([A-G][#b]?)$", name)
    lowest = root(bass[1])[0] if bass else tonic
    keys = np.arange(reach[0], reach[1] + 1)
    parts = np.array([tones.get(int(k) % 12, -1) for k in keys])
    known = {(base + step) % 12 for step in CHORDS[kind]}
    fingers = fingers[-len(keys) :]
    cost = np.empty((len(fingers), len(keys)))
    for i, finger in enumerate(fingers):
        part = _part(int(finger) - base) if int(finger) % 12 in known else 3
        cost[i] = np.abs(keys - finger) + np.where(parts == part, 0, OTHER)
        cost[i][parts < 0] = np.inf
    if fingers[0] < 53 and (fingers[0] - base) % 12 == 0:
        # The left hand holds the root, or what is written under the chord.
        cost[0] = np.where(keys % 12 == lowest, np.abs(keys - fingers[0]), np.inf)
    # Fingers that find no place of their own are left out, from the middle of the hand.
    most = int(np.isfinite(cost).any(0).sum())
    while len(fingers) > most:
        gone = len(fingers) // 2
        fingers, cost = np.delete(fingers, gone), np.delete(cost, gone, 0)
    total = cost[0].copy()
    came = np.zeros(cost.shape, int)
    for i in range(1, len(fingers)):
        best = np.minimum.accumulate(total)
        where = np.maximum.accumulate(np.where(total <= best, np.arange(len(keys)), 0))
        total = np.append(np.inf, best[:-1]) + cost[i]
        came[i] = np.append(0, where[:-1])
    if not np.isfinite(total).any():
        return {}
    out, k = {}, int(np.argmin(total))
    for i in range(len(fingers) - 1, -1, -1):
        out[int(fingers[i])] = int(keys[k])
        k = int(came[i][k])
    return _coloured(out, tones, reach)


def _coloured(
    given: dict[int, int], tones: dict[int, int], reach: tuple[int, int]
) -> dict[int, int]:
    """A chord is not that chord without its third and what it has over the fifth. When no finger
    has them, one that doubles another goes to the nearest."""
    for tone, part in sorted(tones.items(), key=lambda t: t[1] == 3):
        have = [key % 12 for key in given.values()]
        if part not in (1, 3) or tone in have:
            continue
        taken, moves = set(given.values()), []
        for finger, key in list(given.items())[:-1] if len(given) > 2 else []:
            if have.count(key % 12) > 1 and key >= 48:
                for to in range(max(key - 5, reach[0]), min(key + 5, reach[1]) + 1):
                    if to % 12 == tone and to not in taken:
                        moves.append((abs(to - key), finger, to))
        if moves:
            _, finger, to = min(moves)
            given[finger] = to
    return given
