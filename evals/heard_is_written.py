"""Plays the examples and listens to them as if they came from anybody: how much of what was
written is heard.

uv run python evals/heard_is_written.py [FOLDER WITH MASTERS]
"""

import runpy
import sys
from pathlib import Path
from typing import Any

import numpy as np
import soundfile

from levare import files, hear, session
from levare.engine import RATE, render
from levare.mix import mixdown
from levare.score import Song, chord

EXAMPLES = Path(__file__).parents[1] / "plugin" / "skills" / "levare" / "examples"
type Table = Any


def written(path: Path) -> tuple[Song, Any, Any]:
    """The song, the desk and the leads, without playing anything."""
    said: dict[str, Any] = {}

    def keep(song: Song, desk: Any, folder: Any, lead: Any = (), *_: Any, **__: Any) -> bool:
        said.update(song=song, desk=desk, lead=[lead] if isinstance(lead, str) else lead)
        return True

    session.produce, usual = keep, session.produce
    try:
        runpy.run_path(str(path), run_name="__main__")
    except SystemExit:
        pass
    finally:
        session.produce = usual
    return said["song"], said["desk"], said["lead"]


def sounding(notes: list[Any], beats: Table) -> Table:
    """For each moment, how much of each pitch the score has there."""
    out = np.zeros((len(beats), 128))
    for note in notes:
        on = (beats >= note.start - 0.02) & (beats < note.start + note.length - 0.02)
        out[on, note.pitch] += note.velocity / 100
    return out


def compare(song: Song, leads: list[str], found: hear.Heard) -> dict[str, float]:
    last = int(song.end)
    beats = np.array([song.seconds(b) for b in range(last)])
    near = np.abs(found.beats[None] - beats[:, None]).min(1) < 0.07
    fair = np.abs(beats[None] - found.beats[:, None]).min(1) < 0.07
    fair = fair[found.beats < beats[-1]]
    out = {"beats": 2 * near.mean() * fair.mean() / max(near.mean() + fair.mean(), 1e-9)}
    downs = beats[:: song.beats_per_bar]
    heard = found.beats[found.first :: found.meter]
    out["bars"] = float((np.abs(heard[None] - downs[:, None]).min(1) < 0.07).mean())
    # What was written in the time of what was heard.
    grid = np.arange(0, last, 0.25)
    seconds = np.array([song.seconds(b) for b in grid])
    place = np.interp(seconds, found.beats, np.arange(len(found.beats))) - found.first
    drums = ("kick", "snare", "hats", "toms", "cymbals", "perc", "timpani")
    tonal = [
        n for name, t in song.tracks.items() if not any(d in name for d in drums) for n in t.notes
    ]
    pitches = sounding(tonal, grid)
    folded = np.stack([pitches[:, i::12].sum(1) for i in range(12)], 1)
    good, count = 0.0, 0
    starts = [b for b, _ in found.chords]
    names = [n for _, n in found.chords]
    for i, row in enumerate(folded):
        if row.sum() and place[i] >= 0:
            name = names[max(0, int(np.searchsorted(starts, place[i] + 1e-6, "right")) - 1)]
            tones = [n % 12 for n in chord(name)[:3]]
            # Out of what the best chord of three notes would hold.
            most = max(row[[(r + step) % 12 for step in kind]].sum()
                       for r in range(12) for kind in ((0, 4, 7), (0, 3, 7)))  # fmt: skip
            good += float(row[tones].sum() / most)
            count += 1
    out["chords"] = good / max(count, 1)
    tune = sounding([n for name in leads for n in song.tracks[name].notes], grid)
    sung = np.zeros(len(grid), int)
    for at, long, pitch in found.tune:
        sung[(place >= at - 0.05) & (place < at + long - 0.05)] = pitch
    on, row = tune.any(1), np.arange(len(grid))
    classes = np.stack([tune[:, i::12].sum(1) for i in range(12)], 1)
    out["tune"] = float((tune[row, sung] > 0)[on].mean())
    out["tune, any octave"] = float(((classes[row, sung % 12] > 0) & (sung > 0))[on].mean())
    marks = [song.seconds(b) for _, b in song.sections]
    cuts = [found.beats[found.first + (bar - 1) * found.meter] for _, bar in found.sections]
    bar = float(np.median(np.diff(downs)))
    out["sections"] = float(np.mean([min(abs(c - m) for c in cuts) < 1.1 * bar for m in marks]))
    out["cuts that are none"] = float(
        np.mean([min(abs(c - m) for m in marks) > 1.1 * bar for c in cuts])
    )
    return out


def offered(song: Song, found: hear.Heard) -> bool:
    """If the right way to count is the one that was heard, or one of those it says it could be."""
    one = float(found.beats[found.first])
    ways = [(found.bpm, found.meter, one), *((o.bpm, o.meter, o.one) for o in found.others)]
    bars = np.array([song.seconds(b) for b in range(0, int(song.end), song.beats_per_bar)])
    return any(
        abs(np.log2(bpm / song.bpm)) < 0.05
        and meter == song.beats_per_bar
        and np.abs(bars - one).min() < 0.07
        for bpm, meter, one in ways
    )


def main(folder: Path | None) -> bool:
    rows, fair = [], []
    for path in sorted(EXAMPLES.glob("*.py")):
        song, desk, leads = written(path)
        kept = folder / f"{path.stem}.wav" if folder else None
        if kept and kept.exists():
            master = files.load(kept)
        else:
            master = np.asarray(mixdown(song, desk, render(song), lambda *_: None).master)
            if kept:
                soundfile.write(kept, master.T, RATE)
        found = hear.hear(path, master)
        fair.append(offered(song, found))
        if not any(abs(found.beats[found.first :: found.meter] - song.seconds(0)) < 0.07):
            print(f"{path.stem}: {found.sure:.0%} sure, and wrong. It is told where bar 1 is")
            found = hear.hear(path, master, one=song.seconds(0))
        row = compare(song, leads, found)
        rows.append(row)
        print(f"{path.stem}: {song.bpm} bpm, {song.key}. Heard: {found.told().splitlines()[0]}")
        print("   " + "  ".join(f"{name} {value:.0%}" for name, value in row.items()))
    whole = {name: np.mean([row[name] for row in rows]) for name in rows[0]}
    print("all " + "  ".join(f"{name} {value:.0%}" for name, value in whole.items()))
    return bool(all(fair) and whole["beats"] > 0.9 and whole["chords"] > 0.8)


if __name__ == "__main__":
    sys.exit(not main(Path(sys.argv[1]) if len(sys.argv) > 1 else None))
