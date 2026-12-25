"""Learns how a double bass walks, from lines that people wrote down and checked by ear: FiloBass,
by Xavier Riley and Simon Dixon, CC BY 4.0, https://zenodo.org/records/10069709

uv run python tools/learn/bass.py FOLDER

FOLDER holds its scores, `musicxml_no_repeats`. It leaves the style "walk" in
`src/levare/data/taste.npz`: a conditional logit, as in `melody.py`, over each note of the bars that
walk: one on each beat, and some between them.
"""

import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import numpy as np
from corpora import quality
from melody import bits
from scipy.optimize import minimize

from levare import taste
from levare.score import NAMES, STEPS
from levare.taste import SHAPES, WALKS

type Table = Any

LOW, HIGH = 28, 55  # E1 to G3: where a bass walks
MIDDLE = (LOW + HIGH) // 2
TABLES = {**{name: shape for name, shape in SHAPES.items() if name != "close"}, **WALKS}
ALIKE = {"7#11": "7", "7(#11)": "7", "maj7#11": "maj7"}


def text(of: Any, path: str) -> str:
    return of.findtext(path) or ""


def score(
    path: Path,
) -> tuple[taste.Key, dict[int, dict[float, int]], list[tuple[float, int, str]]]:
    """The key; the notes of each bar that walks, by the half beat; and the chords."""
    beat, starts = 0.0, 1
    notes: dict[int, dict[float, int]] = defaultdict(dict)
    chords: list[tuple[float, int, str]] = []
    key = "C major"
    bars = ET.parse(path).getroot().iter("measure")  # noqa: S314 - of a corpus that is known
    for number, bar in enumerate(bars):
        beat = 0.0
        for what in bar:
            long = int(text(what, "duration") or 0) / starts
            if what.tag == "attributes":
                starts = int(text(what, "divisions") or starts)
                if text(what, "key/fifths") and not number:
                    minor = text(what, "key/mode") == "minor"
                    tonic = (7 * int(text(what, "key/fifths")) + 9 * minor) % 12
                    key = f"{NAMES[tonic]} {('major', 'minor')[minor]}"
            elif what.tag == "harmony":
                kind = next(what.iter("kind")).get("text", "").partition("/")[0]
                root = STEPS[text(what, "root/root-step").lower()]
                root += int(float(text(what, "root/root-alter") or 0))
                said = quality(ALIKE.get(kind, kind))
                chords.append((4 * number + beat, root % 12, said if said is not None else ""))
            elif what.tag in ("backup", "forward"):
                beat += long if what.tag == "forward" else -long
            elif what.tag == "note" and what.find("chord") is None and what.find("grace") is None:
                begins = "stop" not in [tie.get("type") for tie in what.findall("tie")]
                if what.find("pitch") is not None and begins:
                    # Written an octave higher than it sounds.
                    pitch = STEPS[text(what, "pitch/step").lower()]
                    pitch += int(float(text(what, "pitch/alter") or 0))
                    half = int(beat + 0.05) + 0.5 * (0.1 < beat % 1 < 0.95)
                    notes[number][half] = pitch + 12 * int(text(what, "pitch/octave"))
                beat += long
    return taste.key(key), {bar: on for bar, on in notes.items() if {0, 1, 2, 3} <= set(on)}, chords


