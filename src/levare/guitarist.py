"""A guitarist for chords that are written: the right hand of somebody who played others, and a left
hand that is worked out for these. Both come from the accompaniments of GuitarSet: six players, one
pickup for each string."""

import itertools
import re
from collections.abc import Sequence
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np

from levare.clay import changes, root
from levare.engine import SOUNDS, Sfz
from levare.errors import LevareError
from levare.score import CHORDS, NAMES, Song, Track, pitch

type Table = Any

DATA = Path(__file__).parent / "data" / "guitarists.npz"
OPEN = np.array([40, 45, 50, 55, 59, 64])  # E A D G B E
TOP = 14  # frets that a left hand goes up to for a chord
FRETS = 22
WIDE = 3  # frets between the first finger and the last: people go over it once in 170 times
FINGERS = 4
QUIET = -1  # a string that does not sound
STYLES = ("bossa", "funk", "jazz", "rock", "folk")
TRAITS = {
    "busy": "how many strokes a bar has",
    "full": "how many strings a stroke has, plucked one by one or strummed",
    "off": "how much comes off the beat",
    "held": "how long the strings ring",
    "high": "where on the neck the hand is",
}
TICKS = 96  # to a beat
BAR = 16  # sixteenths
MANY = 160  # grips of each chord that are taken on to look for the way
NEAR = 0.5  # for each fret away from where it was asked for, as the learnt ones below
LOST = 12  # the column of `looks` that says that the bass is another note
NAMELESS = 4.0  # for each note that a chord is known by and that is not in the grip
ALONE = 3.0  # when nobody else has the bass, against another note than the one of the chord there


def fingers(some: Table, wide: int = WIDE, flat: bool = False) -> Table:
    """How many fingers each grip needs, a row of six frets, or 9 when no hand can. With `flat`,
    another finger than the first can lie on strings that are side by side: x57677."""
    pressed = np.where(some > 0, some, 99)
    first, last = pressed.min(1), some.max(1)
    low = pressed == first[:, None]
    # The first finger lies across the neck, unless a string that sounds open is under it.
    under = np.maximum.accumulate(low, 1) & np.maximum.accumulate(low[:, ::-1], 1)[:, ::-1]
    across = ~(under & (some == 0)).any(1)
    many = np.where(across, 1, low.sum(1)) + ((some > 0) & ~low).sum(1)
    if flat:
        run = most = np.zeros(len(some), int)
        for string in range(1, some.shape[1]):
            same = (some[:, string] == some[:, string - 1]) & (some[:, string] > 0)
            run = np.where(same & ~low[:, string], run + 1, 0)
            most = np.maximum(most, run)
        many = many - most
    return np.where(first == 99, 0, np.where(last - first > wide, 9, many))


@lru_cache(maxsize=256)
def grips(name: str) -> Table:
    """Every way to hold a chord, or a part of it: a row of six frets each, low string first."""
    tonic, kind = root(name)
    tones = {(tonic + step) % 12 for step in CHORDS[kind]} | {_bass(name)}
    found = []
    for first in range(1, TOP - WIDE + 1):
        ways = [
            [QUIET, *(f for f in (0, *range(first, first + WIDE + 1)) if (s + f) % 12 in tones)]
            for s in OPEN.tolist()
        ]
        found.append(np.array(list(itertools.product(*ways)), np.int8)[1:])
    every = np.unique(np.concatenate(found), axis=0)
    return every[fingers(every) <= FINGERS]


@lru_cache(maxsize=4096)
def holds(keys: frozenset[int]) -> bool:
    """Whether some left hand can hold those pitches together, if it has to stretch."""
    if len(keys) > len(OPEN):
        return False
    strings = np.array(list(itertools.permutations(range(len(OPEN)), len(keys))))
    frets = np.array(sorted(keys)) - OPEN[strings]
    on = (frets >= 0).all(1) & (frets <= FRETS).all(1)
    some = np.full((int(on.sum()), len(OPEN)), QUIET)
    np.put_along_axis(some, strings[on], frets[on], 1)
    return bool((fingers(some, WIDE + 1, flat=True) <= FINGERS).any())


