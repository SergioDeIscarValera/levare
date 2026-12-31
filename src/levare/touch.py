"""The same strength, the same loudness, in every instrument. A sampler gives 12 dB to a note that
is struck twice as hard, and that is what people were measured by, but some libraries level each of
their layers: there a crescendo falls off a cliff where one layer ends and the next begins. Here
each note is given what its instrument lacks. And so from a key to the next. Three or four of them
share a recording, and the one beside it was made on another day, or nearer to the microphone: in
most libraries a melody meets jumps of 3 to 10 dB that nobody wrote. Some of those recordings are
a tenth of a semitone or a quarter out of tune too, and each is put where the rest of a band is."""

import hashlib
import json
import os
import re
import warnings
from collections.abc import Mapping, Sequence
from itertools import pairwise
from pathlib import Path
from typing import Any

import numpy as np

from levare.sfz import in_turns, placed, played, resolved, sections

type Table = Any
type Hand = Sequence[tuple[int, float]]  # dB to be added at some strengths
# From a strength to another, in one of the turns of its recordings, or 0 for all of them, what is
# to be added from a key on, in dB.
type Row = tuple[int, int, int, int, Sequence[float]]

VERSION = 4  # of how the file is written
LAW = 40.0  # dB for a hand ten times as strong
NEAR = 3.0  # dB off the law that are let be: a real piano is as far
SHARED = 0.85  # of what a key is off the law: what may be left of it by what the others lack
SOFT = 30  # under it hardly anybody plays, and what is soft is as good as softer
USUAL = np.arange(60, 116)
DEAF = 2.0  # dB from the softest to the loudest
DEEP = 60.0  # dB that the curve goes through
AROUND = 9  # semitones: what is as loud as the keys so far away is how the instrument is
STRANGE = 14.0  # dB from the keys around it: it is a noise, or it is mute
MOST = 9.0  # dB that a key is given or taken
CLOSE = 4.0  # cents out of tune that are let be: nobody plays nearer, and nobody hears it
FARTHEST = 45.0  # and over so many it was meant to be another thing
TOP = 103  # the last key whose tuning anybody hears
SEMITONE = 100.0  # cents that the curve of the tuning goes through
KEYBOARD = 73  # keys, at least, of what is tuned wide on purpose at both ends, if it dies away
CURVE = re.compile(r"\bcurve_index=(\d+)")


