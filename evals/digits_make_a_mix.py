"""Mixes the examples three ways: every part as loud as the others, by hand as they are written, and
from a digit for each part. How much of the tune an ear that does not know the piece follows in
each, and how far the faders that come out of the digits are from the ones that were set by hand.

uv run python evals/digits_make_a_mix.py
"""

import sys
from dataclasses import replace
from typing import Any

import numpy as np
from heard_is_written import EXAMPLES, written

from levare.engine import render
from levare.hear import followed
from levare.mix import Channel, Desk, mixdown
from levare.score import Song

# What `craft.md` gives to each kind of part, by genre. The leads that are not here get a 9.
ROCK = {
    **{"kick": 7, "bass": 7, "upright": 7, "snare": 6, "toms": 5, "hats": 3, "cymbals": 3},
    **{"chop": 4, "rhodes": 4, "organ": 3, "harmony": 4, "baritone": 4, "trumpets": 4},
    **{"trombones": 3, "timpani": 3, "strings": 2, "shiver": 2},
}
HOUSE = {
    **{"kick": 9, "bass": 8, "vibes": 7, "snare": 7, "hats": 6, "percussion": 6, "cymbals": 4},
    **{"pluck": 7, "stab": 6, "pad": 6},
}
JAZZ = {
    **{"bassoon": 8, "upright": 8, "bass": 6, "rhodes": 6, "kick": 5, "snare": 6, "hats": 4},
    **{"cymbals": 5, "horn": 4, "harp": 4, "timpani": 2, "inner strings": 4, "low strings": 4},
}
ROLES = {"rock": ROCK, "electronic": HOUSE}


def clear(song: Song, desk: Desk, leads: list[str], takes: Any) -> tuple[float, dict[str, float]]:
    made = mixdown(song, desk, takes, lambda *_: None)
    tune = [note for name in leads for note in song.tracks[name].notes]
    digits = [digit for digit in followed(song, tune, made.master) if digit >= 0]
    return float(np.mean(digits)), made.balance.levels if made.balance else {}


def main() -> bool:
    rows = []
    for path in sorted(EXAMPLES.glob("*.py")):
        song, desk, leads = written(path)
        roles = ROLES.get(desk.master.genre, JAZZ)
        takes = render(song, lambda *_: None)

        def told(make: Any, desk: Desk = desk) -> Desk:
            return replace(desk, channels={n: make(n, c) for n, c in desk.channels.items()})

        def digit(name: str, channel: Channel, roles: dict[str, int] = roles) -> Channel:
            return replace(channel, heard=roles.get(name, 9))

        flat = clear(song, told(lambda _, c: replace(c, level=-10.0)), leads, takes)[0]
        hand = clear(song, desk, leads, takes)[0]
        solved, faders = clear(song, told(digit), leads, takes)
        gaps = np.array([faders[name] - desk.channels[name].level for name in faders])
        still = np.array([-10.0 - desk.channels[name].level for name in faders])
        off, none = (float(np.abs(x - np.median(x)).mean()) for x in (gaps, still))
        rows.append([flat, hand, solved, off, none])
        print(
            f"{path.stem:20} tune followed, of 9: flat {flat:.1f}, by hand {hand:.1f}, "
            f"from digits {solved:.1f}. Faders {off:.1f} dB from the hand, {none:.1f} if flat"
        )
        print(
            "   "
            + "  ".join(f"{n} {v:.0f}/{desk.channels[n].level:.0f}" for n, v in faders.items())
        )
    flat, hand, solved, off, none = np.mean(rows, 0)
    print(f"all: flat {flat:.1f}, by hand {hand:.1f}, from digits {solved:.1f}. {off:.1f} dB")
    return bool(solved > hand - 0.3 and solved > flat and off < none)


if __name__ == "__main__":
    sys.exit(not main())
