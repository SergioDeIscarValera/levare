"""The rhythm section of a jazz band, for chords that are written: a bass that walks through them,
the left hand of a pianist that comments on them, and a guitar in four.

How a bass walks was learnt from double bass players and lives in `taste`, as one more style that
`mould` knows. When a left hand plays, for how long and how hard is taken from pianists, out of the
Jazz Trio Database; which keys it plays is worked out for the chords of the piece.
"""

import itertools
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np

from levare import taste
from levare.clay import Line, changes, mould, root
from levare.errors import LevareError
from levare.laws import Arrives, Law, Repeats
from levare.score import CHORDS, Track, pitch
from levare.taste import Key

type Table = Any

DATA = Path(__file__).parent / "data" / "trio.npz"
BARS = 8  # in a passage
TRAITS = {
    "busy": "how often the hand comes down",
    "off": "how much of it off the beat",
    "held": "how long it stays down",
}
MIDDLE = 58  # B flat 3: around here a left hand plays without its bass
FELT = 49, 63  # where the three strings are that a swing guitar plays
SHORT = 0.3  # beats: a hand does not play less, whatever the microphone heard
STAY = 1.2  # what it costs to strike the same keys for one more bar, in semitones moved


SKIPS = (11, 6, 8, 11)  # how often a bass skips after each beat of a bar


