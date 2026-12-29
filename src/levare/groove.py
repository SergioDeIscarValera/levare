"""Compares what two pieces do to the feet: where their strokes fall, how low and how hard.

The tone of a piece, its levels and its character say nothing of it. A salsa that was within 1.6 dB
of the one it was made after, and more like it than any pair of a hundred, was heard at once as
another rhythm. So the piece is cut in eighths by its beats, each eighth is looked at in eight
bands, and two bars of that are laid on two bars of the other. Then the whole of it, in tenths:
where it grows, where it lets go, and who is kept for the end.
"""

import math
from collections.abc import Callable
from typing import Any, NamedTuple

import numpy as np
import scipy.fft

from levare.dsp import Audio, cut
from levare.engine import RATE

type Table = Any

EDGES = (35, 60, 110, 200, 320, 800, 2000, 5000, 14000)  # hertz, of the bands
ROWS = {"low": slice(0, 2), "skins": slice(2, 4), "middle": slice(4, 6), "top": slice(6, 8)}
LOOPS = (16, 12)  # eighths, two bars of four beats or of three, or one of six
SURE = 0.9  # of what changes in bars of four, under which they are of three
SIZE, HOP, TOGETHER = 2048, RATE // 100, 2000  # of a look, between two of them, looks at once
FLOOR = 24.0  # dB under the hardest stroke of a loop: what is softer does not make a groove
FADED = 30.0  # and a band that is so far under its loudest loop is not playing
DIGIT = 1.5  # dB
LEAST = 4  # loops, under which nothing is said to come back
# Of fourteen pieces that a person judged beside a published one, the six that they approved are at
# 0.61 or more, and the eight that they turned down at 0.50 or less. But the six were made after it,
# and other published pieces of its style are at 0.19 to 0.58: it says who is like that one, and not
# who is good. Of two ukuleles with a rhythm of their own, one was approved at 0.41, and one was
# preferred, blind, to a published piece, at 0.14.
OTHER = 0.6
# What is left between two strokes, in dB under the hardest of its loop. A person missed a strum or
# a shaker in the versions whose holes were so much deeper than those of the other piece, and found
# heavy or crowded those where they were so much shallower.
DEEPER, SHALLOWER = 5.0, 8.0
# In the lows a bass may be let go sooner than theirs and be right: of those fourteen, only the
# disco that was "less lively" fell more than 5 dB more there, 17.
EMPTIER = 10.0
QUICK = 140  # bpm over which the beat may be twice what a foot taps: boom bap at 86 is read as 171
TENTHS, STEP = 10, 2.0  # parts of a piece to say how it grows, and dB of a digit there
AROUND = slice(5, 8)  # the bands where the ear hears a room: from 800 Hz up
# dB that a tenth is narrower than theirs. The piece that lacked "stars, space" was 7 in one of its
# tenths, and as wide as theirs on the whole. The eight with other verdicts were 4 at most.
NARROW = 5.0
# How alike two published pieces are, each tenth of the 8515 pairs that there are in 131 of them.
ALIKE = (0.00, 0.13, 0.18, 0.21, 0.25, 0.29, 0.33, 0.37, 0.43, 0.50, 0.85)


class Groove(NamedTuple):
    bpm: float
    loop: Table  # (bands, eighths): dB under the hardest of its band
    again: float  # dB from what an eighth has to what it has two bars later
    holes: Table  # dB from the hardest stroke of a loop to what is left between two, for each row
    grows: Table  # (rows, tenths of the piece): dB under the fullest tenth of its row
    sides: Table  # (tenths,): dB of the sides over the centre, from 800 Hz up


