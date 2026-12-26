"""Rhythms for a tune, as people sing them: when each note begins, how long it lasts and where the
phrase breathes, with the pitches left open for `clay.mould`.

It is a chain: how long until the next note, given where in the bar this one is, how long the last
wait was, and how many bars ago the last breath was. It was counted, by `tools/learn/rhythms.py`, in
the tunes that `taste` learnt its notes from. The form is not left to it. Each bar has a letter, and
a letter is the same rhythm each time that it comes, as in any song: so whole tunes are drawn, and
one of those that the chain finds likely, with its bars back in their places, is the one that stays.
"""

from dataclasses import dataclass
from fractions import Fraction
from functools import lru_cache
from itertools import pairwise
from pathlib import Path
from typing import Any

import numpy as np

from levare.errors import LevareError

type Table = Any

DATA = Path(__file__).parent / "data" / "rhythms.npz"
STYLES = ("folk", "pop", "jazz")
BEAT = 12  # steps in a beat: sixteenths are 3 and triplets 4
GRIDS = ((0, 3, 6, 9), (0, 4, 8))  # where in a beat a note may begin: in fours or in threes
LONGEST = 8 * BEAT  # a wait that is longer is as long as this
WAITS = tuple(
    sorted(
        {
            wait
            for b in range(9)
            for p in {*GRIDS[0], *GRIDS[1]}
            for q in {*GRIDS[0], *GRIDS[1]}
            if 3 <= (wait := b * BEAT + p - q) <= LONGEST
        }
    )
)
BREATH = 18  # steps: after a wait of a beat and a half the phrase is over
BARS = 4  # since the last breath: more are as many as this
TRIES = 200
TRUST = 6.0  # notes seen in a place before it is believed over what is seen in all of them


@dataclass(frozen=True)
class Ways:
    """What was counted for a style in a metre."""

    waits: Table  # [bars since the breath, place in the bar, the last wait, this wait] as chances
    rings: Table  # [wait, twelfths of it that sound]
    first: Table  # how many phrases begin at each place in the bar
    busy: Table  # notes to a bar, in the ten tunes that part people in ten
    early: float  # how many times in a bar a note comes just before it and holds over the line


@lru_cache(maxsize=8)
def ways(style: str, beats: int) -> Ways:
    if style not in STYLES:
        raise LevareError(f"no rhythm of style {style!r}: there are {', '.join(STYLES)}")
    with np.load(DATA) as kept:
        name = f"{style}{beats}"
        if name not in kept:
            raise LevareError(f"{style} has no rhythm of {beats} beats: folk has 3 and 4, others 4")
        seen = kept[name].astype(float)
        rings, first, busy = (
            kept[f"{name} {what}"].astype(float) for what in ("rings", "first", "busy")
        )
    over = float(seen.sum((0, 2))[ahead_of(beats * BEAT)].sum() / seen.sum())
    return Ways(smooth(seen), rings, first, busy, over * float(np.median(busy)))


