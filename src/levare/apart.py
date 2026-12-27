"""Takes a recording apart: its drums, its bass, whoever sings, and all the rest.

Somebody who sings or raps is the loudest thing of a song, and covers the very notes that a tune
has. The network that tells them apart is Hybrid Transformer Demucs, by Simon Rouard, Francisco
Massa and Alexandre Défossez; what is here only does its sums. It looks at the sound twice, as a
wave and as how much of each frequency there is, makes both smaller and deeper four times over,
lets each part of both ask any other what it knows, and goes all the way back.
"""

import hashlib
import os
import tempfile
from collections.abc import Callable, Iterator
from functools import cache, partial
from pathlib import Path
from typing import Any

import numpy as np
import scipy
import soundfile

from levare import engine, own
from levare.aside import aside, one_by_one
from levare.dsp import Audio, cut, power
from levare.engine import RATE
from levare.errors import LevareError
from levare.files import save, taped
from levare.sounds import HOME
from levare.tape import flowing, poured, wound
from levare.together import Together
from levare.weights import tables

type Table = Any

LIBRARY = "taken-apart"
BRING = "`levare sounds ears` brings it, 170 MB in all"
FILE = HOME / LIBRARY / "955717e8.safetensors"
PARTS = ("drums", "bass", "rest", "voice")
LONG = 343_980  # samples that it hears at once: 7.8 seconds, at the 44,100 that it was taught with
OURS, THEIRS = 160, 147  # samples of the studio that last as long as so many of those
WHOLE = LONG // THEIRS * OURS
FADE = WHOLE // 8  # where two pieces meet, one fades into the other
SIDE = 10  # turns of 160 on each side of a piece, for the filter that changes its rate
HANDS = 8  # processes at once: more of them than cores only wait for each other
BATCH = 8  # pieces for which they are born and work until all are done
SHARED = 256 << 20  # bytes of what they all see
SIZE, HOP = 4096, 1024
LOOKS = -(-LONG // HOP)
HOPS = 85  # that are heard again at once
WIDE, STEP = 8, 4  # each layer sees eight places at once and leaves one for each four
DEPTH = 4
HEADS = 8
FEW = 4  # of them at once
ROOM = 84  # places that are thought of at once: each side of the middle is so many times that
NEAR = 1 << 15  # numbers that stay close to the processor, with others at work beside it
CURVE = np.array([1.061405429, -1.453152027, 1.421413741, -0.284496736, 0.254829592], "f4") / 2


def ready() -> bool:
    return FILE.exists()


def _laid(table: Table) -> Table:
    """What a convolution takes of each place that it sees, one place after another."""
    return np.ascontiguousarray(np.moveaxis(table, (0, 1), (-2, -1))) if table.ndim > 2 else table


@cache
def _read() -> dict[str, Table]:
    return {name: _laid(table) for name, table in tables(FILE).items()}


def _known() -> dict[str, Table]:
    return _read()


_us = Together()  # who does the sums


# What the layers work on is (channels, places, looks), where a wave has one look at each place. It
# is large, and to bring it from far takes longer than the sums: they go through it few places at a
# time, and what evens the numbers is made part of the sum before. All the hands go through it
# together, as `together.py` says.


def _each(places: int, cells: int, work: Callable[[int, int], object]) -> None:
    """The work for a few places at once, each with so many numbers."""
    _us.each(places, max(1, NEAR // cells), work)


def bent(x: Table) -> Table:
    """GELU: each number times how many of a normal crowd are under it, as Abramowitz and Stegun
    draw that curve (7.1.26), right to a ten-millionth. In place."""
    step = max(1, NEAR * len(x) // (4 * x.size))  # it takes four numbers more for each one
    for at in range(0, len(x), step):
        some = x[at : at + step]
        far = np.abs(some)
        near = 1 / (1 + far * np.float32(0.3275911 / np.sqrt(2)))
        crowd = near * CURVE[0]
        for number in CURVE[1:]:
            crowd += number
            crowd *= near
        crowd *= np.exp(far * far * np.float32(-0.5))
        crowd *= far
        np.maximum(some, 0, out=some)
        some -= crowd
    return x


def _gated(x: Table) -> Table:
    """GLU: half of the channels say how much of the other half goes through."""
    many = len(x) // 2
    out: Table = x[:many]
    out /= 1 + np.exp(-x[many:])
    return out


def _slid(x: Table, name: str, step: int = 1) -> Table:
    """A convolution: each place out of what is around it."""
    kernel, bias = _known()[f"{name}.weight"], _known()[f"{name}.bias"]
    kernel = kernel.reshape(len(kernel), -1, *kernel.shape[-2:])
    high, wide, many, own = kernel.shape
    places, looks = (x.shape[1] - high) // step + 1, x.shape[2] - wide + 1
    out = np.empty((many, places * looks), np.float32)
    seen = [
        x[:, i : i + (places - 1) * step + 1 : step, j : j + looks].reshape(own, -1)
        for i in range(high)
        for j in range(wide)
    ]
    few = max(1, NEAR // out.shape[1])
    for at in range(0, many, few):
        some = out[at : at + few]
        some[:] = bias[at : at + few, None]
        for one, there in zip(kernel.reshape(-1, many, own), seen, strict=True):
            some += one[at : at + few] @ there
    return out.reshape(many, places, looks)


def _around(x: Table, first: int, last: int, sides: int = 0) -> Table:
    """The places between two, and nothing in those that are not there."""
    inside = x[:, max(0, first) : last]
    edges = max(0, -first), last - first - max(0, -first) - inside.shape[1]
    return np.pad(inside, ((0, 0), edges, (sides, sides)))


def _echoed(x: Table, name: str) -> Table:
    """Adds to each look what a few of the others make of it, and then of some farther ones, all
    in each place by itself. In place."""
    for i in range(2):
        with _us.passing():
            _echo(x, f"{name}.dconv.layers.{i}", 2**i)
    return x


def _echo(x: Table, layer: str, far: int) -> None:
    known, (many, places, looks) = _known(), x.shape
    first, few = known[f"{layer}.0.weight"], known[f"{layer}.0.weight"].shape[1]
    step = max(1, NEAR // (2 * many * places))
    blocks = -(-looks // step)
    low = _us.empty(few, places, looks)
    loud = _us.empty(blocks, 2, places, few, dtype=np.float64)
    total = _us.empty(blocks, places, few, dtype=np.float64)
    both = _us.empty(blocks, places, few, few, dtype=np.float64)

    def seen(a: int, b: int) -> None:
        some = low[:, :, a:b]
        some[:] = known[f"{layer}.0.bias"][:, None, None]
        for kernel, off in zip(first, (-far, 0, far), strict=True):
            begin, end = max(a, -off), min(b, looks - off)
            if begin < end:
                heard = kernel @ x[:, :, begin + off : end + off].reshape(many, -1)
                some[:, :, begin - a : end - a] += heard.reshape(few, places, -1)
        loud[a // step] = some.sum(2).T, np.square(some).sum(2).T

    _us.each(looks, step, seen)
    mean, square = loud.sum((0, 3)) / (few * looks)
    scale = known[f"{layer}.1.weight"][:, None] / np.sqrt(square - mean**2 + 1e-5)
    more = known[f"{layer}.1.bias"][:, None] - mean * scale
    low_scale, low_more = (some.astype(np.float32)[:, :, None] for some in (scale, more))

    def evened(a: int, b: int) -> None:
        some = low[:, :, a:b]
        some *= low_scale
        some += low_more
        rows = bent(some).transpose(1, 0, 2).astype(np.float64)
        total[a // step], both[a // step] = rows.sum(2), rows @ rows.transpose(0, 2, 1)

    _us.each(looks, step, evened)
    # How loud each place will be after the next sum is known before it is made.
    kernel, bias = known[f"{layer}.3.weight"][0], known[f"{layer}.3.bias"]
    rows, size = total.sum(0), len(kernel) * looks
    mean = (rows @ kernel.sum(0) + looks * bias.sum()) / size
    power = (both.sum(0) * (kernel.T @ kernel)).sum((1, 2)) + 2 * rows @ (bias @ kernel)
    then = np.sqrt((power + looks * bias @ bias) / size - mean**2 + 1e-5)
    # So the sum evens it by the way, and says at once how much of it goes on.
    scale = known[f"{layer}.4.weight"].copy()
    more = scale[:, None] * (bias[:, None] - mean) / then + known[f"{layer}.4.bias"][:, None]
    scale[:many] *= known[f"{layer}.6.scale"]
    more[:many] *= known[f"{layer}.6.scale"][:, None]
    kernel, more = scale[:, None] * kernel, more.astype(np.float32)[:, :, None]
    then = then.astype(np.float32)[:, None]

    def told(a: int, b: int) -> None:
        made = kernel @ (low[:, :, a:b] / then).reshape(few, -1)
        made = made.reshape(2 * many, places, b - a)
        made += more
        x[:, :, a:b] += _gated(made)

    _us.each(looks, step, told)


def _over_time(x: Table, name: str) -> Table:
    """The same for a wave, that has its looks where the others have their places."""
    return _echoed(x.reshape(len(x), 1, -1), name).reshape(x.shape)


def _down(x: Table, name: str) -> Table:
    places, looks, wave = -(-x.shape[1] // STEP), x.shape[2], x.shape[2] == 1
    many = len(_known()[f"{name}.conv.bias"])
    out = _us.empty(many, places, looks)

    def seen(a: int, b: int) -> None:
        some = _around(x, a * STEP - 2, b * STEP + 2)
        some = bent(_slid(some, f"{name}.conv", STEP))
        out[:, a:b] = some if wave else _gated(_slid(_echoed(some, name), f"{name}.rewrite"))

    def told(a: int, b: int) -> None:
        out[:, a:b] = _gated(_slid(out[:, a:b], f"{name}.rewrite"))

    _each(places, 2 * many * looks, seen)
    if wave:
        _over_time(out, name)
        _each(places, 2 * many, told)
    return out


def _up(x: Table, name: str, out: Table) -> None:
    """The way back of a layer: four places, and what is around them, out of each one. What it makes
    is added to what there is, which is what the layer that made it smaller left."""
    many, places, looks = x.shape
    wave, last = looks == 1, name.endswith(f".{DEPTH - 1}")
    kernel, bias = _known()[f"{name}.conv_tr.weight"], _known()[f"{name}.conv_tr.bias"]
    if last:  # of both channels only their mean is wanted, and it can be had from here on
        kernel = kernel.reshape(WIDE, many, len(PARTS), 2, -1).mean(3)
        bias = bias.reshape(len(PARTS), 2, -1).mean(1).reshape(-1)
    kernel = kernel.reshape(WIDE, many, -1)

    def edged(a: int, b: int) -> None:
        kept[a:b, 0] = kept[a:b, -1] = 0

    def told(a: int, b: int) -> None:
        some = _gated(_slid(_around(x, a - 1, b + 1, 0 if wave else 1), f"{name}.rewrite"))
        after[:, a:b] = some if wave else _echoed(some, name)

    def made(a: int, b: int) -> None:
        # Half of what a place makes lies over the next one's.
        before, here = (some[:, a:b].reshape(many, -1) for some in (kept, after))
        done = np.empty((len(bias), (b - a) * STEP, looks), np.float32)
        for i in range(STEP):
            some = kernel[i].T @ here
            some += kernel[i + STEP].T @ before
            some += bias[:, None]
            done[:, i::STEP] = some.reshape(len(bias), b - a, looks)
        if not last:
            bent(done)
        begin = a * STEP - 2  # it saw two places more on each side
        there = out[:, max(0, begin) : b * STEP - 2]
        there += done[:, max(0, -begin) :][:, : there.shape[1]]

    with _us.passing():
        kept = _us.empty(many, places + 2, looks)
        after = kept[:, 1:]
        _us.each(many, 48, edged)
        _each(places, 2 * many * looks, told)
        if wave:
            _over_time(after[:, :-1], name)
        _each(places + 1, 2 * many * looks, made)


# In the middle, where each place asks the others. Here it is (places, numbers).


def _line(x: Table, name: str) -> Table:
    return x @ _known()[f"{name}.weight"].T + _known()[f"{name}.bias"]


def _level(x: Table, name: str) -> Table:
    x = x - x.mean(-1, keepdims=True)
    x /= np.sqrt(np.square(x).mean(-1, keepdims=True) + 1e-5)
    return x * _known()[f"{name}.weight"] + _known()[f"{name}.bias"]


def _said(x: Table, name: str, norm: str, ways: slice) -> Table:
    """What each place asks, answers and says, or some of the three: (ways, heads, places, some)."""
    size = x.shape[1]
    rows = slice(ways.start * size, ways.stop * size)
    way, side = _known()[f"{name}.in_proj_weight"][rows].T, _known()[f"{name}.in_proj_bias"][rows]
    out = _us.empty(ways.stop - ways.start, HEADS, len(x), size // HEADS)
    heads = out.reshape(-1, *out.shape[2:])

    def work(a: int, b: int) -> None:
        some = _level(x[a:b], norm)
        for i in range(0, len(heads), FEW):
            here = slice(i * heads.shape[2], (i + FEW) * heads.shape[2])
            said = some @ way[:, here] + side[here]
            heads[i : i + FEW, a:b] = said.reshape(b - a, FEW, -1).transpose(1, 0, 2)

    _us.each(len(x), ROOM, work)
    return out


def _thought(x: Table, name: str, whom: Table | None = None) -> Table:
    """One layer of the middle: it asks its own places, or those of the other side."""
    known, (places, size) = _known(), x.shape
    kind = f"{name}.{'self' if whom is None else 'cross'}_attn"
    wide, narrow = known[f"{name}.linear1.weight"], known[f"{name}.linear2.weight"]
    out = _us.empty(places, size)
    heads, blocks = out.reshape(places, HEADS, -1), -(-places // ROOM)
    total, one = _us.empty(blocks, 2, dtype=np.float64), np.float32(np.sqrt(size // HEADS))

    def asked(turn: int, _: int) -> None:
        """Attention: what each place takes from all the others, by how well they answer it."""
        head, at = turn // blocks, turn % blocks * ROOM
        fit = asks[head, at : at + ROOM] / one @ answers[head].T
        fit -= fit.max(1, keepdims=True)
        np.exp(fit, out=fit)
        heads[at : at + ROOM, head] = fit @ says[head] / fit.sum(1, keepdims=True)

    def told(a: int, b: int) -> None:
        some = _line(out[a:b], f"{kind}.out_proj")
        some *= known[f"{name}.gamma_1.scale"]
        some += x[a:b]
        y = _level(some, f"{name}.norm{2 if whom is None else 3}")
        more = np.zeros_like(some) + known[f"{name}.linear2.bias"]
        for i in range(0, len(wide), size // 4):
            here = slice(i, i + size // 4)
            made = bent(y @ wide[here].T + known[f"{name}.linear1.bias"][here])
            more += made @ narrow[:, here].T
        more *= known[f"{name}.gamma_2.scale"]
        more += some
        out[a:b] = more
        total[a // ROOM] = more.sum(), np.square(more).sum()

    with _us.passing():
        if whom is None:
            asks, answers, says = _said(x, kind, f"{name}.norm1", slice(0, 3))
        else:
            (asks,) = _said(x, kind, f"{name}.norm1", slice(0, 1))
            answers, says = _said(whom, kind, f"{name}.norm2", slice(1, 3))
        _us.each(HEADS * blocks, 1, asked)
    _us.each(places, ROOM, told)
    mean, square = total.sum(0) / x.size
    scale = known[f"{name}.norm_out.weight"] / np.float32(np.sqrt(square - mean**2 + 1e-5))
    more = known[f"{name}.norm_out.bias"] - np.float32(mean) * scale

    def evened(a: int, b: int) -> None:
        some = out[a:b]
        some *= scale
        some += more

    _us.each(places, ROOM, evened)
    return out


@cache
def _where(bands: int, looks: int, size: int) -> Table:
    """What tells each place of the frequencies when it is and how high."""
    half = size // 2
    turns = np.exp(np.arange(0, half, 2) * -(np.log(10_000) / half))
    when, high = np.arange(looks)[:, None] * turns, np.arange(bands)[:, None] * turns
    out = np.zeros((looks, bands, size), np.float32)
    out[..., :half:2], out[..., 1:half:2] = np.sin(when)[:, None], np.cos(when)[:, None]
    out[..., half::2], out[..., half + 1 :: 2] = np.sin(high), np.cos(high)
    return out.reshape(-1, size)


@cache
def _when(places: int, size: int) -> Table:
    half = size // 2
    turn = np.arange(places)[:, None] / 10_000 ** (np.arange(half) / (half - 1))
    return np.concatenate([np.cos(turn), np.sin(turn)], 1).astype(np.float32)


def _turned(x: Table) -> tuple[Table, Table]:
    """The same numbers with all the places in a row, and which of them comes first here: all the
    frequencies of a look, and then those of the next one."""
    _, bands, looks = x.shape
    return x.reshape(len(x), -1), np.arange(bands * looks).reshape(bands, looks).T.ravel()


def _brought(x: Table, name: str, norm: str, where: Table) -> Table:
    (kernel,), bias = _known()[f"{name}.weight"], _known()[f"{name}.bias"]
    (x, turns), out = _turned(x), _us.empty(*where.shape)

    def work(a: int, b: int) -> None:
        out[a:b] = _level(x[:, turns[a:b]].T @ kernel.T + bias, norm) + where[a:b]

    _us.each(len(out), ROOM, work)
    return out


def _taken(made: Table, name: str, x: Table) -> None:
    """The way back: it is added to what there was."""
    (kernel,), bias = _known()[f"{name}.weight"], _known()[f"{name}.bias"]
    x, turns = _turned(x)

    def work(a: int, b: int) -> None:
        x[:, turns[a:b]] += kernel @ made[a:b].T + bias[:, None]

    _us.each(len(made), ROOM, work)


def _middle(x: Table, wave: Table) -> None:
    """All the layers of the middle. What they make of both sides is added to them."""
    name, size = "crosstransformer", len(_known()["channel_upsampler.bias"])
    sides = (x, "", _where(*x.shape[1:], size)), (wave, "_t", _when(wave.shape[1], size))
    now = []
    with _us.passing():
        for some, side, there in sides:
            now.append(_brought(some, f"channel_upsampler{side}", f"{name}.norm_in{side}", there))
        for i in range(5):
            ways = (None, None) if i % 2 == 0 else now[::-1]
            now = [
                _thought(some, f"{name}.layers{side}.{i}", whom)
                for some, (_, side, _), whom in zip(now, sides, ways, strict=True)
            ]
        for (some, side, _), made in zip(sides, now, strict=True):
            _taken(made, f"channel_downsampler{side}", some)


# All of it.


def _looked(sound: Table) -> Table:
    """How much of each frequency there is at each look, of the two channels: the real part of the
    first, what is not real of it, and both of the second."""
    window = scipy.signal.get_window("hann", SIZE).astype(np.float32) / np.float32(np.sqrt(SIZE))
    early = HOP * 3 // 2
    sound = np.pad(sound, ((0, 0), (early, early + LOOKS * HOP - LONG)), "reflect")
    runs = np.lib.stride_tricks.sliding_window_view(sound, SIZE, axis=1)[:, ::HOP]
    out = _us.empty(4, SIZE // 2, LOOKS)

    def work(a: int, b: int) -> None:
        cells = scipy.fft.rfft(runs[:, a:b] * window, axis=2)[..., :-1].transpose(0, 2, 1)
        out[::2, :, a:b], out[1::2, :, a:b] = cells.real, cells.imag

    _each(LOOKS, 4 * SIZE, work)
    return out


def _sounded(cells: Table, a: int, b: int, mean: Any = 0, wide: Any = 1) -> Table:
    """The way back for one part, of what is real in it and what is not: from one hop to another."""
    window = scipy.signal.get_window("hann", SIZE).astype(np.float32)
    over = SIZE // HOP
    first, last = max(0, a - over + 1), min(LOOKS, b)
    whole = np.zeros((last - first, SIZE // 2 + 1), np.complex64)
    some = cells[:, :, first:last].transpose(0, 2, 1) * wide + mean
    whole.real[:, :-1], whole.imag[:, :-1] = some
    runs = scipy.fft.irfft(whole, axis=1) * (window * np.float32(np.sqrt(SIZE) / 1.5))
    out = np.zeros((over + b - a, HOP), np.float32)
    for i in range(over):
        begin = max(a - i, first)
        some = runs[begin - first : b - i - first, i * HOP : (i + 1) * HOP]
        out[begin + i - a :][: len(some)] += some
    return out[: b - a].reshape(-1)


@np.errstate(over="ignore")  # a gate that is shut is shut
def heard(sound: Table) -> Table:
    """The four parts of a piece of `LONG` samples of both channels, each of them with one."""
    out = _us.empty(len(PARTS), LONG)
    with _us.passing():
        _hear(sound, out)
    return out


def _hear(sound: Table, out: Table) -> None:
    x, said = _looked(sound), _us.empty(2)
    middle, loud = sound.mean(), sound.std() + 1e-5

    def measured(*_: int) -> None:
        said[:] = x.mean(), x.std() + 1e-5

    def evened(a: int, b: int) -> None:
        x[:, a:b] = (x[:, a:b] - said[0]) / said[1]

    def placed(a: int, b: int) -> None:  # 0.2 of it, that was learnt at a tenth of its size
        first[:, a:b] += 2 * _known()["freq_emb.embedding.weight"].T[:, a:b, None]

    def cleared(i: int, _: int) -> None:
        for some in made:
            some[i : i + 1] = 0

    def told(turn: int, _: int) -> None:
        i, a = turn % len(PARTS), turn // len(PARTS) * HOPS
        some = _sounded(made[0][2 * i : 2 * i + 2], a, a + HOPS, *said)
        begin = a * HOP - HOP * 3 // 2
        there = out[i, max(0, begin) : begin + len(some)]
        there[:] = some[max(0, -begin) :][: len(there)]
        there += made[1][i, max(0, begin) : begin + len(some), 0] * loud + middle

    _us.each(1, 1, measured)
    _each(x.shape[1], 4 * LOOKS, evened)
    kept = [(x, ((sound - middle) / loud)[:, :, None])]
    for i in range(DEPTH):
        kept.append((_down(kept[i][0], f"encoder.{i}"), _down(kept[i][1], f"tencoder.{i}")))
        if not i:
            first = kept[1][0]
            _each(first.shape[1], len(first) * LOOKS, placed)
    _middle(*kept[-1])
    made = _us.empty(2 * len(PARTS), SIZE // 2, LOOKS), _us.empty(len(PARTS), LONG, 1)
    _us.each(len(made[0]), 1, cleared)
    kept[0] = made
    for i in range(DEPTH):
        for some, side, there in zip(kept.pop(), ("", "t"), kept[-1], strict=True):
            _up(some, f"{side}decoder.{i}", there)
    _us.each(len(PARTS) * -(-(LOOKS + 3) // HOPS), 1, told)


def _piece(audio: Audio, begin: int, parts: Table) -> None:
    """The parts of what sounds from a sample on, at the rate of the studio."""
    some = cut(audio, begin - SIDE * OURS, begin + WHOLE + SIDE * OURS)
    if np.abs(some).max() < 1e-4:
        parts[:] = 0
        return
    some = np.broadcast_to(some, (2, some.shape[1]))
    some = scipy.signal.resample_poly(some, THEIRS, OURS, axis=1)[:, SIDE * THEIRS :][:, :LONG]
    with _us.passing():
        made = heard(some)

        def told(i: int, _: int) -> None:
            parts[i] = scipy.signal.resample_poly(made[i], OURS, THEIRS)

        _us.each(len(parts), 1, told)


def _joined(audio: Audio, say: Callable[[str], object]) -> Iterator[Table]:
    """The parts from the first sample to the last, a stretch at a time."""
    global _us
    size, step = audio.shape[1], WHOLE - FADE
    many = -(-(size + FADE) // step)
    _known()  # before any process is born, so that all of them have it, and what resamples too
    scipy.signal.resample_poly(np.zeros(OURS), THEIRS, OURS)
    up = (np.arange(FADE, dtype=np.float32) + 0.5) / FADE
    before = np.zeros((len(PARTS), FADE), np.float32)
    _us = Together(1 if one_by_one() else min(HANDS, os.cpu_count() or 1), SHARED)
    pieces = _us.empty(BATCH, len(PARTS), WHOLE)

    def work(first: int, _: str) -> None:
        for i in range(first, min(first + BATCH, many)):
            _piece(audio, i * step - FADE, pieces[i - first])

    try:
        for i in range(many):
            if not i % BATCH:
                for _ in aside(partial(work, i), map(str, range(_us.many)), _us.many):
                    pass
            if 10 * (i + 1) // many > 10 * i // many:
                say(f"{100 * (i + 1) // many}%")
            piece = pieces[i % BATCH]
            piece[:, :FADE] = piece[:, :FADE] * up + before
            before = piece[:, step:] * up[::-1]
            begin = i * step - FADE
            yield piece[:, max(0, -begin) : min(step, size - begin)]
    finally:
        _us = Together()  # what they shared goes with it, and what they know, that is as large
        _read.cache_clear()


def apart(
    audio: Audio, say: Callable[[str], object] = lambda _: None, path: Path | None = None
) -> Audio:
    """The parts of a recording, in the order of `PARTS`, each with one channel. It takes as long
    as a quarter of the recording or more, so what was taken apart once is kept with the takes. If
    the file that it comes from was rendered here, and its stems are there, they say it at once."""
    if path and (parts := own.apart(path, audio)) is not None:
        return parts
    digest = hashlib.sha256(FILE.name.encode())
    for _, some in flowing(audio):
        digest.update(b"-" if some is None else np.ascontiguousarray(some).tobytes())
    engine.CACHE.mkdir(parents=True, exist_ok=True)
    kept = engine.CACHE / f"{digest.hexdigest()[:32]}.wav"
    if not kept.exists():
        with tempfile.TemporaryDirectory(dir=engine.CACHE) as folder:
            fresh = Path(folder) / kept.name
            with soundfile.SoundFile(fresh, "w", RATE, len(PARTS), "PCM_16") as file:
                for some in _joined(audio, say):
                    file.write(some.T)
            fresh.replace(kept)
    kept.touch()
    return taped(kept, len(PARTS))


def written(path: Path, folder: Path, say: Callable[[str], object] = lambda _: None) -> list[str]:
    """The parts of a recording as files in `NAME-parts`, and how loud each one is against all of
    it."""
    if not ready():
        raise LevareError(f"what takes a recording apart is not here: {BRING}")
    audio = taped(path)
    parts = apart(audio, say, path)
    folder, out = folder / f"{path.stem}-parts", []
    folder.mkdir(parents=True, exist_ok=True)
    for name in PARTS:
        file, one = folder / f"{name}.flac", only(parts, name)
        save(file, one)
        under = 10 * np.log10(max(power(one), 1e-9) / max(power(audio), 1e-9))
        out.append(f"{file}  {under:.0f} dB")
    return out


def only(parts: Audio, *names: str) -> Audio:
    """Some of the parts together, as audio with one channel."""
    rows = [PARTS.index(name) for name in names]
    blocks = (
        (here, None if some is None else some[rows].sum(0, keepdims=True))
        for here, some in flowing(parts)
    )
    return wound(poured(parts, blocks, (1, parts.shape[1])))
