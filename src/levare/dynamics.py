"""Dynamics: a compressor and a true-peak limiter, on (channels, samples) at any rate.

Both channels always move together, so that nothing shifts in the stereo picture. The decay of a
detector is a straight line in decibels, which makes it a running maximum and not a loop. The gain
is worked out once every HOP samples: a sixth of a millisecond, faster than any gain should move.
"""

import numpy as np
from scipy import ndimage, signal

from levare.dsp import Audio, cut, peaks_between, tops, turned
from levare.tape import wound

HOP = 8


def held(level: Audio, fall: float) -> Audio:
    """The highest of `level` so far, which falls by `fall` each step. Any logarithmic unit."""
    slope = fall * np.arange(len(level))
    return np.maximum.accumulate(level + slope) - slope


def compressor(
    audio: Audio, rate: int, threshold: float, ratio: float, attack: float, release: float
) -> Audio:
    """Threshold in dBFS. Attack and release in ms, until the gain has all but arrived: four time
    constants for the attack, which lets the front of a drum through, and six for the release."""
    audio, steps = wound(audio), rate / HOP
    level = tops(audio, HOP).max(0).astype(np.float64)
    level = np.exp(held(np.log(level + 1e-9), 6000 / (steps * release)))
    keep = np.exp(-4000 / (steps * attack))
    level = signal.lfilter([1 - keep], [1, -keep], level)
    over = np.maximum(level / 10 ** (threshold / 20), 1)
    return turned(audio, over ** (1 / ratio - 1), HOP)


def limiter(
    audio: Audio,
    rate: int,
    ceiling: float,
    look: float = 2.0,
    release: float = 80.0,
    heard: Audio | None = None,
) -> Audio:
    """Nothing over `ceiling` dBTP. It turns down `look` ms before a peak, and `release` is the
    time in ms that it takes to give 10 dB back. The peaks may be those of `heard`, what a codec
    made of that audio."""
    audio = wound(audio)
    peaks = peaks_between(audio if heard is None else cut(heard, 0, audio.shape[1]))
    need = 20 * np.log10(peaks.astype(np.float64) + 1e-9) - ceiling
    reach = max(1, round(look / 1000 * rate / HOP))
    # The widest need inside the window, averaged over a narrower one, always covers its own peak,
    # also between two hops.
    need = ndimage.maximum_filter1d(np.maximum(need, 0), 2 * reach + 3)
    need = np.maximum(held(need, 10_000 * HOP / (release * rate)), 0)
    bell = np.hanning(2 * reach + 3)[1:-1]
    need = np.convolve(np.pad(need, reach, "edge"), bell / bell.sum(), "valid")
    return turned(audio, 10 ** (-need / 20), HOP)
