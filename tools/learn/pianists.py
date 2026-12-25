"""Picks the passages that `levare.pianist` plays from: eight bars each, as different from one
another as can be, out of the accompaniments that the pianists of POP909 played.

uv run python tools/learn/pianists.py CORPORA

CORPORA is the folder that `corpora.py` reads, with `pop909/`. It leaves
`src/levare/data/pianists.npz`.
"""

import sys
from collections.abc import Iterator
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

import mido
import numpy as np
from corpora import quality, step

from levare.pianist import BARS, DATA, KINDS, Passage, traits

type Table = Any

KEPT = 360  # passages
STEPS = 16 * BARS


def notes(track: mido.MidiTrack, second: float) -> Iterator[tuple[float, float, int, int]]:
    """Begin, end, pitch and velocity, in seconds. The pedal holds what the fingers let go."""
    now, down = 0, False
    on: dict[int, tuple[int, int]] = {}
    rings: dict[int, tuple[int, int]] = {}

    def over(pitch: int, begun: tuple[int, int]) -> tuple[float, float, int, int]:
        return begun[0] * second, now * second, pitch, begun[1]

    for message in track:
        now += message.time
        if message.type == "control_change" and message.control == 64:
            if down and message.value < 64:
                yield from (over(pitch, begun) for pitch, begun in rings.items())
                rings.clear()
            down = message.value >= 64
        elif message.type in ("note_on", "note_off"):
            begun = on.pop(message.note, None)
            if begun and down and not (message.type == "note_on" and message.velocity):
                rings[message.note] = begun
            elif begun:
                yield over(message.note, begun)
            if message.type == "note_on" and message.velocity:
                if message.note in rings:
                    yield over(message.note, rings.pop(message.note))
                on[message.note] = (now, message.velocity)
    yield from (over(pitch, begun) for pitch, begun in {**rings, **on}.items())


def passages(one: Path) -> list[Passage]:
    rows = np.loadtxt(one / "beat_midi.txt")
    score = mido.MidiFile(one / f"{one.name}.mid")
    pace = [m.tempo for t in score.tracks for m in t if m.type == "set_tempo"]
    piano = next((t for t in score.tracks if t.name == "PIANO"), None)
    if len(pace) != 1 or piano is None:
        return []
    times, downs = rows[:, 0], np.flatnonzero(rows[:, 2])

    def beat(second: float) -> float:
        return float(np.interp(second, times, np.arange(len(times)), left=-9, right=1e6))

    played = [
        (beat(a), beat(b), pitch, hard)
        for a, b, pitch, hard in notes(piano, pace[0] / 1e6 / score.ticks_per_beat)
    ]
    chords = []
    for line in (one / "chord_midi.txt").read_text().splitlines():
        a, b, name = line.split("\t")
        root, _, kind = name.partition(":")
        known = quality(kind) if kind else None
        chords.append((beat(float(a)), beat(float(b)), step(root) if kind else -1, known))
    bpm = 60 / float(np.median(np.diff(times)))
    out = []
    for index in range(4, len(downs) - BARS, 4):
        first = int(downs[index])
        if set(np.diff(downs[index : index + BARS + 1])) != {4}:
            continue
        inside = [
            (max(0, round(4 * (a - first))), root, "?" if kind is None else kind)
            for a, b, root, kind in chords
            if a - first < 4 * BARS - 0.1 and b - first > 0.1
        ]
        if not inside or inside[0][0] > 0 or any(k not in KINDS or r < 0 for _, r, k in inside):
            continue
        some = [
            (round(4 * (a - first)), min(255, max(1, round(8 * (b - a)))), pitch, hard)
            for a, b, pitch, hard in played
            if -0.1 <= a - first < 4 * BARS - 0.13
        ]
        # Every bar is played, and by hands: not more at once than there are fingers.
        starts = np.array([a for a, *_ in some])
        if len(some) < 3 * BARS or len(set(starts // 16)) < BARS or np.bincount(starts).max() > 9:
            continue
        changes = np.array([(at, root, KINDS.index(kind)) for at, root, kind in inside])
        out.append(Passage(one.name, bpm, np.array(sorted(some)), changes))
    return out


def looks(one: Passage) -> Table:
    """What makes two passages differ: when the keys go down, how many, how high and how long."""
    at, long, pitch, _ = one.notes.T
    beats = np.bincount(at % 16, minlength=16) / BARS
    halves = [np.bincount(at[part] % 16, minlength=16) / BARS for part in (pitch < 55, pitch >= 60)]
    return np.r_[
        np.minimum(beats, 3) * 0.5, np.minimum(halves[0], 2) * 0.6, np.minimum(halves[1], 2) * 0.6,
        np.quantile(pitch, [0.1, 0.5, 0.9]) / 12, np.log2(long.mean()),
        np.log2(len(at) / BARS) * 1.5, len(one.chords) / BARS,
    ]  # fmt: skip


def main(corpora: Path) -> None:
    songs = sorted((corpora / "pop909").glob("**/POP909/???"))
    with ProcessPoolExecutor() as hands:
        every = [one for some in hands.map(passages, songs, chunksize=8) for one in some]
    table = np.array([looks(one) for one in every])
    print(len(songs), "songs,", len(every), "passages of", BARS, "bars")
    # Farthest first: each one that is taken is the least like all the ones before it. Not the odd
    # ones out, which are mistakes as often as not.
    middle = np.median(table, 0)
    far = np.linalg.norm(table - middle, axis=1)
    fair = np.flatnonzero(far < np.quantile(far, 0.97))
    taken = [int(fair[far[fair].argmin()])]
    songs_taken = {every[taken[0]].song: 1}
    near = np.linalg.norm(table - table[taken[0]], axis=1)
    while len(taken) < KEPT:
        for index in fair[np.argsort(-near[fair])]:
            if songs_taken.get(every[index].song, 0) < 2:
                break
        taken.append(int(index))
        songs_taken[every[index].song] = songs_taken.get(every[index].song, 0) + 1
        near = np.minimum(near, np.linalg.norm(table - table[index], axis=1))
    some = [every[i] for i in taken]
    print("every other passage is", round(float(np.median(near)), 2), "from one of them")
    np.savez_compressed(
        DATA,
        notes=np.concatenate([p.notes for p in some]).astype(np.uint8),
        many=np.array([len(p.notes) for p in some], np.uint16),
        chords=np.concatenate([p.chords for p in some]).astype(np.uint8),
        changes=np.array([len(p.chords) for p in some], np.uint8),
        bpm=np.array([p.bpm for p in some], np.float32),
        song=np.array([int(p.song) for p in some], np.uint16),
        edges=np.quantile([traits(p) for p in some], np.arange(1, 10) / 10, axis=0),
    )
    print(DATA.stat().st_size, "bytes")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
