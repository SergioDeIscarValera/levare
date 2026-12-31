"""A human drummer for a pattern that is written: the performance that comes nearest to it, and what
its hands do there. The performances are the ones of the Groove MIDI Dataset."""

import csv
import zlib
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

import mido
import numpy as np

from levare.errors import LevareError
from levare.sounds import HOME, AwayError

type Table = Any

ROLAND = {
    36: "kick", 38: "snare", 40: "rimshot", 37: "sidestick", 42: "hat", 22: "hat",
    46: "hat_open", 26: "hat_open", 44: "hat_pedal", 48: "tom_high", 50: "tom_high",
    45: "tom_mid", 47: "tom_mid", 43: "tom_low", 58: "tom_low", 49: "crash", 55: "crash",
    57: "crash2", 52: "crash2", 51: "ride", 59: "ride", 53: "bell",
}  # fmt: skip
LEVELS = {"X": 112, "x": 92, "o": 70, "g": 34}  # the velocities of the marks in a pattern
PIECES = list(dict.fromkeys(ROLAND.values()))
# What one hand or foot does, whatever it hits, and how much it matters that it is the same.
HANDS = {
    "kick": (("kick",), 1.0),
    "snare": (("snare", "rimshot", "sidestick"), 1.2),
    "time": (("hat", "hat_open", "ride", "bell"), 0.4),
    "foot": (("hat_pedal",), 0.1),
    "toms": (("tom_high", "tom_mid", "tom_low"), 0.5),
    "crash": (("crash", "crash2", "splash"), 0.2),
}
HAND = {piece: hand for hand, (pieces, _) in HANDS.items() for piece in pieces}
GHOST = 0.35  # of the strongest: softer than this, a hit that nobody wrote does no harm
# What each thing costs, in hits for each bar: twice the tempo, a fill that is not there, and how
# many milliseconds away from the grid.
FAST, FILL, LOOSE = 6.0, 8.0, 10.0
METRES = {3: ("3-4", "6-8")}  # bars of so many quarters: the pattern says which
WILD = 40.0  # milliseconds: nothing lands further than this from where it is written
SLOW = 0.75  # beats: what changes no faster than this is the pace of a drummer and not his feel


@dataclass(frozen=True)
class Hit:
    beat: float
    piece: str
    velocity: float
    shift: float  # milliseconds


@dataclass(frozen=True)
class Take:
    """The bars that were chosen. `fit` is how much of what was written the drummer played too."""

    drummer: str
    style: str
    bpm: float
    fit: float
    beats: float
    hits: tuple[Hit, ...] = field(
        repr=False
    )  # on the grid, with the time of the drummer in `shift`


def root() -> Path:
    try:
        return next((HOME / "grooves").rglob("info.csv")).parent
    except StopIteration:
        raise AwayError(["grooves"], "the drummer") from None


@lru_cache(maxsize=32)
def performance(path: str) -> list[tuple[float, str, int]]:
    file = mido.MidiFile(root() / path)
    found = []
    for track in file.tracks:
        now = 0
        for message in track:
            now += message.time
            if message.type == "note_on" and message.velocity and message.note in ROLAND:
                found.append((now / file.ticks_per_beat, ROLAND[message.note], message.velocity))
    return sorted(found, key=lambda hit: hit[0])


@lru_cache(maxsize=1)
def everybody() -> tuple[list[dict[str, str]], Table]:
    """The beats of all the drummers, and their hits: which one, beat, piece, velocity. Reading them
    takes seconds, so it is done once and kept."""
    with (root() / "info.csv").open() as text:
        rows = [row for row in csv.DictReader(text) if row["beat_type"] == "beat"]
    kept = root() / "hits.npy"
    if kept.exists() and kept.stat().st_mtime > (root() / "info.csv").stat().st_mtime:
        return rows, np.load(kept)
    hits = np.array(
        [
            (index, beat, PIECES.index(piece), velocity)
            for index, row in enumerate(rows)
            for beat, piece, velocity in performance(row["midi_filename"])
        ],
        np.float32,
    )
    half = kept.with_suffix(".part.npy")
    np.save(half, hits)
    half.replace(kept)
    return rows, hits