def ahead_of(bar: int) -> Table:
    """[place, wait] of what begins in the last half beat of a bar and goes on into the next."""
    places = np.arange(bar)[:, None]
    return (places >= bar - BEAT // 2) & (places + np.array(WAITS) > bar)


def smooth(seen: Table) -> Table:
    """Counts as chances. Where little was seen, less is asked: no matter the last wait, then no
    matter the breath, then no matter the bar and only the place in the beat."""
    bars, places, _, waits = seen.shape
    beat = np.arange(places) % BEAT
    chance = np.ones(waits) / waits
    all_ = seen.sum((0, 2))
    whole = np.stack([all_[beat == place].sum(0) for place in range(BEAT)])
    out = _with(whole, np.broadcast_to(chance, whole.shape))[beat]
    out = _with(all_, out)
    out = _with(seen.sum(2), np.broadcast_to(out, (bars, places, waits)))
    return _with(seen, np.broadcast_to(out[:, :, None], seen.shape))


def _with(seen: Table, else_: Table) -> Table:
    return (seen + TRUST * else_) / (seen.sum(-1, keepdims=True) + TRUST)


@lru_cache(maxsize=BEAT)
def fits(place: int) -> Table:
    """The waits that go from a place in the beat to one that people use: a beat that was begun in
    threes goes on in threes."""
    out = []
    for wait in WAITS:
        to = place + wait
        grids = [grid for grid in GRIDS if place in grid and to in grid]
        out.append(bool(grids) if to < BEAT else any(to % BEAT in grid for grid in GRIDS))
    return np.array(out)


def context(starts: list[int], bar: int) -> list[tuple[int, int, int]]:
    """For each note, how many bars since the phrase began, its place, and the wait before it."""
    out, since, last = [], starts[0] if starts else 0, len(WAITS)
    for i, at in enumerate(starts):
        if i:
            wait = min(at - starts[i - 1], LONGEST)
            last = int(np.argmin(np.abs(np.array(WAITS) - wait)))
            since = at if wait >= BREATH else since
        out.append((min(BARS - 1, (at - since) // bar), at % bar, last))
    return out


def rhythm(
    form: str = "abac abad", style: str = "pop", busy: int = 5, beats: int = 4, seed: int = 0
) -> str:
    """The words of a tune with its notes open, for `mould`. A letter for each bar: the same letter
    is the same rhythm, and `-` a bar where the tune is silent. A space ends a phrase, and there the
    tune takes a breath; what follows it may begin before its bar. `busy` is a digit, from few notes
    to as many as anybody sings."""
    letters = [letter for letter in form if letter != " "]
    if not letters or not all(letter.isalpha() or letter == "-" for letter in letters):
        raise LevareError(f"{form!r} is no form: a letter for each bar and a space after a phrase")
    if all(letter == "-" for letter in letters):
        raise LevareError(f"{form!r} has nobody singing")
    how, bar, luck = ways(style, beats), beats * BEAT, np.random.default_rng(seed)
    ends = set(np.cumsum([len(phrase) for phrase in form.split()]).tolist())
    want = float(np.interp(busy, np.arange(1, 10), how.busy))
    best: tuple[float, list[int]] | None = None
    for _ in range(TRIES):
        drawn = _drawn(letters, ends, how, bar, luck)
        if drawn is None:
            continue
        likely, starts = drawn
        sung = sum(letter != "-" for letter in letters)
        far = abs(np.log2(len(starts) / sung / want))
        early = sum(a % bar >= bar - BEAT // 2 and b // bar > a // bar and b % bar > 0
                    for a, b in pairwise(starts))  # fmt: skip
        lacks = max(0, round(how.early * sung) - early)
        worth = likely - 9 * far - 3 * lacks + luck.gumbel()
        if best is None or worth > best[0]:
            best = worth, starts
    if best is None:
        raise LevareError(f"no rhythm was found for {form!r}: try another seed or a shorter phrase")
    hush = [i * bar for i, letter in enumerate(letters) if letter == "-"]
    return _written(best[1], how, bar, len(letters), hush, luck)


def _drawn(
    letters: list[str], ends: set[int], how: Ways, bar: int, luck: Any
) -> tuple[float, list[int]] | None:
    """One tune, a bar after another, and the logarithm of how likely it is to go from each bar to
    one that was known and had to come there. None if a phrase has no breath."""
    known: dict[str, list[int]] = {"-": []}
    starts: list[int] = []
    likely, waits = 0.0, np.array(WAITS)
    since, last = 0, len(WAITS)
    ahead = _first(how, bar, luck)  # where the next note is, if nothing else is said
    for number, letter in enumerate(letters):
        begin = number * bar
        if letter in known:
            for place, at in enumerate(known[letter]):
                if starts:
                    wait = min(begin + at - starts[-1], LONGEST)
                    index = int(np.argmin(np.abs(waits - wait)))
                    where = min(BARS - 1, (starts[-1] - since) // bar), starts[-1] % bar, last
                    if not place:  # inside of the bar it was drawn already
                        likely += float(np.log(how.waits[where][index]))
                    last, since = index, begin + at if wait >= BREATH else since
                starts.append(begin + at)
            if starts:
                ahead = starts[-1] + _next(how, starts[-1], since, last, bar, luck)
        else:
            mine: list[int] = []
            ahead = max(ahead, begin)
            while ahead < begin + bar:
                if starts:
                    wait = min(ahead - starts[-1], LONGEST)
                    last = int(np.argmin(np.abs(waits - wait)))
                    since = ahead if wait >= BREATH else since
                else:
                    since = ahead
                starts.append(ahead)
                mine.append(ahead - begin)
                ahead += _next(how, ahead, since, last, bar, luck)
            if not mine:
                return None
            known[letter] = mine
        if number + 1 in ends and letter != "-" and not _breathes(starts, ahead, begin, bar):
            return None
    return likely, _closed(starts, len(letters) * bar, bar)


def _first(how: Ways, bar: int, luck: Any) -> int:
    """The first note of all, where phrases begin, but not so late that it leads to the next bar."""
    chance = how.first * (np.arange(bar) <= bar // 2)
    return int(luck.choice(bar, p=chance / chance.sum()))


def _next(how: Ways, at: int, since: int, last: int, bar: int, luck: Any) -> int:
    chance = how.waits[min(BARS - 1, (at - since) // bar), at % bar, last] * fits(at % BEAT)
    return WAITS[int(luck.choice(len(WAITS), p=chance / chance.sum()))]


def _breathes(starts: list[int], ahead: int, begin: int, bar: int) -> bool:
    """Whether a wait as long as a breath goes on in this bar, for a beat of it at least."""
    said = [at for at in starts if at >= begin - bar] + [ahead]
    return any(
        b - a >= BREATH and min(b, begin + bar) - max(a, begin) >= BEAT for a, b in pairwise(said)
    )


def _closed(starts: list[int], end: int, bar: int) -> list[int]:
    """Without what would begin another phrase after the last breath."""
    for i in range(len(starts) - 1, 0, -1):
        if starts[i] < end - bar:
            break
        if starts[i] - starts[i - 1] >= BREATH:
            return starts[:i]
    return starts


def _written(starts: list[int], how: Ways, bar: int, bars: int, hush: list[int], luck: Any) -> str:
    """As `Track.line` and `mould` read it. A note that goes over a bar line is written whole, with
    the line after it."""
    words, line = [], bar
    rings: dict[tuple[int, int], int] = {}
    if starts[0]:
        words.append(f"-:{_beats(starts[0])}")
    for at, after in pairwise([*starts, bars * bar]):
        wait = after - at
        if at >= line:
            words.append("|")
            line = (at // bar + 1) * bar
        index = int(np.argmin(np.abs(np.array(WAITS) - min(wait, LONGEST))))
        if (at % bar, wait) not in rings:
            twelfths = int(luck.choice(12, p=how.rings[index] / how.rings[index].sum())) + 1
            rings[at % bar, wait] = max(3, round(wait * twelfths / 12 / 3) * 3)
        sounds = rings[at % bar, wait]
        if wait - sounds < BEAT // 2 or after == bars * bar:  # the last one rings
            sounds = wait
        sounds = min([sounds, *(quiet - at for quiet in hush if quiet > at)])
        words.append(f"_:{_beats(sounds)}")
        if sounds < wait:
            words.append(f"-:{_beats(wait - sounds)}")
    return " ".join(words)


def _beats(steps: int) -> str:
    if steps % 3:
        return str(Fraction(steps, BEAT))
    return f"{steps / BEAT:g}".removeprefix("0")
