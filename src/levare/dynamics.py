"""Dynamics: a compressor and a true-peak limiter, on (channels, samples) at any rate.

Both channels always move together, so that nothing shifts in the stereo picture. The decay of a
detector is a straight line in decibels, which makes it a running maximum and not a loop.
"""

import numpy as np
from scipy import ndimage, signal


def held(level: np.ndarray, fall: float) -> np.ndarray:
    """The highest of `level` so far, which falls by `fall` each sample. Any logarithmic unit."""
    slope = fall * np.arange(len(level))
    return np.maximum.accumulate(level + slope) - slope


def compressor(audio, rate, threshold: float, ratio: float, attack: float, release: float):
    """Threshold in dBFS. Attack and release in ms, until the gain has all but arrived: four time
    constants for the attack, which lets the front of a drum through, and six for the release."""
    level = np.log(np.abs(audio).max(0).astype(np.float64) + 1e-9)
    level = np.exp(held(level, 6000 / (rate * release)))
    keep = np.exp(-4000 / (rate * attack))
    level = signal.lfilter([1 - keep], [1, -keep], level)
    over = np.maximum(level / 10 ** (threshold / 20), 1)
    return audio * over ** (1 / ratio - 1)


def true_peak(audio: np.ndarray) -> np.ndarray:
    """The peak at each sample of the wave that a converter draws between the samples."""
    size = audio.shape[1]
    peak = np.zeros(size, np.float32)
    for channel in audio.astype(np.float32):
        between = np.abs(signal.resample_poly(channel, 4, 1)).reshape(size, 4).max(1)
        peak = np.maximum(peak, between)
    return peak


def limiter(audio, rate, ceiling: float, look: float = 2.0, release: float = 80.0):
    """Nothing over `ceiling` dBTP. It turns down `look` ms before a peak, and `release` is the
    time in ms that it takes to give 10 dB back."""
    over = 20 * np.log10(true_peak(audio) + 1e-9) - ceiling
    reach = max(1, round(look / 1000 * rate))
    window = 2 * reach + 1
    # The widest need inside the window, averaged over the window, always covers its own peak.
    need = ndimage.maximum_filter1d(np.maximum(over, 0).astype(np.float64), window)
    need = held(need, 10_000 / (release * rate))
    need = np.maximum(need, 0)
    bell = np.hanning(window + 2)[1:-1]
    need = signal.oaconvolve(np.pad(need, reach, "edge"), bell / bell.sum(), "valid")
    return audio * 10 ** (-np.maximum(need, 0) / 20)
