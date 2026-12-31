"""A bend of so many semitones is that many in every instrument, wherever its maker left the wheel:
at two semitones, five, twelve or twenty-four. And on its way it is where it was written."""

import sys

import numpy as np

from levare.audition import fundamental
from levare.engine import RATE, Sfz, Surge, render
from levare.score import Song

PLAYERS = {
    "trumpet, two": (Sfz("TrumpetSus.sfz"), "C5"),
    "tenor sax, five": (Sfz("Weresax/Programs/Sax.sfz"), "C4"),
    "clean guitar, twelve": (Sfz("emily_clean"), "E3"),
    "rock guitar, twelve": (Sfz("04-green_twang"), "E3"),
    "synth, two": (Surge("patches_factory/Leads/Sine Lead"), "C5"),
    "synth, twelve": (Surge("Giana Brotherz/Basses/Dark Notch"), "C4"),
    "synth, twenty-four": (Surge("Zoozither/Leads/Neustation"), "C4"),
}
PLACES = (0.25, 0.5, 0.75)  # of the way
BENDS = (-1.0, 2.0, 7.0, -12.0)
HELD = 0.6  # seconds, on each side of the bend
FALL, LONG = 12.0, 0.8  # semitones that it falls on the way that is measured, and seconds


def nearest(bent: float, far: float) -> float:
    """The last synth sounds in two octaves, and the meter takes now one and now the other."""
    return bent - 12 * np.sign(bent - far) if abs(far) < 12 and abs(bent - far) > 11 else bent


def main() -> bool:
    song, good = Song("bends", 60), True
    for name, (kind, note) in PLAYERS.items():
        for far in BENDS:
            track = song.track(f"{name} {far:g}", kind).note(0, note, 1.6, 100)
            track.bend((0, 0), (HELD, 0), (HELD + 0.1, far), (1.6, far))
        song.track(f"{name} falls", kind).note(0, note, 1.6, 100).bend(
            (0.2, 0), (0.2 + LONG, -FALL)
        )
    takes = render(song, say=lambda _: None, raw=True)
    for name in PLAYERS:
        said = []
        for far in BENDS:
            one = np.asarray(takes[f"{name} {far:g}"]).mean(0)
            a, b = (
                fundamental(one[round(at * RATE) : round((at + 0.35) * RATE)]) or 1.0
                for at in (0.2, HELD + 0.2)
            )
            said.append(nearest(12 * np.log2(b / a), far))
        fine = all(abs(s - far) < 0.25 for s, far in zip(said, BENDS, strict=True))
        one = np.asarray(takes[f"{name} falls"]).mean(0)
        start, *way = (
            fundamental(one[round((at - 0.03) * RATE) : round((at + 0.03) * RATE)]) or 1.0
            for at in (0.15, *(0.2 + LONG * np.array(PLACES)))
        )
        fell = [(12 * np.log2(hz / start), -FALL * at) for at, hz in zip(PLACES, way, strict=True)]
        off = [nearest(bent, far) - far for bent, far in fell]
        worst = max(off, key=abs)
        fine &= abs(worst) < 0.8
        good &= fine
        told = ", ".join(f"{far:+g} is {s:+.2f}" for s, far in zip(said, BENDS, strict=True))
        print(f"[{'ok  ' if fine else 'FAIL'}] {name}: {told}; falling, {worst:+.2f} away")
    return good


if __name__ == "__main__":
    sys.exit(not main())
