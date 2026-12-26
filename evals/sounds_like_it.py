"""How near a master gets to a file it has to sound like, from finished music of any kind to any
other: the tone, the width and the loudness, before and after.

uv run python evals/sounds_like_it.py FOLDER

FOLDER has audio files. Each one is taken as a mix and mastered like three of the others.
"""

import sys
import time
from pathlib import Path

import numpy as np

from levare import aim, files
from levare.engine import RATE
from levare.loudness import loudness
from levare.mix import Master, master
from levare.score import Song

SECONDS = 60
EARED = (aim.CENTRES > 45) & (aim.CENTRES < 13000)
OPEN = aim.CENTRES > 150


def apart(audio: np.ndarray, to: aim.Aim) -> tuple[float, float]:
    """dB between two tones, whatever their loudness, and between two widths, band by band."""
    tone, sides = aim.spread(audio)
    assert to.sides is not None
    gap = (tone - to.curve)[EARED]
    wide = np.maximum(sides, -25) - np.maximum(to.sides, -25)
    return float(np.abs(gap - gap.mean()).mean()), float(np.abs(wide[OPEN]).mean())


def main() -> None:
    paths = sorted(p for p in Path(sys.argv[1]).iterdir() if p.suffix in (".mp3", ".wav", ".flac"))
    rows = []
    for i, path in enumerate(paths):
        audio = files.load(path)
        start = max(0, audio.shape[1] // 2 - SECONDS * RATE // 2)
        mix = audio[:, start : start + SECONDS * RATE]
        for step in (1, 5, 8):
            other = paths[(i + step) % len(paths)]
            how = Master(like=other, drive=0)
            to, begun = how.aim, time.monotonic()
            done = master(mix.copy(), how, Song("", 120))
            rows.append([*apart(mix, to), *apart(done, to), loudness(done) - how.loud])
            tone, wide, tone_, wide_, miss = rows[-1]
            print(
                f"{path.stem[:26]:26} like {other.stem[:26]:26} tone {tone:4.1f} -> {tone_:4.1f} dB"
                f"  width {wide:4.1f} -> {wide_:4.1f} dB  loudness {miss:+.1f} LU"
                f"  {time.monotonic() - begun:.1f} s",
                flush=True,
            )
    tone, wide, tone_, wide_, miss = np.median(rows, 0)
    print(f"median: tone {tone:.1f} -> {tone_:.1f} dB, width {wide:.1f} -> {wide_:.1f} dB")


if __name__ == "__main__":
    main()
