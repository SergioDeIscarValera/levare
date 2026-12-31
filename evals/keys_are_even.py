"""Whether a scale is a scale: how far each key is from the loudness of those around it, when it is
heard, and how far it is from its note, in the samplers that the skill names: as they were recorded,
and as they are played. A minute.

uv run python evals/keys_are_even.py
"""

import sys

import numpy as np
from stronger_is_louder import named

from levare.audition import compass, out_of_tune, speaks
from levare.engine import RATE, Sfz, facts, render
from levare.loudness import loudness
from levare.score import Song
from levare.touch import uneven

STRONG, EACH, BEFORE = (60, 95), 1.6, 0.25
FAR, LATE = 1.5, 45.0  # dB, and milliseconds: as the root of the mean square
SOUR = 8.0  # cents that nine keys of ten have to be within


def scale(
    kind: Sfz, keys: list[int], raw: bool, rings: bool, octave: int = 0
) -> tuple[float, float, float]:
    """dB off the keys around, ms off the usual moment, and the cents that nine of ten are within.
    In what still rings when the next key is struck, nothing before it can be told apart."""
    song = Song("scale", 60)
    track = song.track("one", kind)
    for i, (strength, key) in enumerate((v, key) for v in STRONG for key in keys):
        track.note(1 + i * EACH, key, 1.2, strength)
    song.end = 2 + len(STRONG) * len(keys) * EACH
    audio = render(song, lambda _: None, raw=raw)["one"]
    audio /= np.abs(audio).max()
    starts = [round((1 + i * EACH) * RATE) for i in range(len(STRONG) * len(keys))]
    loud = np.array([loudness(audio[:, at : at + round(1.2 * RATE)]) for at in starts])
    lead = 0 if rings else round(BEFORE * RATE)
    moment = [speaks(audio[:, at - lead : at + round(0.6 * RATE)]) for at in starts]
    off = [uneven(keys, row[None])[0] for row in loud.reshape(len(STRONG), -1)]
    # What sounds, that may be an octave away from its key. Pianos are wide at both ends.
    notes = [key - octave for _ in STRONG for key in keys]
    cents = [
        out_of_tune(audio[:, at - lead : at + RATE].mean(0), key)
        for at, key in zip(starts, notes, strict=True)
        if 36 <= key <= 84
    ]
    sour = np.abs([one for one in cents if np.isfinite(one)] or [0.0])
    return (
        float(np.std(off)),
        float(np.nanstd(np.clip(moment, 0, 1000 * BEFORE + 300))),
        float(np.percentile(sour, 90)),
    )


def main() -> int:
    failed = 0
    for kind in named():
        known = facts(kind)
        if not known["even"]:
            print(f"{kind.name:44} has nothing to be evened")
            continue
        # What it plays is written an octave away from its keys, in some libraries.
        keys = [key for key in compass(kind) if 28 <= key <= 96]
        written, rings = [key - known["octave"] for key in keys], not any(known["still"])
        before = scale(kind, keys, True, rings, known["octave"])
        now = scale(kind, written, False, rings)
        bad = now[0] > FAR or now[1] > LATE or now[2] > SOUR
        failed += bad
        print(
            f"{kind.name:44} {before[0]:4.1f} dB, {before[1]:3.0f} ms and {before[2]:2.0f} cents"
            f" as recorded, {now[0]:4.1f}, {now[1]:3.0f} and {now[2]:2.0f} now{'  <--' * bad}"
        )
    return failed


if __name__ == "__main__":
    sys.exit(main())
