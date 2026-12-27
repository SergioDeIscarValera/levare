"""Writes down every note of a recording, chords and all: what a guitar, a piano or a bass plays.

The network that tells the notes is Basic Pitch, that Rachel Bittner and others at Spotify taught
with thousands of recordings of all sorts. It is tiny, seventeen thousand numbers, so it lives here
and nobody has to bring it; what is here only does its sums. It looks at the sound in thirds of a
semitone, puts the overtones of each pitch side by side, and says for each key of a piano, in each
hundredth of a second, how likely it is that it sounds and that it begins to.

It hears best who plays alone, so `apart` goes first with a whole band.
"""

from functools import cache
from itertools import pairwise
from pathlib import Path
from typing import Any, NamedTuple

import numpy as np
import scipy

from levare.aside import Task, alone, tasks
from levare.dsp import Audio, cut
from levare.engine import RATE
from levare.kept import kept

type Table = Any

DATA = Path(__file__).parent / "data" / "notes.npz"
TAUGHT = 22_050  # samples in a second of what it was taught with, looked at every 256
HOP = round(256 * RATE / TAUGHT)
LOWEST = 27.5  # Hz: A0, the first key of a piano, which are 88
FIRST, KEYS = 21, 88
FINE = 3  # parts of each semitone
ROUND = 12 * FINE  # of an octave
SEEN = 309  # of those, up to 10 kHz
TURNS = 1 / (2 ** (1 / ROUND) - 1)  # of each frequency, that a look at it takes
OVERTONES = (0.5, 1, 2, 3, 4, 5, 6, 7)
AT_ONCE = 24  # looks that a layer goes over, so that they stay close to the processor
PIECE, EDGE = 172, 15  # looks at once, two seconds as it was taught, and what it hears badly
FAINT = 0.2  # how likely it has to be that a note begins to look closer at it
REAL = 0.35  # and that it was played, once looked at, to be written
HOLDS = 0.3  # and that it still sounds
GAP = 11  # looks that it may be lost for and be the same
SHORTEST = 5  # looks
NEAR = 3  # looks between two that begin together
UNDER = (12, 19, 24, 28, 31)  # semitones from an overtone to the note that it rings with
DEEP = 80.0  # dB from the loudest to nothing
PAST, WIDE = 12, 36  # looks and keys around the edge, with nothing in them


class Played(NamedTuple):
    """One note, in seconds."""

    begins: float
    ends: float
    pitch: int
    hard: int  # how hard it was played, as a velocity


@cache
def _known() -> dict[str, Table]:
    with np.load(DATA) as kept:
        return {name: kept[name].astype(np.float32) for name in kept.files}