# What a guitar is made to pass for, with other strings.
OTHERS = "mandol|banjo|lute|ukulele|bouzouki|cuatro|cavaquinho|cittern|charango|oud|sitar|harp|koto"


def unheld(song: Song) -> list[str]:
    """The chords written for a guitar that no left hand can hold: the first of each part."""
    out = []
    for name, track in song.tracks.items():
        if not track.notes or not re.search("guitar", _where(track), re.I):
            continue
        if re.search(OTHERS, name, re.I):
            continue
        together: dict[float, set[int]] = {}
        for note in track.notes:
            together.setdefault(round(note.start, 2), set()).add(note.pitch)
        # One that is tuned lower is held in the same way.
        down = min(0, min(note.pitch for note in track.notes) - int(OPEN[0]))
        bad = {
            beat: frozenset(key - down for key in keys)
            for beat, keys in together.items()
            if len(keys) > 1 and not holds(frozenset(key - down for key in keys))
        }
        if bad:
            first = min(bad)
            said = " ".join(f"{NAMES[key % 12]}{key // 12 - 1}" for key in sorted(together[first]))
            also = f", and {len(bad) - 1} more like it" if len(bad) > 1 else ""
            bar = int(first // song.beats_per_bar) + 1
            out.append(
                f"{name}: no left hand holds {said}, in bar {bar}{also}. `shapes(chords)` gives"
                " grips, and `pick` plays them"
            )
    return out


def _where(track: Track) -> str:
    kind = track.instrument
    if not isinstance(kind, Sfz):
        return ""
    try:
        return str(kind.path.relative_to(SOUNDS))
    except (LevareError, ValueError):
        return kind.name  # not installed


def _bass(name: str) -> int:
    under = re.search(r"/([A-G][#b]?)$", name)
    return root(under[1])[0] if under else root(name)[0]


def _first(some: Table) -> Table:
    """The lowest fret that is pressed, or 0."""
    low = np.where(some > 0, some, 99).min(1)
    return np.where(low == 99, 0, low)


def looks(some: Table, name: str, struck: Table | None = None) -> Table:
    """What somebody who chooses a grip looks at, a row for each. `struck` says how many times each
    string is going to be played, if that is known."""
    tonic, kind = root(name)
    on, order = some >= 0, np.arange(6)
    tones = np.where(on, (OPEN + some) % 12, -1)

    def without(*steps: int) -> Table:
        gone = [~(tones == (tonic + step) % 12).any(1) for step in steps]
        return sum((one.astype(float) for one in gone), np.zeros(len(some)))

    steps = CHORDS[kind]
    thirds = [s for s in steps if s in (3, 4)] or [s for s in steps if s in (2, 5)]
    colours = [s for s in steps if s > 8 and s not in thirds]
    first, last = _first(some), some.max(1)
    wide = np.where(first > 0, last - first, 0)
    low, high = np.argmax(on, 1), 5 - np.argmax(on[:, ::-1], 1)
    inner = ~on & (order > low[:, None]) & (order < high[:, None])
    share = np.zeros(6) if struck is None else struck / struck.sum()
    # The bass is a matter of the three low strings.
    lost = (tones[np.arange(len(some)), low] != _bass(name)) & (low < 3)
    open_ = (some == 0).sum(1)
    return np.column_stack([
        ~on if struck is None else np.zeros_like(on), ~on @ share, inner.sum(1),
        without(*thirds), without(*colours), without(*(s for s in steps if s in (6, 7, 8))),
        without(0), lost, wide >= 3, wide == 2, open_, open_ * (first <= 3), first, first > 7,
    ]).astype(float)  # fmt: skip


def unsaid(some: Table, name: str) -> Table:
    """How many of the notes that give a chord its name each grip leaves out: its third, or what is
    in its place, its seventh or its sixth, and the last one, that is written after it. The root is
    in the bass and the fifth in the root: people leave those out first, and so does this."""
    tonic, kind = root(name)
    steps = CHORDS[kind]
    named = {next((s for s in steps if s in those), 0) for those in ((3, 4), (9, 10, 11))}
    if not named & {3, 4}:
        named |= {s for s in steps if s in (2, 5)}
    named = (named | {steps[-1] if steps[-1] > 11 else 0}) - {0}
    tones = np.where(some >= 0, (OPEN + some) % 12, -1)
    gone = [~(tones == (tonic + step) % 12).any(1) for step in named]
    return sum((one.astype(float) for one in gone), np.zeros(len(some)))


def moves(some: Table, then: Table) -> tuple[Table, Table]:
    """From each grip to each of the next ones: how far a string goes, and how many stay."""
    both = (some[:, None] >= 0) & (then[None] >= 0)
    apart = np.abs(some[:, None].astype(int) - then[None])
    return (apart * both).sum(2) / np.maximum(both.sum(2), 1), (both & (apart == 0)).sum(2)


@dataclass(frozen=True)
class Passage:
    player: int
    style: int  # which of STYLES
    bpm: float
    bars: int
    notes: Table  # the sixteenth it belongs to, tick, ms after it, string, fret, length, velocity
    changes: Table  # sixteenths where its chord was another


@dataclass(frozen=True)
class Take:
    """Who was chosen, their digits, a place among all of them, and what the left hand holds."""

    player: int
    style: str
    bpm: float
    digits: dict[str, int]
    grips: list[tuple[str, str]]


def strokes(notes: Table) -> tuple[Table, Table]:
    """The tick of each stroke of the right hand, and how many strings it takes."""
    return np.unique(notes[:, 1], return_counts=True)


def traits(one: Passage) -> Table:
    at, full = strokes(one.notes)
    near = np.abs(at / TICKS - np.rint(at / TICKS)) * 60 / one.bpm
    gap = np.append(np.diff(at), one.bars * 4 * TICKS - at[-1])
    gaps = dict(zip(at.tolist(), gap.tolist(), strict=True))
    held = [min(n / max(1, gaps[t]), 4) for t, n in one.notes[:, [1, 5]].tolist()]
    frets = one.notes[:, 4]
    return np.array([
        len(at) / one.bars, full.mean(), (near > 0.06).mean(), np.mean(held), frets.mean()
    ])  # fmt: skip


@lru_cache(maxsize=1)
def everybody() -> tuple[list[Passage], Table, Table]:
    """The passages, their digits, and what weighs on a left hand: when it is known what the right
    one plays, and when it is not."""
    with np.load(DATA) as kept:
        many, changed = np.cumsum(kept["many"])[:-1], np.cumsum(kept["changed"])[:-1]
        notes = np.column_stack([kept[name].astype(int) for name in NOTES])
        some = [
            Passage(int(who), int(style), float(bpm), int(bars), played, where)
            for who, style, bpm, bars, played, where in zip(
                kept["player"], kept["style"], kept["bpm"], kept["bars"],
                np.split(notes, many), np.split(kept["changes"].astype(int), changed), strict=True,
            )
        ]  # fmt: skip
        edges, weights = kept["edges"], kept["weights"]
    digits = [
        [int(np.searchsorted(e, v)) for e, v in zip(edges.T, traits(p), strict=True)] for p in some
    ]
    return some, np.array(digits), weights


NOTES = ("slot", "tick", "wait", "string", "fret", "long", "hard")


def held(ways: Sequence[Table], alone: Sequence[Table]) -> Table:
    """The grips for some chords, one after another, that a player is most likely to choose, all of
    them taken together. For each chord, its grips and what each has against it by itself."""
    glide, same = everybody()[2][0, -2:]
    total = np.zeros(1)
    came: list[Table] = []
    kept: list[Table] = []
    for every_way, against in zip(ways, alone, strict=True):
        best = np.argsort(against, kind="stable")[:MANY]
        some, cost = every_way[best], against[best]
        if kept:
            far, stay = moves(kept[-1], some)
            every = total[:, None] - glide * far - same * stay
            came.append(every.argmin(0))
            cost = cost + every.min(0)
        total = cost
        kept.append(some)
    k = int(total.argmin())
    out = [kept[-1][k]]
    for back, some in zip(came[::-1], kept[-2::-1], strict=True):
        k = int(back[k])
        out.append(some[k])
    return np.array(out[::-1])


def tab(grip: Table) -> str:
    """A grip as a book of chords writes it: x32010, and x-10-12-12-11-x when a fret has two
    digits."""
    said = ["x" if f < 0 else str(f) for f in np.asarray(grip).tolist()]
    return ("-" if any(len(s) > 1 for s in said) else "").join(said)


def shapes(chords: str, strings: int = 6, fret: int = -1) -> list[tuple[str, list[int]]]:
    """How a guitar holds those chords, as people do it and with the hand moving little: the grip,
    `x32010`, and its pitches from the bass up, for `strum`. With 4 `strings` it leaves the low end
    to a bass, and with 3 it is a chop. `fret` is where on the neck, and it leaves out the open
    strings."""
    ways, alone = [], []
    for _, name in changes(chords):
        some = grips(name)
        some = some[(some[:, : 6 - strings] == QUIET).all(1)]
        some = some[(some >= 0).sum(1) >= min(4, strings)]
        cost = NAMELESS * unsaid(some, name) - looks(some, name) @ everybody()[2][1, :-2]
        ways.append(some)
        # An open string is as far from there as the nut: it rings, and what is chopped does not.
        far = np.abs(_first(some) - fret) + fret * (some == 0).sum(1) if fret >= 0 else 0
        alone.append(cost + NEAR * far)
    return [(tab(g), (OPEN + g)[g >= 0].tolist()) for g in held(ways, alone)]


def pick(
    track: Track,
    beat: float,
    chords: str,
    style: str = "",
    low: str | int = "E2",
    velocity: float = 78,
    take: int = 0,
    bpm: float = 0,
    own: dict[str, str] | None = None,
    **wishes: int,
) -> Take:
    """Plays those chords on a guitar, in bars of four, with the right hand of somebody who played
    others in that `style`: bossa, funk, jazz, rock or folk.

    It is the one that comes nearest to the wishes, a digit each, `busy=3, full=8`, to `bpm`, and
    that changes its chords where these do. The left hand is new: what it holds can be held, with
    four fingers, and is what people choose, or what `own={"G": "320003"}` says. Each chord has its
    root in the bass, unless `low="G3"` leaves the low strings to somebody else. `take` 1, 2... is
    the next nearest."""
    for wish in wishes:
        if wish not in TRAITS:
            raise LevareError(f"no wish called {wish}: there are {', '.join(TRAITS)}")
    if style and style not in STYLES:
        raise LevareError(f"no guitarist plays {style}: there are {', '.join(STYLES)}")
    said = [(round(4 * at), name) for at, name in changes(chords)]
    size = BAR * max(1, sum(bool(bar.strip()) for bar in chords.split("|")))
    some, digits, _ = everybody()
    cost = np.array([_unlike(one, [at for at, _ in said], size) for one in some])
    if bpm:
        cost += 2 * np.abs(np.log2(np.array([one.bpm for one in some]) / bpm))
    for wish, digit in wishes.items():
        cost += np.abs(digits[:, list(TRAITS).index(wish)] - digit) / 2
    there = [i for i, one in enumerate(some) if not style or STYLES[one.style] == style]
    index = sorted(there, key=lambda i: cost[i])[take % len(there)]
    one = some[index]
    pieces = _pieces(one, said, size, pitch(low))
    left = _left(pieces, pitch(low), {name: _read(name, how) for name, how in (own or {}).items()})
    level = velocity / np.median(one.notes[:, 6])
    for piece, grip in zip(pieces, left, strict=True):
        for tick, wait, key, long, hard in _played(piece, grip, said):
            strength = min(127.0, max(1.0, hard * level))
            if key >= pitch(low):
                track.note(beat + tick / TICKS, key, long / TICKS, strength, shift=wait)
    told: list[tuple[str, str]] = []
    for piece, grip in zip(pieces, left, strict=True):
        if (now := (piece.name, tab(grip))) not in told[-1:]:
            told.append(now)
    return Take(
        one.player, STYLES[one.style], one.bpm,
        dict(zip(TRAITS, digits[index].tolist(), strict=True)), told,
    )  # fmt: skip


def _unlike(one: Passage, said: list[int], size: int) -> float:
    """How badly these changes fall for that passage, for each bar."""
    turn = BAR * one.bars
    there = {int(at) + lap for lap in range(0, size, turn) for at in one.changes}
    missed = sum(at not in there for at in said if at % BAR)
    late = sum(at not in there for at in said if at % BAR == 0)
    return float(missed + 0.3 * late + 0.3 * len({t for t in there if t < size} - {*said})) / (
        size / BAR
    )


@dataclass(frozen=True)
class _Piece:
    """A stretch with one chord and one grip, a bar at most."""

    name: str
    start: int  # where the passage was laid, in ticks
    end: int  # where its chord ends, in ticks
    notes: Table
    main: Table  # the fret that each string had most of the time, or QUIET
    struck: Table  # how many times each was played


def _pieces(one: Passage, said: list[tuple[int, str]], size: int, low: int) -> list[_Piece]:
    turn = BAR * one.bars
    ends = [at for at, _ in said[1:]] + [size]
    out = []
    for (start, name), end in zip(said, ends, strict=True):
        cuts = {start, end, *range(start - start % BAR + BAR, end, BAR)}
        cuts |= {lap + int(at) for lap in range(0, size, turn) for at in one.changes
                 if start < lap + at < end}  # fmt: skip
        for a, b in itertools.pairwise(sorted(cuts)):
            lap = a - a % turn
            notes = one.notes[(one.notes[:, 0] >= a - lap) & (one.notes[:, 0] < b - lap)]
            struck = np.bincount(notes[:, 3], minlength=6).astype(float)
            main = np.full(6, QUIET)
            for string in np.flatnonzero(struck):
                main[string] = np.bincount(notes[notes[:, 3] == string, 4]).argmax()
            # A string that was under the low end is somebody else's: the bass has it.
            under = OPEN + main < low
            struck[under], main[under] = 0, QUIET
            notes = notes[~under[notes[:, 3]]]
            out.append(_Piece(name, lap * TICKS // 4, end * TICKS // 4, notes, main, struck))
    return out


def _read(name: str, how: str) -> Table:
    """The frets of `x32010`, or of `x-10-12-12-11-x`."""
    frets = how.split("-") if "-" in how else list(how)
    if len(frets) != len(OPEN) or not all(f in "xX" or f.isdecimal() for f in frets):
        raise LevareError(f"{name} as {how!r}: a grip is a fret for each of the six strings, or x")
    grip = np.array([QUIET if f in "xX" else int(f) for f in frets], np.int8)
    if (grip < 0).all() or grip.max() > FRETS or fingers(grip[None])[0] > FINGERS:
        raise LevareError(f"{name} as {how}: no left hand holds it")
    return grip


def _left(pieces: list[_Piece], low: int, own: dict[str, Table]) -> Table:
    """What the left hand holds in each piece. A string that nobody plays is not held, but the thumb
    goes to the string where the bass of the chord is, if the bass is left to this guitar."""
    weights = everybody()[2][0, :-2].copy()
    solo = low <= OPEN[0]
    weights[LOST] -= ALONE * solo
    ways, alone = [], []
    for piece in pieces:
        if not piece.struck.any():  # silence
            ways.append(np.full((1, 6), QUIET, np.int8))
            alone.append(np.zeros(1))
            continue
        every = own[piece.name][None] if piece.name in own else grips(piece.name)
        thumb = int(np.flatnonzero(piece.struck)[0])
        some, cost = [], []
        for string in range(3) if solo and thumb < 3 else (thumb,):
            struck = piece.struck.copy()
            if string != thumb:
                struck[string] += struck[thumb]
                struck[:string] = 0
            if piece.name in own:
                here = np.where(struck > 0, every, QUIET)
            else:
                here = every[(every[:, struck == 0] == QUIET).all(1)]
            if string != thumb:
                here = here[here[:, string] >= 0]
            here = here[(here >= 0).any(1)]
            some.append(here)
            much = -looks(here, piece.name, struck) @ weights
            cost.append(much + (piece.name not in own) * NAMELESS * unsaid(here, piece.name))
        found, against = np.concatenate(some), np.concatenate(cost)
        if not len(found):
            raise LevareError(f"nothing of {piece.name} is on the strings that this passage plays")
        over = ((found < 0) | (OPEN + found >= low)).all(1)
        if over.any():
            found, against = found[over], against[over]
        ways.append(found)
        alone.append(against + NEAR * np.abs(_first(found) - _first(piece.main[None])[0]))
    return held(ways, alone)


def _played(
    piece: _Piece, grip: Table, said: list[tuple[int, str]]
) -> list[tuple[int, int, int, float, int]]:
    """The strokes of a piece with another grip: (tick, ms after it, pitch, ticks, velocity)."""
    tones = {(root(name)[0] + step) % 12 for _, name in said for step in CHORDS[root(name)[1]]}
    tonic, kind = root(piece.name)
    own = {(tonic + step) % 12 for step in CHORDS[kind]} | {_bass(piece.name)}
    # On the way to the chord anything that the piece has, but not what grinds against it.
    tones = own | {tone for tone in tones if (tone - 1) % 12 not in own}
    out = []
    bass, thumb = int(np.argmax(grip >= 0)), int(np.argmax(piece.struck > 0))
    for tick in np.unique(piece.notes[:, 1]):
        stroke = piece.notes[piece.notes[:, 1] == tick]
        beside = stroke[:, 4] - piece.main[stroke[:, 3]]
        stroke = _thumbed(np.column_stack([stroke, beside]), thumb, bass)
        stroke = stroke[grip[stroke[:, 3]] >= 0]
        strings = stroke[:, 3]
        off = stroke[:, 7]
        frets = grip[strings].astype(int)
        if len(stroke) > 2 and len({*off.tolist()}) == 1 and 0 < abs(off[0]) < 3:
            new = np.maximum(frets + off, 0)  # the whole hand comes from a fret aside
        else:
            new = np.array([
                _near(OPEN[s] + f, d, f, tones) if d else f
                for s, f, d in zip(strings.tolist(), frets.tolist(), off.tolist(), strict=True)
            ], int)  # fmt: skip
        hand = np.full((1, 6), QUIET)
        hand[0, strings] = new
        if len(new) and fingers(hand)[0] > FINGERS:
            new = frets
        keys = (OPEN[strings] + new).tolist()
        for i, (_, _, wait, _, _, long, hard, _) in enumerate(stroke.tolist()):
            if keys[i] in keys[:i]:
                continue  # two strings on one note
            at = int(tick) + piece.start
            # Nothing rings into the next chord of the piece.
            rings = float(max(TICKS // 16, min(long, piece.end - at + TICKS // 32)))
            out.append((at, wait, keys[i], rings, hard))
    return out


def _thumbed(stroke: Table, thumb: int, bass: int) -> Table:
    """A stroke with its lowest string on the one where the bass of the chord is now. A strum goes
    through both; the thumb alone plays one or the other."""
    if bass == thumb or bass > 2 or thumb not in stroke[:, 3] or bass in stroke[:, 3]:
        return stroke
    moved = stroke.copy()
    moved[stroke[:, 3] == thumb, 3] = bass
    return np.concatenate([moved[:1], stroke]) if bass < thumb and len(stroke) > 2 else moved


def _near(key: int, off: int, fret: int, tones: set[int]) -> int:
    """The fret for a note that was `off` frets from the grip: the nearest that is in tune, on the
    same side of it, or the grip itself."""
    if abs(off) > WIDE + 1:
        return fret
    side = 1 if off > 0 else -1
    ways = [d for d in range(1, 6) if (key + side * d) % 12 in tones and fret + side * d >= 0]
    return fret + side * min(ways, key=lambda d: abs(d - abs(off))) if ways else fret
