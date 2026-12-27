"""What comes back in a recording: the bar, or the two or four, that a beat goes round, and what is
struck in each sixteenth of them. What does not come back, as somebody who raps over it, is left
out: each place says the middle one of all the times that it was heard.

What a kick, a snare or a hat looks like in the middle of a mix was not written by hand:
`tools/learn/beats.py` learnt it from beats whose every stroke is known."""

import itertools
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np

from levare.dsp import Audio, cut
from levare.engine import RATE

type Table = Any

DATA = Path(__file__).parent / "data" / "strokes.npz"
EDGES = (30, 60, 130, 300, 700, 1200, 2200, 4000, 7000, 10000, 15000)  # hertz
SIZES = (1024, 2048)  # samples of a look: a short one tells when, and a long one what is low
STRUCK = {"kick": (0, 1), "snare": (5, 6), "hats": (8, 9)}  # the bands where each is loudest
HOP = 240  # samples between two looks: five thousandths of a second
NEAR = 1 << 16  # samples that are looked at together, so that they stay close to the processor
LOOPS = (1, 2, 4)  # bars
AGAIN = 0.4  # how much a loop has to be like itself to be told
WORTH = 0.06  # what a loop twice as long has to add to be the one
DEEP = 40.0  # dB under the loudest, from where nothing counts
STEP = 3.0  # dB in each digit
LOWS = slice(0, 2)  # the bands of a bass and of a kick
FALL = 2.0  # dB in each digit of what is held
LIKELY = -0.5  # the logit from where a stroke is told: it finds more, and errs little more
WEAK = 0.4  # of a strong sixteenth, for a weak one to have been struck
LOOSE = 0.04  # beats: when half of them are further apart than this, it is no swing
ENOUGH = 0.2  # of the weak ones have to be, for a swing to be told


@dataclass
class Look:
    """How loud each band is at each moment, in decibels under its own loudest, and how loud that
    is under the loudest band: with the short window first and then with the long one."""

    level: Table  # (bands, looks)
    tops: Table  # (bands,)


@dataclass
class Loop:
    bars: int
    alike: float  # from 0 to 1, how much each time is like the others
    late: float  # where the second sixteenth of each pair falls: 0.5 when nothing swings
    strokes: dict[str, list[int]]  # a digit for each sixteenth, 9 the loudest; none, no drums
    fills: dict[str, list[int]]  # how much there is in each sixteenth, struck or held, as digits
    bass: tuple[str, ...] = ()  # the lowest note in each beat

    def told(self, meter: int = 4) -> list[str]:
        swings = (
            f", its sixteenths swing {self.late / (1 - self.late):.1f}" if self.late != 0.5 else ""
        )
        every = "every bar" if self.bars == 1 else f"every {self.bars} bars"
        bare = "" if self.strokes else ", with no drums"
        out = [f"  beat    comes back {every}{swings}{bare}"]
        for name, row in [*self.strokes.items(), *self.fills.items()]:
            marks = [str(digit) if digit or name in self.fills else "." for digit in row]
            beats = ["".join(four) for four in itertools.batched(marks, 4)]
            bars = [" ".join(bar) for bar in itertools.batched(beats, meter)]
            out.append(f"  {name:7} {' | '.join(bars)}")
        if self.bass:
            bars = [
                " ".join(f"{name:4}" for name in bar) for bar in itertools.batched(self.bass, meter)
            ]
            out.append(f"  bass    {' | '.join(bars)}".rstrip())
        return out


@lru_cache(maxsize=1)
def known() -> Table:
    with np.load(DATA) as kept:
        return kept["weights"].astype(float)


