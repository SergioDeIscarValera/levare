"""Counts in the songs of people what `levare.square` looks for in a score.

uv run python tools/learn/people.py FOLDER

FOLDER is `clean_midi`, the part of the Lakh MIDI Dataset with a name for each song, from
colinraffel.com/projects/lmd (CC BY 4.0). Nothing of the songs is kept, only how much of each thing
there is in 21 of them, from the least to the most: `src/levare/data/people.npz`.
"""

import re
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

import numpy as np

from levare import midi, square
from levare.drums import kit
from levare.errors import LevareError

DRUMS = 2  # strokes to a bar, or the song has no drums


def counted(path: Path) -> tuple[bool, dict[str, float]] | None:
    try:
        song = midi.read(path)
    except LevareError:
        return None
    bars = song.end / song.beats_per_bar
    if song.beats_per_bar not in (3, 4) or not 32 <= bars <= 220 or not 60 <= song.bpm <= 200:
        return None
    if len(song.tracks) < 3 or midi.loose(song):
        return None
    strokes = sum(len(track.notes) for track in song.tracks.values() if kit(track))
    return strokes > DRUMS * bars, {name: value for name, (value, _) in square.count(song).items()}


def main(folder: Path) -> None:
    songs: dict[tuple[str, str], Path] = {}
    for path in sorted(folder.rglob("*.mid")):  # one version of each
        name = re.sub(r"(\.\d+)?$", "", path.stem.lower())
        songs.setdefault((path.parent.name.lower(), name), path)
    with ProcessPoolExecutor() as hands:
        rows = [row for row in hands.map(counted, songs.values(), chunksize=16) if row]
    print(len(songs), "songs,", len(rows), "with bars,", sum(drums for drums, _ in rows), "drums")
    out: dict[str, Any] = {}
    for name in square.SIGNS:
        some = [[r[name] for with_, r in rows if with_ == d and name in r] for d in (False, True)]
        out[name] = np.array([np.quantile(s, np.linspace(0, 1, 21)) for s in some], np.float32)
    np.savez_compressed(square.DATA, **out)
    square.people.cache_clear()
    signs = [
        sum(square.place(name, value, drums) > square.FAR for name, value in row.items())
        for drums, row in rows
    ]
    print("songs with 0, 1, 2... signs:", np.round(np.bincount(signs) / len(signs), 2))
    print(square.DATA.stat().st_size, "bytes")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
