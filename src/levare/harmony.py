"""Chords with holes in them, and voices that sing them: the same solver as the melody."""

import itertools
from collections.abc import Sequence
from typing import Any

import numpy as np

from levare import taste
from levare.clay import ClashError, changes, letters, name, root
from levare.lattice import NEVER, Lattice
from levare.laws import Table, classes
from levare.score import CHORDS, COUNTED, STEPS, Track, pitch
from levare.taste import KINDS, Key

MOST = 72  # chords that are weighed in each place: the likeliest there
VOICINGS = 700  # and ways to spread each one over the voices

ROOTS, DRESS = np.divmod(np.arange(12 * len(KINDS)), len(KINDS))


class Chords(str):
    """'Em | C | Am D7 | G', that knows what it costs."""

    bits: float  # for each chord
    ways: float  # the base 2 logarithm of how many there were


def progression(
    text: str,
    key: str = "C",
    style: str = "pop",
    melody: str = "",
    kinds: Sequence[str] = (),
    stay: bool = False,
    heat: float = 0.7,
    seed: int = 0,
    beats: float = 4,
) -> Chords:
    """Fills the holes of 'Em | _ | A_ _7 | B7': `_` is any chord, `A_` any on A, `_7` any seventh.
    With a melody, as `Track.line` takes it, the chords are the ones that carry it. `kinds` are the
    only ones that a hole may take, as in ("", "m"). A hole moves on from the chord before it,
    unless it may `stay`."""
    inside = taste.key(key)
    words = [word for bar in text.split("|") for word in bar.split()]
    slots = changes(text, beats)
    if any(word == "%" for word in words):
        raise ValueError("write the bars out: % is for finished chords")
    ends = [at for at, _ in slots[1:]] + [beats * len([b for b in text.split("|") if b.strip()])]
    sung = Track("melody", None).line(0, melody, gate=1).notes
    model = taste.weights(style)
    # What each chord costs in each place without a look at the others.
    base, choices = [], []
    for index, (at, said) in enumerate(slots):
        cells = _moves(inside, slots, index, beats, np.zeros(1, int), np.arange(len(ROOTS)))
        cost = -sum(model[what][cells[what]] for what in ("home", "kind", "place")) / np.log(2)
        cost = np.asarray(cost).reshape(-1) + _open(said, inside, kinds)
        for before, note in zip([None, *sung], sung, strict=False):
            on = max(at, note.start)
            long = min(ends[index], note.start + note.length) - on
            if long > 0.01:
                last = before.pitch if before else None
                under = _under(style, inside, note.pitch, last, on, long, beats)
                # A clash is heard for as long as it lasts, and the model only knows that it was.
                cost = cost + (1 + long) * (under - under.min())
        if not np.isfinite(cost).any():
            raise ClashError(f"{said!r}, chord {index + 1}, is not a chord that can be")
        best = np.argsort(cost, kind="stable")[:MOST]
        choices.append(best[np.isfinite(cost[best])])
        base.append(cost)
    lattice = Lattice(*_tables(inside, slots, beats, choices, base, model, stay))
    path = lattice.best()[0] if heat <= 0 else (lattice.draw(heat, 1, seed) or [[]])[0]
    if len(path) < len(slots):
        raise ClashError("no chords can do all that")
    names = iter(
        _name(int(choice[x]), inside) if "_" in said else said
        for choice, x, (_, said) in zip(choices, path, slots, strict=True)
    )
    bars = [
        " ".join(next(names) + (":" + w.partition(":")[2] if ":" in w else "") for w in bar.split())
        for bar in text.split("|")
        if bar.strip()
    ]
    out = Chords(" | ".join(bars))
    out.ways = lattice.count()
    out.bits = lattice.cost(path) / len(path)
    return out


