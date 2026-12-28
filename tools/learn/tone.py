"""Counts how far from the tone of its genre a recording usually is: what `genres.USUAL` says.
And how much it moves, `genres.MOVES`.

A slope is the middle of many recordings and none of them is on it. So before a piece is told that
it is far from pop, the recordings of pop are asked how far they are. OpenMIC-2018 is 20,000 pieces
of ten seconds of the Free Music Archive, with the genres that whoever made them gave them:
https://zenodo.org/records/1432913

uv run python tools/learn/tone.py OPENMIC [GENRE...]
"""

import ast
import csv
import random
import sys
from pathlib import Path
from typing import Any

import numpy as np

from levare.aim import BODY, CENTRES, Aim, of_genre, off, slope, spread
from levare.aside import aside
from levare.files import load
from levare.genres import CURVES, SLOPES
from levare.loudness import moves

type Table = Any

MOST = 400  # recordings of each
NAMES = {
    "electronic": "Techno House Dance Dubstep Trance Breakbeat Electronic Downtempo Chiptune IDM",
    "hiphop": "Hip-Hop Rap Nerdcore Wonky",
    "pop": "Pop Synth-Pop Power-Pop",
    "rock": "Rock Indie-Rock Garage Punk Psych-Rock Post-Rock Metal",
    "rnb": "Soul-RnB Funk Disco",
    "folk": "Folk Singer-Songwriter Americana Country Bluegrass",
    "jazz": "Jazz",
    "bigband": "Big-Band/Swing",
    "classical": "Classical Contemporary-Classical 20th-Century-Classical Composed-Music"
    " Chamber-Music Symphony Choral-Music Opera",
    "ambient": "Ambient",
    "funk": "Funk Disco Afrobeat",
    "reggae": "Reggae---Dub Reggae---Dancehall",
    "latin": "Latin-America Brazilian Latin Tango Cumbia Salsa",
    "blues": "Blues",
    "metal": "Metal Black-Metal Death-Metal Thrash Sludge Loud-Rock",
    "dnb": "Drum-&-Bass Jungle Breakcore---Hard",
}
# Whose lows are not the middle but the upper quarter: half of these recordings are somebody's room,
# with no bass, where 131 published pieces have 4 to 15 dB more under 125 Hz. Those of the other
# genres have their bass already.
DEEP = {"funk", "latin", "blues", "metal"}
# What goes by another name too, and has the tone of that one.
APART = {
    "Experimental", "Noise", "Avant-Garde", "Improv", "Drone", "Field-Recordings", "Sound-Collage",
    "Musique-Concrete", "Electroacoustic", "Lo-Fi", "Spoken", "Sound-Art", "Free-Jazz", "Glitch",
    "Unclassifiable",
}  # fmt: skip


def named(row: dict[str, str]) -> set[str]:
    try:
        some = ast.literal_eval(row["track_genres"])
    except (SyntaxError, ValueError):  # it has none
        return set()
    return {str(one["genre_title"]).replace(" ", "-") for one in some}


def tone(path: str) -> tuple[Table, float] | None:
    """How much it has of each band, level in the body, and how much it moves, unless nothing
    sounds."""
    audio = load(Path(path))
    if np.sqrt((audio**2).mean()) < 1e-3:
        return None
    power, _ = spread(audio)
    return power - power[BODY].mean(), moves(audio)


def middle(made: Table, genre: str) -> Table:
    """The curve that a genre goes by."""
    low = np.interp(np.log2(CENTRES), np.log2([125, 315]), [0.75, 0.5])
    deep = low if genre in DEEP else np.full(len(CENTRES), 0.5)
    return np.array([np.quantile(band, much) for band, much in zip(made.T, deep, strict=True)])


def main(folder: Path, only: list[str]) -> None:
    with (folder / "openmic-2018-metadata.csv").open() as file:
        rows = [(row["sample_key"], named(row)) for row in csv.DictReader(file)]
    random.Random(1).shuffle(rows)
    for genre in only or NAMES:
        # Music that floats has another name for each thing: it is nobody's pop nor jazz.
        apart = APART if genre == "ambient" else APART | {"Ambient"}
        mine = {*NAMES[genre].split()}
        some = [key for key, own in rows if own & mine and not own & apart][:MOST]
        files = [f"{folder}/audio/{key[:3]}/{key}.ogg" for key in some]
        asked = [one for _, one in aside(tone, files) if one is not None]
        made = np.array([one for one, _ in asked])
        to = of_genre(genre) if genre in SLOPES else None
        if genre in CURVES or not to:
            curve = middle(made, genre).round()
            print(f'    "{genre}": ({", ".join(f"{x + 0:.0f}" for x in curve)}),', flush=True)
            to = Aim(genre, curve, 0)
        tilt = np.array([slope(one) for one in made])
        far = np.array([off(one, to)[1] for one in made])
        tenths = ", ".join(f"{x:.1f}" for x in np.quantile(far, np.linspace(0, 1, 11)))
        low, high = np.quantile(tilt, (0.1, 0.9))
        said = f'    "{genre}": (({low:.1f}, {high:.1f}), ({tenths})),  # {len(far)}'
        print(f"{said}, slope {np.median(tilt):.1f}", flush=True)
        much = np.quantile([one for _, one in asked], np.linspace(0, 1, 11))
        print(f'    "{genre}": ({", ".join(f"{x:.1f}" for x in much)}),  # MOVES', flush=True)


if __name__ == "__main__":
    main(Path(sys.argv[1]), sys.argv[2:])
