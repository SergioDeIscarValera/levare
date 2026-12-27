"""Counts how far from the tone of its genre a recording usually is: what `genres.USUAL` says.

A slope is the middle of many recordings and none of them is on it. So before a piece is told that
it is far from pop, the recordings of pop are asked how far they are. OpenMIC-2018 is 20,000 pieces
of ten seconds of the Free Music Archive, with the genres that whoever made them gave them:
https://zenodo.org/records/1432913

uv run python tools/learn/tone.py OPENMIC
"""

import ast
import csv
import random
import sys
from pathlib import Path
from typing import Any

import numpy as np

from levare.aim import of_genre, off, slope, spread
from levare.aside import aside
from levare.files import load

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
}
# What goes by another name too, and has the tone of that one.
APART = {
    "Experimental", "Noise", "Avant-Garde", "Improv", "Drone", "Field-Recordings", "Sound-Collage",
    "Musique-Concrete", "Electroacoustic", "Lo-Fi", "Spoken", "Sound-Art", "Free-Jazz", "Ambient",
    "Glitch", "Unclassifiable",
}  # fmt: skip


def named(row: dict[str, str]) -> set[str]:
    try:
        some = ast.literal_eval(row["track_genres"])
    except (SyntaxError, ValueError):  # it has none
        return set()
    return {str(one["genre_title"]).replace(" ", "-") for one in some}


def main(folder: Path) -> None:
    with (folder / "openmic-2018-metadata.csv").open() as file:
        rows = [(row["sample_key"], named(row)) for row in csv.DictReader(file)]
    random.Random(1).shuffle(rows)
    for genre, names in NAMES.items():
        to = of_genre(genre)

        def tone(key: str, to: Any = to) -> tuple[float, float] | None:
            audio = load(folder / "audio" / key[:3] / f"{key}.ogg")
            if np.sqrt((audio**2).mean()) < 1e-3:
                return None
            power, _ = spread(audio)
            return off(power, to)[1], slope(power)

        some = [key for key, own in rows if own & set(names.split()) and not own & APART][:MOST]
        far, tilt = np.array([made for _, made in aside(tone, some) if made]).T
        tenths = ", ".join(f"{x:.1f}" for x in np.quantile(far, np.linspace(0, 1, 11)))
        low, high = np.quantile(tilt, (0.1, 0.9))
        print(f'    "{genre}": (({low:.1f}, {high:.1f}), ({tenths})),  # {len(far)}', flush=True)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
