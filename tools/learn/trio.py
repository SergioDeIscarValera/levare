"""Picks the left hands that `levare.trio` comps with: eight bars each, as different from one
another as can be, out of what the pianists of the Jazz Trio Database play under their own solos.

uv run python tools/learn/trio.py FOLDER

FOLDER is `jazz-trio-database-v02`, from github.com/HuwCheston/Jazz-Trio-Database/releases (MIT).
It leaves `src/levare/data/trio.npz`: when the hand comes down, for how long and how hard. Not the
keys, which are worked out for each piece.
"""

import csv
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

import mido
import numpy as np

from levare.trio import BARS, DATA, Hand, traits

type Table = Any

KEPT = 360  # passages
EACH = 12  # of one pianist, at most
TOP = 66  # F#4: a left hand is under it


def played(path: Path) -> Table:
    """Begin, end, pitch and velocity, in seconds."""
    on: dict[int, tuple[float, int]] = {}
    out, now = [], 0.0
    for message in mido.MidiFile(path):
        now += message.time
        if message.type in ("note_on", "note_off"):
            if message.note in on:
                begin, hard = on.pop(message.note)
                out.append((begin, now, message.note, hard))
            if message.type == "note_on" and message.velocity:
                on[message.note] = (now, message.velocity)
    return np.array(sorted(out))


def left(notes: Table) -> tuple[Table, Table]:
    """The chords of the left hand, (begin, end, how many keys, their middle, velocity), and the
    notes that are not in them."""
    chords, used = [], np.zeros(len(notes), bool)
    under = np.flatnonzero(notes[:, 2] <= TOP)
    j = 0
    while j < len(under):
        k = j
        while k + 1 < len(under) and notes[under[k + 1], 0] - notes[under[j], 0] < 0.04:
            k += 1
        some = under[j : k + 1]
        begin, end, keys, hard = notes[some].T
        if len(some) > 1 and np.ptp(keys) <= 15 and keys.min() >= 43:
            chords.append((np.median(begin), np.median(end), len(some), keys.mean(), hard.mean()))
            used[some] = True
        j = k + 1
    return np.array(chords).reshape(-1, 5), notes[~used]


def passages(folder: Path) -> list[Hand]:
    said = json.loads((folder / "metadata.json").read_text().replace("NaN", "null"))
    rows = list(csv.DictReader((folder / "beats.csv").open()))
    times = np.array([float(row["beats"]) for row in rows])
    place = np.array([float(row["metre_auto"] or 0) for row in rows])
    if said["time_signature"] != 4:
        return []
    chords, rest = left(played(folder / "piano_midi.mid"))
    count = np.arange(len(times))
    chords[:, :2] = np.interp(chords[:, :2], times, count, left=-9, right=1e6)
    solo = np.interp(rest[rest[:, 2] > 60, 0], times, count, left=-9, right=1e6)
    inside = chords[:, 0] % 1
    halves = inside[(inside > 0.4) & (inside < 0.8)]
    if len(halves) < 10:
        return []
    swung, pace = float(np.median(halves)), float(np.median(np.diff(times)))
    downs, out = np.flatnonzero(place == 1), []
    for index in range(0, len(downs) - BARS, 4):
        first = int(downs[index])
        if set(np.diff(downs[index : index + BARS + 1])) != {4}:
            continue
        here = (chords[:, 0] >= first - 0.2) & (chords[:, 0] < first + 4 * BARS - 0.2)
        begin, end, many, middle, hard = chords[here].T
        whole = np.floor(begin + 0.2)
        on, off = begin - whole < 0.2, abs(begin - whole - swung) < 0.17
        lines = ((solo >= first) & (solo < first + 4 * BARS)).sum() / BARS
        fair = 8 <= len(begin) <= 48 and (on | off).mean() > 0.95 and lines > 8
        if not fair or many.mean() < 2.5 or not 52 <= middle.mean() <= 62:
            continue
        good = on | off
        at = (2 * (whole - first) + ~on).astype(int)[good]
        late = 1000 * pace * (begin - whole - np.where(on, 0, swung))[good]
        late -= np.median(late)  # the whole hand is as late as the track
        _, one = np.unique(at, return_index=True)
        out.append(
            Hand(
                *(said["pianist"], said["track_name"], 60 / pace, at[one]),
                *(25 * np.tanh(late / 25)[one], (end - begin)[good][one]),
                *(many[good][one].astype(int), (hard / np.median(hard))[good][one]),
            )
        )
    return out


def looks(one: Hand) -> Table:
    """What makes two passages differ: where in the bar, how the bars differ, how long."""
    struck = np.zeros(8 * BARS)
    struck[one.at] = 1
    bars = struck.reshape(BARS, 8)
    return np.r_[
        bars.mean(0) * 1.2, bars[::2].mean(0) - bars[1::2].mean(0), traits(one) * [0.5, 1.5, 1.5],
        np.log2(np.median(one.long)) * 0.4, np.log2(one.bpm / 160) * 0.7, one.velocity.std(),
    ]  # fmt: skip


def main(folder: Path) -> None:
    folders = sorted(p for p in folder.iterdir() if (p / "beats.csv").exists())
    with ProcessPoolExecutor() as hands:
        every = [one for some in hands.map(passages, folders, chunksize=8) for one in some]
    table = np.array([looks(one) for one in every])
    print(len(folders), "recordings,", len(every), "passages of", BARS, "bars")
    # Farthest first, as in `pianists.py`, and nobody more than a few times.
    far = np.linalg.norm(table - np.median(table, 0), axis=1)
    fair = np.flatnonzero(far < np.quantile(far, 0.97))
    taken = [int(fair[far[fair].argmin()])]
    names: dict[str, int] = {}
    near = np.linalg.norm(table - table[taken[0]], axis=1)
    while len(taken) < KEPT:
        names[every[taken[-1]].who] = names.get(every[taken[-1]].who, 0) + 1
        index = next(i for i in fair[np.argsort(-near[fair])] if names.get(every[i].who, 0) < EACH)
        taken.append(int(index))
        near = np.minimum(near, np.linalg.norm(table - table[index], axis=1))
    some = [every[i] for i in taken]
    print("every other passage is", round(float(np.median(near)), 2), "from one of them, and two"
          " taken by chance are", round(float(np.median(np.linalg.norm(
              table[::7][:500] - table[::5][:500], axis=1))), 2), "apart")  # fmt: skip
    np.savez_compressed(
        DATA,
        at=np.concatenate([h.at for h in some]).astype(np.uint8),
        shift=np.concatenate([h.shift for h in some]).round().astype(np.int8),
        long=np.concatenate([np.clip(h.long * 16, 1, 255) for h in some]).astype(np.uint8),
        voices=np.concatenate([np.clip(h.voices, 2, 5) for h in some]).astype(np.uint8),
        hard=np.concatenate([np.clip(h.velocity * 64, 1, 255) for h in some]).astype(np.uint8),
        many=np.array([len(h.at) for h in some], np.uint8),
        who=np.array([h.who for h in some]),
        song=np.array([h.song for h in some]),
        bpm=np.array([h.bpm for h in some], np.float32),
        edges=np.quantile([traits(h) for h in some], np.arange(1, 10) / 10, axis=0),
    )
    print(DATA.stat().st_size, "bytes")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
