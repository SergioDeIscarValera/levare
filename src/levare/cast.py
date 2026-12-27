"""Says who plays in a recording: a sax, an organ, somebody who raps.

The network that listens is EfficientAT, a MobileNet that Florian Schmid and others trained to name
what sounds in two million clips; what is here only does its sums. It was taught to tell a dog from
a train as well as a flute from a violin, and it hears one thing at a time, so what it makes of the
instruments goes through two layers more. `tools/learn/cast.py` taught them with 15,000 recordings
that people had listened to, and with thousands of arrangements of two to six parts that were
played here, so that it is known who is in them. Under a voice and drums it finds nobody, so `apart`
goes first.
"""

import os
from functools import cache
from pathlib import Path
from typing import Any

import numpy as np

from levare.aside import aside
from levare.dsp import Audio
from levare.engine import RATE
from levare.sounds import HOME
from levare.weights import weights

type Table = Any

LIBRARY = "who-plays"
FILE = HOME / LIBRARY / "mn10_as_mAP_471.pt"
# It was taught at 32,000 samples in a second, with looks of 1,024 every 320. At another rate a
# look that lasts the same has the same frequencies in the same places.
TAUGHT = 32_000
SIZE, HOP, LONG = (round(n * RATE / TAUGHT) for n in (1024, 320, 800))
CELL = 32  # looks in each moment that it tells apart: a third of a second
PIECE = 32  # moments that it hears at once, ten seconds, as it was taught
EDGE = 4  # and the first and the last ones, that it hears worse
BANDS = 128
HALVED = (2, 4, 7, 13)  # the blocks that look at half of what comes in
SOFT = 7  # from this block on, what bends each number is another curve
DEEP = 15  # blocks
NEAR = 1 << 16  # numbers that stay close to the processor
MOMENT = CELL * HOP  # samples
LASTS = (PIECE * CELL - 1) * HOP + SIZE  # samples of a piece
DATA = Path(__file__).parent / "data" / "cast.npz"
VOICES = {"sings": (27, 28, 32, 33), "raps": (0, 1, 2, 36)}  # places among its names
PLAYED = slice(137, 216)  # and those of the instruments
DOUBT = 1.5  # how much likelier one of them has to be, as a logit, for it to be no voice


def ready() -> bool:
    return FILE.exists()


@cache
def _known() -> dict[str, Table]:
    """The weights, each of the layers with what evens it out already in it."""
    kept = weights(FILE)
    for name in [name.removesuffix(".running_var") for name in kept if name.endswith("_var")]:
        scale = kept[f"{name}.weight"] / np.sqrt(kept[f"{name}.running_var"] + 1e-3)
        layer = f"{name[: name.rindex('.')]}.0"
        kept[f"{layer}.weight"] *= scale[:, None, None, None]
        kept[f"{layer}.bias"] = kept[f"{name}.bias"] - kept[f"{name}.running_mean"] * scale
    return kept


@cache
def _bands() -> Table:
    """How much of each frequency there is in each band, up to 15 kHz and as an ear spaces them."""

    def mel(hz: Any) -> Any:
        return 1127 * np.log(1 + hz / 700)

    step = mel(15_000) / (BANDS + 1)
    at = mel(TAUGHT / 1024 * np.arange(512))
    left = np.arange(BANDS)[:, None] * step
    tents = np.minimum((at - left) / step, (left + 2 * step - at) / step)
    # What is high counts for more: the difference between a sample and most of the one before.
    lean = np.abs(1 - 0.97 * np.exp(-2j * np.pi * np.arange(512) / 1024)) ** 2
    return (np.maximum(tents, 0) * lean).astype(np.float32)


def seen(mono: Audio) -> Table:
    """(bands, looks): how loud each band is in each hundredth of a second."""
    window = np.zeros(SIZE, np.float32)
    begin = (SIZE - LONG) // 2
    window[begin : begin + LONG] = np.hanning(LONG)
    looks = np.lib.stride_tricks.sliding_window_view(mono, SIZE)[::HOP]
    power = np.abs(np.fft.rfft(looks * window, axis=1)[:, :512]) ** 2 * (TAUGHT / RATE) ** 2
    return (np.log(_bands() @ power.T.astype(np.float32) + 1e-5) + 4.5) / 5


def _soft(x: Table) -> Table:
    return x * np.clip(x + 3, 0, 6) / 6


def _hard(x: Table) -> Table:
    return np.maximum(x, 0)


