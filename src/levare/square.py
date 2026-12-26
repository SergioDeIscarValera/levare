"""Where a piece is unlike the songs that people make, against thousands of them.

A program writes in squares: everybody comes in on the first beat, each bar has the rhythm of the
one before it, no note is said twice and nothing comes before its time. Twelve such things are
counted in the score, and each one is put among the songs of people, with drums or without them.
It is a sign when nine of ten people are on the other side of it.

It says what is rare and not what is bad. A listener who compared blind a song with three signs and
the same one with its tune written again to have fewer chose by far the one with three: its tune was
simpler, and it breathed.
"""

from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from functools import lru_cache
from itertools import pairwise
from pathlib import Path
from typing import Any

import numpy as np

from levare.drums import kit
from levare.score import Song

type Table = Any
type Part = tuple[str, Table]  # its name, and a sixteenth, a length and a pitch for each note
type Counted = tuple[float, str]  # how much, and where it is worst

DATA = Path(__file__).parent / "data" / "people.npz"
STEPS = 4  # in a beat
FEW = 16  # bars: under these there is nothing to compare
FAR = 0.9  # of the people are on the other side of it
REST = 4  # bars of silence after which a part comes in again
LINE = 57  # A3: a part of one note at a time over it is a tune, or answers one


@dataclass(frozen=True)
class Sign:
    many: bool  # too much of it is the sign, and not too little
    said: str
    cure: str


SIGNS = {
    "early": Sign(
        False,
        "nothing comes in just before its bar and holds over the line",
        "`push(song, beat)` brings the band in half a beat before; a tune can too",
    ),
    "again": Sign(
        False,
        "the tunes hardly ever say a note twice",
        "people do, one time in four: `=` in `mould`",
    ),
    "copied": Sign(
        True,
        "bars have the rhythm of the one before them",
        "answer a bar with another rhythm: `rhythm(\"abac\")`",
    ),
    "block": Sign(
        True,
        "parts come and go all at the same time",
        "one brings the next: a bar before, two bars after",
    ),
    "roams": Sign(
        True,
        "the harmony moves too much from bar to bar",
        "stay on a chord for two bars, or keep notes in common",
    ),
    "one": Sign(
        True,
        "too much of what begins, begins on the first beat",
        "let some parts leave it empty and answer after it",
    ),
    "beat": Sign(
        False,
        "the tunes walk on the beat",
        "begin a note between beats",
    ),
    "back": Sign(
        False,
        "hardly a bar comes back as it was",
        "say it again, note for note, before you change it: `copy`",
    ),
    "begins": Sign(
        True,
        "the phrases of the tunes begin on the first beat",
        "begin with an upbeat, or after a rest on the one",
    ),
    "even": Sign(
        False,
        "the notes of the tunes last the same",
        "a long one after short ones, and a rest",
    ),
    "still": Sign(
        True,
        "for too long nobody comes in or goes out",
        "take a part out, or bring one in, every 8 to 16 bars",
    ),
    "flat": Sign(
        False,
        "every section has as many notes as the others",
        "empty one of them, so that the next one is full",
    ),
}  # fmt: skip
UNITS = {"block": "{:.1f} parts", "roams": "{:.2f}", "even": "{:.1f} bits", "still": "{:.0f} bars",
         "flat": "{:.2f}"}  # fmt: skip


def count(song: Song) -> dict[str, Counted]:
    """How much of each sign the score has, and where."""
    size = round(song.beats_per_bar * STEPS)
    bars = int(np.ceil(song.end * STEPS / size))
    tuned, struck = _parts(song, bars * size)
    if bars < FEW or not tuned:
        return {}
    out: dict[str, Counted] = {}
    if lines := {name: line for name, part in tuned if (line := _line(part)) is not None}:
        out |= _tunes(lines, size)
    out |= _bars(tuned, size)
    out |= _together(tuned, bars, size)
    if (roams := _harmony(tuned, bars, size)) is not None:
        out["roams"] = roams
    out |= _cast(song, tuned, struck, bars, size)
    return out


