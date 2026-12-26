"""The same strength, the same loudness, in every instrument. A sampler gives 12 dB to a note that
is struck twice as hard, and that is what people were measured by, but some libraries level each of
their layers: there a crescendo falls off a cliff where one layer ends and the next begins. Here
each note is given what its instrument lacks."""

import hashlib
import json
import os
import re
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import numpy as np

from levare.sfz import placed, resolved, sections

type Table = Any
type Hand = Sequence[tuple[int, float]]  # dB to be added at some strengths

VERSION = 2  # of how the file is written
LAW = 40.0  # dB for a hand ten times as strong
NEAR = 3.0  # dB off the law that are let be: a real piano is as far
SHARED = 0.85  # of what a key is off the law: what may be left of it by what the others lack
SOFT = 30  # under it hardly anybody plays, and what is soft is as good as softer
USUAL = np.arange(60, 116)
DEAF = 2.0  # dB from the softest to the loudest
DEEP = 60.0  # dB that the curve goes through
CURVE = re.compile(r"\bcurve_index=(\d+)")


def strengths(path: Path, many: int = 24, key: int | None = None) -> list[int]:
    """The strengths that tell one layer from another, and some between them. Those of one piece, if
    it is a kit."""
    edges = set[int]()
    for _, body, low, high in sections("\n".join(resolved(path))):
        if key is not None and not low <= key <= high:
            continue
        for side, value in re.findall(r"\b(lo|hi)vel=(\d+)", body):
            edges |= {int(value) - 1, int(value)} if side == "lo" else {int(value), int(value) + 1}
    inside = sorted(edge for edge in edges if 16 <= edge <= 127)
    return sorted({*inside[:: len(inside) // many + 1], *range(16, 128, 16), 127})


def lacks(strong: Sequence[int], loud: Table) -> Hand:
    """What has to be added at each strength, in dB, from how loud some keys are at each: a row for
    a key. Nothing if they keep near the law as they were recorded, if what one key lacks is not
    what the others do, or if they do not answer to the hand at all. A row alone is a piece of a
    kit, that answers for itself."""
    heard = np.array(strong) >= SOFT
    # A layer that some key does not have is silence there, and says nothing.
    loud = np.ma.masked_invalid(loud)
    off = LAW * np.log10(np.array(strong) / 127) - loud
    off -= np.ma.median(off[:, heard], axis=1)[:, None]
    all_ = np.ma.median(off, axis=0).filled(0)
    all_ -= np.median(all_[heard])
    near = np.abs(all_[heard]).max() < NEAR
    # An organ and a harpsichord do not answer to the hand, and nobody forgot it.
    if near or np.ptp(loud[:, heard], axis=1).max() < DEAF:
        return []
    if len(off) > 1:
        others = [np.ma.median(np.delete(off, key, 0), axis=0) for key in range(len(off))]
        left = (off - np.ma.stack(others))[:, heard]
        left -= np.ma.median(left, axis=1)[:, None]
        if left.std() > SHARED * off[:, heard].std():
            return []
    # Where most is played it is as loud as it was: whoever recorded a kit set its pieces so.
    usual = np.interp(USUAL, strong, all_).mean()
    all_ = np.clip(all_ - usual, -DEEP, DEEP)
    return [(v, round(float(dB), 1)) for v, dB in zip(strong, all_, strict=True)]


def given(hand: Hand, velocity: Table) -> Table:
    """What is added to a note of that velocity, in dB."""
    if not hand:
        return np.zeros_like(velocity, float)
    return np.interp(velocity, *np.array(hand, float).T)


def evened(path: Path, hands: Mapping[int | None, Hand], folder: Path) -> Path:
    """The same instrument with what it lacks, made once and kept in the folder: one hand for all
    of it, under None, or one for each piece of a kit, and then the kit has only those pieces. The
    sampler weighs each note by the strength that it had, whatever is struck after it."""
    if not any(hands.values()):
        return path
    said = json.dumps([VERSION, str(path), path.stat().st_mtime_ns, [*hands.items()]])
    made = folder.resolve() / f"{hashlib.sha256(said.encode()).hexdigest()[:24]}.sfz"
    if made.is_file():
        return made
    text = "\n".join(placed(path)) + "\n"
    index = max([19, *map(int, CURVE.findall(text))]) + 1
    curves = {key: index + i for i, key in enumerate(hands)}
    out = [
        f"<curve> curve_index={curves[key]}\n"
        + "".join(f"v{v:03}={given(hand, v) / DEEP:.5f}\n" for v in range(128))
        for key, hand in hands.items()
    ]
    for header, body, low, high in sections(text):
        out.append(f"<{header}>{body}" if header else body)
        if header != "region":
            continue
        whose = [key for key in hands if key is None or low <= key <= high]
        if whose:
            out.append(f"\ngain_oncc131={DEEP:g} gain_curvecc131={curves[whose[0]]}\n")
        else:
            out.pop()
    folder.mkdir(parents=True, exist_ok=True)
    fresh = made.with_suffix(f".{os.getpid()}")
    fresh.write_text("".join(out))
    fresh.replace(made)
    return made