def rows(path: Path) -> list[tuple[Any, ...]]:
    """For each note, where it falls, the two before it and which one it was."""
    inside, bars, chords = score(path)
    begins = np.array([at for at, *_ in chords])
    out: list[tuple[Any, ...]] = []
    line = [
        (4.0 * bar + at, high) for bar in sorted(bars) for at, high in sorted(bars[bar].items())
    ]
    ends = [at for at, _ in line[1:]] + [line[-1][0] + 1]

    def under(at: float) -> int:
        return max(0, int(np.searchsorted(begins, at + 0.01)) - 1)

    for (_, before), (from_, last), (at, high), end in zip(
        line, line[1:], line[2:], ends[2:], strict=False
    ):
        if at - from_ > 1.01 or not all(LOW <= note <= HIGH for note in (before, last, high)):
            continue
        # A chord that is said again is the same one.
        first = then = now = under(at)
        while first and chords[first - 1][1:] == chords[now][1:]:
            first -= 1
        while then < len(chords) and chords[then][1:] == chords[now][1:]:
            then += 1
        left = int(np.ceil(begins[then] - at - 0.01)) - 1 if then < len(chords) else 9
        _, root, kind = chords[now]
        out.append((
            taste.roles(root, kind, inside), inside.tonic, inside.minor, taste.strength(at),
            int(end - at > 0.9), root, taste.third(kind), int(max(0, at - begins[first]) + 0.01),
            left if left < 3 else -1, chords[then][1] if left < 3 else 0, before, last,
            taste.roles(*chords[under(from_)][1:], inside)[last % 12], high,
        ))  # fmt: skip
    return out


def cells(lines: list[tuple[Any, ...]]) -> tuple[Table, Table]:
    held, tonic, minor, strong, long, root, third, since, left, then, before, last, past, high = (
        np.array(column)[:, None] for column in zip(*lines, strict=True)
    )
    notes = np.broadcast_to(np.arange(LOW, HIGH + 1), (len(high), HIGH - LOW + 1))
    roles = np.take_along_axis(held[:, 0], notes % 12, 1)

    class Roles:
        def __getitem__(self, _: Any) -> Table:
            return roles

    where = SimpleNamespace(
        roles=Roles(), tonic=tonic, minor=minor, strength=strong, long=long,
        root=root, third=third, since=since, left=left, then=then,
    )  # fmt: skip
    found = {
        **taste.alone(where, notes, MIDDLE),
        **taste.after(where, last, past, notes),
        **taste.turning(before, last, notes),
        **taste.walking(where, notes),
    }
    base, out = 0, []
    for name, shape in TABLES.items():
        cell = np.broadcast_arrays(*found[name], notes)[:-1]
        index = np.ravel_multi_index([np.maximum(axis, 0) for axis in cell], shape) + base
        out.append(np.where(cell[0] < 0, -1, index).astype(np.int32))
        base += int(np.prod(shape))
    return np.stack(out), high[:, 0] - LOW


def learn(index: Table, true: Table, only: tuple[str, ...] = tuple(TABLES)) -> Table:
    sizes = [int(np.prod(shape)) for shape in TABLES.values()]
    mask = np.concatenate(
        [np.full(n, float(t in only)) for t, n in zip(TABLES, sizes, strict=True)]
    )

    def cost(weights: Table) -> tuple[float, Table]:
        value, slope = bits(weights * mask, index, true)
        return value + 1e-3 * float(weights @ weights), slope * mask + 2e-3 * weights

    return minimize(cost, np.zeros(sum(sizes)), jac=True, method="L-BFGS-B").x * mask


def main(folder: Path) -> None:
    paths = sorted(folder.glob("*.xml"), key=lambda path: int(path.stem))
    every = [rows(path) for path in paths]
    index, true = cells([row for i, some in enumerate(every) if i % 6 for row in some])
    test, truth = cells([row for some in every[::6] for row in some])
    print(len(paths), "tunes,", len(true) + len(truth), "notes. Bits for each note of the others:")
    print(f"  any {np.log2(HIGH - LOW + 1):.2f}")
    some = ("role", "degree", "height", "interval", "resolve", "land", "turn", "back")
    for name, only in (("the interval", ("interval",)), ("as a melody", some),
                       ("all", tuple(TABLES))):  # fmt: skip
        print(f"  {name} {bits(learn(index, true, only), test, truth)[0]:.2f}")
    weights = learn(*cells([row for some in every for row in some]))
    kept, base = dict(np.load(taste.DATA)), 0
    for name, shape in TABLES.items():
        size = int(np.prod(shape))
        kept[f"walk/{name}"] = weights[base : base + size].reshape(shape).astype(np.float32)
        base += size
    kept["walk/close"] = np.zeros(SHAPES["close"], np.float32)
    np.savez_compressed(taste.DATA, **kept)
    print(taste.DATA.stat().st_size, "bytes")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
