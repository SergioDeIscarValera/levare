"""Draws the letters of the picture that `ear` leaves, from the font of the README.

uv run --with fonttools --with brotli --with freetype-py python tools/art/letters.py
"""

import io
from pathlib import Path

import freetype
import numpy as np
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

ROOT = Path(__file__).resolve().parents[2]
FONT = Path(__file__).parent / "fonts" / "sans.woff2"
OUT = ROOT / "src" / "levare" / "data" / "letters.npz"
SIZE, HIGH, BASE = 14, 18, 14  # pixels: the letters, their row and where they stand in it


def main() -> None:
    font = instancer.instantiateVariableFont(TTFont(FONT), {"wght": 500})
    font.flavor = None
    plain = io.BytesIO()
    font.save(plain)
    plain.seek(0)
    face = freetype.Face(plain)
    face.set_pixel_sizes(0, SIZE)
    codes = [c for c in (*range(32, 127), *range(161, 256)) if face.get_char_index(c)]
    cells = []
    for code in codes:
        face.load_char(chr(code), freetype.FT_LOAD_RENDER)
        glyph = face.glyph
        shape = glyph.bitmap
        ink = np.array(shape.buffer, np.uint8).reshape(shape.rows, shape.width)
        cell = np.zeros((HIGH, round(glyph.advance.x / 64)), np.uint8)
        top, left = BASE - glyph.bitmap_top, max(0, glyph.bitmap_left)
        ink = ink[max(0, -top) :, : cell.shape[1] - left]
        top = max(0, top)
        ink = ink[: HIGH - top]
        cell[top : top + ink.shape[0], left : left + ink.shape[1]] = ink
        cells.append(cell)
    ends = np.cumsum([0, *(cell.shape[1] for cell in cells)])
    np.savez_compressed(OUT, codes=np.array(codes), ends=ends, ink=np.concatenate(cells, axis=1))
    print(OUT, OUT.stat().st_size, "bytes,", len(codes), "letters")


if __name__ == "__main__":
    main()
