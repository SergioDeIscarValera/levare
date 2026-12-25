"""A white sheet to draw charts on, with numbers alone, that is kept as a PNG."""

import struct
import zlib
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import NDArray

type Values = NDArray[Any]
type Colour = tuple[int, int, int]

INK, SOFT, HAIR = (25, 25, 25), (102, 102, 102), (231, 231, 231)
LETTERS = Path(__file__).parent / "data" / "letters.npz"
# From dark to light in even steps for the eye: the `magma` of matplotlib, which is of all (CC0).
HEAT = [
    *((0, 0, 4), (28, 16, 68), (79, 18, 123), (129, 37, 129), (181, 54, 122)),
    *((229, 80, 100), (251, 135, 97), (254, 194, 135), (252, 253, 191)),
]


@lru_cache(maxsize=1)
def _letters() -> dict[str, Values]:
    with np.load(LETTERS) as kept:
        ink, ends, codes = kept["ink"], kept["ends"], kept["codes"]
    return {chr(c): ink[:, ends[i] : ends[i + 1]] / 255 for i, c in enumerate(codes)}


def heat(share: Values) -> Values:
    """Numbers from 0 to 1 as colours."""
    steps = np.linspace(0, 1, len(HEAT))
    table = np.stack([np.interp(np.linspace(0, 1, 256), steps, c) for c in np.transpose(HEAT)], 1)
    return table.astype(np.float32)[(share.clip(0, 1) * 255).astype(np.uint8)]


def even_steps(low: float, high: float, most: int) -> Values:
    """Round numbers between two, and no more than `most`."""
    rough = (high - low) / most
    size = 10 ** np.floor(np.log10(rough))
    step = next(size * by for by in (1, 2, 5, 10) if size * by >= rough)
    return np.arange(np.ceil(low / step), np.floor(high / step) + 1) * step


class Sheet:
    def __init__(self, wide: int, high: int) -> None:
        self.ink = np.full((high, wide, 3), 255, np.float32)

    def blend(self, top: int, left: int, cover: Values, colour: Colour) -> None:
        """Paint over what there is, as much as `cover` says for each pixel, from 0 to 1."""
        top, left = max(0, top), max(0, left)
        place = self.ink[top : top + cover.shape[0], left : left + cover.shape[1]]
        cover = cover[: place.shape[0], : place.shape[1], None]
        place += (np.array(colour, np.float32) - place) * cover.astype(np.float32)

    def width(self, said: str) -> int:
        return sum(_letters().get(letter, _letters()["?"]).shape[1] for letter in said)

    def text(self, x: float, y: float, said: str, colour: Colour = SOFT, lean: float = 0) -> None:
        """A line of text whose middle is at `y`. It starts at `x`, or with a `lean` of 1 it ends
        there. A letter that the font does not have is a question mark."""
        known = _letters()
        if said:
            cover = np.concatenate([known.get(letter, known["?"]) for letter in said], axis=1)
            left = round(x - lean * cover.shape[1])
            self.blend(round(y) - 9, left, cover[:, max(0, -left) :], colour)

    def save(self, out: Path) -> None:
        pixels = self.ink.round().astype(np.uint8)
        high, wide, _ = pixels.shape
        # Each row as what changes from the one above, which packs into less.
        rows = np.diff(pixels.reshape(high, -1), axis=0, prepend=np.zeros((1, 3 * wide), np.uint8))
        rows = np.concatenate([np.full((high, 1), 2, np.uint8), rows], axis=1)
        head = struct.pack(">2I5B", wide, high, 8, 2, 0, 0, 0)
        parts = ((b"IHDR", head), (b"IDAT", zlib.compress(rows.tobytes(), 6)), (b"IEND", b""))
        framed = [
            struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
            for kind, data in parts
        ]
        out.write_bytes(b"\x89PNG\r\n\x1a\n" + b"".join(framed))


@dataclass
class Plot:
    """A part of the sheet with its two scales."""

    sheet: Sheet
    left: int
    top: int
    wide: int
    high: int
    across: tuple[float, float]
    up: tuple[float, float]

    def x(self, value: Any) -> Any:
        low, high = self.across
        return self.left + (np.asarray(value) - low) / (high - low) * self.wide

    def y(self, value: Any) -> Any:
        low, high = self.up
        return self.top + self.high - (np.asarray(value) - low) / (high - low) * self.high

    def fill(self, colours: Values) -> None:
        """Colours for each pixel of the plot, from the top down."""
        self.sheet.ink[self.top : self.top + self.high, self.left : self.left + self.wide] = colours

    def between(self, above: Values, below: Values, colour: Colour) -> None:
        """Paint between two heights in pixels, given for each column. Where they are not numbers
        there is nothing."""
        rows = np.arange(self.top, self.top + self.high)[:, None]
        cover = np.minimum(below, rows + 1) - np.maximum(above, rows)
        self.sheet.blend(self.top, self.left, np.nan_to_num(cover).clip(0, 1), colour)

    def line(self, xs: Values, ys: Values, colour: Colour, thick: float = 2, dash: int = 0) -> None:
        edges = np.arange(self.left, self.left + self.wide + 1)
        heights = np.interp(edges, self.x(xs), self.y(ys), left=np.nan, right=np.nan)
        above = np.minimum(heights[:-1], heights[1:]) - thick / 2
        below = np.maximum(heights[:-1], heights[1:]) + thick / 2
        if dash:
            above[edges[:-1] // dash % 3 == 2] = np.nan
        self.between(above, below, colour)

    def upright(self, value: float, colour: Colour) -> None:
        column = min(round(float(self.x(value))), self.left + self.wide - 1)
        self.sheet.blend(self.top, column, np.ones((self.high, 1)), colour)

    def level(self, value: float, colour: Colour) -> None:
        self.sheet.blend(round(float(self.y(value))), self.left, np.ones((1, self.wide)), colour)

    def name(self, said: str) -> None:
        self.sheet.text(self.left, self.top - 12, said, INK)

    def below(self, values: Iterable[float], said: Sequence[str] | None = None) -> None:
        for index, value in enumerate(values):
            word = said[index] if said else f"{value:g}"
            self.sheet.text(float(self.x(value)), self.top + self.high + 13, word, lean=0.5)

    def beside(
        self, values: Iterable[float], said: Sequence[str] | None = None, lines: bool = False
    ) -> None:
        for index, value in enumerate(values):
            if lines:
                self.level(value, HAIR)
            word = said[index] if said else f"{value:g}"
            self.sheet.text(self.left - 8, float(self.y(value)), word, lean=1)
