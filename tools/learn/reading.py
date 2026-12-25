"""Learns to name the chords of a score, whoever plays them: a pianist who breaks them, a bass that
walks, a left hand that leaves the root out.

uv run python tools/learn/reading.py CORPORA

CORPORA is the folder that `corpora.py` reads, with `pop909/`, and with the scores of FiloBass in
`filobass/`, which `bass.py` reads. People wrote the chords of both. Over the lines of the bass goes
the left hand of `trio.comp`. It leaves `src/levare/data/reading.npz`: the chain of `hearing.py`,
that here looks at notes and not at sound.
"""

import sys
from collections.abc import Iterator
from itertools import islice
from pathlib import Path
from random import Random
from typing import Any

import numpy as np
from band import accompanied, low_end, pop, tunes
from bass import score
from hearing import NEAR, follow, one_chord

from levare import hear, page
from levare.errors import LevareError
from levare.score import NAMES, Note, Song, voiced
from levare.trio import comp

type Table = Any
type Row = tuple[Table, Table, Table, Table]
type Key = tuple[int, int]

UNSEEN = 5  # one song in so many is kept for the exam
MADE = 60  # tunes of each kind that a band made up here plays
# What a chord may wear and still be called the same.
DRESSED = {
    **{"": ("add9", "6"), "m": ("madd9", "m6"), "7": ("9", "13", "7b9", "7#9")},
    **{"maj7": ("maj9",), "m7": ("m9", "m11")},
}


def row(
    parts: list[list[Note]], chords: list[Any], many: int, key: Key, style: str, meter: int = 4
) -> Row:
    """What sounds in each beat, which chords it could be, where it falls and what a change costs
    in that style."""
    right = np.ones((many, len(hear.CHOICES)), bool)
    for begin, end, root, kind in chords:
        kind = NEAR.get(kind, kind)
        some = slice(max(0, round(begin)), max(0, round(end)))
        these = [(root, kind)] if kind in hear.HEARD else [(root, other) for other in hear.HEARD]
        right[some] = np.array([choice in these for choice in hear.CHOICES])
    return page.signs(parts, many, meter), right, page.places(many, meter), page.costs(*key, style)


def band(path: Path, luck: Random) -> Iterator[tuple[str, Key, Row]]:
    """Tunes with their chords, that a band made up here plays: long chords with what dresses them,
    or a hand of `band.py`, and a bass under them."""
    for style in ("folk", "pop", "jazz"):
        for said in islice(tunes(path, style), MADE):
            said["house"], key = False, tuple(said["key"])
            played: list[Any] = []
            if luck.random() < 0.6:
                near: list[int] = []
                for begin, end, root, kind in said["chords"]:
                    dressed = luck.choice((kind or "", *DRESSED.get(kind, ())))
                    near = voiced(NAMES[root] + dressed, near)
                    played += [(begin, end - begin, high, 70) for high in near]
            else:
                played = accompanied(said, luck)
            parts = [played if luck.random() < 0.9 else [], low_end(said, 33, luck), said["melody"]]
            parts = [part for part, odds in zip(parts, (1, 0.8, 0.7), strict=True)
                     if luck.random() < odds]  # fmt: skip
            end = int(said["chords"][-1][1]) // said["meter"] * said["meter"]
            changes = "jazz" if style == "jazz" else "pop"
            yield (
                "band",
                key,
                row(noted(parts, end), said["chords"], end, key, changes, said["meter"]),
            )


def songs(corpora: Path) -> list[tuple[str, Key, Row]]:
    out = list(band(corpora / "tunes.json", Random("band")))
    for said in pop(corpora / "pop909"):
        parts = [said.get(part, []) for part in ("piano", "bridge", "melody")]
        end = int(max(at for part in parts for at, *_ in part)) // 4 * 4
        key = said["key"]
        out.append(("pop", key, row(noted(parts, end), said["chords"], end, key, "pop")))
    luck = Random("reading")
    for number, path in enumerate(sorted(corpora.glob("filobass/**/musicxml_no_repeats/*"))):
        inside, bars, chords = score(path)
        end = 4 * (max(bars) + 1)
        ends = [at for at, *_ in chords[1:]] + [end]
        spans = [(at, to, root, kind) for (at, root, kind), to in zip(chords, ends, strict=True)]
        for alone in (True, False):
            song = Song("bass", 150, f"{NAMES[inside.tonic]} {inside.name}")
            line = sorted((4 * b + at, high) for b, on in bars.items() for at, high in on.items())
            begins = [at for at, _ in line[1:]] + [end]
            notes = [Note(at, min(to - at, 1), high, 80)
                     for (at, high), to in zip(line, begins, strict=True)]  # fmt: skip
            parts = [notes] if alone else [notes, left_hand(song, spans, end, luck, number)]
            key, what = (inside.tonic, int(inside.minor)), "bass" if alone else "trio"
            out.append((what, key, row(parts, spans, end, key, "jazz")))
    return out


def noted(parts: list[Any], end: int) -> list[list[Note]]:
    return [
        [Note(at, long, high, round(hard)) for at, long, high, hard in part if at < end]
        for part in parts
    ]


def left_hand(song: Song, spans: list[Any], end: int, luck: Random, take: int) -> list[Note]:
    track = song.track("piano", None)
    names = [""] * end
    for at, to, root, kind in spans:
        names[round(at) : round(to)] = [NAMES[root] + kind] * (round(to) - round(at))
    for at in range(0, end, 32):
        some = names[at : at + 32]
        bars = [some[i : i + 4] for i in range(0, len(some), 4)]
        if not all(all(bar) for bar in bars):
            continue
        said = " | ".join(bar[0] if len(set(bar)) == 1 else f"{bar[0]} {bar[2]}" for bar in bars)
        try:
            pace = luck.randrange(100, 230)
            comp(track, at, said, song.key, take=take + luck.randrange(40), bpm=pace)
        except LevareError as error:
            print("  ", error)
    return track.notes


def exam(rows: list[tuple[str, Key, Row]], weights: Table) -> None:
    for what in ("band", "pop", "bass", "trio"):
        roots, whole = [], []
        for style, key, (signs, right, places, _) in rows:
            if style != what:
                continue
            path = page.path(signs, places, key, weights)
            for fair, one in zip(right, path, strict=True):
                if not fair.all():
                    same = [root == hear.CHOICES[one][0] for root, _ in hear.CHOICES]
                    roots.append(fair[same].any())
                    whole.append(fair[one])
        print(f"{what:5} root {np.mean(roots):.1%}, whole {np.mean(whole):.1%} of {len(roots)}")


if __name__ == "__main__":
    rows = songs(Path(sys.argv[1]))
    # Both ways to play a line are kept or both are learnt from.
    kept = [index // 2 % UNSEEN == 0 for index in range(len(rows))]
    # The bass alone is not learnt from: too many chords go with it.
    train = [row for (what, _, row), out in zip(rows, kept, strict=True)
             if not out and what != "bass"]  # fmt: skip
    found = follow(train, one_chord, len(hear.HEARD) * train[0][0].shape[2] + 4, 1e-5)
    exam([row for row, out in zip(rows, kept, strict=True) if out], found)
    np.savez_compressed(page.DATA, reading=found.astype(np.float32))
    print(page.DATA.stat().st_size, "bytes")
