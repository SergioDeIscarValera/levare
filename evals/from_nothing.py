"""A computer that has just been set up makes a piece: both players sound, in tune and mixed.

Needs `levare setup salamander` and the synths, and no more:
    levare run evals/from_nothing.py
"""

import sys
import tempfile

import numpy as np

from levare import fx
from levare.audition import fundamental
from levare.engine import RATE, Sfz, Surge, render
from levare.mix import Channel, Desk, Master
from levare.score import Song
from levare.session import produce

song = Song("From Nothing", 90, "C major")
song.form(("all", 4))
piano = song.track("piano", Sfz("salamander"))
piano.line(0, "C4:1 E4:1! G4:1 C5:1 | A4:2 F4:2 | G4:1 E4:1 D4:2 | C4:4")
song.track("pad", Surge("MKS-70 Warm Pad", set=(("a_filter_1_cutoff", 0.6),))).note(
    0, ["C3", "G3"], 16, 70
)
desk = Desk(
    channels={
        "piano": Channel(-4, fx=[fx.low_cut(40), fx.compress(-18, 2)], sends={"tank": -14}),
        "pad": Channel(-12),
    },
    returns={"tank": [fx.space("spring")]},
    master=Master(lufs=-16, genre="jazz"),
)


def wrong_notes() -> list[str]:
    audio = render(song, say=lambda _: None)["piano"].mean(0)
    found = []
    for on, off, key, _ in song.played(piano):
        hz = fundamental(audio[round((on + 0.1) * RATE) : round(off * RATE)])
        if hz is None or abs(12 * np.log2(hz / 440) + 69 - key) > 0.5:
            found.append(f"{key} at {on:.1f} s sounds at {hz} Hz")
    return found


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        fine = produce(song, desk, folder, lead="piano")
    if wrong := wrong_notes():
        print("[FAIL]", "; ".join(wrong))
    sys.exit(bool(wrong) or not fine)
