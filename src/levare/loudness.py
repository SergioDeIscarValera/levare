"""How loud a thing is to a person, in LUFS: ITU-R BS.1770 and EBU R 128."""

import numpy as np
import scipy

from levare.dsp import Audio, cut, near, shelf
from levare.engine import RATE
from levare.tape import wound

STEP = RATE // 10  # a gate looks at four of these at a time
ROUND = 40 * STEP
BREATH = 30  # tenths of a second: some beats of any tempo
# How much a song moves, in dB: what each tenth of a thousand of the Free Music Archive stays under.
MOVES = (0.2, 2.4, 3.4, 4.3, 5.1, 6.0, 7.0, 8.5, 10.6, 14.1, 30.0)


def _weighting() -> Audio:
    """The head, which favours the highs, and the ear, which barely hears the lowest."""
    turn = 2 * np.pi * 38 / RATE
    cos, wide = np.cos(turn), np.sin(turn)
    above, below = [(1 + cos) / 2, -(1 + cos), (1 + cos) / 2], [1 + wide, -2 * cos, 1 - wide]
    return np.concatenate([shelf(1500, 4, -1), np.array([[*above, *below]]) / below[0]])


WEIGHTING = _weighting()


def energies(audio: Audio) -> Audio:
    """What each tenth of a second carries, the channels together: all that loudness is made of."""
    audio = wound(audio)
    out = np.zeros(-(-audio.shape[1] // STEP))

    for at in range(0, audio.shape[1], ROUND):
        # A tenth of a second before it is all that the filter remembers, to -300 dB.
        end = min(at + ROUND, len(out) * STEP)
        if not near(audio, at - STEP, end):
            continue
        heard = scipy.signal.sosfilt(WEIGHTING, cut(audio, at - STEP, end))[:, STEP:]
        steps = heard.reshape(len(audio), -1, STEP)
        out[at // STEP :][: steps.shape[1]] = np.einsum("cst,cst->s", steps, steps)
    return out / STEP


def gated(steps: Audio) -> float:
    """LUFS over some tenths of a second, without the silences: what is 10 under the rest is out."""
    if len(steps) < 4:
        return -np.inf
    blocks = np.convolve(steps, np.ones(4) / 4, "valid")
    blocks = blocks[blocks >= 10 ** ((-70 + 0.691) / 10)]
    if len(blocks):
        blocks = blocks[blocks > blocks.mean() / 10]
    return float(10 * np.log10(blocks.mean()) - 0.691) if len(blocks) else -np.inf


def loudness(audio: Audio) -> float:
    """LUFS of what sounds: the gate leaves the silences out."""
    if audio.shape[1] < RATE:
        return -np.inf
    # A last step that is mostly missing does not count, as the norm rounds it.
    return gated(energies(audio)[: round(audio.shape[1] / STEP)])


def moves(audio: Audio) -> float:
    """How far the loudest tenth of three seconds stands over the quietest one, in dB, whatever the
    song does from one minute to the next: what is left between the strokes for them to be heard."""
    steps = 10 * np.log10(energies(audio) + 1e-12)
    if len(steps) < BREATH:
        return 0.0
    looks = np.lib.stride_tricks.sliding_window_view(steps, BREATH)[::5]
    looks = looks[looks.max(1) > steps.max() - 20]
    low, high = np.quantile(looks, (0.1, 0.9), axis=1)
    return float(np.median(high - low))


def moved(much: float) -> float:
    """Out of a hundred songs, how many move less than so many dB."""
    return float(np.interp(much, MOVES, np.linspace(0, 100, len(MOVES))))