def strengths(path: Path, many: int = 24, key: int | None = None) -> list[int]:
    """The strengths that tell one layer from another, and some between them. Those of one piece, if
    it is a kit."""
    edges = set[int]()
    for one in sections("\n".join(resolved(path))):
        if key is not None and not one.low <= key <= one.high:
            continue
        for side, value in re.findall(r"\b(lo|hi)vel=(\d+)", one.body):
            edges |= {int(value) - 1, int(value)} if side == "lo" else {int(value), int(value) + 1}
    inside = sorted(edge for edge in edges if 16 <= edge <= 127)
    return sorted({*inside[:: len(inside) // many + 1], *range(16, 128, 16), 127})


def layers(path: Path, many: int) -> list[tuple[int, int]]:
    """From which strength to which each recording is played: where some keys have two of them and
    others three, all the parts. If they are too many, some of them go together."""
    regions = [one for one in sections("\n".join(resolved(path))) if one.header == "region"]
    edges = {edge for one in regions for edge in (one.soft, one.strong + 1)}
    inside = sorted(edge for edge in edges if SOFT + 8 < edge < 120)
    inside = [
        inside[round(at)] for at in np.linspace(0, len(inside) - 1, min(len(inside), many - 1))
    ]
    return list(pairwise([0, *inside, 128]))


def usually(table: Table, axis: int = 0) -> Table:
    """The median of the numbers that there are, or no number where there is none."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        return np.nanmedian(table, axis=axis)


def around(keys: Table, loud: Table) -> Table:
    """How loud each key would be if it were as those around it, by a line through them that the
    nearest say most about."""
    apart = np.subtract.outer(keys, keys).T.astype(float)
    near = np.clip(1 - np.abs(apart / AROUND) ** 3, 0, None) ** 3
    one, two, three = (near.sum(1), (near * apart).sum(1), (near * apart**2).sum(1))
    level, slope = near @ loud, (near * apart) @ loud
    return (three * level - two * slope) / (one * three - two**2 + 1e-9)


def uneven(keys: Sequence[int], loud: Table) -> Table:
    """What each key lacks to be as loud as those around it, in dB: as it usually is, and then in
    each of the turns of its recordings, that are the rows of `loud`. One that is nearly mute, or
    far from all of them, was meant to be another thing, and nothing is learnt from it. A key with
    less turns than another has no number there."""
    here, usual = np.asarray(keys), usually(loud)
    there = np.isfinite(usual)
    level = [
        np.median(usual[there & (abs(here - key) <= AROUND)]) if one else np.inf
        for key, one in zip(keys, there, strict=True)
    ]
    there[there] = np.abs(usual - level)[there] < STRANGE
    out = np.zeros((1 + len(loud), len(keys)))
    if there.sum() > 2:
        more = around(here[there], usual[there]) - np.vstack([usual, loud])[:, there]
        out[:, there] = np.clip(np.nan_to_num(more, posinf=0), -MOST, MOST)
    return out.round(1)


def untuned(keys: Sequence[int], cents: Table, still: bool = False) -> Table:
    """What each key lacks to be in tune, in cents, from how far off it is: a table for each layer,
    with a row for each turn of its recordings, and no number where that was not clear. The first
    row of what comes out is how it usually is. It is brought near and not to the very place. A
    piano is tuned wide, flat at its bottom and sharp at its top, for its own overtones to agree.
    What stays `still` while a key is held is none."""
    here, wide = np.asarray(keys), len(keys) >= KEYBOARD and not still
    layer = usually(cents, 1)
    known = usually(layer)
    out = np.zeros((len(cents), 1 + cents.shape[1], len(here)))
    clear = np.flatnonzero(np.abs(known) <= FARTHEST)
    if 3 * len(clear) < 2 * len(here):
        return out
    low = -CLOSE - wide * 0.3 * np.clip(52 - here, 0, None)
    high = CLOSE + wide * 0.8 * np.clip(here - 72, 0, None)

    def believed(off: Table, usual: Table) -> Table:
        """A take that says nothing, or something strange, is as the others of its key."""
        return np.where(np.abs(off - usual) <= FARTHEST / 2, off, usual)

    # A key that says nothing at all is as the nearest one that does: they often share a recording.
    near = clear[np.abs(np.subtract.outer(here, here[clear])).argmin(1)]
    known = np.where(np.abs(here - here[near]) <= 3, known[near], 0)
    layer = believed(layer, known)
    off = np.concatenate([layer[:, None], believed(cents, layer[:, None])], axis=1)
    out = np.clip(off, low, high) - off
    return np.where((np.abs(out) < 2) | (here > TOP), 0, out).round()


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


def added(rows: Sequence[Row], key: int, velocity: int) -> float:
    """What a key is usually given at a strength, in dB."""
    for soft, strong, turn, first, more in rows:
        if soft <= velocity < strong and not turn and 0 <= key - first < len(more):
            return more[key - first]
    return 0.0


def evened(
    path: Path,
    hands: Mapping[int | None, Hand],
    folder: Path,
    rows: Sequence[Row] = (),
    tuning: Sequence[Row] = (),
) -> Path:
    """The same instrument with what it lacks, made once and kept in the folder: one hand for all
    of it, under None, or one for each piece of a kit, and then the kit has only those pieces; and
    in the `rows`, what each key lacks in each layer, and in the `tuning` how many cents. The
    sampler weighs each note by the strength and the key that it had, whatever is struck after it.
    """
    if not any(any(more) for *_, more in rows):
        rows = ()
    if not any(any(more) for *_, more in tuning):
        tuning = ()
    if not any(hands.values()) and not rows and not tuning:
        return path
    said = json.dumps(
        [VERSION, str(path), path.stat().st_mtime_ns, [*hands.items()], [*rows], *tuning]
    )
    made = folder.resolve() / f"{hashlib.sha256(said.encode()).hexdigest()[:24]}.sfz"
    if made.is_file():
        return played(made)
    text = "\n".join(placed(path)) + "\n"
    text = in_turns(text) if rows or tuning else text
    index = max([19, *map(int, CURVE.findall(text))]) + 1
    curves = {key: index + i for i, key in enumerate(hands)}
    drawn = [(curves[key], given(hand, np.arange(128))) for key, hand in hands.items()]
    for place, (*_, first, more) in enumerate(rows, index + len(hands)):
        drawn.append((place, np.pad(more, (first, 128 - first - len(more)))))
    drawn = [(place, curve / DEEP) for place, curve in drawn]
    bent = index + len(hands) + len(rows)
    for place, (*_, first, more) in enumerate(tuning, bent):
        drawn.append((place, np.pad(more, (first, 128 - first - len(more))) / SEMITONE))
    out = [
        f"<curve> curve_index={place}\n"
        + "".join(f"v{at:03}={part:.5f}\n" for at, part in enumerate(curve))
        for place, curve in drawn
    ]
    for one in sections(text):
        whole = f"<{one.header}>{one.body}" if one.header else one.body
        if one.header != "region":
            out.append(whole)
            continue
        whose = [key for key in hands if key is None or one.low <= key <= one.high]
        if not whose:
            continue
        whole += f"\ngain_oncc131={DEEP:g} gain_curvecc131={curves[whose[0]]}\n"
        # A recording has one tuning, wherever it is played: that of the layer it is the middle of.
        middle = (one.soft + one.strong) // 2
        tunes = [
            place
            for place, (soft, strong, turn, *_) in enumerate(tuning, bent)
            if turn in (0, one.turn) and soft <= middle < strong
        ]
        if tunes:
            whole += f"pitch_oncc133={SEMITONE:g} pitch_curvecc133={tunes[-1]}\n"
        # What is said of its turn, or of all of them where nothing is. A recording whose neighbours
        # are two, one for each strength, is in two parts here.
        own = {
            (soft, strong): (place, max(soft, one.soft), min(strong - 1, one.strong))
            for place, (soft, strong, turn, *_) in enumerate(rows, index + len(hands))
            if turn in (0, one.turn)
        }
        parts = sorted((part for part in own.values() if part[1] <= part[2]), key=lambda p: p[1])
        for place, soft, strong in parts:
            out.append(f"{whole}gain_oncc133={DEEP:g} gain_curvecc133={place}\n")
            # The first and the last go on to where the recording does, that may be far into the
            # next one, where they melt.
            if place != parts[0][0]:
                out.append(f"lovel={soft}\n")
            if place != parts[-1][0]:
                out.append(f"hivel={strong}\n")
        if not parts:
            out.append(whole)
    folder.mkdir(parents=True, exist_ok=True)
    fresh = made.with_suffix(f".{os.getpid()}")
    fresh.write_text("".join(out))
    fresh.replace(made)
    return played(made)
