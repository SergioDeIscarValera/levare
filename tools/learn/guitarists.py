"""What `levare.guitarist` plays with: the right hands of the accompaniments of GuitarSet, stroke by
stroke, and what weighs on a left hand when it chooses a grip.

uv run python tools/learn/guitarists.py CORPORA

CORPORA is the folder that `corpora.py` reads, with `guitarset/`: the files of `annotation.zip` and
`audio_hex-pickup_debleeded.zip`, from doi.org/10.5281/zenodo.3371780 (CC BY 4.0). It leaves
`src/levare/data/guitarists.npz`.
"""

import json
import sys
from collections.abc import Iterator
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import soundfile
from corpora import quality, step
from scipy.optimize import minimize

from levare.guitarist import (
    BAR,
    DATA,
    NOTES,
    OPEN,
    QUIET,
    TICKS,
    Passage,
    grips,
    looks,
    moves,
    traits,
)
from levare.score import CHORDS, COUNTED, NAMES

type Table = Any

STYLES = ("BN", "Funk", "Jazz", "Rock", "SS")  # as the files call them, in the order of STYLES
STROKE = 0.06  # seconds from its first string to its last
AHEAD = 3  # sixteenths before a chord in which a hand may already be there


@dataclass(frozen=True)
class Played:
    name: str
    bpm: float
    bars: int
    notes: Table  # second, length, string, fret, how high the wave gets
    asked: list[int]  # sixteenths of the chords of the sheet
    held: list[tuple[float, float, str]]  # second, length and name of the chords that were played


