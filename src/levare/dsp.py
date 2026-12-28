"""The arithmetic under the desk: filters, convolution, oversampling, peaks and spectra.

Most of a part is silence, and silence is exact zeros. So everything here goes a block at a time,
of a size that the processor keeps at hand, and leaves a silent block as it was born: what is never
written takes no time and no memory. Audio is in single precision, 150 dB of it, and the memory of
a filter in double. It may be an array or a tape: both are read by slices, and nobody asks for all
of it at once.
"""

from collections.abc import Callable, Iterable, Iterator
from functools import lru_cache
from typing import Any

import numpy as np
import scipy
from numpy.typing import NDArray

from levare.aside import HANDS, aside
from levare.engine import RATE
from levare.tape import BLOCK, Block, Flow, Tape, Window, flowing, gathered, poured, sounds, wound

ENDED = 0.003  # of full scale: a piece whose last hundredth of a second is under it has ended
QUIET = 1e-9  # what is left in a filter when it is as good as silent: -180 dBFS
HOP = 16  # samples that a resampler draws at once
REACH = 10  # samples on each side that it looks at
LONG = 20 * RATE  # samples: what is shorter is done before anybody comes to help

type Audio = NDArray[Any]  # (channels, samples), or the samples of one channel


def silence(like: Audio) -> Audio:
    """The shape of another with nothing in it yet, on a tape if the other is."""
    return Tape(like.shape) if isinstance(like, Tape) else np.zeros(like.shape, np.float32)


def sounding(*parts: Audio, size: int = BLOCK) -> Iterator[slice]:
    """The blocks where there is something to hear in any of the parts."""
    end = parts[0].shape[-1]
    for at in range(0, end, size):
        here = slice(at, min(at + size, end))
        if any(sounds(part, (..., here)) for part in parts):
            yield here


