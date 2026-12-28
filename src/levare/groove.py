"""Compares what two pieces do to the feet: where their strokes fall, how low and how hard.

The tone of a piece, its levels and its character say nothing of it. A salsa that was within 1.6 dB
of the one it was made after, and more like it than any pair of a hundred, was heard at once as
another rhythm. So the piece is cut in eighths by its beats, each eighth is looked at in eight
bands, and two bars of that are laid on two bars of the other.
"""

from typing import Any, NamedTuple

import numpy as np
import scipy.fft

from levare.dsp import Audio, cut
from levare.engine import RATE

type Table = Any

EDGES = (35, 60, 110, 200, 320, 800, 2000, 5000, 14000)  # hertz, of the bands
ROWS = {"low": slice(0, 2), "skins": slice(2, 4), "middle": slice(4, 6), "top": slice(6, 8)}
LOOP = 16  # eighths, two bars of four beats
SIZE, HOP, TOGETHER = 2048, RATE // 100, 2000  # of a look, between two of them, looks at once
FLOOR = 24.0  # dB under the hardest stroke of a loop: what is softer does not make a groove
FADED = 30.0  # and a band that is so far under its loudest loop is not playing
DIGIT = 1.5  # dB
LEAST = 4  # loops, under which nothing is said to come back
# The three versions that a person turned down are under it, and the two that they approved over it.
OTHER = 0.6
# How alike two published pieces are, each tenth of the 8515 pairs that there are in 131 of them.
ALIKE = (0.03, 0.15, 0.19, 0.22, 0.26, 0.30, 0.33, 0.38, 0.43, 0.51, 0.88)


class Groove(NamedTuple):
    bpm: float
    loop: Table  # (bands, eighths): dB under the hardest of its band
    again: float  # dB from what an eighth has to what it has two bars later


def groove(audio: Audio, eighths: Table | None = None) -> Groove | None:
    """What comes back every two bars. `eighths` are the seconds where they fall, for who knows
    them. None if it is too short to come back."""
    at = _eighths(audio) if eighths is None else np.asarray(eighths, float)
    at = at[at < audio.shape[1] / RATE - 0.1]
    if len(at) < LEAST * LOOP:
        return None
    looks = _looks(audio)
    begin = np.clip((at * RATE / HOP).round().astype(int), 0, looks.shape[1] - 1)
    lasts = max(4, int(np.median(np.diff(at)) * RATE / HOP * 0.75))
    seen = np.lib.stride_tricks.sliding_window_view(
        np.pad(looks, ((0, 0), (0, lasts))), lasts, axis=1
    )
    many = len(at) // LOOP
    cells = seen[:, begin[: many * LOOP]].max(2).reshape(len(looks), many, LOOP)
    cells = 10 * np.log10(cells + 1e-12)
    # Each loop under its own hardest stroke: what a section weighs is not its groove.
    top = cells.max(2, keepdims=True)
    under = np.maximum(cells - top, -FLOOR)
    plays = top[..., 0] > cells.max((1, 2))[:, None] - FADED
    loop = np.array([own[on].mean(0) for own, on in zip(under, plays, strict=True)])
    both = plays[:, 1:] & plays[:, :-1]
    again = float(np.abs(np.diff(under, axis=1))[both].mean()) if both.any() else 0.0
    return Groove(30 / float(np.median(np.diff(at))), loop, again)


def _eighths(audio: Audio) -> Table:
    from levare.hear import halved, pulse
    from levare.tones import onsets, slowed

    begins = onsets(slowed(audio))
    beats = pulse(begins)
    gaps = np.append(np.diff(beats), beats[-1] - beats[-2])
    return np.stack([beats, beats + halved(begins, beats) * gaps], 1).ravel()


def _looks(audio: Audio) -> Table:
    """(bands, looks): the energy of each band in each hundredth of a second."""
    window = np.hanning(SIZE).astype(np.float32)
    hertz = np.arange(SIZE // 2 + 1) * RATE / SIZE
    first = np.searchsorted(hertz, EDGES)
    many, out = -(-audio.shape[1] // HOP), []
    for look in range(0, many, TOGETHER):
        some = min(TOGETHER, many - look)
        begin = look * HOP - SIZE // 4  # a stroke is heard in the look that begins just before it
        mono = cut(audio, begin, begin + (some - 1) * HOP + SIZE).mean(0)
        rows = np.lib.stride_tricks.sliding_window_view(mono, SIZE)[::HOP]
        power = np.abs(scipy.fft.rfft(rows * window)) ** 2
        out.append(np.add.reduceat(power, first, axis=1)[:, :-1].T)
    return np.concatenate(out, 1)


def alike(theirs: Table, yours: Table) -> tuple[float, int]:
    """From -1 to 1, how much the strokes of one fall where those of the other do and weigh the
    same, and by how many eighths theirs has to be turned: nobody knows where a recording says
    that its bar begins."""
    own = yours - yours.mean(1, keepdims=True)
    its = theirs - theirs.mean(1, keepdims=True)
    whole = np.sqrt((own**2).sum() * (its**2).sum()) + 1e-9
    fits = [float((np.roll(its, turn, 1) * own).sum() / whole) for turn in range(LOOP)]
    turn = int(np.argmax(fits))
    return fits[turn], turn


def against(theirs: Groove, yours: Groove) -> list[str]:
    """Both of them to read, one over the other: a digit for each eighth, 9 the hardest one of its
    band and one less for each `DIGIT` dB."""
    near, turn = alike(theirs.loop, yours.loop)
    more = float(np.interp(near, ALIKE, np.linspace(0, 100, len(ALIKE))))
    out = ["groove, two bars in eighths, theirs over yours: 9 the hardest, 1 less each 1.5 dB"]
    out.append("                  1 & 2 & 3 & 4 &   1 & 2 & 3 & 4 &")
    for name, rows in ROWS.items():
        for whose, loop in ((name, np.roll(theirs.loop, turn, 1)), ("", yours.loop)):
            line = loop[rows].mean(0)
            digits = [f"{d:.0f}" for d in np.clip(9 + (line - line.max()) / DIGIT, 0, 9)]
            out.append(f"  {whose:<16}{' '.join(digits[:8])}   {' '.join(digits[8:])}")
    said = f"  alike           {near:.2f}, more than {more:.0f} of a hundred pairs of songs"
    if near < OTHER:
        said += f": another rhythm, for a person hears it so under {OTHER}"
    paces = f"{theirs.bpm:.0f} bpm ({yours.bpm:.0f})"
    back = f"an eighth is {theirs.again:.1f} dB ({yours.again:.1f}) from itself two bars later"
    return [*out, said, f"  comes back      {back}, at {paces}"]
