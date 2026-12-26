"""How many cuts of a film fall on a beat, at the tempo that `landings` finds and at the best steady
one, for films cut by hand and for cuts at random, which is the worst that can be.

uv run python evals/cuts_fall_on_beats.py [FOLDER]

FOLDER has the shots of films, two frames to a line at 25 a second, as `tools/learn/cuts.py` takes
them. Each minute of them is a film.
"""

import sys
from pathlib import Path

import numpy as np

from levare.eyes import Cut
from levare.film import landings
from levare.score import Song

NEAR = 0.041  # seconds: a frame


def steady(times: np.ndarray, meter: int) -> float:
    """The best that a tempo that does not move does, from the first frame."""
    beats = np.geomspace(70, 160, 200)[:, None] / 60 / meter
    off = np.abs(times * beats - np.round(times * beats)) / beats
    return float((off < NEAR).mean(1).max())


def judged(times: np.ndarray) -> list[float]:
    way = landings([Cut(float(at), 1.0) for at in times])[0]
    song = Song("", way.tempo[0][1], tempo=way.tempo[1:])
    landed = [(beat, at) for beat, at in zip(way.beats, times, strict=True) if beat is not None]
    off = max(abs(way.start + song.seconds(beat) - at) for beat, at in landed)
    assert off < NEAR, f"a cut is {off:.3f} s from its beat"
    on = [beat for beat, _ in landed]
    bends = max(abs(pace / way.bpm - 1) for _, pace in way.tempo)
    many = len(times)
    return [
        len(on) / many, sum(beat % 1 == 0 for beat in on) / many, steady(times, 1),
        sum(beat % 4 == 0 for beat in on) / many, steady(times, 4), bends,
    ]  # fmt: skip


def films(folder: Path) -> list[np.ndarray]:
    out = []
    for path in sorted(folder.glob("*.txt")):
        starts = np.array([int(line.split()[0]) for line in path.read_text().splitlines()]) / 25
        for minute in range(0, int(starts[-1]) - 60, 180):
            times = starts[(starts > minute + 1) & (starts < minute + 59)] - minute
            if len(times) >= 5:
                out.append(times)
    return out


def random() -> list[np.ndarray]:
    dice = np.random.default_rng(3)
    some = [np.sort(dice.uniform(1, 29, 10)) for _ in range(40)]
    return [np.round(at[np.r_[True, np.diff(at) > 0.5]] * 25) / 25 for at in some]


if __name__ == "__main__":
    print(f"{'':22}{'landed':>8}{'on a beat':>11}{'(steady)':>10}{'on the one':>12}{'(steady)':>10}"
          f"{'bends':>8}")  # fmt: skip
    asked = {"at random, 30 s": random()}
    if sys.argv[1:]:
        asked["films, a minute"] = films(Path(sys.argv[1]))
    good = True
    for name, some in asked.items():
        a, b, c, d, e, f = np.mean([judged(times) for times in some], 0)
        print(f"{name:16}{len(some):4}  {a:8.0%}{b:11.0%}{c:10.0%}{d:12.0%}{e:10.0%}{f:8.1%}")
        good &= b > c + 0.15 and d > e + 0.1
    sys.exit(not good)
