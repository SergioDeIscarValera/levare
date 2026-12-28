"""How loud a thing is to a person, in LUFS: ITU-R BS.1770 and EBU R 128."""

import numpy as np
import scipy

from levare.dsp import Audio, cut, near, shared, shelf
from levare.engine import RATE
from levare.tape import wound

STEP = RATE // 10  # a gate looks at four of these at a time
ROUND = 40 * STEP
FEW = 8 * STEP  # that go through at once: what the processor keeps at hand
BREATH = 30  # tenths of a second: some beats of any tempo
# How much a song moves, in dB: what each tenth of a thousand of the Free Music Archive stays under.
MOVES = (0.2, 2.4, 3.4, 4.3, 5.1, 6.0, 7.0, 8.5, 10.6, 14.1, 30.0)
# And the seconds that it takes them to leave, of the ends of 520 songs of free labels.
LEAVES = (0.0, 0.3, 0.8, 1.7, 2.5, 3.7, 5.6, 7.6, 9.8, 13.4, 26.6)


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
    many = -(-audio.shape[1] // STEP)

    def weigh(places: range) -> Audio:
        out = np.zeros((len(places), ROUND // STEP))
        for at, tenths in zip(places, out, strict=True):
            # A tenth of a second before it is all that the filter remembers, to -300 dB.
            end = min(at + ROUND, many * STEP)
            if not near(audio, at - STEP, end):
                continue
            memory = np.zeros((len(WEIGHTING), len(audio), 2))
            for start in range(at - STEP, end, FEW):
                some = cut(audio, start, min(start + FEW, end))
                heard, memory = scipy.signal.sosfilt(WEIGHTING, some, zi=memory)
                steps = heard.reshape(len(audio), -1, STEP)[:, start < at :]
                place = tenths[(max(start, at) - at) // STEP :][: steps.shape[1]]
                place[:] = sum(np.einsum("st,st->s", one, one) for one in steps)
        return out.reshape(-1)

    return np.concatenate(shared(audio, weigh, ROUND))[:many] / STEP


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
    """LUFS of what sounds: the gate leaves the silences out. Under four tenths of a second there is
    no saying."""
    # A last step that is mostly missing does not count, as the norm rounds it.
    return gated(energies(audio)[: round(audio.shape[1] / STEP)])


def moves(audio: Audio) -> float:
    """How far the loudest tenth of three seconds stands over the quietest one, in dB, whatever the
    song does from one minute to the next: what is left between the strokes for them to be heard."""
    return stirred(energies(audio), BREATH)


def stirred(energy: Audio, many: int) -> float:
    """The same, of what a piece carries in each of so many steps for three seconds."""
    steps = 10 * np.log10(energy + 1e-12)
    if len(steps) < many:
        return 0.0
    looks = np.lib.stride_tricks.sliding_window_view(steps, many)[:: many // 6]
    looks = looks[looks.max(1) > steps.max() - 20]
    low, high = np.quantile(looks, (0.1, 0.9), axis=1)
    return float(np.median(high - low))


def moved(much: float, tenths: tuple[float, ...] = MOVES) -> float:
    """Out of a hundred songs, how many move less than so many dB."""
    return float(np.interp(much, tenths, np.linspace(0, 100, len(tenths))))


def leaves(audio: Audio) -> float:
    """The seconds that a piece takes to leave: from the last moment that is as loud as its last
    half minute, 3 dB less at most, to the last one that is not 30 dB under it."""
    steps = np.convolve(energies(audio[:, -48 * RATE :]), np.full(4, 0.25), "valid")
    loud = 10 * np.log10(steps + 1e-12)
    end = int(np.flatnonzero(loud > loud.max() - 50)[-1])
    before = steps[max(0, end - 400) : max(end - 80, end // 2 + 1)]
    full = 10 * np.log10(before[before >= before.max() / 1000].mean() + 1e-12)
    last, gone = (np.flatnonzero(loud >= full - under) for under in (3, 30))
    return float(gone[-1] - last[-1]) / 10 if len(last) else 0.0


def left(seconds: float) -> float:
    """Out of a hundred songs, how many leave in less time."""
    return float(np.interp(seconds, LEAVES, np.linspace(0, 100, len(LEAVES))))
