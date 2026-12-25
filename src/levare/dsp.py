"""The arithmetic under the desk: filters, convolution, oversampling, peaks and spectra.

Most of a part is silence, and silence is exact zeros. So everything here goes a block at a time,
of a size that the processor keeps at hand, and leaves a silent block as it was born: what is never
written takes no time and no memory. Audio is in single precision, 150 dB of it, and the memory of
a filter in double.
"""

import os
from collections import deque
from collections.abc import Callable, Iterable, Iterator
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from typing import Any

import numpy as np
from numpy.typing import NDArray
from scipy import fft, signal

from levare.engine import RATE

BLOCK = 1 << 15
HANDS = min(3, os.cpu_count() or 1)  # threads for one thing: each takes memory
QUIET = 1e-9  # what is left in a filter when it is as good as silent: -180 dBFS
HOP = 16  # samples that a resampler draws at once
REACH = 10  # samples on each side that it looks at

type Audio = NDArray[Any]  # (channels, samples), or the samples of one channel


# For work that starts no other: whoever waits for it never holds up what it waits for.
_hands = ThreadPoolExecutor(HANDS)


def shared(work: Callable[[int], None], places: Iterable[int]) -> None:
    """Does the work at each place, among HANDS threads: numpy and scipy let go while they add."""
    deque(_hands.map(work, places), maxlen=0)


def silence(like: Audio) -> Audio:
    """The shape of another with nothing in it yet: it takes memory where it is written."""
    return np.zeros(like.shape, np.float32)


def sounding(*parts: Audio, size: int = BLOCK) -> Iterator[slice]:
    """The blocks where there is something to hear in any of the parts."""
    end = parts[0].shape[-1]
    for at in range(0, end, size):
        here = slice(at, min(at + size, end))
        if any(part[..., here].any() for part in parts):
            yield here


def middle(audio: Audio) -> Audio:
    """Both channels as one."""
    out = silence(audio[0])
    for here in sounding(audio):
        out[here] = audio[:, here].mean(0)
    return out


def filtered(sos: Audio, audio: Audio) -> Audio:
    """Second-order sections, one after another in a single pass."""
    out = silence(audio)
    memory = np.zeros((len(sos), *audio.shape[:-1], 2))
    ringing = False
    for at in range(0, audio.shape[-1], BLOCK):
        piece = audio[..., at : at + BLOCK]
        if ringing or piece.any():
            out[..., at : at + BLOCK], memory = signal.sosfilt(sos, piece, zi=memory)
            ringing = np.abs(memory).max() > QUIET
            if not ringing:
                memory[:] = 0
    return out


def shelf(hz: float, gain: float, side: int) -> Audio:
    """The section of the Audio EQ Cookbook: `side` is 1 for the lows and -1 for the highs."""
    turn, high = 2 * np.pi * hz / RATE, 10 ** (gain / 40)
    cos = side * np.cos(turn)
    slope = np.sqrt(2 * high) * np.sin(turn)
    up, down = high + 1, high - 1
    above = [
        high * (up - down * cos + slope),
        2 * side * high * (down - up * cos),
        high * (up - down * cos - slope),
    ]
    below = [up + down * cos + slope, -2 * side * (down + up * cos), up + down * cos - slope]
    return np.array([[*above, *below]]) / below[0]


def moving(stages: Audio, audio: Audio, hop: int) -> Audio:
    """A filter with sections of its own for each `hop` samples: (hops, sections, 6)."""
    out = silence(audio)
    memory = np.zeros((stages.shape[1], len(audio), 2))
    # Not a power of two, for then every row falls on the same few lines of the cache.
    ringing, many = False, 250
    for first in range(0, len(stages), many):
        here = slice(first * hop, (first + many) * hop)
        piece, turn = audio[:, here], stages[first : first + many]
        if not ringing and not piece.any():
            continue
        if (turn == turn[0]).all():
            out[:, here], memory = signal.sosfilt(turn[0], piece, zi=memory)
        else:
            wave = cut(audio, here.start, here.start + len(turn) * hop)
            wave = wave.reshape(len(audio), -1, hop).transpose(2, 0, 1).astype(np.float64)
            for section, held in zip(turn.transpose(1, 2, 0), memory, strict=True):
                wave = _hops_at_once(section, wave, held)
            out[:, here] = wave.transpose(1, 2, 0).reshape(len(audio), -1)[:, : piece.shape[1]]
        ringing = np.abs(memory).max() > QUIET
        if not ringing:
            memory[:] = 0
    return out