def _parts(song: Song, end: int) -> tuple[list[Part], list[Part]]:
    """The parts that have a pitch, and those that are struck."""
    tuned: list[Part] = []
    struck: list[Part] = []
    for name, track in song.tracks.items():
        rows = sorted(
            (round(n.start * STEPS), max(1, round(n.length * STEPS)), n.pitch) for n in track.notes
        )
        if rows := [row for row in rows if 0 <= row[0] < end]:
            pitched = getattr(track.instrument, "tuned", True)
            (tuned if pitched else struck).append((name, np.array(rows)))
    return tuned, struck


# The tunes.


def _line(part: Table) -> Table | None:
    """A part of one note at a time: when each begins, its pitch, and how long it sounds."""
    starts, where = np.unique(part[:, 0], return_index=True)
    if len(starts) < 16 or len(part) > 1.3 * len(starts) or np.median(part[:, 2]) < LINE:
        return None
    waits = np.append(np.diff(starts), 999)
    top = np.maximum.reduceat(part[:, 2], where)
    return np.stack([starts, top, np.minimum(part[where, 1], waits)])


def _tunes(lines: dict[str, Table], size: int) -> dict[str, Counted]:
    def each(what: Callable[[Table], float], worst: Callable[..., str]) -> Counted:
        some = {name: float(what(line)) for name, line in lines.items()}
        weights = [line.shape[1] for line in lines.values()]
        return float(np.average(list(some.values()), weights=weights)), worst(some, key=some.get)

    def begins(line: Table) -> Table:
        """The first note of each phrase: there is a rest before it."""
        starts, _, long = line
        return starts[np.append(True, starts[1:] - starts[:-1] - long[:-1] >= 2)]

    phrases = {name: begins(line) for name, line in lines.items()}
    first = {name: (some % size == 0).mean() for name, some in phrases.items()}
    return {
        "again": each(lambda line: np.mean(np.diff(line[1]) == 0), min),
        "beat": each(lambda line: np.mean(line[0] % STEPS != 0), min),
        "even": each(lambda line: _bits(np.minimum(np.diff(line[0]), 32).tolist()), min),
        "begins": (
            sum(float((some % size == 0).sum()) for some in phrases.values())
            / sum(map(len, phrases.values())),
            max(first, key=lambda name: first[name]),
        ),
    }


def _bits(some: Sequence[int]) -> float:
    share = np.array(list(Counter(some).values())) / len(some)
    return float(-(share * np.log2(share)).sum())


# The bars.