def groove(
    audio: Audio, eighths: Table | None = None, wide: Audio | None = None, bar: int = 0
) -> Groove | None:
    """What comes back every two bars. `eighths` are the seconds where they fall and `bar` the beats
    that it has, for who knows them: eight bars of a base over eight chords were taken for threes.
    Whoever sings is taken out in one channel: `wide` is the recording as it was, for its sides.
    None if it is too short to come back: `least` says how much that is."""
    at = _eighths(audio) if eighths is None else np.asarray(eighths, float)
    at = at[at < audio.shape[1] / RATE - 0.1]
    if len(at) < least(bar):
        return None
    looks = _looks(audio)
    begin = np.clip((at * RATE / HOP).round().astype(int), 0, looks.shape[1] - 1)
    # Half a beat, and not what there is from one to the next: in a jig one is twice the other.
    half = float(np.median(np.diff(at[::2]))) / 2
    lasts = max(4, int(half * RATE / HOP * 0.75))
    seen = np.lib.stride_tricks.sliding_window_view(
        np.pad(looks, ((0, 0), (0, lasts))), lasts, axis=1
    )
    cells = 10 * np.log10(seen[:, begin].max(2) + 1e-12)
    four, three = (_folded(cells, long) for long in LOOPS)
    threes = bar % 3 == 0 if bar else three[1] < SURE * four[1]
    loop, again = three if threes else four
    sides = _looks(audio if wide is None else wide, _side)
    return Groove(30 / half, loop, again, _holes(looks, begin), *_grows(looks, sides))


def least(bar: int = 0) -> int:
    """The eighths that a piece in bars of so many beats has to have, for something to come back."""
    return LEAST * LOOPS[bar > 0 and bar % 3 == 0]


def _grows(looks: Table, sides: Table) -> tuple[Table, Table]:
    """What each row has in each tenth of the piece, from its first sound to its last, and how wide
    the piece is there."""
    whole = looks.sum(0)
    heard = np.flatnonzero(whole > whole.max() * 1e-3)  # without the tail of its hall
    ends = np.linspace(heard[0], heard[-1] + 1, TENTHS + 1).astype(int)

    def tenths(power: Table) -> Table:
        each = np.add.reduceat(power[: ends[-1]], ends[:-1]) / np.diff(ends)
        return 10 * np.log10(each + 1e-12)

    level = np.array([tenths(looks[rows].sum(0)) for rows in ROWS.values()])
    wide = tenths(sides[AROUND].sum(0)) - tenths(looks[AROUND].sum(0))
    return level - level.max(1, keepdims=True), wide


