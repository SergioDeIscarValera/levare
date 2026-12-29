"""Says what a recording is like, in the words that somebody would use: raw, tender, hypnotic.

The network that listens is CLAP, of LAION: Yusong Wu, Ke Chen, Tianyu Zhang, Yuchen Hui, Marianna
Nezhurina, Taylor Berg-Kirkpatrick and Shlomo Dubnov taught two networks at once, one that hears and
one that reads, until a recording and the sentence that tells what it is end up near each other.
What is here does the sums of the one that hears. The one that reads has already read all the words
that matter, in `tools/learn/character.py`, and what it made of them is in `data/character.npz`.
"""

import itertools
from collections.abc import Iterable, Iterator, Mapping, Sequence
from functools import cache, lru_cache, partial
from pathlib import Path
from typing import Any

import numpy as np

from levare.apart import bent
from levare.aside import Task, tasks
from levare.dsp import Audio, power
from levare.engine import RATE
from levare.kept import kept
from levare.loudness import loudness
from levare.sounds import HOME
from levare.weights import views

type Table = Any

LIBRARY = "character"
FILE = HOME / LIBRARY / "character.safetensors"
SIZE, HOP = 1024, 480
BANDS = 64
LOWEST, HIGHEST = 50, 14_000  # Hz
LOOKS = 1001
FEW = 32  # of them that are taken at once
PIECE = (LOOKS - 1) * HOP  # samples that it hears at once, ten seconds
FOLDS = 4  # the ten seconds are cut in so many, one over another, to make a square of 256
SIDE = 256
PATCH = 4
DEPTHS, HEADS = (2, 2, 12, 2), (4, 8, 16, 32)
NEAR = 1 << 16  # numbers that stay close to the processor
AT_ONCE = 256  # places that think at once: for each time, all that they know comes from far
TOGETHER = 3  # pieces that one process hears at once, layer by layer
LAYER = 4  # large tables that are at work at once
PANE = 8  # places on each side of what asks at once
MANY = 12  # pieces that tell what a long recording is like
QUIETEST = -60.0  # LUFS: under this there is nobody
# The power that each band has in an empty room, white and 60 dB under the music. The network hears
# down to -100, where nobody does: a hiss at -65 took a piano from 26 of a hundred smoky to 4.
AIR = 3.3e-7
FAINTEST = 0.01  # of the power of the loudest of them
EVEN = -14.0  # LUFS that all are heard at: the same music 12 dB softer is a third less heavy to it


DATA = Path(__file__).parent / "data" / "character.npz"
MOST, LEAST, GAPS = 10, 6, 5  # words that are said of each
FAR = 15  # places of a hundred, for a gap to be told
SAYS = "out of a hundred songs of all kinds, how many are less so"


def ready() -> bool:
    return FILE.exists()


class Tables(Mapping[str, Table]):
    """The weights. The large ones came in whole numbers, and how much one of them is, by rows.
    They are four times as large when they are ready to be used, and stay on the disk until they
    are: only those of the layer that is at work are held."""

    def __init__(self, path: Path) -> None:
        there = views(path)
        self.there = {
            name: table if f"{name}.step" in there else table.astype(np.float32)
            for name, table in there.items()
        }
        self.large = lru_cache(LAYER)(self._large)

    def _large(self, name: str) -> Table:
        return self.there[name] * self.there[f"{name}.step"]

    def __getitem__(self, name: str) -> Table:
        return self.large(name) if f"{name}.step" in self.there else self.there[name]

    def __iter__(self) -> Iterator[str]:
        return (name for name in self.there if not name.endswith(".step"))

    def __len__(self) -> int:
        return sum(1 for _ in self)