def _through(x: Table, name: str, step: int = 1) -> Table:
    """One layer: each cell of (channels, bands, looks) with what is around it."""
    kernel, bias = _known()[f"{name}.0.weight"], _known()[f"{name}.0.bias"]
    many, _, wide, _ = kernel.shape
    if wide == 1:
        flat = kernel[:, :, 0, 0] @ x.reshape(len(x), -1)
        return flat.reshape(many, *x.shape[1:]) + bias[:, None, None]
    bands, looks = x.shape[1:]
    padded = np.pad(x, ((0, 0), (wide // 2, wide // 2), (wide // 2, wide // 2)))
    out = np.zeros((many, -(-bands // step), -(-looks // step)), np.float32)
    # Each channel by itself, but in the first layer, where all come from one. Some of them at a
    # time, so that they stay close to the processor.
    size = max(1, NEAR // padded[0].size)
    for first in range(0, many, size):
        some = slice(first, first + size)
        seen, there = padded[some] if len(x) > 1 else padded, out[some]
        for i in range(wide):
            for j in range(wide):
                place = seen[:, i : i + bands : step, j : j + looks : step]
                there += kernel[some, 0, i, j, None, None] * place
    return out + bias[:, None, None]


def features(look: Table) -> Table:
    """(960, moments): what the network makes of it before it gives it a name."""
    known = _known()
    x = _soft(_through(look[None], "features.0", 2))
    for number in range(1, DEEP + 1):
        bend = _hard if number < SOFT else _soft
        name, layer, y = f"features.{number}.block", 0, x
        step = 2 if number in HALVED else 1
        if known[f"{name}.0.0.weight"].shape[2] == 1:
            y, layer = bend(_through(y, f"{name}.0")), 1
        y = bend(_through(y, f"{name}.{layer}", step))
        layer += 1
        gate = f"{name}.{layer}.conc_se_layers.0"
        if f"{gate}.fc1.weight" in known:
            level = _hard(known[f"{gate}.fc1.weight"] @ y.mean((1, 2)) + known[f"{gate}.fc1.bias"])
            level = known[f"{gate}.fc2.weight"] @ level + known[f"{gate}.fc2.bias"]
            y = y / (1 + np.exp(-level))[:, None, None]
            layer += 1
        y = _through(y, f"{name}.{layer}")
        x = x + y if x.shape == y.shape else y
    return _soft(_through(x, f"features.{DEEP + 1}")).mean(1)


def heard(audio: Audio) -> Table:
    """(960, moments) of a whole recording, ten seconds at a time and some of them at once. A
    silence before it begins or after it ends would change what it makes of all the rest, so each
    piece is full: the first and the last are inside, and what is shorter than one goes round."""
    _known()  # before any process is born, so that all of them share it
    many = -(-audio.shape[1] // MOMENT)
    last, inner = max(0, many - PIECE), PIECE - 2 * EDGE
    firsts = [*range(0, last, inner), last]
    turns = [0, *(first + EDGE for first in firsts[1:]), many]

    def piece(number: str) -> Table:
        first, begin, end = firsts[int(number)], *turns[int(number) : int(number) + 2]
        start = max(0, first * MOMENT - SIZE // 2)
        mono = np.resize(np.asarray(audio[:, start : start + LASTS]).mean(0), LASTS)
        loudest = max(0.05, float(np.abs(mono).max()))
        return features(seen(mono / loudest))[:, begin - first : end - first]

    work = aside(piece, map(str, range(len(firsts))), min(8, os.cpu_count() or 1))
    return np.concatenate([made for _, made in work], 1)


@cache
def _learnt() -> tuple[tuple[str, ...], Table, Table, Table, Table]:
    with np.load(DATA) as kept:
        names = tuple(str(name) for name in kept["names"])
        first, lean, last, bias = (
            kept[each].astype(np.float32) for each in ("first", "lean", "last", "bias")
        )
        return names, first, lean, last, bias


def _said(what: Table) -> Table:
    """How likely the network itself finds each of its 527 names, as logits."""
    known = _known()
    deep = _soft(known["classifier.2.weight"] @ what + known["classifier.2.bias"])
    return known["classifier.5.weight"] @ deep + known["classifier.5.bias"]


def players(what: Table) -> dict[str, float]:
    """How likely it is that each instrument plays, from what `heard` made of some moments."""
    names, first, lean, last, bias = _learnt()
    mean = what.mean(1)
    between = _hard(np.append(mean, _said(mean)[PLAYED]) @ first + lean)
    chances = 1 / (1 + np.exp(-(between @ last + bias)))
    return dict(zip(names, chances.tolist(), strict=True))


def does(what: Table) -> str:
    """What a voice does: it sings, or it raps, that when it is alone is to speak. Nothing if it is
    an instrument, for a sax or a flute that sings alone is easily taken for one."""
    said = _said(what.mean(1))
    chances = {way: max(said[list(places)]) for way, places in VOICES.items()}
    way = max(chances, key=lambda way: chances[way])
    return way if chances[way] > max(said[PLAYED]) - DOUBT else ""