def _moves(
    inside: Key, slots: list[tuple[float, str]], index: int, beats: float, last: Any, chord: Any
) -> dict[str, tuple[Any, ...]]:
    at = slots[index][0]
    return taste.moves(
        inside.minor, taste.strength(at, beats), int(at // beats), index == len(slots) - 1,
        np.full(1, -1), last, chord,
    )  # fmt: skip


def _tables(
    inside: Key, slots: list[tuple[float, str]], beats: float,
    choices: list[Table], base: list[Table], model: dict[str, Table], stay: bool,
) -> tuple[list[Table], list[Table | None], list[Table | None]]:  # fmt: skip
    alone: list[Table] = [_chances(base[0][choices[0]])]
    pairs: list[Table | None] = [None]
    triples: list[Table | None] = [None] * len(slots)
    for t in range(1, len(slots)):
        last, chord = choices[t - 1][:, None], choices[t]
        total = np.zeros((len(last), len(chord)))
        for what, cell in _moves(inside, slots, t, beats, last, chord).items():
            if what in ("home", "kind", "place", "loop"):
                continue
            index = np.broadcast_arrays(*cell, last * chord)[:-1]
            if np.all(index[0] < 0):
                continue
            total -= model[what][tuple(index)] / np.log(2)
        pair = total + base[t][chord]
        if not stay and "_" in slots[t - 1][1] + slots[t][1]:
            pair = np.where(chord == last, NEVER, pair)
        if t == 1:
            pairs.append(_chances(pair))
        else:
            loop = -model["loop"] / np.log(2)
            before = choices[t - 2][:, None, None]
            again = (chord == before) & (chord != last)
            triples[t] = _chances(pair[None] + loop[again * 1])
            pairs.append(None)
        alone.append(np.zeros(len(chord)))
    return alone, pairs, triples


def _chances(cost: Table) -> Table:
    """Costs in bits whose chances add up to one along the last axis."""
    low = cost.min(-1, keepdims=True)
    low = np.where(np.isfinite(low), low, 0.0)
    with np.errstate(divide="ignore", invalid="ignore"):
        whole = np.log2(np.exp2(low - cost).sum(-1, keepdims=True))
        return np.where(np.isfinite(cost), cost - low + whole, NEVER)


def _open(said: str, inside: Key, kinds: Sequence[str]) -> Table:
    """Infinite for the chords that a word does not leave open."""
    said = said.partition("/")[0]
    if "_" not in said:
        root_, kind = root(said)
        dress = KINDS.index(COUNTED.get(kind, kind))
        return np.where((_from(inside) == root_) & (dress == DRESS), 0.0, NEVER)
    head, _, tail = said.partition("_")
    good = np.ones(len(ROOTS), bool)
    if head:
        if head[0].lower() not in STEPS or head[1:].strip("#b"):
            raise ValueError(f"not a chord nor a hole: {said!r}")
        good &= _from(inside) == classes(head)
    if tail:
        if tail not in KINDS:
            raise ValueError(f"not a kind for a hole: {tail!r}. There are {', '.join(KINDS)}")
        good &= KINDS.index(tail) == DRESS
    elif kinds:
        good &= np.isin(DRESS, [KINDS.index(kind) for kind in kinds])
    return np.where(good, 0.0, NEVER)


def _from(inside: Key) -> Table:
    return (ROOTS + inside.tonic) % 12


def _under(
    style: str, inside: Key, note: int, last: int | None, at: float, long: float, beats: float
) -> Table:
    """What a note of the melody costs over each chord: the chance that people sing it there."""
    model, notes = taste.weights(style), np.arange((last or note) - 14, (last or note) + 15)
    strong = taste.strength(at, beats)
    step = abs(notes - (note if last is None else last))
    leap = np.digitize(step, (3, 5))
    base = model["degree"][inside.minor, (notes - inside.tonic) % 12]
    if last is not None:
        base = base + model["interval"][np.clip(notes - last, -13, 13) + 13]
    out = np.zeros(len(ROOTS))
    for chord in range(len(ROOTS)):
        what = taste.roles(int(_from(inside)[chord]), KINDS[DRESS[chord]], inside)[notes % 12]
        score = base + model["role"][strong, int(long >= 1), what]
        score += model["land"][leap, (what < 4) * 1, int(strong > 1)]
        whole = np.log(np.exp(score).sum())
        out[chord] = (whole - score[np.clip(note - notes[0], 0, len(notes) - 1)]) / np.log(2)
    return out


def _name(chord: int, inside: Key) -> str:
    root_ = int(_from(inside)[chord])
    return letters(inside)[root_] + KINDS[DRESS[chord]]


# Voices.


def voices(
    chords: str,
    ranges: Sequence[str] = ("E2 C4", "C3 G4", "G3 D5", "C4 A5"),
    top: str = "",
    key: str = "C",
    beats: float = 4,
    heat: float = 0,
    seed: int = 0,
) -> list[str]:
    """A line for each voice, from the bass up, that sing the chords and move as little as can be:
    no two of them in parallel fifths or octaves, none over another, no third or seventh doubled.
    With a `top`, as `Track.line` takes it, the highest voice is on its notes."""
    inside = taste.key(key)
    slots = changes(chords, beats)
    reach = [tuple(pitch(end) for end in said.split()) for said in ranges]
    sung = Track("top", None).line(0, top, gate=1).notes
    spreads, alone = [], []
    for at, said in slots:
        over = next((n.pitch for n in sung if n.start <= at + 0.01 < n.start + n.length), None)
        ways, cost = _spreads(said, reach, over)
        if not len(ways):
            raise ClashError(f"{said} at beat {at:g} does not fit in the ranges of the voices")
        spreads.append(ways)
        alone.append(cost)
    pairs: list[Table | None] = [None]
    pairs += [_led(a, b) for a, b in itertools.pairwise(spreads)]
    lattice = Lattice(alone, pairs)
    path = lattice.best()[0] if heat <= 0 else (lattice.draw(heat, 1, seed) or [[]])[0]
    if len(path) < len(slots):
        raise ClashError(f"no way without parallels from {slots[len(path) - 1][1]} on")
    size = beats * len([bar for bar in chords.split("|") if bar.strip()])
    ends = [at for at, _ in slots[1:]] + [size]
    out = []
    for voice in range(len(ranges)):
        said_ = []
        for (at, _), end, ways, way in zip(slots, ends, spreads, path, strict=True):
            bar = "| " if at and at % beats == 0 else ""
            said_.append(f"{bar}{name(int(ways[way][voice]), inside)}:{end - at:g}")
        out.append(" ".join(said_))
    return out


def _spreads(said: str, reach: list[tuple[int, ...]], top: int | None) -> tuple[Table, Table]:
    root_, kind = root(said)
    tones = [(root_ + step) % 12 for step in CHORDS[kind]]
    bass = classes(said.partition("/")[2]) if "/" in said else root_
    lanes = [[n for n in range(low, high + 1) if n % 12 in tones] for low, high in reach]
    lanes[0] = [n for n in range(reach[0][0], reach[0][1] + 1) if n % 12 == bass]
    if top is not None:
        lanes[-1] = [top]
    ways = np.array(np.meshgrid(*lanes, indexing="ij")).reshape(len(lanes), -1).T
    if not len(ways):
        return ways, np.zeros(0)
    gaps = np.diff(ways, axis=1)
    good = (gaps > 0).all(1) & (gaps[:, 1:] <= 12).all(1)
    ways = ways[good]
    heard = np.stack([(ways % 12 == tone).sum(1) for tone in tones], 1)
    # The fifth is the first one to go when there are more notes than voices, and then the ninth.
    order = [i for i, step in enumerate(CHORDS[kind]) if step not in (6, 7, 8)]
    cost = np.zeros(len(ways))
    for i in range(len(tones)):
        missing = heard[:, i] == 0
        cost += missing * (2.0 if i not in order or i == 0 else 6.0 if len(reach) > 3 else 4.0)
        dear = CHORDS[kind][i] in (3, 4, 10, 11, 6, 9)
        cost += np.maximum(heard[:, i] - 1, 0) * (3.0 if dear else 0.5)
    low = ways[:, :-1] < 48
    cost += (low & (np.diff(ways, axis=1) < 7)).sum(1) * 2.0  # thirds down there are mud
    best = np.argsort(cost, kind="stable")[:VOICINGS]
    return ways[best], cost[best]


def _led(before: Table, after: Table) -> Table:
    """What it costs to go from each spread to each other."""
    step = after[None, :, :] - before[:, None, :]
    size = abs(step)
    cost = (size * 0.35 + (size > 4) * 1.5 + (size > 7) * 3.0)[..., 1:].sum(-1)
    cost += size[..., 0] * 0.1 + (size[..., 0] > 9) * 2.0
    for a, b in itertools.combinations(range(before.shape[1]), 2):
        old = (before[:, b] - before[:, a])[:, None] % 12
        new = (after[:, b] - after[:, a])[None] % 12
        both = (step[..., a] != 0) & (step[..., b] != 0)
        cost = np.where(both & (old == new) & ((new == 0) | (new == 7)), NEVER, cost)
        cost += (before[:, a][:, None] >= after[None, :, b]) * 2.0  # one jumps over the other
    return cost