def _some(many: int, cells: int) -> Iterator[slice]:
    """A few rows at once, each with so many numbers."""
    step = max(1, NEAR // cells)
    return (slice(at, at + step) for at in range(0, many, step))


@cache
def _known() -> Mapping[str, Table]:
    return Tables(FILE)


@cache
def _bands() -> Table:
    """How much of each frequency there is in each band, spaced as Slaney's ear: even up to 1 kHz
    and by the same ratio from there on, and each with the same area."""
    linear, ratio = 200 / 3, np.log(6.4) / 27

    def mel(hz: Any) -> Any:
        return np.where(hz < 1000, hz / linear, 15 + np.log(np.maximum(hz, 1000) / 1000) / ratio)

    def hertz(at: Any) -> Any:
        return np.where(at < 15, at * linear, 1000 * np.exp(ratio * (at - 15)))

    edges = hertz(np.linspace(mel(LOWEST), mel(HIGHEST), BANDS + 2))
    at, rise = np.linspace(0, 24_000, SIZE // 2 + 1), np.diff(edges)
    up = (at - edges[:-2, None]) / rise[:-1, None]
    down = (edges[2:, None] - at) / rise[1:, None]
    area = 2 / (edges[2:] - edges[:-2])
    return (np.maximum(0, np.minimum(up, down)) * area[:, None]).astype(np.float32)


@cache
def _wider() -> tuple[Table, Table]:
    """For each of 1,024 looks, the four of the 1,001 around it and how much of each: a cubic."""
    wide = SIDE * FOLDS
    at = np.arange(wide) * (LOOKS - 1) / (wide - 1)
    first = np.floor(at).astype(int)
    off = np.abs(at[:, None] - (first[:, None] + np.arange(-1, 3)))
    near = (1.25 * off - 2.25) * off * off + 1
    far = ((-0.75 * off + 3.75) * off - 6) * off + 3
    places = np.clip(first[:, None] + np.arange(-1, 3), 0, LOOKS - 1)
    return places, np.where(off <= 1, near, far).astype(np.float32)[:, :, None]


def seen(mono: Audio) -> Table:
    """The square that the network looks at, (256, 256): each quarter of its height is two seconds
    and a half, with the low bands first."""
    known, padded = _known(), np.pad(mono, SIZE // 2, "reflect")
    window = np.hanning(SIZE + 1)[:-1].astype(np.float32)
    looks = np.lib.stride_tricks.sliding_window_view(padded, SIZE)[::HOP]
    parts = np.empty((len(looks), SIZE // 2 + 1), np.float32)
    for at in range(0, len(looks), FEW):
        parts[at : at + FEW] = np.abs(np.fft.rfft(looks[at : at + FEW] * window, axis=1)) ** 2
    loud = 10 * np.log10(parts @ _bands().T + AIR)
    even = known["batch_norm.weight"] / np.sqrt(known["batch_norm.running_var"] + 1e-5)
    loud = (loud - known["batch_norm.running_mean"]) * even + known["batch_norm.bias"]
    places, much = _wider()
    wide = (loud[places] * much).sum(1)
    return wide.reshape(FOLDS, SIDE, BANDS).transpose(0, 2, 1).reshape(SIDE, SIDE)


def _evened(x: Table, name: str) -> Table:
    """Each place with the same weight as the others, whatever is in it."""
    scale, bias = _known()[f"{name}.weight"], _known()[f"{name}.bias"]
    out = np.empty_like(x)
    rows, made = x.reshape(-1, x.shape[-1]), out.reshape(-1, x.shape[-1])
    for some in _some(*rows.shape):
        y = rows[some] - rows[some].mean(-1, keepdims=True)
        y /= np.sqrt(np.square(y).mean(-1, keepdims=True) + 1e-5)
        y *= scale
        np.add(y, bias, out=made[some])
    return out


def _summed(x: Table, name: str) -> Table:
    known = _known()
    out = x.reshape(-1, x.shape[-1]) @ known[f"{name}.weight"].T
    if f"{name}.bias" in known:
        out += known[f"{name}.bias"]
    return out.reshape(*x.shape[:-1], -1)


def _thought(x: Table, name: str) -> None:
    """Each place by itself makes four times as many numbers, and of them what it adds to its own.
    In place."""
    rows = x.reshape(-1, x.shape[-1])
    for some in _some(len(rows), NEAR // AT_ONCE):
        one = _summed(_evened(rows[some], f"{name}.layernorm_after"), f"{name}.intermediate.dense")
        flat = one.reshape(-1)
        for few in _some(len(flat), 4):
            bent(flat[few])
        rows[some] += _summed(one, f"{name}.output.dense")


@cache
def _apart() -> Table:
    """For each two places of a pane, which of the 225 ways of being apart theirs is."""
    row, column = (at.ravel() for at in np.indices((PANE, PANE)))
    down, along = (at[:, None] - at + PANE - 1 for at in (row, column))
    return down * (2 * PANE - 1) + along


@cache
def _strangers(side: int) -> Table:
    """In the panes that the turn left with places from two ends, who is not to ask whom."""
    at = np.arange(side)
    region = (at >= side - PANE).astype(int) + (at >= side - PANE // 2)
    panes = _panes((region[:, None] * 3 + region)[:, :, None])[:, :, 0]
    return np.where(panes[:, None, :] != panes[:, :, None], np.float32(-100), np.float32(0))


def _panes(x: Table) -> Table:
    """(side, side, channels) in squares of eight by eight: (panes, 64, channels)."""
    side, _, deep = x.shape
    rows = x.reshape(side // PANE, PANE, side // PANE, PANE, deep)
    return rows.transpose(0, 2, 1, 3, 4).reshape(-1, PANE * PANE, deep)


def _whole(panes: Table, side: int) -> Table:
    rows = panes.reshape(side // PANE, side // PANE, PANE, PANE, -1)
    return rows.transpose(0, 2, 1, 3, 4).reshape(side, side, -1)


def _asked(x: Table, name: str, heads: int, turned: bool) -> Table:
    """Each place asks the ones of its pane what they know, in several ways at once."""
    side, deep = len(x), x.shape[2]
    turned = turned and side > PANE
    half = PANE // 2 if turned else 0
    panes = _panes(np.roll(x, (-half, -half), (0, 1)))
    table = _known()[f"{name}.self.relative_position_bias_table"]
    places, told = table[_apart()].transpose(2, 0, 1), np.empty_like(panes)
    for some in _some(len(panes), heads * PANE**4 // 4):
        want, have, give = (
            _summed(panes[some], f"{name}.self.{part}")
            .reshape(-1, PANE * PANE, heads, deep // heads)
            .transpose(0, 2, 1, 3)
            for part in ("query", "key", "value")
        )
        score = want @ have.transpose(0, 1, 3, 2)
        score /= np.sqrt(np.float32(deep // heads))
        score += places
        if turned:
            score += _strangers(side)[some, None]
        score -= score.max(-1, keepdims=True)
        np.exp(score, out=score)
        score /= score.sum(-1, keepdims=True)
        out = (score @ give).transpose(0, 2, 1, 3).reshape(-1, PANE * PANE, deep)
        told[some] = _summed(out, f"{name}.output.dense")
    return np.roll(_whole(told, side), (half, half), (0, 1))


def features(squares: list[Table]) -> Table:
    """The 512 numbers that say what each ten seconds are like, of length one. All of them go
    through a layer before any goes through the next one, that has to be brought from far."""
    known, side = _known(), SIDE // PATCH
    kernel = known["patch_embed.proj.weight"]
    kernel = kernel.reshape(len(kernel), -1).T
    x = np.empty((len(squares), side, side, kernel.shape[1]), np.float32)
    for own, square in zip(x, squares, strict=True):
        cells = square.reshape(side, PATCH, side, PATCH).transpose(0, 2, 1, 3)
        cells = cells.reshape(side, side, -1) @ kernel + known["patch_embed.proj.bias"]
        own[:] = _evened(cells, "patch_embed.norm")
    for stage, (depth, heads) in enumerate(zip(DEPTHS, HEADS, strict=True)):
        for number in range(depth):
            name = f"layers.{stage}.blocks.{number}"
            for own in x:
                one = _evened(own, f"{name}.layernorm_before")
                own += _asked(one, f"{name}.attention", heads, number % 2 == 1)
            _thought(x, name)
        if stage < len(DEPTHS) - 1:
            four = [x[:, row::2, column::2] for column in range(2) for row in range(2)]
            name = f"layers.{stage}.downsample"
            x = _summed(_evened(np.concatenate(four, 3), f"{name}.norm"), f"{name}.reduction")
    deep = _evened(x, "norm").mean((1, 2))
    out = _summed(np.maximum(0, _summed(deep, "linear1")), "linear2")
    return out / np.linalg.norm(out, axis=1, keepdims=True)


def _looks(audio: Audio, spans: Iterable[tuple[int, int]]) -> Task[Table]:
    """What each of those stretches is like, ten seconds at most and at one loudness for all."""
    gain = np.float32(10 ** ((EVEN - max(loudness(audio), QUIETEST)) / 20))

    def some(these: tuple[tuple[int, int], ...]) -> Table:
        monos = [np.asarray(audio[:, at:to]).mean(0) for at, to in these]
        # What is short goes round.
        return features([seen(np.resize(mono, PIECE) * gain) for mono in monos])

    return Task(
        [partial(some, these) for these in itertools.batched(spans, TOGETHER)], np.concatenate
    )


def _pieces(audio: Audio) -> Task[Table]:
    size = audio.shape[1]
    many = min(MANY, max(1, round(size / PIECE)))
    starts = np.linspace(0, max(0, size - PIECE), many).astype(int).tolist()
    loud = [power(audio[:, at : at + PIECE]) for at in starts]
    kept = [at for at, own in zip(starts, loud, strict=True) if own >= max(loud) * FAINTEST]
    return _looks(audio, [(at, at + PIECE) for at in kept])


def passing(audio: Audio, seconds: Sequence[tuple[float, float]]) -> Task[Table]:
    """(stretches, 512): what each section is like, by the ten seconds in the middle of it."""
    spans = []
    for begin, end in seconds:
        start, stop = round(begin * RATE), min(round(end * RATE), audio.shape[1])
        start = max(0, min(start, stop - RATE))  # a second at least
        spans.append((at := start + max(0, stop - start - PIECE) // 2, min(at + PIECE, stop)))
    return _looks(audio, spans)


def heard(audio: Audio) -> Table:
    """(pieces, 512): what each ten seconds are like, and of a long recording twelve of them. The
    ones that are nearly silent say nothing of it: what dies away sounds like an old record."""
    return next(tasks([_pieces(audio)]))


def listening(audio: Audio) -> Task[Table]:
    """What all of it is like, 512 numbers of length one, for who has more to do at once. There is
    nothing to do if it was done before."""

    def task() -> Task[Table]:
        parts, joined = _pieces(audio)

        def mean(made: list[Table]) -> Table:
            what = joined(made).mean(0)
            return what / np.linalg.norm(what)

        return Task(parts, mean)

    return kept(audio, "like", task, FILE)


@cache
def _read() -> dict[str, Table]:
    with np.load(DATA) as kept:
        return {name: kept[name] for name in kept.files}


def _near(what: Table) -> tuple[Table, Table]:
    """For each word, out of a hundred songs how many are less so, and how far it is from the one
    in the middle, that tells apart two that are both the first."""
    read = _read()
    near = read["table"].astype(np.float32) @ what
    near -= near[: int(read["many"])].mean()
    steps = read["steps"]
    hundred = np.linspace(0, 100, len(steps))
    places = np.array([np.interp(a, some, hundred) for a, some in zip(near, steps.T, strict=True)])
    tenth = len(steps) // 10
    return places, (near - steps[len(steps) // 2]) / (steps[-1 - tenth] - steps[tenth])


def places(what: Table) -> dict[str, float]:
    """Of each word, out of a hundred songs of all kinds how many are less so."""
    return dict(zip(_read()["words"].tolist(), _near(what)[0].tolist(), strict=True))


def most(what: Table, many: int = 5) -> str:
    """The words that it is most, in a line."""
    (at, far), words = _near(what), _read()["words"]
    return ", ".join(f"{words[i]} {at[i]:.0f}" for i in np.argsort(-far)[:many])


def told(what: Table) -> list[str]:
    """What it is most, what it is least, and the rest of the words, to read: whoever changes a
    piece to make it tender has to see tender move before it is among the first."""
    (at, far), words = _near(what), _read()["words"]
    order = np.argsort(-far)

    def said(some: Table) -> str:
        return ", ".join(f"{words[i]} {at[i]:.0f}" for i in some)

    return [
        f"character, {SAYS}",
        f"  most    {said(order[:MOST])}",
        f"  least   {said(order[: -LEAST - 1 : -1])}",
        f"  others  {said(order[MOST:-LEAST])}",
    ]


def alike(one: Table, other: Table) -> float:
    """1 for the same, 0 for two songs taken at random."""
    middle = _read()["middle"]
    a, b = one - middle, other - middle
    return float(a @ b / np.linalg.norm(a) / np.linalg.norm(b))


def against(theirs: Table, yours: Table) -> list[str]:
    """What one is and the other is not, to read: the gaps that are farthest first."""
    (its, far), (own, away), read = _near(theirs), _near(yours), _read()
    words, gap = read["words"], away - far
    near = alike(theirs, yours)
    more = np.interp(near, read["alike"], np.linspace(0, 100, len(read["alike"])))

    def said(some: Table) -> str:
        return ", ".join(f"{words[i]} {its[i]:.0f} ({own[i]:.0f})" for i in some)

    def gaps(order: Table, sign: int) -> str:
        some = [i for i in order if sign * (own[i] - its[i]) >= FAR][:GAPS]
        return said(some) or "nothing"

    return [
        f"character, {SAYS}: theirs (yours)",
        "  it is most      " + said(np.argsort(-far)[:GAPS]),
        "  yours lacks     " + gaps(np.argsort(gap), -1),
        "  yours has over  " + gaps(np.argsort(-gap), 1),
        f"  character alike {near:.2f}, more than {more:.0f} of a hundred pairs of songs",
    ]