def played(path: Path) -> Played:
    said = json.loads(path.read_text())["annotations"]
    strings = [a["data"] for a in said if a["namespace"] == "note_midi"]
    beats = next(a["data"] for a in said if a["namespace"] == "beat_position")
    sheet, heard = [a["data"] for a in said if a["namespace"] == "chord"]
    bpm = next(a["data"][0]["value"] for a in said if a["namespace"] == "tempo")
    sound, rate = soundfile.read(
        next(path.parents[1].glob(f"**/{path.stem}_hex*.wav")), dtype="float32"
    )
    rows = []
    for string, notes in enumerate(strings):
        for note in notes:
            at = round(note["time"] * rate)
            high = np.abs(sound[max(0, at - rate // 200) : at + rate // 16, string]).max(initial=0)
            fret = round(note["value"]) - int(OPEN[string])
            rows.append((note["time"], note["duration"], string, fret, high))
    return Played(
        path.stem.removesuffix("_comp"), bpm, beats[-1]["value"]["measure"], np.array(sorted(rows)),
        [round(chord["time"] * bpm / 15) for chord in sheet],
        [(chord["time"], chord["duration"], chord["value"]) for chord in heard],
    )  # fmt: skip


def usual(notes: Table) -> Table:
    """The fret that each string has most of the time, or QUIET."""
    out = np.full(6, QUIET)
    for string in range(6):
        frets = notes[notes[:, 2] == string, 3].astype(int)
        if len(frets):
            out[string] = np.bincount(frets).argmax()
    return out


def passage(one: Played, strength: Table) -> Passage:
    second = 15 / one.bpm  # a sixteenth
    notes, rows, i = one.notes, [], 0
    size = one.bars * BAR
    changes = sorted({at for at in one.asked if at < size})
    ends = [*changes[1:], size]
    hands = [usual(notes[(notes[:, 0] >= a * second - 0.03) & (notes[:, 0] < b * second - 0.03)])
             for a, b in zip(changes, ends, strict=True)]  # fmt: skip
    while i < len(notes):
        # Those that come together, each string once.
        j = i
        while (
            j < len(notes)
            and notes[j, 0] - notes[i, 0] < STROKE
            and notes[j, 2] not in notes[i:j, 2]
        ):
            j += 1
        stroke, begun = notes[i:j], notes[i, 0]
        i = j
        slot = round(begun / second)
        which = int(np.searchsorted(changes, slot, "right")) - 1
        if which + 1 < len(changes) and changes[which + 1] - slot <= AHEAD:
            now, then = (
                (hands[k][stroke[:, 2].astype(int)] == stroke[:, 3]).mean()
                for k in (which, which + 1)
            )
            slot = changes[which + 1] if then > now else slot
        tick = round(begun / second * TICKS / 4)
        if not 0 <= slot < size:
            continue
        for at, long, string, fret, high in stroke.tolist():
            hard = np.clip(round(80 * np.sqrt(high / strength[int(string)])), 20, 127)
            rings = np.clip(round(long / second * TICKS / 4 / 8), 1, 255) * 8
            rows.append((
                slot, max(0, tick), round((at - begun) * 1000), string, fret, rings, hard,
            ))  # fmt: skip
    kind = next(i for i, name in enumerate(STYLES) if name in one.name)
    return Passage(
        int(one.name[:2]), kind, one.bpm, one.bars, np.array(rows, int), np.array(changes)
    )


def chosen(one: Played) -> Iterator[tuple[str, Table, Table, Table | None]]:
    """The chord, the grip, how many times each string was struck, and the grip before it."""
    before = None
    for start, long, said in one.held:
        notes = one.notes[
            (one.notes[:, 0] >= start - 0.05) & (one.notes[:, 0] < start + long - 0.05)
        ]
        grip, struck = usual(notes), np.bincount(notes[:, 2].astype(int), minlength=6)
        tonic, _, kind = said.partition(":")
        sounds = {int(key) % 12 for key in (OPEN + grip)[grip >= 0]}
        # The smallest chord that has all that is held.
        ways = [
            ((len(steps), name != quality(kind)), name)
            for name, steps in CHORDS.items()
            if name not in COUNTED and sounds <= {(step(tonic) + s) % 12 for s in steps}
        ]
        if len(sounds) < 2 or not ways:
            before = None
            continue
        yield NAMES[step(tonic)] + min(ways)[1], grip, struck.astype(float), before
        before = grip


def choices(some: list[Played], whole: bool) -> list[tuple[int, Table, int]]:
    """Who chose, what every grip that would do looks like, and which one it was. `whole` is
    without knowing what strings will be struck, and with four at least."""
    out = []
    for one in some:
        for name, grip, struck, before in chosen(one):
            every = grips(name)
            if whole:
                every = every[(every >= 0).sum(1) >= 4]
            else:
                every = every[(every[:, struck == 0] == QUIET).all(1)]
            where = np.flatnonzero((every == grip).all(1))
            if not len(where):
                continue
            far = np.zeros((len(every), 2))
            if before is not None:
                far = np.column_stack([m[0] for m in moves(before[None], every)])
            table = np.column_stack([looks(every, name, None if whole else struck), far])
            out.append((int(one.name[:2]), table, int(where[0])))
    return out


def fitted(some: list[tuple[int, Table, int]]) -> Table:
    """A choice among many, as McFadden has it: the chance of each goes with the exponential of what
    speaks for it."""

    def loss(weights: Table) -> tuple[float, Table]:
        much, slope = 0.0, np.zeros_like(weights)
        for _, table, which in some:
            for_ = table @ weights
            chance = np.exp(for_ - for_.max())
            chance /= chance.sum()
            much -= np.log(chance[which] + 1e-300)
            slope -= table[which] - chance @ table
        size = len(some)
        return much / size + 1e-3 * (weights @ weights), slope / size + 2e-3 * weights

    return minimize(loss, np.zeros(some[0][1].shape[1]), jac=True, method="L-BFGS-B").x


def judged(some: list[tuple[int, Table, int]]) -> None:
    """How often the grip of a player comes first, with what was learnt from the others."""
    places = []
    for who in range(6):
        weights = fitted([one for one in some if one[0] != who])
        for player, table, which in some:
            if player == who:
                for_ = table @ weights
                places.append(int((for_ > for_[which]).sum()))
    ranks = np.array(places)
    print(
        f"{len(some)} grips, each out of {np.median([len(t) for _, t, _ in some]):.0f}: the one of"
        f" a player that was not studied comes first {(ranks == 0).mean():.0%} of the times, and"
        f" among five {(ranks < 5).mean():.0%}"
    )


def main(corpora: Path) -> None:
    paths = sorted((corpora / "guitarset").glob("**/*_comp.jams"))
    with ProcessPoolExecutor() as hands:
        every = list(hands.map(played, paths, chunksize=4))
    rows = np.concatenate([one.notes for one in every])
    strength = np.array([np.median(rows[rows[:, 2] == string, 4]) for string in range(6)])
    some = [passage(one, strength) for one in every]
    # Somebody who stops for bars is no accompaniment.
    some = [p for p in some if len(set(p.notes[:, 0] // BAR)) >= p.bars - 1]
    print(len(paths), "accompaniments,", len(some), "passages,", sum(len(p.notes) for p in some))
    known, whole = choices(every, False), choices(every, True)
    judged(known)
    judged(whole)
    notes = np.concatenate([p.notes for p in some])
    kinds = (np.uint8, np.uint16, np.uint8, np.uint8, np.uint8, np.uint16, np.uint8)
    kept: dict[str, Any] = {
        name: notes[:, i].astype(kind)
        for i, (name, kind) in enumerate(zip(NOTES, kinds, strict=True))
    }
    np.savez_compressed(
        DATA,
        **kept,
        many=np.array([len(p.notes) for p in some], np.uint16),
        changes=np.concatenate([p.changes for p in some]).astype(np.uint8),
        changed=np.array([len(p.changes) for p in some], np.uint8),
        player=np.array([p.player for p in some], np.uint8),
        style=np.array([p.style for p in some], np.uint8),
        bpm=np.array([p.bpm for p in some], np.float32),
        bars=np.array([p.bars for p in some], np.uint8),
        edges=np.quantile([traits(p) for p in some], np.arange(1, 10) / 10, axis=0),
        weights=np.stack([fitted(known), fitted(whole)]),
    )  # fmt: skip
    print(DATA.stat().st_size, "bytes")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
