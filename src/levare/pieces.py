"""What a published piece of each style measures, for who has no recording to stand beside.

Five pieces were made after a recording, from its groove up, and a person approved each of them
beside it. The sixth was made by the skill alone: every check was green, and at the first
listening it was "simple, less lively, less clean". Beside a record of its style it had 10 dB less
in the lows, and drums that fell to nothing between two strokes, and nobody had told it. So here
is what such a record measures: numbers, and nothing that sounds. `tools/learn/pieces.py` made them.
"""

import json
from functools import cache
from pathlib import Path
from typing import Any, NamedTuple

import numpy as np

from levare.aim import CENTRES, Aim
from levare.files import ListenError
from levare.groove import ROWS, TENTHS, Groove, alone, pace

type Table = Any

DATA = Path(__file__).parent / "data" / "pieces.npz"
LEVELS = ("lufs", "lra", "peak", "moves", "strikes")
OTHERS = ("moves", "strikes")  # the levels that are kept of more pieces of its style
BANDS = 8  # of a groove
# How the facts of a piece lie in its row: the loop is the last one, for some go in threes.
LONG = {
    "curve": len(CENTRES), "sides": len(CENTRES), "slope": 1, "levels": len(LEVELS), "bpm": 1,
    "again": 1, "holes": len(ROWS), "grows": len(ROWS) * TENTHS, "wide": TENTHS,
}  # fmt: skip


class Piece(NamedTuple):
    name: str
    by: str
    styles: tuple[str, ...]  # the first is the one that it is asked for by
    who: str  # plays in it
    judged: bool  # a person has laid one made here beside it, or liked it, if it was made here
    lasts: float  # seconds
    aim: Aim
    groove: Groove
    like: Table  # its character, as `character.listening` gives it
    form: str = ""  # how it is counted, and a digit for each bar of what tells who comes and goes
    others: tuple[str, ...] = ()  # more of its style, that only say how far it goes


def row(aim: Aim, groove: Groove) -> Table:
    """The facts of a piece one after the other, to be kept."""
    if aim.sides is None or aim.levels is None:
        raise ValueError("a genre is no piece")
    levels = [aim.levels[name] for name in LEVELS]
    parts = (aim.curve, aim.sides, aim.slope, levels, groove.bpm, groove.again, groove.holes,
             groove.grows, groove.sides, groove.loop)  # fmt: skip
    return np.concatenate([np.ravel(part) for part in parts]).astype(np.float32)


@cache
def pieces() -> list[Piece]:
    with np.load(DATA) as kept:
        told, facts, like = json.loads(str(kept["told"])), kept["facts"], kept["like"]
    out = []
    for one, its, near in zip(told, facts, like.astype(np.float32), strict=True):
        cuts = np.cumsum(list(LONG.values()))
        *each, loop = np.split(its[~np.isnan(its)], cuts)
        at = dict(zip(LONG, each, strict=True))
        levels = dict(zip(LEVELS, at["levels"].astype(float).round(1).tolist(), strict=True))
        names, *some = zip(*one.pop("others"), strict=True) if one["others"] else ((),)
        others = dict(zip(OTHERS, some, strict=True)) if some else None
        aim = Aim(one["name"], at["curve"], float(at["slope"][0]), at["sides"], levels,
                  others=others)  # fmt: skip
        groove = Groove(
            float(at["bpm"][0]), loop.reshape(BANDS, -1), float(at["again"][0]), at["holes"],
            at["grows"].reshape(len(ROWS), TENTHS), at["wide"],
        )  # fmt: skip
        out.append(
            Piece(**one | {"styles": tuple(one["styles"]), "others": names}, aim=aim, groove=groove,
                  like=near / np.linalg.norm(near))
        )  # fmt: skip
    return out


def _plain(name: str) -> str:
    return "".join(letter for letter in name.lower() if letter.isalnum())


def of(style: str) -> Piece | None:
    """The piece of a style, or the one that is called so."""
    said = _plain(style)
    for piece in pieces():
        if said in {_plain(name) for name in (*piece.styles, piece.name)}:
            return piece
    return None


def beside(said: str) -> Piece:
    """The same for who asked for one, that is not a file: `disco-strings` is a disco."""
    if piece := of(said) or of(said.replace("-", " ").partition(" ")[0]):
        return piece
    styles = ", ".join(piece.styles[0] for piece in pieces())
    if Path(said).suffix or "/" in said:
        raise ListenError(f"no file {Path(said).absolute()} to sound like. Or a style: {styles}")
    raise ListenError(f"no published piece of the style {said}, only of: {styles}")


def _far(piece: Piece, what: str) -> str:
    """From where to where more pieces of its style go, for this one may be the odd one."""
    some = (piece.aim.others or {}).get(what)
    return f"; {len(some)} more of its style, {min(some):.1f} to {max(some):.1f}" if some else ""


def told(piece: Piece) -> list[str]:
    """All that is known of it, for who is about to write one."""
    from levare import character

    level = piece.aim.levels or {}
    minutes, seconds = divmod(round(piece.lasts), 60)
    third = " ".join(f"{hertz:.0f}:{much:.0f}" for hertz, much in
                     zip(CENTRES[::2], piece.aim.curve[::2], strict=True))  # fmt: skip
    return [
        f"{piece.styles[0]}, as {piece.name} is, by {piece.by}: {minutes}:{seconds:02},"
        f" {pace(piece.groove.bpm)}, {level['lufs']:.1f} LUFS",
        *["  Nobody has judged one made here beside it yet: trust it less"] * (not piece.judged),
        f"  who plays       {piece.who}",
        f"  character       {character.most(piece.like)}",
        f"  tone            {piece.aim.slope:.1f} dB/octave. In dB by hertz, {third}",
        f"  moves           {level['moves']:.1f} dB from its quiet moments to its loud ones"
        + _far(piece, "moves"),
        f"  strokes         {level['strikes']:.1f} dB over what goes on around them, where the"
        f" snare and the claps are{_far(piece, 'strikes')}",
        "",
        *([f"form, a digit for each bar {piece.form}", ""] if piece.form else []),
        *alone(piece.groove),
        "",
        f'Lay yours beside it: levare check out/NAME.wav --like "{piece.styles[0]}"',
    ]