def levels(audio: Audio) -> Look:
    many = audio.shape[1] // HOP
    out = np.empty((len(SIZES), len(EDGES) - 1, many), np.float32)
    for size, rows in zip(SIZES, out, strict=True):
        window, freqs = np.hanning(size).astype(np.float32), np.fft.rfftfreq(size, 1 / RATE)
        edges = np.searchsorted(freqs, np.array(EDGES) - freqs[1] / 2)
        few = NEAR // size
        for at in range(0, many, few):
            last = min(at + few, many)
            mono = cut(audio, at * HOP - size // 2, (last - 1) * HOP + size // 2).mean(0)
            runs = np.lib.stride_tricks.sliding_window_view(mono, size)[::HOP]
            power = np.abs(np.fft.rfft(runs * window, axis=1)[:, : edges[-1]]) ** 2
            for row, (low, high) in zip(rows, itertools.pairwise(edges), strict=True):
                row[at:last] = power[:, low:high].sum(1)
    out = 10 * np.log10(out + 1e-9)
    tops = np.quantile(out, 0.998, axis=2, keepdims=True)
    # What moves under there is the noise of a silence, and nobody strikes it.
    level = np.maximum(out - tops, -DEEP).reshape(-1, many)
    return Look(level, (tops - tops.max(1, keepdims=True)).reshape(-1))


def places(beats: Table, bars: int, meter: int, late: float) -> Table:
    """When each sixteenth of each bar falls, in seconds: (bars, sixteenths)."""
    parts = np.array([0, late / 2, 0.5, 0.5 + late / 2])
    ends = np.r_[beats, beats[-1] + np.median(np.diff(beats))]
    starts, long = ends[: bars * meter], np.diff(ends)[: bars * meter]
    return (starts[:, None] + long[:, None] * parts).reshape(bars, -1)


def rises(look: Look, at: Table, beat: float) -> tuple[Table, Table]:
    """Near each moment, how far each band rises and how loud it is then: (bands, *moments)."""
    each, level = RATE / HOP, look.level
    reach = np.arange(-max(1, round(beat / 12 * each)), max(1, round(beat / 12 * each)) + 1)
    here = np.clip((np.ravel(at) * each).astype(int)[:, None] + reach, 0, level.shape[1] - 1)
    up = level[:, here] - level[:, np.maximum(here - 10, 0)]
    best = up.argmax(2)[..., None]
    shape = (len(level), *np.shape(at))
    loud = np.take_along_axis(level[:, here], best, 2)
    return np.take_along_axis(up, best, 2).reshape(shape), loud.reshape(shape)


def usual(each: Table, bars: int) -> Table:
    """The middle one of all the times that a loop of so many bars is heard: from (bands, bars,
    sixteenths) to (bands, sixteenths of the loop)."""
    whole = each.shape[1] // bars * bars
    turns = each[:, :whole].reshape(len(each), -1, bars, each.shape[2])
    return np.median(turns, 1).reshape(len(each), -1)


def signs(look: Look, at: Table, beat: float, bars: int) -> Table:
    """What tells who is struck in each sixteenth of a loop of so many bars: (sixteenths, signs)."""
    up, loud = (usual(each, bars) for each in rises(look, at, beat))
    up, loud = np.clip(up, 0, 30) / 15, np.clip(loud, -DEEP, 0) / DEEP + 1
    # And against the loudest of the loop: the same stroke is another in another mix.
    under = [each - each.max(1, keepdims=True) for each in (up, loud)]
    # A piano alone has little up there: it is what tells it from a kit.
    tops = np.repeat(np.clip(look.tops, -80, 0)[:, None] / 40, up.shape[1], 1)
    return np.concatenate([up, loud, *under, tops, np.ones((1, up.shape[1]))]).T


def loop(look: Look, beats: Table, meter: int, notes: Table | None = None) -> Loop | None:
    """The loop of some whole bars, whose beats are these, or nothing when none comes back. With
    the `notes` that sound in each beat, it is as long as their turn."""
    bars = len(beats) // meter
    if bars < 2:
        return None
    beat = float(np.median(np.diff(beats)))
    late = swung(look, beats, bars, meter)
    at = places(beats, bars, meter, late)
    many, alike = _comes_back(rises(look, at, beat), bars, notes)
    if alike < AGAIN:
        return None
    chance = signs(look, at, beat, many) @ known()
    loud = usual(rises(look, at, beat)[1], many)
    rows = {}
    for (kind, bands), score in zip(STRUCK.items(), chance.T, strict=True):
        high = loud[list(bands)].max(0)
        there = score > LIKELY
        under = (high - high[there].max(initial=-np.inf)) / STEP
        rows[kind] = np.where(there, np.clip(np.round(9 + under), 1, 9), 0).astype(int).tolist()
    # A piano that is struck now and then like a kick is no kit.
    if sum(map(bool, rows["snare"] + rows["hats"])) < 2 * many:
        rows = {}
    return Loop(many, alike, late, rows, _fills(look, at, beat, many))


def _fills(look: Look, at: Table, beat: float, bars: int) -> dict[str, list[int]]:
    """How much sounds in each sixteenth of a loop, under 130 hertz and over it: where a bass
    is quiet and where all of them are, that is what makes a stroke be heard."""
    half = len(look.level) // 2  # the long window: a low note is nothing in a short one
    power = 10 ** ((look.level[half:] + look.tops[half:, None]) / 10)
    long, each = max(1, round(beat / 4 * RATE / HOP)), (at * RATE / HOP).astype(int)
    here = np.clip(each[..., None] + np.arange(long), 0, power.shape[1] - 1)
    out = {}
    for name, bands in (("low", LOWS), ("others", slice(LOWS.stop, None))):
        much = 10 * np.log10(power[bands][:, here].sum(0).mean(-1) + 1e-9)
        row = usual(much[None], bars)[0]
        out[name] = np.clip(np.round(9 + (row - row.max()) / FALL), 0, 9).astype(int).tolist()
    return out


def _comes_back(
    heard: tuple[Table, Table], bars: int, notes: Table | None = None
) -> tuple[int, float]:
    """How many bars it takes to come back, and how much each time is like the one before."""
    up, loud = heard
    flat = np.where(up > 4, np.clip(loud, -DEEP, 0) + DEEP, 0)  # bands, bars, sixteenths
    flat = flat - flat.mean((1, 2), keepdims=True)
    size = np.linalg.norm(flat, axis=2) + 1e-9
    like = np.einsum("bis,bjs->bij", flat, flat) / size[:, :, None] / size[:, None]
    # Whoever sings over it hides some of the bands, and the beat is in the others.
    fits = {
        many: float(np.sort([np.diagonal(row, many).mean() for row in like])[-8:].mean())
        for many in LOOPS
        if 2 * many <= bars
    }
    sung = dict.fromkeys(fits, 0.0)
    if notes is not None:
        each = notes[: len(notes) // bars * bars].reshape(bars, -1)
        each = each / (np.linalg.norm(each, axis=1, keepdims=True) + 1e-9)
        sung = {many: float((each[many:] * each[:-many]).sum(1).mean()) for many in fits}
    best = 1
    for many in fits:
        if fits[many] + sung[many] > fits[best] + sung[best] + WORTH:
            best = many
    return best, fits[best]


def swung(look: Look, beats: Table, bars: int, meter: int) -> float:
    """Where the second sixteenth of each pair falls: how much later than its place it is struck,
    against how much later the strong ones are."""
    each, beat = RATE / HOP, float(np.median(np.diff(beats)))
    lag = 6
    up = np.clip(look.level[:, lag:] - look.level[:, :-lag], 0, 20).sum(0)
    grid = places(beats, bars, meter, 0.5)
    reach = np.arange(-round(0.05 * beat * each), round(0.14 * beat * each) + 1)

    turn = 2 if bars >= 6 else 1  # what comes every two bars is heard, and what never does is not

    def when(at: Table) -> tuple[Table, Table]:
        """How far from each place its stroke is, and how strong."""
        here = (at[: bars // turn * turn] * each).astype(int)[..., None] + reach
        much = up[np.clip(here, 0, len(up) - 1)].reshape(-1, turn * at.shape[1], len(reach))
        much = np.median(much, 0)
        top = much.argmax(1)[:, None]
        # It rises for as long as the look at it: its place is the middle of that.
        weight = np.maximum(much - 0.6 * much.max(1, keepdims=True), 0) * (
            np.abs(np.arange(len(reach)) - top) <= lag
        )
        return (weight @ reach) / (weight.sum(1) + 1e-9), much.max(1)

    (strong, loud), (weak, soft) = when(grid[:, ::2]), when(grid[:, 1::2])
    there = soft > WEAK * np.median(loud)
    if there.mean() < ENOUGH:
        return 0.5
    low, high = np.quantile(weak[there], (0.25, 0.75)) / each / beat
    if high - low > LOOSE:
        return 0.5
    late = 0.5 + float(np.median(weak[there]) - np.median(strong)) / each / beat * 2
    return round(late, 2) if 0.53 < late < 0.76 else 0.5
