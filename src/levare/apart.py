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
from functools import cache
from pathlib import Path
from typing import Any

import numpy as np
import scipy

from levare import engine, own
from levare.aside import aside, fit
from levare.dsp import Audio, cut, power
from levare.errors import LevareError
from levare.files import save, taped
from levare.sounds import HOME
from levare.tape import Block, flowing, poured, wound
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
MEMORY = 600 << 20  # bytes that a piece takes
AT_ONCE = 8
SIZE, HOP = 4096, 1024
LOOKS = -(-LONG // HOP)
WIDE, STEP = 8, 4  # each layer sees eight places at once and leaves one for each four
DEPTH = 4
HEADS = 8
ROOM = 128  # places that ask at once, so that what they ask of stays at hand
NEAR = 1 << 18  # numbers that stay close to the processor
CURVE = np.array([1.061405429, -1.453152027, 1.421413741, -0.284496736, 0.254829592], "f4") / 2


def ready() -> bool:
    return FILE.exists()


@cache
def _known() -> dict[str, Table]:
    return tables(FILE)


# What the layers work on is (channels, places, looks), where a wave has one look at each place. It
# is large, and to bring it from far takes longer than the sums: they go through it some places at
# a time, and what evens the numbers is made part of the sum before.


def _some(places: int, cells: int) -> Iterator[tuple[int, int]]:
    """A few places at once, each with so many numbers."""
    step = max(2, NEAR // cells)
    return ((at, min(at + step, places)) for at in range(0, places, step))


def bent(x: Table) -> Table:
    """GELU: each number times how many of a normal crowd are under it, as Abramowitz and Stegun
    draw that curve (7.1.26), right to a ten-millionth. In place."""
    far = np.abs(x)
    near = 1 / (1 + far * np.float32(0.3275911 / np.sqrt(2)))
    crowd = near * CURVE[0]
    for number in CURVE[1:]:
        crowd += number
        crowd *= near
    crowd *= np.exp(far * far * np.float32(-0.5))
    crowd *= far
    np.maximum(x, 0, out=x)
    x -= crowd
    return x


def _gated(x: Table) -> Table:
    """GLU: half of the channels say how much of the other half goes through."""
    many = len(x) // 2
    out: Table = x[:many]
    out /= 1 + np.exp(-x[many:])
    return out


def _slid(x: Table, name: str, step: int = 1) -> Table:
    """A convolution: each place out of what is around it."""
    kernel = _known()[f"{name}.weight"]
    kernel = kernel.reshape(*kernel.shape[:3], -1)
    many, own, high, wide = kernel.shape
    places, looks = (x.shape[1] - high) // step + 1, x.shape[2] - wide + 1
    out = np.zeros((many, places * looks), np.float32)
    for i in range(high):
        for j in range(wide):
            seen = x[:, i : i + (places - 1) * step + 1 : step, j : j + looks]
            out += kernel[:, :, i, j] @ seen.reshape(own, -1)
    out += _known()[f"{name}.bias"][:, None]
    return out.reshape(many, places, looks)


def _around(x: Table, first: int, last: int, sides: int = 0) -> Table:
    """The places between two, and nothing in those that are not there."""
    inside = x[:, max(0, first) : last]
    edges = max(0, -first), last - first - max(0, -first) - inside.shape[1]
    return np.pad(inside, ((0, 0), edges, (sides, sides)))


def _echoed(x: Table, name: str) -> Table:
    """Adds to each look what a few of the others make of it, and then of some farther ones, all
    in each place by itself. In place."""
    known, (many, places, looks) = _known(), x.shape
    for i in range(2):
        layer, far = f"{name}.dconv.layers.{i}", 2**i
        kernel = known[f"{layer}.0.weight"]
        low = np.zeros((len(kernel), places, looks), np.float32)
        for j, off in enumerate((-far, 0, far)):
            seen = x[:, :, max(0, off) : looks + min(0, off)]
            heard = kernel[:, :, j] @ seen.reshape(many, -1)
            low[:, :, max(0, -off) : looks - max(0, off)] += heard.reshape(len(kernel), places, -1)
        low += known[f"{layer}.0.bias"][:, None, None]
        low -= low.mean((0, 2), keepdims=True)
        low /= np.sqrt(np.square(low).mean((0, 2), keepdims=True) + 1e-5)
        low *= known[f"{layer}.1.weight"][:, None, None]
        low += known[f"{layer}.1.bias"][:, None, None]
        bent(low)
        # How loud each place will be after the next sum is known before it is made.
        kernel, bias = known[f"{layer}.3.weight"][:, :, 0], known[f"{layer}.3.bias"]
        rows = low.transpose(1, 0, 2).astype(np.float64)
        total, both = rows.sum(2), rows @ rows.transpose(0, 2, 1)
        size = len(kernel) * looks
        mean = (total @ kernel.sum(0) + looks * bias.sum()) / size
        power = (both * (kernel.T @ kernel)).sum((1, 2)) + 2 * total @ (bias @ kernel)
        loud = np.sqrt((power + looks * bias @ bias) / size - mean**2 + 1e-5)
        # So the sum evens it by the way, and says at once how much of it goes on.
        scale = known[f"{layer}.4.weight"].copy()
        more = scale[:, None] * (bias[:, None] - mean) / loud + known[f"{layer}.4.bias"][:, None]
        scale[:many] *= known[f"{layer}.6.scale"]
        more[:many] *= known[f"{layer}.6.scale"][:, None]
        kernel, more = scale[:, None] * kernel, more.astype(np.float32)[:, :, None]
        low /= loud.astype(np.float32)[:, None]
        for a, b in _some(looks, 2 * many * places):
            made = kernel @ low[:, :, a:b].reshape(len(low), -1)
            made = made.reshape(2 * many, places, b - a)
            made += more
            x[:, :, a:b] += _gated(made)
    return x


def _over_time(x: Table, name: str) -> Table:
    """The same for a wave, that has its looks where the others have their places."""
    return _echoed(x.reshape(len(x), 1, -1), name).reshape(x.shape)


def _down(x: Table, name: str) -> Table:
    places, looks, wave = -(-x.shape[1] // STEP), x.shape[2], x.shape[2] == 1
    many = len(_known()[f"{name}.conv.bias"])
    out = np.empty((many, places, looks), np.float32)
    for a, b in _some(places, 2 * many * looks):
        some = _around(x, a * STEP - 2, b * STEP + 2)
        some = bent(_slid(some, f"{name}.conv", STEP))
        out[:, a:b] = some if wave else _gated(_slid(_echoed(some, name), f"{name}.rewrite"))
    if wave:
        _over_time(out, name)
        for a, b in _some(places, 2 * many):
            out[:, a:b] = _gated(_slid(out[:, a:b], f"{name}.rewrite"))
    return out


def _up(x: Table, over: Table, name: str, size: int) -> Table:
    """The way back of a layer: four places, and what is around them, out of each one."""
    x += over
    many, places, looks = x.shape
    wave = looks == 1
    kernel, bias = _known()[f"{name}.conv_tr.weight"], _known()[f"{name}.conv_tr.bias"]
    kernel = kernel.reshape(many, -1, WIDE)
    out = np.zeros((kernel.shape[1], (places + 1) * STEP, looks), np.float32)
    if wave:
        kept = np.empty_like(x)
        for a, b in _some(places, 2 * many):
            kept[:, a:b] = _gated(_slid(_around(x, a - 1, b + 1), f"{name}.rewrite"))
        x = _over_time(kept, name)
    for a, b in _some(places, 2 * many * looks):
        some = x[:, a:b]
        if not wave:
            some = _gated(_slid(_around(x, a - 1, b + 1, 1), f"{name}.rewrite"))
            _echoed(some, name)
        flat = some.reshape(many, -1)
        for i in range(WIDE):
            there = out[:, a * STEP + i : (b - 1) * STEP + i + 1 : STEP]
            there += (kernel[:, :, i].T @ flat).reshape(there.shape)
        done = out[:, a * STEP : b * STEP if b < places else None]
        done += bias[:, None, None]
        if not name.endswith(f".{DEPTH - 1}"):
            bent(done)
    return out[:, 2 : 2 + size]


# In the middle, where each place asks the others. Here it is (places, numbers).


def _line(x: Table, name: str) -> Table:
    return x @ _known()[f"{name}.weight"].T + _known()[f"{name}.bias"]


def _level(x: Table, name: str, axes: Any = -1) -> Table:
    x = x - x.mean(axes, keepdims=True)
    x /= np.sqrt(np.square(x).mean(axes, keepdims=True) + 1e-5)
    return x * _known()[f"{name}.weight"] + _known()[f"{name}.bias"]


def _asked(who: Table, whom: Table, name: str) -> Table:
    """Attention: what each place takes from all the others, by how well they answer it."""
    known, size = _known(), who.shape[1]
    ways = np.split(known[f"{name}.in_proj_weight"], 3)
    sides = np.split(known[f"{name}.in_proj_bias"], 3)
    asks, answers, says = (
        (some @ way.T + side).reshape(len(some), HEADS, -1).transpose(1, 0, 2)
        for some, way, side in zip((who, whom, whom), ways, sides, strict=True)
    )
    asks /= np.sqrt(size // HEADS, dtype=np.float32)
    out = np.empty((len(who), HEADS, size // HEADS), np.float32)
    for head in range(HEADS):
        for at in range(0, len(who), ROOM):
            fit = asks[head, at : at + ROOM] @ answers[head].T
            fit -= fit.max(1, keepdims=True)
            np.exp(fit, out=fit)
            fit /= fit.sum(1, keepdims=True)
            out[at : at + ROOM, head] = fit @ says[head]
    return _line(out.reshape(len(who), size), f"{name}.out_proj")


def _thought(x: Table, name: str, whom: Table | None = None) -> Table:
    """One layer of the middle: it asks its own places, or those of the other side."""
    known, own = _known(), _level(x, f"{name}.norm1")
    if whom is None:
        x = x + known[f"{name}.gamma_1.scale"] * _asked(own, own, f"{name}.self_attn")
    else:
        other = _level(whom, f"{name}.norm2")
        x = x + known[f"{name}.gamma_1.scale"] * _asked(own, other, f"{name}.cross_attn")
    for at in range(0, len(x), ROOM):
        some = x[at : at + ROOM]
        y = _level(some, f"{name}.norm{2 if whom is None else 3}")
        y = _line(bent(_line(y, f"{name}.linear1")), f"{name}.linear2")
        some += known[f"{name}.gamma_2.scale"] * y
    return _level(x, f"{name}.norm_out", None)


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


def _middle(x: Table, wave: Table) -> tuple[Table, Table]:
    bands, looks = x.shape[1:]
    x, wave = _slid(x, "channel_upsampler"), _slid(wave, "channel_upsampler_t")
    x = x.transpose(2, 1, 0).reshape(looks * bands, -1)
    wave = wave[:, :, 0].T
    name = "crosstransformer"
    x = _level(x, f"{name}.norm_in") + _where(bands, looks, x.shape[1])
    wave = _level(wave, f"{name}.norm_in_t") + _when(*wave.shape)
    for i in range(5):
        ways = (None, None) if i % 2 == 0 else (wave, x)
        x, wave = (
            _thought(x, f"{name}.layers.{i}", ways[0]),
            _thought(wave, f"{name}.layers_t.{i}", ways[1]),
        )
    x = np.ascontiguousarray(x.reshape(looks, bands, -1).transpose(2, 1, 0))
    wave = np.ascontiguousarray(wave.T)[:, :, None]
    return _slid(x, "channel_downsampler"), _slid(wave, "channel_downsampler_t")


# All of it.


def _looked(sound: Table) -> Table:
    """(channels, frequencies, looks) of a piece."""
    window = scipy.signal.get_window("hann", SIZE).astype(np.float32)
    early = HOP * 3 // 2
    sound = np.pad(sound, ((0, 0), (early, early + LOOKS * HOP - LONG)), "reflect")
    runs = np.lib.stride_tricks.sliding_window_view(sound, SIZE, axis=1)[:, ::HOP]
    return scipy.fft.rfft(runs * window, axis=2)[..., :-1].transpose(0, 2, 1) / np.sqrt(SIZE)


def _sounded(cells: Table) -> Table:
    """The way back: (some, samples)."""
    window = scipy.signal.get_window("hann", SIZE).astype(np.float32)
    whole = np.pad(cells.transpose(0, 2, 1), ((0, 0), (0, 0), (0, 1)))
    runs = scipy.fft.irfft(whole, axis=2) * (window * np.float32(np.sqrt(SIZE) / 1.5))
    out = np.zeros((len(cells), LOOKS + 3, HOP), np.float32)
    for i in range(SIZE // HOP):
        out[:, i : i + LOOKS] += runs[:, :, i * HOP : (i + 1) * HOP]
    return out.reshape(len(cells), -1)[:, HOP * 3 // 2 :][:, :LONG]


@np.errstate(over="ignore")  # a gate that is shut is shut
def heard(sound: Table) -> Table:
    """The four parts of a piece of `LONG` samples of both channels, each of them with one."""
    cells = _looked(sound)
    x = np.stack([cells.real, cells.imag], 1).reshape(4, SIZE // 2, LOOKS)
    mean, wide = x.mean(), x.std() + 1e-5
    x = (x - mean) / wide
    middle, loud = sound.mean(), sound.std() + 1e-5
    wave = ((sound - middle) / loud)[:, :, None]
    kept, sizes = [], []
    for i in range(DEPTH):
        sizes.append(wave.shape[1])
        wave, x = _down(wave, f"tencoder.{i}"), _down(x, f"encoder.{i}")
        if not i:
            # 0.2 of it, that was learnt at a tenth of its size.
            x += 2 * _known()["freq_emb.embedding.weight"].T[:, :, None]
        kept.append((x, wave))
    x, wave = _middle(x, wave)
    for i, (over, before) in enumerate(reversed(kept)):
        x = _up(x, over, f"decoder.{i}", over.shape[1] * STEP)
        wave = _up(wave, before, f"tdecoder.{i}", sizes.pop())
    x = x.reshape(len(PARTS), 2, 2, SIZE // 2, LOOKS).mean(1) * wide + mean
    wave = wave.reshape(len(PARTS), 2, LONG).mean(1) * loud + middle
    return _sounded(x[:, 0] + 1j * x[:, 1]) + wave


def _piece(audio: Audio, begin: int) -> Table:
    """The parts of what sounds from a sample on, at the rate of the studio."""
    some = cut(audio, begin - SIDE * OURS, begin + WHOLE + SIDE * OURS)
    if np.abs(some).max() < 1e-4:
        return np.zeros((len(PARTS), WHOLE), np.float32)
    some = np.broadcast_to(some, (2, some.shape[1]))
    some = scipy.signal.resample_poly(some, THEIRS, OURS, axis=1)[:, SIDE * THEIRS :][:, :LONG]
    return scipy.signal.resample_poly(heard(some), OURS, THEIRS, axis=1).astype(np.float32)


def _joined(audio: Audio, say: Callable[[str], object]) -> Iterator[Block]:
    size, step = audio.shape[1], WHOLE - FADE
    many = -(-(size + FADE) // step)
    _known()  # before any process is born, so that all of them share it
    up = (np.arange(FADE, dtype=np.float32) + 0.5) / FADE
    before = np.zeros((len(PARTS), FADE), np.float32)
    work = aside(
        lambda name: _piece(audio, int(name) * step - FADE),
        map(str, range(many)),
        fit(MEMORY, min(AT_ONCE, os.cpu_count() or 1)),
    )
    for i, (_, piece) in enumerate(work):
        if 10 * (i + 1) // many > 10 * i // many:
            say(f"{100 * (i + 1) // many}%")
        piece[:, :FADE] = piece[:, :FADE] * up + before
        before = piece[:, step:] * up[::-1]
        begin = i * step - FADE
        here = slice(max(0, begin), min(size, begin + step))
        yield here, piece[:, here.start - begin : here.stop - begin]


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
        parts = wound(poured(audio, _joined(audio, say), (len(PARTS), audio.shape[1])))
        with tempfile.TemporaryDirectory(dir=engine.CACHE) as folder:
            fresh = Path(folder) / kept.name
            save(fresh, parts)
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
