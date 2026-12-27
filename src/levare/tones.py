"""From a recording to what it is made of: what begins in each moment, and which notes sound."""

import itertools
from collections.abc import Iterator
from functools import lru_cache
from typing import Any

import numpy as np
import scipy

from levare.dsp import Audio, cut, near
from levare.engine import RATE
from levare.tape import BLOCK

type Table = Any

SLOW = 4  # the sound is looked at a quarter of its rate: six kilohertz hold all that is asked here
AROUND = 16 * SLOW  # samples that decide one of those, on each side, and some more
HOP = 120  # samples between two looks for something that begins: a hundredth of a second
FRAMES = RATE / SLOW / HOP
LONG, SHORT = 6144, 2048  # samples of a look at the harmony, and at the tune
NEAR = 1 << 16  # samples that are looked at together, so that they stay close to the processor
LOW, HIGH = 28, 100  # the pitches that are listened for
FINE = 3  # and in how many parts each semitone is looked at


@lru_cache(maxsize=1)
def _less() -> Audio:
    """What takes out all that is over the lower rate: the filter that scipy would draw again for
    each block."""
    long = 20 * SLOW + 1
    return scipy.signal.firwin(long, 1 / SLOW, window=("kaiser", 5.0)).astype(np.float32)


def slowed(audio: Audio) -> Audio:
    """Both channels as one, with one sample for each `SLOW`: a block at a time, each with what the
    filter looks at on its sides."""
    out = np.zeros(-(-audio.shape[1] // SLOW), np.float32)
    for at in range(0, audio.shape[1], BLOCK):
        if near(audio, at - AROUND, at + BLOCK + AROUND):
            mono = cut(audio, at - AROUND, at + BLOCK + AROUND).mean(0)
            place = out[at // SLOW : (at + BLOCK) // SLOW]
            less = scipy.signal.resample_poly(mono, 1, SLOW, window=_less())
            place[:] = less[AROUND // SLOW :][: len(place)]
    return out


def onsets(mono: Audio) -> Table:
    """How much begins in each hundredth of a second: in all, where the kick is, where the snare
    is and where the hats are."""
    size = 512
    window = np.hanning(size).astype(np.float32)
    padded = np.pad(mono, (size // 2, size))
    runs = np.lib.stride_tricks.sliding_window_view(padded, size)[::HOP]
    edges = np.unique(np.geomspace(2, size // 2, 33).astype(int))
    level = np.empty((len(runs), len(edges) - 1), np.float32)
    few = NEAR // size
    for at in range(0, len(runs), few):
        cells = np.fft.rfft(runs[at : at + few] * window, axis=1)[:, : edges[-1]]
        level[at : at + few] = np.add.reduceat(np.abs(cells) ** 2, edges[:-1], axis=1)
    level = np.log10(level / (level.max() + 1e-12) + 1e-5)
    rise = np.maximum(level[2:] - level[:-2], 0)
    rise = np.pad(rise, ((1, 1), (0, 0)))
    third = len(edges) // 3
    parts = [rise, rise[:, :5], rise[:, 5 : 2 * third], rise[:, 2 * third :]]
    out = []
    for part in parts:
        mean = part.mean(1)
        over = np.maximum(mean - scipy.ndimage.uniform_filter1d(mean, int(FRAMES)), 0)
        out.append(over / (over.std() + 1e-9))
    return np.array(out)


def pitches(mono: Audio, size: int, hop: int) -> tuple[float, Table, Table]:
    """How sharp it is, and a spectrum with a cell for each third of a semitone. The cells are where
    the piece is tuned, which only all of it says: so it is looked at twice, for what is seen the
    first time would take more memory than all the rest."""
    window = np.hanning(size).astype(np.float32)
    runs = np.lib.stride_tricks.sliding_window_view(np.pad(mono, size // 2), size)[::hop]
    freqs = np.fft.rfftfreq(size, SLOW / RATE)
    high = int(np.searchsorted(freqs, 5000))
    few = NEAR // size

    def levels() -> Iterator[Table]:
        for at in range(0, len(runs), few):
            yield np.abs(np.fft.rfft(runs[at : at + few] * window, axis=1)[:, :high])

    mean = np.zeros(high, np.float32)
    for level in levels():
        mean = np.vstack([mean, level]).sum(0)
    mean /= len(runs)
    # The tops of the mean spectrum say how the piece is tuned.
    tops = np.flatnonzero((mean[1:-1] > mean[:-2]) & (mean[1:-1] > mean[2:])) + 1
    tops = tops[(freqs[tops] > 180) & (freqs[tops] < 2000)]
    a, b, c = (np.log(mean[tops + i] + 1e-9) for i in (-1, 0, 1))
    exact = freqs[1] * (tops + (a - c) / (2 * (a - 2 * b + c) - 1e-9))
    off = 12 * np.log2(exact / 440)
    turn = np.angle((mean[tops] * np.exp(2j * np.pi * off)).sum()) / (2 * np.pi)
    scale = LOW - 1 + np.arange((HIGH - LOW + 26) * FINE) / FINE + turn
    at_ = 440 * 2 ** ((scale - 69) / 12) / freqs[1]
    at_ = np.minimum(at_, high - 2)
    base = at_.astype(int)
    part = (at_ - base).astype(np.float32)
    bands = np.concatenate([
        level[:, base] * (1 - part) + level[:, base + 1] * part for level in levels()
    ])  # fmt: skip
    return 100 * turn, bands, np.arange(len(runs)) * hop * SLOW / RATE


def between(beats: Table, parts: int, half: float = 0.5) -> Table:
    """The edges of each part of a beat. `half` is where its second half begins: later, in a
    swing."""
    ends = np.r_[beats, beats[-1] + np.median(np.diff(beats))]
    beat, inside = np.divmod(np.arange(len(beats) * parts + 1) / parts, 1)
    inside = np.interp(inside, [0, 0.5, 1], [0, half, 1])
    return np.interp(beat + inside, np.arange(len(ends)), ends)


def gathered(spectrum: Table, times: Table, edges: Table) -> Table:
    """What holds through each stretch: the middle value, so that a drum is not a note."""
    out = np.zeros((len(edges) - 1, spectrum.shape[1]), np.float32)
    cuts = [int(np.searchsorted(times, edge)) for edge in edges]
    for i, (a, b) in enumerate(itertools.pairwise(cuts)):
        if b > a:
            out[i] = np.median(spectrum[a:b], axis=0)
        elif a < len(spectrum):
            out[i] = spectrum[a]
    return _above(out)


@lru_cache(maxsize=4)
def _voices(size: int, fade: float = 0.7) -> Table:
    """What each pitch looks like through a window of that size: itself and its overtones, as wide
    as the window makes them. Down there that is more than a semitone."""
    cells = 440 * 2 ** ((LOW - 1 + np.arange((HIGH - LOW + 26) * FINE) / FINE - 69) / 12)
    out = np.zeros((HIGH - LOW + 1, len(cells)))
    for i, pitch in enumerate(range(LOW, HIGH + 1)):
        for k in range(1, 16):
            off = (cells - 440 * 2 ** ((pitch - 69) / 12) * k) * size * SLOW / RATE
            off = np.where(abs(abs(off) - 1) < 1e-3, off + 2e-3, off)
            out[i] += fade ** (k - 1) * abs(np.sinc(off) / (1 - off**2))
    out = np.sqrt(_above(out))
    return (out / np.linalg.norm(out, axis=1, keepdims=True)).astype(np.float32)


def _above(spectrum: Table) -> Table:
    """What stands over the octave around it."""
    return np.maximum(spectrum - scipy.ndimage.uniform_filter1d(spectrum, 12 * FINE, axis=1), 0)


def explained(spectrum: Table, size: int, rounds: int = 40) -> Table:
    """How much of each pitch there is, none below zero, that together make the spectrum. What the
    overtones of others explain is nobody's note."""
    voices = _voices(size)
    scale = np.linalg.norm(spectrum, axis=1, keepdims=True) + 1e-9
    wanted = np.sqrt(spectrum / scale)  # the quiet ones count as well
    # A note that is there has a bottom: where nothing sounds at its own pitch it starts from none,
    # and does not grow out of the overtones of its neighbours.
    own_place = (np.arange(len(voices)) + 1) * FINE
    amount = np.maximum(wanted[:, own_place], wanted[:, own_place + 1] * 0.7)
    amount = np.maximum(amount, wanted[:, own_place - 1] * 0.7) + 1e-4
    match = wanted @ voices.T
    own = voices @ voices.T
    for _ in range(rounds):
        amount *= match / (amount @ own + 0.02)
    return amount * np.minimum(1, scale / (np.percentile(scale, 80) * 0.1))


def folded(notes: Table) -> Table:
    out = np.zeros((len(notes), 12))
    for i in range(notes.shape[1]):
        out[:, (LOW + i) % 12] += notes[:, i]
    return out / (np.linalg.norm(out, axis=1, keepdims=True) + 1e-9)