def looks(mono: Audio) -> Table:
    """(looks, thirds of a semitone): the power of each, one octave at a time from the top. For
    each one down half of the samples are enough."""
    many = -(-len(mono) // HOP)
    octaves = -(-SEEN // ROUND)
    size = scipy.fft.next_fast_len(-(-len(mono) >> octaves) + 8, real=True) << octaves
    whole = scipy.fft.rfft(mono, size)
    hertz = LOWEST * 2 ** (np.arange(SEEN) / ROUND)
    out = np.empty((many, SEEN), np.float32)
    for down in range(octaves):
        some = slice(max(0, SEEN - ROUND * (down + 1)), SEEN - ROUND * down)
        rate = RATE / 2**down
        less = size >> down
        wave = scipy.fft.irfft(whole[: less // 2 + 1], less)
        wave /= 2**down
        longs = np.ceil(TURNS * rate / hertz[some]).astype(int)
        wide = int(longs.max()) + 2
        table = np.zeros((len(longs), wide), np.complex64)
        for row, long, hz in zip(table, longs, hertz[some], strict=True):
            window = scipy.signal.get_window("hann", long)
            turns = hz / rate * (np.arange(long) - long // 2)
            row[wide // 2 - long // 2 :][:long] = window / window.sum() * np.exp(2j * np.pi * turns)
        at = np.round(np.arange(many) * HOP / 2**down).astype(int)
        padded = np.pad(wave, (wide // 2, wide)).astype(np.float32, copy=False)
        del wave  # they are long, and one is enough
        runs = np.lib.stride_tricks.sliding_window_view(padded, wide)
        for first in range(0, many, 512):
            these = runs[at[first : first + 512]]
            power = (these @ table.real.T) ** 2 + (these @ table.imag.T) ** 2
            out[first : first + 512, some] = power
    return out * np.ceil(TURNS * TAUGHT / hertz).astype(np.float32)


def _through(x: Table, name: str, step: int = 1) -> Table:
    """One layer: each cell of (channels, looks, thirds) with what is around it. The sums go row by
    row of the kernel, always in the same order, so that not even the last bit of them moves."""
    kernel, bias = _known()[name], _known()[f"{name}_bias"]
    many, own, tall, wide = kernel.shape
    looks, thirds = x.shape[1:]
    cells = -(-thirds // step)
    before = ((cells - 1) * step + wide - thirds) // 2
    padded = np.pad(x, ((0, 0), (tall // 2, tall // 2), (before, wide)))
    seen = np.empty((AT_ONCE + tall - 1, cells, own, wide), np.float32)
    out = np.zeros((looks, cells, many), np.float32)
    for at in range(0, looks, AT_ONCE):
        there = out[at : at + AT_ONCE]
        here = padded[:, at : at + len(there) + tall - 1].transpose(1, 2, 0)
        for j in range(wide):
            seen[: len(here), :, :, j] = here[:, j::step][:, :cells]
        for row in range(tall):
            some = seen[row : row + len(there)].reshape(len(there), cells, -1)
            there += some @ kernel[:, :, row].reshape(many, -1).T
    out += bias
    return out.transpose(2, 0, 1)


def _far(x: Table, name: str) -> Table:
    """The same for a layer that looks at more than an octave: by its spectrum, that is less."""
    kernel, bias = _known()[name], _known()[f"{name}_bias"]
    many, _, tall, wide = kernel.shape
    looks, thirds = x.shape[1:]
    size = scipy.fft.next_fast_len(thirds + wide, real=True)
    table = np.conj(scipy.fft.rfft(kernel, size)).transpose(3, 2, 1, 0)
    padded = np.pad(x, ((0, 0), (tall // 2, tall // 2), (0, 0)))
    out = np.empty((many, looks, thirds), np.float32)
    for at in range(0, looks, AT_ONCE):
        last = min(AT_ONCE, looks - at)
        seen = scipy.fft.rfft(padded[:, at : at + last + tall - 1], size).transpose(2, 1, 0)
        cells = np.zeros((size // 2 + 1, last, many), np.complex64)
        for row in range(tall):
            cells += seen[:, row : row + last] @ table[:, row]
        made = scipy.fft.irfft(cells.transpose(2, 1, 0), size)
        out[:, at : at + last] = np.roll(made, wide // 2, -1)[:, :, :thirds]
    return out + bias[:, None, None]


def _sure(x: Table) -> Table:
    return 1 / (1 + np.exp(-x))


def _told(power: Table) -> tuple[Table, Table]:
    """How likely it is that each key sounds, and that it begins to, in (looks, thirds)."""
    known = _known()
    level = 10 * np.log10(power + 1e-10)
    level -= level.min()
    level = level / max(level.max(), 1e-9) * known["even_mul"] + known["even_add"]
    shifts = [round(ROUND * np.log2(times)) for times in OVERTONES]
    padded = np.pad(level, ((0, 0), (-min(shifts), max(shifts))))
    each = [padded[:, shift - min(shifts) :][:, : KEYS * FINE] for shift in shifts]
    stacked = np.stack(each).astype(np.float32)
    pitched = _sure(_through(np.maximum(_far(stacked, "pitch_in"), 0), "pitch_out"))
    held = _sure(_through(np.maximum(_through(pitched, "holds_in", FINE), 0), "holds_out"))
    risen = np.maximum(_through(stacked, "begins_in", FINE), 0)
    return held[0], _sure(_through(np.concatenate([held, risen]), "begins_out"))[0]


def heard(power: Table) -> tuple[Table, Table]:
    """(looks, keys) twice, of what `looks` made of a recording: what sounds and what begins."""
    inner = PIECE - 2 * EDGE
    padded = np.pad(power, ((EDGE, PIECE), (0, 0)))
    told = [_told(padded[at : at + PIECE]) for at in range(0, len(power), inner)]
    held, begun = (
        np.concatenate([one[EDGE:-EDGE] for one in some]) for some in zip(*told, strict=True)
    )
    return held[: len(power)], begun[: len(power)]


# Which of them were played.


def candidates(begun: Table) -> Table:
    """(notes, 2): the look and the key where each may begin."""
    top = scipy.ndimage.maximum_filter1d(begun, 2 * NEAR + 1, axis=0)
    return np.argwhere((begun >= top) & (begun >= FAINT))


def signs(held: Table, begun: Table, power: Table, at: Table) -> Table:
    """What tells a note that was played from an overtone of another, and from one that was already
    sounding: how much louder that pitch gets there, and what sounds under it and over it."""
    level = 10 * np.log10(power[:, : KEYS * FINE].reshape(-1, KEYS, FINE).max(2) + 1e-10)
    level = np.maximum(level, level.max() - DEEP)
    edge = ((PAST, 3 * PAST), (WIDE, WIDE))
    held, sudden = np.pad(held, edge), np.pad(begun, edge)
    level = np.pad(level, edge, constant_values=level.max() - DEEP)
    look, key = at[:, 0] + PAST, at[:, 1] + WIDE

    def around(table: Table, first: int, last: int, over: int = 0) -> Table:
        return np.stack([table[look + i, key + over] for i in range(first, last)])

    def rise(over: int = 0) -> Table:
        return (around(level, 0, 7, over).max(0) - around(level, -8, 0, over).min(0)) / 20

    sure, before = np.clip(sudden[look, key], 1e-3, 1 - 1e-3), around(held, -8, -2).mean(0)
    loud, high = around(level, 0, 7).max(0), at[:, 1] / KEYS
    out = [
        *(np.log(sure / (1 - sure)) / 3, around(held, 1, 9).mean(0), around(held, 1, 25).mean(0)),
        *(rise(), rise(12), before, before * rise(), (loud - level[look + 3].max(1)) / 40),
        *(high, high**2, sudden[look].sum(1) / 4),
        *(around(sudden, -NEAR, NEAR + 1, 12).max(0), around(held, 0, 9, 12).mean(0)),
        np.maximum(*(around(sudden, -NEAR, NEAR + 1, one).max(0) for one in (-1, 1))),
    ]
    for step in UNDER:
        there = around(held, 0, 9, -step).mean(0)
        over = np.clip((loud - around(level, 0, 7, -step).max(0)) / 20, -2, 2)
        out += [around(sudden, -NEAR, NEAR + 1, -step).max(0), there, over * there]
    return np.stack(out, 1)


def real(rows: Table) -> Table:
    """The chance that each one was played, from its signs."""
    known = _known()
    seen = np.maximum(rows @ known["real_in"] + known["real_in_bias"], 0)
    return _sure(seen @ known["real_out"] + known["real_out_bias"])


def _found(audio: Audio) -> Table:
    """(4, notes): the look where each one begins, how many it lasts, its key, and how hard it was
    played."""
    power = looks(cut(audio, 0, audio.shape[1]).mean(0))
    held, begun = heard(power)
    at = candidates(begun)
    if not len(at):
        return np.zeros((4, 0), np.float32)
    at = at[real(signs(held, begun, power, at)) >= REAL]
    level = 10 * np.log10(power[:, : KEYS * FINE].reshape(-1, KEYS, FINE).max(2) + 1e-10)
    top, out = level.max(), []
    for key in range(KEYS):
        starts = at[at[:, 1] == key, 0]
        for start, then in pairwise([*starts, len(held)]):
            on = np.flatnonzero(held[start:then, key] >= HOLDS)
            broken = np.flatnonzero(np.diff(on) > GAP)
            on = on[: broken[0] + 1] if len(broken) else on
            long = int(on[-1]) + 1 if len(on) else 0
            loud = level[start : start + 7, key].max() - top
            hard = int(np.clip(round(127 * 10 ** (loud / 40)), 1, 127))
            out.append((start, max(long, SHORTEST), key, hard))
    return np.array(out, np.float32).reshape(-1, 4).T


def listening(audio: Audio) -> Task[list[Played]]:
    """What `played` does, for who has more to do at once. There is nothing to do if it was done
    before."""
    parts, joined = kept(audio, "notes", lambda: alone(lambda: _found(audio)))

    def written(made: list[Table]) -> list[Played]:
        rows = joined(made).astype(int).T.tolist()
        return sorted(
            Played(begin * HOP / RATE, (begin + long) * HOP / RATE, key + FIRST, hard)
            for begin, long, key, hard in rows
        )

    return Task(parts, written)


def played(audio: Audio) -> list[Played]:
    """The notes of a recording of one thing, or of a few, in the order that they begin."""
    return next(tasks([listening(audio)]))