def _bars(tuned: list[Part], size: int) -> dict[str, Counted]:
    """How many have the rhythm of the one before, and how many were heard already."""
    copied: dict[str, tuple[int, int]] = {}
    back: dict[str, tuple[int, int]] = {}
    for name, part in tuned:
        rhythm: dict[int, set[int]] = {}
        notes: dict[int, set[tuple[int, int]]] = {}
        for at, _, pitch in part.tolist():
            rhythm.setdefault(at // size, set()).add(at % size)
            notes.setdefault(at // size, set()).add((at % size, pitch))
        same = sum(rhythm.get(bar - 1) == rhythm[bar] for bar in rhythm)
        heard = {frozenset(bar) for bar in notes.values()}
        copied[name] = same, len(rhythm)
        back[name] = len(notes) - len(heard), len(notes)

    def told(some: dict[str, tuple[int, int]], worst: Callable[..., str]) -> Counted:
        long = {name: pair for name, pair in some.items() if pair[1] >= 4} or some
        many, of = np.sum(list(some.values()), axis=0)
        return float(many / of), worst(long, key=lambda name: long[name][0] / long[name][1])

    return {"copied": told(copied, max), "back": told(back, min)}


def _together(tuned: list[Part], bars: int, size: int) -> dict[str, Counted]:
    """What is struck on the first beat, and what comes before it and holds over it."""
    first, every, before, on = 0, 0, 0, 0
    share = {}
    for name, part in tuned:
        starts = np.unique(part[:, 0])
        ones = int((starts % size == 0).sum())
        place = part[:, 0] % size
        over = part[(place >= size - 2) & (place + part[:, 1] > size), 0]
        first, every, on = first + ones, every + len(starts), on + ones
        before += len(np.unique(over // size))
        share[name] = ones / len(starts) if len(starts) >= bars / 4 else 0
    return {
        "one": (first / every, max(share, key=lambda name: share[name])),
        "early": (before / max(1, before + on), ""),
    }


def _harmony(tuned: list[Part], bars: int, size: int) -> Counted | None:
    """How far what sounds in a bar is from what sounded in the one before."""
    heard = np.zeros((bars * size + 1, 12))
    for _, part in tuned:
        for at, long, pitch in part.tolist():
            heard[at : at + min(long, 4 * size), pitch % 12] = 1
    by_bar = heard[:-1].reshape(bars, size, 12).mean(1)
    far = np.linalg.norm(by_bar, axis=1)
    there = far > 0
    both = there[1:] & there[:-1]
    if not both.any():
        return None
    unit = by_bar / np.maximum(far, 1e-9)[:, None]
    return float(1 - (unit[1:] * unit[:-1]).sum(1)[both].mean()), ""


# Who plays.


def _cast(
    song: Song, tuned: list[Part], struck: list[Part], bars: int, size: int
) -> dict[str, Counted]:
    """How many come and go at once, for how long nobody does, and how the notes are shared out."""
    many = np.zeros(bars)
    some = [part for _, part in tuned]
    if struck:  # a kit is one player
        some.append(np.concatenate([part for _, part in struck]))
    plays = []
    for part in some:
        here = np.zeros(bars, bool)
        np.add.at(many, part[:, 0] // size, 1)
        here[part[:, 0] // size] = True
        on = np.flatnonzero(here)
        for a, b in pairwise(on.tolist()):
            here[a:b] |= b - a <= REST
        if here.sum() >= REST:
            plays.append(here)
    out = {"flat": (float(many.std() / many.mean()), "")}
    if len(plays) < 3:
        return out
    moves = np.abs(np.diff(np.array(plays).astype(int), axis=1)).sum(0)
    moves[-REST:] = 0  # to end together is no sign of anything
    turns = [0, *(np.flatnonzero(moves) + 1).tolist(), bars]
    if moves.any():
        most = int(moves.argmax())
        where = f"{moves[most]} of {len(plays)} at bar {most + 2}"
        out["block"] = float(moves[moves > 0].mean()), where
    long, since = max((b - a, a) for a, b in pairwise(turns))
    out["still"] = float(long), f"bars {since + 1} to {since + long}"
    return out


# Against people.


@lru_cache(maxsize=1)
def people() -> dict[str, Table]:
    """For each sign, 21 songs from the one that has least of it to the one that has most: in the
    first row without drums, and with them in the second."""
    with np.load(DATA) as kept:
        return {name: kept[name] for name in SIGNS}


def place(name: str, value: float, drums: bool) -> float:
    """The share of the songs of people that are on the usual side of it."""
    row = people()[name][int(drums)]
    ways = np.linspace(0, 1, len(row))
    below = float(np.mean([np.interp(value, row, ways), 1 - np.interp(-value, -row[::-1], ways)]))
    return below if SIGNS[name].many else 1 - below


def told(song: Song) -> str:
    """The signs that a score has, one to a line, and what to do about each. Empty if it is too
    short to say."""
    if not (some := count(song)):
        return ""
    drums = any(kit(track) and track.notes for track in song.tracks.values())
    signs = {n: place(n, v, drums) for n, (v, _) in some.items()}
    found = sorted((n for n in signs if signs[n] > FAR), key=lambda n: -signs[n])
    head = f"square {len(found)} of {len(some)}: what few songs of people do, no fault by itself"
    out = [f"{head}. Most songs of theirs have none or one" if found else f"{head}, none"]
    for name in found:
        value, where = some[name]
        row, unit = people()[name][int(drums)], UNITS.get(name, "{:.0%}")
        few = unit.partition("}")[0] + "}"
        usual = f"{unit.format(value)}, people {few.format(row[2])} to {unit.format(row[-3])}"
        sign = SIGNS[name]
        out.append(f"  {name:7} {usual}: {sign.said}{f' ({where})' if where else ''}. {sign.cure}")
    return "\n".join(out)