# How the step that a wave starts with goes away, in 5 thousandths of a second.
SETTLES = (np.cos(np.linspace(0, np.pi, RATE // 200, dtype=np.float32)) + 1) / 2


def settled(audio: Any) -> Any:
    """The same audio, that comes out of silence with no step. A bow begins some hundredths of a
    second before its beat, to be there in time, and where the music starts that is cut. A fade
    would blunt a drum, and this does nothing to it: only what was already sounding is let in. What
    is taken away may lean a peak out, and that one is brought back under the ceiling it had."""
    wide = len(SETTLES)
    first = np.array(audio[:, : 2 * wide])
    calm = first.astype(np.float32)
    calm[:, :wide] -= first[:, :1] * SETTLES[: calm.shape[1]]
    had, has = (float(np.abs(some).max(initial=0)) for some in (first, calm))
    if has > had:
        calm *= 1 - (1 - had / has) * np.append(np.ones(wide, np.float32), SETTLES)[: calm.shape[1]]
    audio[:, : 2 * wide] = calm if first.dtype.kind == "f" else np.rint(calm)
    return audio


def let_go(audio: Any) -> Any:
    """The same audio, that ends in silence. A part is played for six seconds after its last note,
    and a harp that nobody damps, or a cathedral, rings for longer: what is left of it then falls
    away in the last three. What had died out by itself is not touched."""
    if np.abs(audio[:, -RATE // 100 :].astype(np.float32)).max(initial=0) < (
        ENDED if audio.dtype.kind == "f" else ENDED * 32768
    ):
        return audio
    last = np.array(audio[:, -3 * RATE :])
    fallen = last * (np.cos(np.linspace(0, np.pi, last.shape[1], dtype=np.float32)) + 1) / 2
    audio[:, -last.shape[1] :] = fallen if last.dtype.kind == "f" else np.rint(fallen)
    return audio


def middle(audio: Audio) -> Audio:
    """Both channels as one."""
    blocks = ((here, None if some is None else some.mean(0)) for here, some in flowing(audio))
    return poured(audio, blocks, audio.shape[1:])


def halves(audio: Audio, share: float = 0.5) -> Audio:
    """What both speakers say, and what tells one from the other. With a `share` of 1, the way
    back."""

    def turn(_: slice, some: Audio) -> Audio:
        return np.stack([some[0] + some[1], some[0] - some[1]]) * np.float32(share)

    return each(audio, turn)


def paired(left: Audio, right: Audio) -> Audio:
    """Two channels as one stereo part."""
    return together(lambda _, *rows: np.stack(rows), left, right, shape=(2, *left.shape))


def together(
    change: Callable[..., Audio], *parts: Audio, shape: tuple[int, ...] | None = None
) -> Audio:
    """What comes of the same block of some parts, where any of them sounds."""

    def work() -> Iterator[Block]:
        for blocks in zip(*map(flowing, parts), strict=True):
            here, rows = blocks[0][0], [some for _, some in blocks]
            there = next((some for some in rows if some is not None), None)
            if there is not None:
                there = change(here, *(np.zeros_like(there) if r is None else r for r in rows))
            yield here, there

    return poured(parts[0], work(), shape)


def shared[Made](audio: Audio, work: Callable[[range], Made], step: int) -> list[Made]:
    """What the work makes of the places of an audio, one every `step` samples. Those of a long tape
    are shared out among some processes, each with a stretch of it: what is done at one place may
    look at the others, and not depend on what was done there."""
    places = range(0, audio.shape[-1], step)
    many = HANDS if isinstance(audio, Tape) and audio.shape[-1] > LONG else 1
    wide = -(-len(places) // many)
    turns = {f"stretch {i + 1}": places[i * wide : (i + 1) * wide] for i in range(many)}
    return [made for _, made in aside(lambda name: work(turns[name]), turns)]


def each(audio: Audio, change: Callable[[slice, Audio], Audio]) -> Audio:
    """The audio with something done to each of its blocks that sound."""
    return together(change, audio)


def filtered(sos: Audio, audio: Audio) -> Audio:
    """Second-order sections, one after another in a single pass."""

    def work() -> Iterator[Block]:
        memory = np.zeros((len(sos), *audio.shape[:-1], 2))
        ringing = False
        for here, some in flowing(audio):
            if some is None and not ringing:
                yield here, None
                continue
            if some is None:
                some = np.zeros((*audio.shape[:-1], here.stop - here.start), np.float32)
            out, memory = scipy.signal.sosfilt(sos, some, zi=memory)
            ringing = np.abs(memory).max() > QUIET
            if not ringing:
                memory[:] = 0
            yield here, out

    return poured(audio, work())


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
    audio, many = wound(audio), 250  # not a power of two: every row would fall on the same lines
    size = audio.shape[1]

    def work() -> Iterator[Block]:
        memory = np.zeros((stages.shape[1], len(audio), 2))
        ringing = False
        for first in range(0, len(stages), many):
            here = slice(first * hop, min((first + many) * hop, size))
            turn = stages[first : first + many]
            if not ringing and not sounds(audio, (..., here)):
                yield here, None
                continue
            if (turn == turn[0]).all():
                out, memory = scipy.signal.sosfilt(turn[0], audio[:, here], zi=memory)
            else:
                wave = cut(audio, here.start, here.start + len(turn) * hop)
                wave = wave.reshape(len(audio), -1, hop).transpose(2, 0, 1).astype(np.float64)
                for section, held in zip(turn.transpose(1, 2, 0), memory, strict=True):
                    wave = _hops_at_once(section, wave, held)
                out = wave.transpose(1, 2, 0).reshape(len(audio), -1)[:, : here.stop - here.start]
            ringing = np.abs(memory).max() > QUIET
            if not ringing:
                memory[:] = 0
            yield here, out

    return poured(audio, work())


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
    length, size = taps.shape[-1], audio.shape[1]
    span = max(1 << 13, 1 << (4 * length - 1).bit_length())
    step = span - length + 1
    response = scipy.fft.rfft(np.atleast_2d(taps).astype(np.float32), span)
    dry: Any = Window(audio) if isinstance(audio, Flow) else audio

    def rings() -> Iterator[Block]:
        """What each stretch leaves, that goes on under the next one."""
        left = np.zeros((audio.shape[0], length - 1), np.float32)
        for at in range(0, size, step):
            here = slice(at, min(at + step, size))
            some = dry[:, here]
            wet = np.zeros((len(left), span), np.float32)
            if some.any():
                wet = scipy.fft.irfft(scipy.fft.rfft(some, span) * response, span)
            wet[:, : length - 1] += left
            left = wet[:, step:]
            stop = here.stop if here.stop < size else size + length - 1
            yield slice(at, stop), wet[:, : stop - at]

    wet: Any = Window(Flow((audio.shape[0], size + length - 1), rings()))

    def work() -> Iterator[Block]:
        for at in range(0, size, BLOCK):
            here = slice(at, min(at + BLOCK, size))
            some = cut(wet, here.start + early, here.stop + early)
            yield here, some if some.any() else None

    return poured(audio, work())


@lru_cache
def _drawing(up: int) -> Audio:
    """What draws `up` samples for each one: a run of HOP and its neighbours times this matrix. The
    low-pass is the one of scipy's resample_poly, and a matrix is five times faster."""
    taps = up * scipy.signal.firwin(2 * REACH * up + 1, 1 / up, window=("kaiser", 5.0))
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
    taps = scipy.signal.firwin(4 * REACH + 1, 1 / 2, window=("kaiser", 5.0))
    out = np.zeros((2 * HOP + 4 * REACH, HOP), np.float32)
    for column in range(HOP):
        out[2 * column : 2 * column + len(taps), column] = taps
    return out


def _runs(wave: Audio, size: int, hop: int) -> Audio:
    """Runs of `size` samples, one every `hop`, side by side in memory."""
    count = (len(wave) - size) // hop + 1
    return np.lib.stride_tricks.sliding_window_view(wave, size)[::hop][:count].copy()


def near(audio: Audio, start: int, stop: int) -> bool:
    """Whether anything sounds between two samples, that may lie outside."""
    here = (..., slice(max(0, start), max(0, stop)))
    # A tape knows by the block, and a curve may not leave a silence as it was.
    return sounds(audio, here) and (not isinstance(audio, Tape) or bool(audio[here].any()))


def traced(places: Iterable[float], levels: Iterable[float]) -> Callable[[Audio], Audio]:
    """Reads the line through some points at any places in order. Numpy copies every point that it
    is given, so it gets the ones around those places: a long piece would pay for all in each block.
    """
    points, worth = np.fromiter(places, float), np.fromiter(levels, float)

    def read(at: Audio) -> Audio:
        first, last = np.searchsorted(points, at[0]), np.searchsorted(points, at[-1], "right")
        some = slice(max(0, int(first) - 1), int(last) + 1)
        return np.interp(at, points[some], worth[some])

    return read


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


def around(audio: Audio, start: int, stop: int) -> Audio:
    """What there is between two samples, and what is needed on each side for it to be `drawn`."""
    return cut(audio, start - REACH, stop + REACH)


def drawn(near: Audio, up: int) -> Audio:
    """A wave at `up` times the rate, but for the REACH samples of each end, that only its
    neighbours need. The rest of them are a multiple of HOP, and there is a row for each HOP."""
    return _runs(near, HOP + 2 * REACH, HOP) @ _drawing(up)


def bent(audio: Audio, curve: Callable[[Audio], Audio]) -> Audio:
    """A curve that leaves zero where it is, applied at twice the rate so that few of the harmonics
    that it makes fold back."""
    audio = wound(audio)
    out = silence(audio)
    size = BLOCK // 2

    def bend(places: range) -> Audio:
        for at in places:
            some = around(audio, at - 2 * HOP, at + size + 2 * HOP)
            if not some[:, REACH:-REACH].any():
                continue
            for i, wave in enumerate(some):
                hot = curve(drawn(wave, 2).reshape(-1))
                hot = hot[4 * HOP - 2 * REACH :]
                runs = _runs(hot, 2 * HOP + 4 * REACH, 2 * HOP)[: size // HOP]
                out[i, at : at + size] = (runs @ _halving()).reshape(-1)[: audio.shape[1] - at]
        return out

    return gathered(shared(audio, bend, size))


def tops(audio: Audio, hop: int) -> Audio:
    """The highest absolute value of each channel in each run of `hop` samples."""
    size = audio.shape[-1]
    out = np.zeros((*audio.shape[:-1], -(-size // hop)), np.float32)
    block = BLOCK // hop * hop
    for here, some in flowing(audio, block):
        if some is None:
            continue
        level = np.abs(some)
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
    half = HOP // 2

    def peaks(places: range) -> Audio:
        out = np.zeros((len(places), BLOCK // half), np.float32)
        for at, place in zip(places, out, strict=True):
            some = around(audio, at, at + BLOCK)
            if some.any():
                for wave in some:
                    fine = np.abs(drawn(wave, 4)).reshape(-1, 4 * half)
                    np.maximum(place, fine.T.copy().max(0), out=place)
        return out.reshape(-1)

    return np.concatenate(shared(audio, peaks, BLOCK))[: -(-audio.shape[1] // half)]


def turned(audio: Audio, gain: Audio, hop: int) -> Audio:
    """The audio times a gain that is given in the middle of each hop and straight in between."""
    slope = ((np.arange(hop) + 0.5) / hop).astype(np.float32)
    line = np.stack([1 - slope, slope])
    ends = np.concatenate([gain[:1], gain, gain[-1:]]).astype(np.float32)
    half = hop // 2

    def work() -> Iterator[Block]:
        for here, some in flowing(audio, BLOCK // hop * hop):
            if some is None:
                yield here, None
                continue
            # The line between two middles starts half a hop before the block does.
            first, count = here.start // hop, -(-(here.stop - here.start) // hop) + 1
            level = (_runs(ends[first : first + count + 1], 2, 1) @ line).reshape(-1)
            yield here, some * level[half : half + here.stop - here.start]

    return poured(audio, work())


def power(audio: Audio) -> float:
    """The mean of the squares."""
    total = sum(float(np.vdot(some, some)) for s in sounding(audio) for some in [audio[..., s]])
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
    """Windows of `size` samples, each half over the last, as spectra: some at a time, a row each,
    of one channel or of each of them. `flat` takes out the mean of each window; `around` centres
    the first on the first sample and goes on past the last."""
    window = scipy.signal.get_window("hann", size).astype(np.float32)
    # Few windows at a time: what the caches do not hold is waited for, and by all who work at once.
    half, many, long = size // 2, max(4, BLOCK // size), wave.shape[-1]
    count = -(-long // half) + 1 if around else (long - size) // half + 1
    seen: Any = Window(wave) if isinstance(wave, Flow) else wave
    for first in range(0, count, many):
        last = min(first + many, count)
        begin = (first - around) * half
        some = cut(seen, begin, begin + (last - first + 1) * half)
        rows = np.lib.stride_tricks.sliding_window_view(some, size, -1)[..., ::half, :]
        if flat:
            rows = rows - rows.mean(-1, keepdims=True)
        yield scipy.fft.rfft(rows * window, overwrite_x=True)