@dataclass(frozen=True)
class Played:
    """One performance on a grid."""

    row: dict[str, str]
    at: Table  # the step of each hit
    piece: Table
    velocity: Table
    late: Table  # milliseconds
    did: Table  # how hard each hand hit at each step, 0 to 1
    loose: float  # milliseconds: how far from the grid


@lru_cache(maxsize=8)
def gridded(step: float, beats: int) -> list[Played]:
    rows, hits = everybody()
    steps = round(beats / step)
    hand = np.array([list(HANDS).index(HAND[p]) for p in PIECES])
    edges = np.searchsorted(hits[:, 0], np.arange(len(rows) + 1))
    out = []
    for row, first, last in zip(rows, edges[:-1], edges[1:], strict=True):
        if row["time_signature"] not in METRES.get(beats, (f"{beats}-4",)) or last - first < steps:
            continue
        _, beat, piece, velocity = hits[first:last].T
        at = np.round(beat / step).astype(int)
        late = (beat - at * step) * 60_000 / float(row["bpm"])
        late -= np.median(late)  # how far from the click the whole kit was recorded
        did = np.zeros(((at.max() // steps + 1) * steps, len(HANDS)))
        np.maximum.at(did, (at, hand[piece.astype(int)]), velocity / 127)
        # Each hand of each drummer has its own strength: against its own strong hits.
        did = np.minimum(did / np.maximum(np.quantile(did, 0.98, axis=0), 0.3), 1)
        loose = float(np.median(np.abs(late)))
        out.append(Played(row, at, piece.astype(int), velocity, late, did, loose))
    return out


def _grid(lanes: dict[str, str], long: int) -> tuple[Table, Table]:
    """What is asked of each hand at each step, 0 to 1, and which hands are asked anything."""
    said: dict[str, Table] = {}
    for piece, text in lanes.items():
        if piece not in HAND:
            raise LevareError(f"a drummer has no {piece}: there are {', '.join(HAND)}")
        strengths = [LEVELS.get(mark, 0) / LEVELS["X"] for mark in text]
        hand = said.setdefault(HAND[piece], np.zeros(long))
        if len(text) > 1:
            hand[:] = np.maximum(hand, np.resize(strengths, long))
    asked = np.stack([said.get(hand, np.zeros(long)) for hand in HANDS], 1)
    return asked, np.array([hand in said for hand in HANDS])


def steady(beat: Table, piece: Table, late: Table, hard: Table) -> Table:
    """What a drummer runs ahead or lags for some beats, a band goes along with. Here nobody does,
    and a stroke that all of them give would sound twice: so that goes, and what stays is where
    each hand has its place, and how it falls from one stroke to the next. A hand that is there for
    a moment, as the toms of a fill, has no place of its own but that of them all."""
    hard = np.maximum(hard, 1)
    place = np.full(len(late), np.average(late, weights=hard) if len(late) else 0.0)
    for hand in np.unique(piece):
        here = piece == hand
        if np.ptp(beat[here]) > np.ptp(beat) / 2:
            place[here] = np.average(late[here], weights=hard[here])
    near = np.exp(-0.5 * ((beat[:, None] - beat[None]) / SLOW) ** 2) * hard
    drift: Table = near @ (late - place) / near.sum(1)
    return late - drift


def seek(
    lanes: dict[str, str],
    bars: int,
    beats: int,
    step: float,
    bpm: float,
    style: str,
    fill: bool,
    take: int,
) -> Take:
    """The run of bars that comes nearest to the pattern."""
    steps = round(beats / step)
    for piece, text in lanes.items():
        if len(text) > 1 and len(text) % steps:
            raise LevareError(f"{piece} has {len(text)} steps, and a bar has {steps}")
    many = bars * steps
    asked, named = _grid(lanes, many)
    weight = np.array([w for _, w in HANDS.values()])
    toms, free = list(HANDS).index("toms"), slice(many - round(2 / step), many)
    found = []
    for index, one in enumerate(gridded(step, beats)):
        if style not in one.row["style"] or len(one.did) < many:
            continue
        windows = np.lib.stride_tricks.sliding_window_view(one.did, many, 0)[::steps]
        windows = windows.transpose(0, 2, 1)
        off = np.where(asked > 0, np.abs(asked - windows), np.maximum(windows - GHOST, 0))
        off = off * weight * named
        if not named[toms]:  # nobody asked for a fill in the middle
            off[:, :, toms] = np.maximum(windows[:, :, toms] - GHOST, 0) * weight[toms]
        cost = off.sum(2)
        if fill:
            hard = windows[:, free] > GHOST
            cost[:, free] = 0
            cost[:, -1] = FILL * np.maximum(0, 1 - (hard[:, :, toms] | hard[:, :, 1]).sum(1) / 6)
        cost = cost.sum(1) / bars
        cost += FAST * abs(np.log2(float(one.row["bpm"]) / bpm)) + one.loose / LOOSE
        best = int(cost.argmin())
        found.append((float(cost[best]), index, best * steps))
    if not found:
        words = f" called {style}" if style else ""
        raise LevareError(f"no drummer{words} plays {bars} bars of {beats} in a row")
    _, index, start = sorted(found)[take % len(found)]
    one = gridded(step, beats)[index]
    here = (one.at >= start) & (one.at < start + many)
    late = steady(one.at[here] * step, one.piece[here], one.late[here], one.velocity[here])
    rows = zip(one.at[here], one.piece[here], one.velocity[here], late, strict=True)
    hits = tuple(
        # A hand that is all over the place is not feel.
        Hit(int(t - start) * step, PIECES[p], float(v), float(WILD * np.tanh(ms / WILD)))
        for t, p, v, ms in rows
    )
    wanted = asked > 0.4
    fit = float((one.did[start : start + many][wanted] > 0).mean()) if wanted.any() else 1.0
    row = one.row
    return Take(row["drummer"], row["style"], float(row["bpm"]), round(fit, 2), bars * beats, hits)


def played(take: Take, lanes: dict[str, str], step: float, fill: bool, swung: bool) -> list[Hit]:
    """What sounds: the pattern as it is written, with the hands of the drummer."""
    # Each hand to the strength of the marks, by what it does when it means it.
    strong = {}
    for hand in HANDS:
        hard = sorted(h.velocity for h in take.hits if HAND[h.piece] == hand)
        strong[hand] = 100 / hard[int(0.8 * (len(hard) - 1))] if hard else 1.0
    late: dict[int, list[float]] = {}
    for hit in take.hits:
        late.setdefault(round(hit.beat / step) % 2, []).append(hit.shift)
    lean = {odd: float(np.median(all_)) if swung else 0.0 for odd, all_ in late.items()}

    def scaled(hit: Hit) -> Hit:
        hard = min(127.0, hit.velocity * strong[HAND[hit.piece]])
        return Hit(hit.beat, hit.piece, hard, hit.shift - lean[round(hit.beat / step) % 2])

    hits = [scaled(hit) for hit in take.hits]
    free = take.beats - 2 if fill else take.beats
    named = {HAND[piece] for piece in lanes}
    if {"hat", "hat_open"} & set(lanes):
        named.add("foot")  # it is the same pair of cymbals
    out = [hit for hit in hits if HAND[hit.piece] not in named or hit.beat >= free - 1e-6]
    near: dict[tuple[int, str], Hit] = {}
    for hit in hits:
        place = (round(hit.beat / step), HAND[hit.piece])
        if place not in near or hit.velocity > near[place].velocity:
            near[place] = hit
    taken = set()
    for piece, text in lanes.items():
        for t in range(round(free / step)):
            mark = text[t % len(text)]
            if mark not in LEVELS:
                continue
            taken.add((t, HAND[piece]))
            same = near.get((t, HAND[piece]))
            if same:
                hard = (LEVELS[mark] * same.velocity) ** 0.5
                out.append(Hit(t * step, piece, hard, same.shift))
            else:
                loose = zlib.crc32(f"{piece}{t}".encode()) % 9 - 4
                out.append(Hit(t * step, piece, LEVELS[mark] + loose, 0.0))
    if any(mark in LEVELS for mark in lanes.get("snare", "")):
        # The ghost notes around what is written, which is where a groove lives.
        out += [
            hit
            for (t, hand), hit in near.items()
            if hand == "snare" and hit.velocity < 45 and (t, hand) not in taken
            if hit.beat < free - 1e-6
        ]
    return sorted(out, key=lambda h: (h.beat, h.piece))