def walk(
    chords: str,
    key: str = "C",
    low: str | int = "E1",
    high: str | int = "G3",
    skips: float = 2,
    laws: tuple[Law, ...] = (Repeats(2), Arrives()),
    heat: float = 0.6,
    seed: int = 0,
    beats: int = 4,
) -> Line:
    """A bass that walks through those chords, a note on each beat, as double bass players do: the
    root when a chord arrives, or another note of it, and a way to the next one. After the last
    chord it goes to the first.

    `skips` are the light notes between two beats, for every eight bars. It is a line of `mould` in
    the style "walk", so it can be asked `again` with a change, for `others` and for `why`."""
    bars = max(1, sum(bool(bar.strip()) for bar in chords.split("|")))
    words = [["_"] * beats for _ in range(bars)]
    often = np.resize(SKIPS, bars * beats) / np.sum(np.resize(SKIPS, bars * beats))
    many = min(round(skips * bars / 8), bars * beats // 2)
    for place in np.random.default_rng(seed).choice(bars * beats, many, False, often):
        words[place // beats][place % beats] = "_:.5 _:.5?"
    text = " | ".join(" ".join(bar) for bar in words)
    return mould(text, chords, key, "walk", low, high, laws, heat, seed, beats)


@dataclass(frozen=True)
class Hand:
    """Eight bars of a left hand: when it comes down, and how."""

    who: str
    song: str
    bpm: float
    at: Table  # in eighths
    shift: Table  # milliseconds
    long: Table  # beats
    voices: Table
    velocity: Table  # against its own middle


@dataclass(frozen=True)
class Take:
    """Whose hand it was, and its digits: a place among all of them."""

    who: str
    song: str
    bpm: float
    digits: dict[str, int]


def traits(hand: Hand) -> Table:
    waits = np.append(np.diff(hand.at), 16 * BARS / 2 - hand.at[-1]) / 2
    return np.array([
        len(hand.at) / BARS, (hand.at % 2).mean(), np.mean(np.minimum(hand.long / waits, 1)),
    ])  # fmt: skip


@lru_cache(maxsize=1)
def everybody() -> tuple[list[Hand], Table]:
    with np.load(DATA) as kept:
        cuts = np.cumsum(kept["many"])[:-1]
        strikes = zip(*(np.split(kept[k], cuts) for k in ("at", "shift", "long", "voices", "hard")),
                      strict=True)  # fmt: skip
        some = [
            Hand(
                *(str(who), str(song), float(bpm), at.astype(int), shift.astype(float)),
                *(long / 16, voices.astype(int), hard / 64),
            )
            for who, song, bpm, (at, shift, long, voices, hard) in zip(
                kept["who"], kept["song"], kept["bpm"], strikes, strict=True
            )
        ]
        edges = kept["edges"]
    digits = [
        [int(np.searchsorted(e, v)) for e, v in zip(edges.T, traits(h), strict=True)] for h in some
    ]
    return some, np.array(digits)


def four(guitar: Track, beat: float, chords: str, velocity: float = 66) -> None:
    """The guitar of a swing band, four to the bar: three strings of each chord, let go at once, the
    second and the fourth beats a little harder. It is felt under the bass and hardly heard."""
    from levare.guitarist import shapes

    grips = list(zip(changes(chords), shapes(chords), strict=True))
    bars = max(1, sum(bool(bar.strip()) for bar in chords.split("|")))
    for count in range(4 * bars):
        keys = next(keys for (at, _), (_, keys) in reversed(grips) if at <= count)
        middle = [key for key in keys if FELT[0] <= key <= FELT[1]][:3] or keys[1:4]
        back = count % 2
        guitar.strum(beat + count, middle, 0.45 if back else 0.6, velocity + 10 * back, ms=8)


def comp(
    track: Track,
    beat: float,
    chords: str,
    key: str = "C",
    low: str | int = "C3",
    high: str | int = "G4",
    velocity: float = 62,
    take: int = 0,
    bpm: float = 0,
    lead: Track | None = None,
    **wishes: int,
) -> Take:
    """Plays those chords, in bars of four, as the left hand of a jazz pianist under a solo: short
    chords without their root, mostly off the beat, that hardly move from one to the next.

    When it comes down is from a pianist of a trio, the one nearest to the wishes, a digit each:
    `busy=3, off=7, held=4`. With a `lead`, one who speaks in its rests. `take` 1, 2... is the next
    nearest. Every eight bars it is another passage. The eighths are written even: the track has the
    `swing`."""
    for wish in wishes:
        if wish not in TRAITS:
            raise LevareError(f"no wish called {wish}: there are {', '.join(TRAITS)}")
    said, inside = changes(chords), taste.key(key)
    bars = max(1, sum(bool(bar.strip()) for bar in chords.split("|")))
    ends = [at for at, _ in said[1:]] + [4.0 * bars]
    some, digits = everybody()
    cost = np.zeros(len(some))
    if bpm:
        cost += np.abs(np.log2(np.array([one.bpm for one in some]) / bpm))
    for wish, digit in wishes.items():
        cost += np.abs(digits[:, list(TRAITS).index(wish)] - digit) / 2
    strikes: list[tuple[float, float, int, float, float]] = []
    left = list(range(len(some)))
    first = None
    for turn in range(-(-bars // BARS)):
        begin = 4.0 * BARS * turn
        price = cost[left].copy()
        if first is not None:  # the same person goes on, if there is more of them
            price += [0.5 * (some[i].who != some[first].who) for i in left]
        if lead:
            price += [_over(some[i], lead, beat + begin) for i in left]
        index = left[int(np.argsort(price, kind="stable")[take % len(left) if not turn else 0])]
        left.remove(index)
        left = left or list(range(len(some)))
        first = index if first is None else first
        one = some[index]
        strikes += [
            (begin + at / 2, float(long), int(many), float(hard), float(shift))
            for at, shift, long, many, hard in zip(
                one.at, one.shift, one.long, one.voices, one.velocity, strict=True
            )
            if begin + at / 2 < 4 * bars
        ]
    # What falls just before a chord belongs to it: that is how a chord is announced.
    over = [
        next(
            i for i, end in enumerate(ends) if at + (0.5 if at % 1 else 0) < end or end == ends[-1]
        )
        for at, *_ in strikes
    ]
    grips = _led([said[i][1] for i in over], [int(at // 4) for at, *_ in strikes],
                 [ends[i] for i in over], said, inside, (pitch(low), pitch(high)))  # fmt: skip
    for n, ((at, long, many, hard, shift), i, grip) in enumerate(
        zip(strikes, over, grips, strict=True)
    ):
        until = min(ends[i], strikes[n + 1][0] if n + 1 < len(strikes) else 9e9)
        # The two that say which chord it is are the last to go.
        base = root(said[i][1])[0]
        guides = colours(said[i][1], "", inside)[0]
        order = sorted(grip, key=lambda note: ((note - base) % 12 not in guides, -note))
        for note in sorted(order[: max(many, 2)]):
            lasts = max(SHORT, min(long, until - at))
            track.note(beat + at, note, lasts, min(127, velocity * hard), shift)
    chosen = some[first or 0]
    return Take(
        chosen.who, chosen.song, chosen.bpm,
        dict(zip(TRAITS, digits[first or 0].tolist(), strict=True)),
    )  # fmt: skip


def _over(hand: Hand, lead: Track, begin: float) -> float:
    """How much of what the hand does falls on what the lead begins, and not in its rests."""
    starts = np.array([note.start for note in lead.notes])
    here = np.round(2 * (starts - begin)).astype(int)
    busy = np.bincount(here[(here >= 0) & (here < 8 * BARS)], minlength=8 * BARS) > 0
    return 1.5 * float(busy[hand.at].mean() - busy.mean())


# Which keys.


def colours(name: str, then: str, inside: Key) -> tuple[list[int], list[int]]:
    """What a left hand plays of a chord, in semitones over its root: the two that say which one it
    is, and what it may add. A seventh that resolves into a minor chord darkens."""
    base, kind = root(name)
    steps = CHORDS[kind]
    third = next((s for s in (4, 3, 5, 2) if s in steps), 7)
    seventh = next((s for s in (10, 11) if s in steps), 9 if 9 in steps else None)
    fifth = next((s for s in (7, 6, 8) if s in steps), 7)
    scale = {(inside.tonic + step - base) % 12 for step in inside.scale}
    if kind in ("dim7", "dim", "aug", "5"):
        return [steps[-1], third], [s % 12 for s in steps[:-1] if s != third]
    guides = [third] if seventh is None else [third, seventh]
    if third == 4 and seventh == 10:
        to, how = root(then) if then else (base, "")
        dark = 3 in CHORDS[how] and (to - base) % 12 == 5
        said = [s % 12 for s in steps if s > 12]
        ninth = said[0] if said else 1 if dark else 2
        return guides, [ninth, 8 if dark else 9]
    ninth = 2 if 2 in scale or 14 in steps else 0
    return guides, [fifth, ninth] + ([0] if seventh is None else [])


def spreads(
    name: str, then: str, inside: Key, reach: tuple[int, int]
) -> tuple[list[tuple[int, ...]], Table]:
    """Every way to hold it in one hand, and what each one costs."""
    base, _ = root(name)
    guides, more = colours(name, then, inside)
    tones = [(base + s) % 12 for s in dict.fromkeys([*guides, *more])]
    keys = [[k for k in range(reach[0], reach[1] + 1) if k % 12 == tone] for tone in tones]
    ways = {tuple(sorted(way)) for way in itertools.product(*keys)}
    out, cost = [], []
    for way in ways:
        gaps = np.diff(way)
        if way[-1] - way[0] > 14 or (gaps > 7).any():
            continue
        price = 0.25 * abs(np.mean(way) - MIDDLE)
        price += 3.0 * (gaps == 1).sum() + 4.0 * (gaps[-1] <= 1)
        price += 1.5 * (gaps[0] < 5) * (way[0] < 50)  # mud
        out.append(way)
        cost.append(price)
    if not out:
        raise LevareError(f"{name} does not fit in a hand between {reach[0]} and {reach[1]}")
    return out, np.array(cost)


def _led(
    names: list[str], bars: list[int], ends: list[float],
    said: list[tuple[float, str]], inside: Key, reach: tuple[int, int],
) -> list[tuple[int, ...]]:  # fmt: skip
    """The keys of each strike. The hand moves as little as it can from chord to chord, and does not
    hold one shape for ever: it is the cheapest way through all of them."""
    then = dict(said)
    held = [*zip(names, ends, bars, strict=True)]
    turns = [held[0], *(b for a, b in itertools.pairwise(held) if a[:2] != b[:2] or a[2] != b[2])]
    ways = [spreads(name, then.get(end, ""), inside, reach) for name, end, _ in turns]
    total, back = ways[0][1], []
    for (before, _), (after, own), one, two in zip(ways, ways[1:], turns, turns[1:], strict=False):
        move = np.array([[_moved(a, b) for b in after] for a in before])
        if one[:2] == two[:2]:
            move = np.where(move == 0, STAY, move * 0.5)
        whole = total[:, None] + move
        back.append(whole.argmin(0))
        total = whole.min(0) + own
    path = [int(np.argmin(total))]
    for came in back[::-1]:
        path.append(int(came[path[-1]]))
    grips = dict(zip(turns, (w[0][p] for w, p in zip(ways, path[::-1], strict=True)), strict=True))
    return [grips[one] for one in held]


def _moved(before: tuple[int, ...], after: tuple[int, ...]) -> float:
    if len(before) != len(after):
        near = [min(abs(a - b) for b in before) for a in after]
        return float(sum(near)) + 1
    steps = [abs(a - b) for a, b in zip(before, after, strict=True)]
    return float(sum(steps)) + 2.0 * max(0, steps[-1] - 4)
