"""Plays the reference piece and checks, note by note, that what sounds is what was written.

Slow lane: needs the sound library. Run it after a change to the engine or to the library:
    uv run python evals/written_is_heard.py
"""

import runpy
import sys
from pathlib import Path

import numpy as np

from levare.audition import fundamental
from levare.dynamics import Audio
from levare.engine import RATE, render
from levare.score import Song

SKILL = Path(__file__).parents[1] / "plugin" / "skills" / "levare"
SONG = SKILL / "examples" / "thirty_minutes_away.py"
PASS = {"lead": 0.95, "sax": 0.9, "upright": 0.9, "bass": 0.95, "baritone": 0.95, "strings": 0.9}
ON_TIME = 25  # milliseconds, median over a part
BOWED = {"strings": 40}  # a bow is heard before it speaks


def heard(song: Song, name: str, audio: Audio) -> tuple[int, int, float]:
    """(right, tested, median lateness in ms) over the notes that sound alone for long enough."""
    notes = song.played(song.tracks[name])
    right, tested, late = 0, 0, []
    for index, (on, off, key, _) in enumerate(notes):
        # A slurred note starts under the end of the last: listen to its middle.
        skip = min(0.12, 0.3 * (off - on))
        alone = all(
            b <= on + skip or a >= off - skip for i, (a, b, *_) in enumerate(notes) if i != index
        )
        if not alone or off - on < 0.15:
            continue
        start = round((on + skip) * RATE)
        hz = fundamental(audio[:, start : start + round(min(0.4, off - on - skip) * RATE)].mean(0))
        if hz is None:
            continue
        tested += 1
        away = (12 * np.log2(hz / 440) + 69 - key + 6) % 12 - 6
        right += abs(away) < 0.5
        gap = on - max((b for _, b, *_ in notes[:index]), default=0)
        if gap > 0.3:
            near = np.abs(audio[:, round((on - 0.1) * RATE) : round((on + 0.2) * RATE)].mean(0))
            late.append(np.argmax(near > 0.1 * near.max()) / RATE * 1000 - 100)
    return right, tested, float(np.median(late)) if late else 0.0


def main() -> int:
    song = runpy.run_path(str(SONG), run_name="lib")["song"]
    song.tracks = {name: song.tracks[name] for name in PASS}
    failed = False
    for name, audio in render(song, say=lambda _: None).items():
        right, tested, late = heard(song, name, audio)
        share = right / max(1, tested)
        bad = tested < 5 or share < PASS[name] or abs(late) > BOWED.get(name, ON_TIME)
        failed |= bad
        print(
            f"[{'FAIL' if bad else 'ok':4}] {name}: {right}/{tested} notes in pitch "
            f"({share:.0%}, asked {PASS[name]:.0%}), median attack {late:+.0f} ms from the beat"
        )
    return failed


if __name__ == "__main__":
    sys.exit(main())