def _hops_at_once(section: Audio, wave: Audio, held: Audio) -> Audio:
    """One section over many hops, each with its own numbers: (samples, channels, hops). A hop has
    to know how the one before ended. So all of them run as if from silence, and beside them what
    is left of a one in each memory; then the ends are chained, and what each hop was owed is added.
    `held` is what the section remembers of each channel, before and after."""
    channels, hops = wave.shape[1:]
    b0, b1, b2, _, a1, a2 = np.repeat(section[:, None], channels + 2, axis=1)
    one, two = np.zeros((channels + 2, hops)), np.zeros((channels + 2, hops))
    one[channels], two[channels + 1] = 1, 1
    out, spare = np.empty((len(wave), channels + 2, hops)), np.empty_like(one)
    fresh = np.concatenate([wave, np.zeros((len(wave), 2, hops))], axis=1)
    # A step for each sample, and no array is made in it: there are millions.
    for heard, said in zip(fresh, out, strict=True):
        np.add(np.multiply(b0, heard, out=said), one, out=said)
        np.add(np.multiply(b1, heard, out=one), two, out=one)
        np.subtract(one, np.multiply(a1, said, out=spare), out=one)
        np.subtract(np.multiply(b2, heard, out=two), np.multiply(a2, said, out=spare), out=two)
    ends = np.stack([one, two]).transpose(1, 0, 2)
    chain = ends[channels:].reshape(4, -1).tolist()
    for channel in range(channels):
        x, y = held[channel].tolist()
        starts = []
        for end_x, end_y, xx, yx, xy, yy in zip(*ends[channel].tolist(), *chain, strict=True):
            starts.append((x, y))
            x, y = end_x + xx * x + xy * y, end_y + yx * x + yy * y
        held[channel] = x, y
        owed = np.array(starts).T
        out[:, channel] += out[:, channels] * owed[0] + out[:, channels + 1] * owed[1]
    return out[:, :channels]


def convolved(audio: Audio, taps: Audio, early: int = 0) -> Audio:
    """The audio through an impulse response, of one channel or two, `early` samples sooner."""
    length = taps.shape[-1]
    span = max(1 << 13, 1 << (4 * length - 1).bit_length())
    step = span - length + 1
    response = fft.rfft(np.atleast_2d(taps).astype(np.float32), span)
    out = silence(audio)
    for here in sounding(audio, size=step):
        wet = fft.irfft(fft.rfft(audio[:, here], span) * response, span)
        start = max(0, here.start - early)
        place = out[:, start : here.start - early + here.stop - here.start + length - 1]
        place += wet[:, start - here.start + early :][:, : place.shape[1]]
    return out


@lru_cache
def _drawing(up: int) -> Audio:
    """What draws `up` samples for each one: a run of HOP and its neighbours times this matrix. The
    low-pass is the one of scipy's resample_poly, and a matrix is five times faster."""
    taps = up * signal.firwin(2 * REACH * up + 1, 1 / up, window=("kaiser", 5.0))
    out = np.zeros((HOP + 2 * REACH, HOP * up), np.float32)
    for column in range(HOP * up):
        for row in range(HOP + 2 * REACH):
            tap = column - (row - 2 * REACH) * up
            if 0 <= tap < len(taps):
                out[row, column] = taps[tap]
    return out


@lru_cache
def _halving() -> Audio:
    """The way back from twice the rate."""
    taps = signal.firwin(4 * REACH + 1, 1 / 2, window=("kaiser", 5.0))
    out = np.zeros((2 * HOP + 4 * REACH, HOP), np.float32)
    for column in range(HOP):
        out[2 * column : 2 * column + len(taps), column] = taps
    return out


def _runs(wave: Audio, size: int, hop: int) -> Audio:
    """Runs of `size` samples, one every `hop`, side by side in memory."""
    count = (len(wave) - size) // hop + 1
    return np.lib.stride_tricks.sliding_window_view(wave, size)[::hop][:count].copy()


def cut(audio: Audio, start: int, stop: int) -> Audio:
    """What there is between two samples, with silence for what lies outside."""
    size = audio.shape[-1]
    if start >= 0 and stop <= size:
        return audio[..., start:stop]
    out = np.zeros((*audio.shape[:-1], stop - start), np.float32)
    inside = audio[..., max(0, start) : max(0, stop)]
    begin = max(0, -start)
    out[..., begin : begin + inside.shape[-1]] = inside
    return out


def drawn(wave: Audio, start: int, count: int, up: int) -> Audio:
    """The wave at `up` times the rate, from one of its samples and for a count of them that is a
    multiple of HOP. A row for each HOP."""
    near = cut(wave, start - REACH, start + count + REACH)
    return _runs(near, HOP + 2 * REACH, HOP) @ _drawing(up)


