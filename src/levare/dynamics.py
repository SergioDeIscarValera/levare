"""Dynamics: a compressor and a true-peak limiter, on (channels, samples) at any rate.

Both channels always move together, so that nothing shifts in the stereo picture. The decay of a
detector is a straight line in decibels, which makes it a running maximum and not a loop. The gain
is worked out once every HOP samples: a sixth of a millisecond, faster than any gain should move.
"""

from typing import Any

import numpy as np
from numpy.typing import NDArray
from scipy import ndimage, signal

HOP = 8

type Audio = NDArray[Any]  # (channels, samples), or the samples of one channel


def held(level: Audio, fall: float) -> Audio:
    """The highest of `level` so far, which falls by `fall` each step. Any logarithmic unit."""
    slope = fall * np.arange(len(level))
    return np.maximum.accumulate(level + slope) - slope


def _tops(wave: Audio, size: int) -> Audio:
    """The highest absolute value in each run of `size` samples."""
    return np.maximum.reduceat(np.abs(wave), np.arange(0, len(wave), size))


def _spread(gain: Audio, size: int) -> Audio:
    """A gain for each hop as a gain for each sample."""
    middles = (np.arange(len(gain)) + 0.5) * HOP
    return np.interp(np.arange(size) + 0.5, middles, gain).astype(np.float32)


def compressor(
    audio: Audio, rate: int, threshold: float, ratio: float, attack: float, release: float
) -> Audio:
    """Threshold in dBFS. Attack and release in ms, until the gain has all but arrived: four time
    constants for the attack, which lets the front of a drum through, and six for the release."""
    steps = rate / HOP
    level = np.max([_tops(channel, HOP) for channel in audio], axis=0).astype(np.float64)
    level = np.exp(held(np.log(level + 1e-9), 6000 / (steps * release)))
    keep = np.exp(-4000 / (steps * attack))
    level = signal.lfilter([1 - keep], [1, -keep], level)
    over = np.maximum(level / 10 ** (threshold / 20), 1)
    return audio * _spread(over ** (1 / ratio - 1), audio.shape[1])


def true_peak(audio: Audio, size: int = 1) -> Audio:
    """The peak of each `size` samples in the wave that a converter draws between the samples."""
    return np.max(
        [_tops(signal.resample_poly(c.astype(np.float32), 4, 1), 4 * size) for c in audio], axis=0
    )


def limiter(
    audio: Audio, rate: int, ceiling: float, look: float = 2.0, release: float = 80.0
) -> Audio:
    """Nothing over `ceiling` dBTP. It turns down `look` ms before a peak, and `release` is the
    time in ms that it takes to give 10 dB back."""
    need = 20 * np.log10(true_peak(audio, HOP).astype(np.float64) + 1e-9) - ceiling
    reach = max(1, round(look / 1000 * rate / HOP))
    # The widest need inside the window, averaged over a narrower one, always covers its own peak,
    # also between two hops.
    need = ndimage.maximum_filter1d(np.maximum(need, 0), 2 * reach + 3)
    need = np.maximum(held(need, 10_000 * HOP / (release * rate)), 0)
    bell = np.hanning(2 * reach + 3)[1:-1]
    need = np.convolve(np.pad(need, reach, "edge"), bell / bell.sum(), "valid")
    return audio * _spread(10 ** (-need / 20), audio.shape[1])