def _holes(looks: Table, begin: Table) -> Table:
    """How far it falls between strokes. A strum, a shaker or an organ behind the others is heard
    there and nowhere else: the strokes are as hard with it as without."""
    lasts, long = max(4, int(np.median(np.diff(begin)))), LOOPS[0]
    begin = begin[: len(begin) // long * long]
    out = []
    for rows in ROWS.values():
        level = 10 * np.log10(looks[rows].sum(0) + 1e-12)
        seen = np.lib.stride_tricks.sliding_window_view(np.pad(level, (0, lasts), "edge"), lasts)
        each = seen[begin]
        hard = each.max(1).reshape(-1, long).max(1)
        left = np.median(np.quantile(each, 0.2, axis=1).reshape(-1, long), 1)
        out.append(float(np.median(hard - left)))
    return np.array(out)


def _folded(cells: Table, long: int) -> tuple[Table, float]:
    """(bands, eighths) of a loop so long, and how far each eighth is from itself in the next."""
    many = cells.shape[1] // long
    cells = cells[:, : many * long].reshape(len(cells), many, long)
    # Each loop under its own hardest stroke: what a section weighs is not its groove.
    top = cells.max(2, keepdims=True)
    under = np.maximum(cells - top, -FLOOR)
    plays = top[..., 0] > cells.max((1, 2))[:, None] - FADED
    loop = np.array([own[on].mean(0) for own, on in zip(under, plays, strict=True)])
    both = plays[:, 1:] & plays[:, :-1]
    return loop, float(np.abs(np.diff(under, axis=1))[both].mean()) if both.any() else 0.0


def _eighths(audio: Audio) -> Table:
    from levare.hear import halved, pulse
    from levare.tones import onsets, slowed

    begins = onsets(slowed(audio))
    beats = pulse(begins)
    gaps = np.append(np.diff(beats), beats[-1] - beats[-2])
    return np.stack([beats, beats + halved(begins, beats) * gaps], 1).ravel()


def _side(some: Audio) -> Audio:
    return (some[0] - some[-1]) / 2


def _looks(audio: Audio, of: Callable[[Audio], Audio] = lambda some: some.mean(0)) -> Table:
    """(bands, looks): the energy of each band in each hundredth of a second."""
    window = np.hanning(SIZE).astype(np.float32)
    hertz = np.arange(SIZE // 2 + 1) * RATE / SIZE
    first = np.searchsorted(hertz, EDGES)
    many, out = -(-audio.shape[1] // HOP), []
    for look in range(0, many, TOGETHER):
        some = min(TOGETHER, many - look)
        begin = look * HOP - SIZE // 4  # a stroke is heard in the look that begins just before it
        mono = of(cut(audio, begin, begin + (some - 1) * HOP + SIZE))
        rows = np.lib.stride_tricks.sliding_window_view(mono, SIZE)[::HOP]
        power = np.abs(scipy.fft.rfft(rows * window)) ** 2
        out.append(np.add.reduceat(power, first, axis=1)[:, :-1].T)
    return np.concatenate(out, 1)


def alike(theirs: Table, yours: Table) -> tuple[float, int]:
    """From -1 to 1, how much the strokes of one fall where those of the other do and weigh the
    same, and by how many eighths theirs has to be turned: nobody knows where a recording says
    that its bar begins."""
    if theirs.shape != yours.shape:  # bars of three beside bars of four: until both begin at once
        whole_ = math.lcm(theirs.shape[1], yours.shape[1])
        theirs, yours = (np.tile(each, whole_ // each.shape[1]) for each in (theirs, yours))
    own = yours - yours.mean(1, keepdims=True)
    its = theirs - theirs.mean(1, keepdims=True)
    whole = np.sqrt((own**2).sum() * (its**2).sum()) + 1e-9
    fits = [float((np.roll(its, turn, 1) * own).sum() / whole) for turn in range(own.shape[1])]
    turn = int(np.argmax(fits))
    return fits[turn], turn


def against(theirs: Groove, yours: Groove) -> list[str]:
    """Both of them to read, one over the other: a digit for each eighth, 9 the hardest one of its
    band and one less for each `DIGIT` dB."""
    near, turn = alike(theirs.loop, yours.loop)
    more = float(np.interp(near, ALIKE, np.linspace(0, 100, len(ALIKE))))
    beats = [len(each.loop[0]) // 4 for each in (theirs, yours)]
    out = [
        "groove, two bars in eighths, theirs over yours: 9 the hardest, 1 less each 1.5 dB. Theirs"
        " is turned to where both fit best, so read the strokes and not the count"
    ]
    out.append(_count(max(beats)))
    for name, rows in ROWS.items():
        for whose, loop in ((name, np.roll(theirs.loop, turn, 1)), ("", yours.loop)):
            out.append(_strokes(whose, loop[rows]))
    said = f"  groove alike    {near:.2f}, more than {more:.0f} of a hundred pairs of songs"
    if near < OTHER:
        said += f": another rhythm. To pass for that one it takes {OTHER}; a piece of its own"
        said += " may be right with less"
    if beats[0] != beats[1]:
        said += f". Theirs goes in {'threes' if beats[0] == 3 else 'fours'} and yours does not:"
        said += " if you chose that, this number says nothing, and `strokes` and `moves` still do"
    paces = f"{theirs.bpm:.0f} bpm ({yours.bpm:.0f})"
    if max(theirs.bpm, yours.bpm) > QUICK:
        paces += ", or half of it: a machine cannot tell which of the two is felt"
    back = f"an eighth is {theirs.again:.1f} dB ({yours.again:.1f}) from itself two bars later"
    return [
        *out,
        said,
        f"  comes back      {back}, at {paces}",
        *_between(theirs, yours),
        *_shapes(theirs, yours),
    ]


def pace(bpm: float) -> str:
    """Its tempo, and the other one that it may be: nothing in a loop says at which it is felt."""
    return f"{bpm:.0f} bpm" + (f" or {bpm / 2:.0f}" if bpm > QUICK else "")


def alone(one: Groove) -> list[str]:
    """The same of a single piece, for who is about to write one like it. Its loop begins where
    most falls in the lows, for nobody says where its bar does."""
    turn = -int(np.argmax(one.loop[ROWS["low"]].mean(0)))
    left = "  ".join(f"{name} {much:.0f}" for name, much in zip(ROWS, one.holes, strict=True))
    return [
        "groove, two bars in eighths: 9 the hardest, 1 less each 1.5 dB",
        _count(len(one.loop[0]) // 4),
        *(_strokes(name, np.roll(one.loop, turn, 1)[rows]) for name, rows in ROWS.items()),
        f"  comes back      an eighth is {one.again:.1f} dB from itself two bars later",
        f"  between strokes {left} dB under the hardest: what never stops behind keeps it small",
        "",
        "shape, in tenths: 9 the fullest of its row, 1 less each 2 dB",
        *(_tenths(name, one.grows[at]) for at, name in enumerate(ROWS)),
        _tenths("sides", one.sides),
    ]


def _count(beats: int) -> str:
    count = "".join(f"{beat} & " for beat in range(1, beats + 1))
    return f"{'':18}{count}  {count}".rstrip()


def _strokes(whose: str, loop: Table) -> str:
    line = loop.mean(0)
    digits = [f"{d:.0f}" for d in np.clip(9 + (line - line.max()) / DIGIT, 0, 9)]
    half = len(digits) // 2
    return f"  {whose:<16}{' '.join(digits[:half])}   {' '.join(digits[half:])}"


def _tenths(whose: str, much: Table) -> str:
    return f"  {whose:<16}{' '.join(f'{d:.0f}' for d in np.clip(9 + much / STEP, 0, 9))}"


def _between(theirs: Groove, yours: Groove) -> list[str]:
    """What is behind the strokes of each one, in words where the two are far."""
    pairs = list(zip(ROWS, theirs.holes, yours.holes, strict=True))
    told = "  ".join(f"{name} {its:.0f} ({own:.0f})" for name, its, own in pairs)
    out = [f"  between strokes {told} dB under the hardest"]
    if pairs[0][2] - pairs[0][1] > EMPTIER:
        out.append(
            "                  yours falls to nothing in low: theirs has a bass that goes on"
        )
    if empty := [name for name, its, own in pairs if own - its > DEEPER and name != "low"]:
        out.append(
            f"                  yours falls to nothing in {' and '.join(empty)}: behind theirs"
            " somebody never stops, as a strum, a shaker, a piano or an organ does"
        )
    if full := [name for name, its, own in pairs if its - own > SHALLOWER and name != "low"]:
        out.append(
            f"                  yours leaves no hole in {' and '.join(full)}: too many hold on, or"
            " they ring for too long"
        )
    return out


def _shapes(theirs: Groove, yours: Groove) -> list[str]:
    """How each one grows, to read: no number of these says which is better."""
    out = ["", "shape, in tenths, theirs over yours: 9 the fullest of its row, 1 less each 2 dB"]
    for at, name in enumerate(ROWS):
        for whose, each in ((name, theirs), ("", yours)):
            out.append(_tenths(whose, each.grows[at]))
    for whose, each in (("sides", theirs), ("", yours)):  # 9 as much as in the centre
        out.append(_tenths(whose, each.sides))
    if len(thin := np.flatnonzero(theirs.sides - yours.sides > NARROW)):
        out.append(
            f"                  yours is narrow in {', '.join(str(at + 1) for at in thin)} of 10:"
            " theirs has a bright room, echoes or a chorus around whoever plays there"
        )
    its, own = (float(np.abs(np.diff(each.grows)).mean()) for each in (theirs, yours))
    return [*out, f"  changes         {its:.1f} dB ({own:.1f}) from a tenth to the next"]