def bent(audio: Audio, curve: Callable[[Audio], Audio]) -> Audio:
    """A curve that leaves zero where it is, applied at twice the rate so that few of the harmonics
    that it makes fold back."""
    out = silence(audio)
    size = BLOCK // 2

    def work(at: int) -> None:
        if not cut(audio, at - 2 * HOP, at + size + 2 * HOP).any():
            return
        for wave, place in zip(audio, out[:, at : at + size], strict=True):
            hot = curve(drawn(wave, at - 2 * HOP, size + 4 * HOP, 2).reshape(-1))
            hot = hot[4 * HOP - 2 * REACH :]
            runs = _runs(hot, 2 * HOP + 4 * REACH, 2 * HOP)[: size // HOP]
            place[:] = (runs @ _halving()).reshape(-1)[: len(place)]

    shared(work, range(0, audio.shape[1], size))
    return out


def tops(audio: Audio, hop: int) -> Audio:
    """The highest absolute value of each channel in each run of `hop` samples."""
    size = audio.shape[-1]
    out = np.zeros((*audio.shape[:-1], -(-size // hop)), np.float32)
    block = BLOCK // hop * hop
    for here in sounding(audio, size=block):
        level = np.abs(audio[..., here])
        if short := -level.shape[-1] % hop:
            level = np.concatenate([level, np.zeros((*level.shape[:-1], short))], axis=-1)
        level = level.reshape(*level.shape[:-1], -1, hop)
        place = out[..., here.start // hop : -(-here.stop // hop)]
        # Over the rows and not along them: a row is too short for the processor to gain speed.
        np.max(np.moveaxis(level, -1, 0).copy(), axis=0, out=place)
    return out


def peaks_between(audio: Audio) -> Audio:
    """The highest value in each run of HOP / 2 samples, in the wave that a converter draws between
    them, of all the channels together."""
    size, half = audio.shape[1], HOP // 2
    out = np.zeros(-(-size // half), np.float32)

    def work(at: int) -> None:
        if not cut(audio, at - REACH, at + BLOCK + REACH).any():
            return
        place = out[at // half : (at + BLOCK) // half]
        for wave in audio:
            fine = np.abs(drawn(wave, at, BLOCK, 4)).reshape(-1, 4 * half)
            np.maximum(place, fine.T.copy().max(0)[: len(place)], out=place)

    shared(work, range(0, size, BLOCK))
    return out


def turned(audio: Audio, gain: Audio, hop: int) -> Audio:
    """The audio times a gain that is given in the middle of each hop and straight in between."""
    slope = ((np.arange(hop) + 0.5) / hop).astype(np.float32)
    line = np.stack([1 - slope, slope])
    ends = np.concatenate([gain[:1], gain, gain[-1:]]).astype(np.float32)
    out = silence(audio)
    half = hop // 2
    for here in sounding(audio, size=BLOCK // hop * hop):
        # The line between two middles starts half a hop before the block does.
        first, count = here.start // hop, -(-(here.stop - here.start) // hop) + 1
        level = (_runs(ends[first : first + count + 1], 2, 1) @ line).reshape(-1)
        out[:, here] = audio[:, here] * level[half : half + here.stop - here.start]
    return out


def power(audio: Audio) -> float:
    """The mean of the squares."""
    total = sum(float(np.vdot(audio[..., s], audio[..., s])) for s in sounding(audio))
    return total / max(1, audio.size)


def nearly_peak(audio: Audio, share: float = 0.001) -> float:
    """What only that share of the samples goes over: a peak that one stray sample cannot move."""
    above, part = divmod(share * (audio.size - 1), 1)
    wanted = int(above) + 2
    # As many runs as that reach the floor, so at least as many samples do, and no other counts.
    runs = tops(audio, 64).reshape(-1)
    floor = np.partition(runs, -wanted)[-wanted] if len(runs) > wanted else 0
    found = [level[level >= floor] for s in sounding(audio) for level in [np.abs(audio[..., s])]]
    level = np.sort(np.concatenate([*found, np.zeros(wanted, np.float32)]))[-wanted:]
    return float(level[1] + part * (level[0] - level[1]))


def spectra(wave: Audio, size: int, flat: bool = False, around: bool = False) -> Iterator[Audio]:
    """Windows of `size` samples, each half over the last, as spectra: some at a time, a row each.
    `flat` takes out the mean of each window; `around` centres the first on the first sample and
    goes on past the last."""
    window = signal.get_window("hann", size).astype(np.float32)
    half, many = size // 2, max(1, 8 * BLOCK // size)
    count = -(-len(wave) // half) + 1 if around else (len(wave) - size) // half + 1
    for first in range(0, count, many):
        last = min(first + many, count)
        begin = (first - around) * half
        rows = _runs(cut(wave, begin, begin + (last - first + 1) * half), size, half)
        if flat:
            rows -= rows.mean(1, keepdims=True)
        rows *= window
        yield fft.rfft(rows, overwrite_x=True)
