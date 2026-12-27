"""Plays the examples and listens to them as if they came from anybody: how much of what was
written is heard, and how many of its notes are taken down. With `--voices`, also with people
singing something else over them, 3 dB louder than the whole band: heard as it is, and taken apart.

The voices are vocadito, 40 recordings, CC BY 4.0: https://zenodo.org/records/5578807

uv run python evals/heard_is_written.py [FOLDER WITH MASTERS] [--voices FOLDER]
"""

import argparse
import runpy
import sys
from pathlib import Path
from typing import Any

import numpy as np
import soundfile

from levare import apart, files, hear, notes, session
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


def taken_down(song: Song, master: Table) -> dict[str, float]:
    """Of the notes of the bass and of all the others, how many are written, and of what is
    written how much was played: both as one number."""
    parts, out = apart.apart(master), {}
    drums = ("kick", "snare", "hats", "toms", "cymbals", "perc", "timpani")
    tonal = {
        name: {(round(song.seconds(n.start) / 0.03), n.pitch) for n in track.notes}
        for name, track in song.tracks.items() if not any(d in name for d in drums)
    }  # fmt: skip
    for part, low in (("rest", False), ("bass", True)):
        there = set().union(*(some for name, some in tonal.items() if ("bass" in name) == low))
        real = np.array(sorted(there)) * [0.03, 1]
        some = notes.played(apart.only(parts, *(("bass",) if low else ("rest", "voice"))))
        found = np.array([(note.begins, note.pitch) for note in some])
        same = np.abs(real[:, None, 0] - found[None, :, 0]) < 0.07
        same &= real[:, None, 1] == found[None, :, 1]
        out[f"notes of the {part}"] = float(
            (same.any(1).sum() + same.any(0).sum()) / sum(same.shape)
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


def sung_over(master: Table, voices: list[Path], over: float = 3) -> Table:
    """The master with one singer after another in front of it."""
    front, size = np.zeros(master.shape[1], np.float32), 0
    for path in voices:
        if size == len(front):
            break
        voice = files.load(path).mean(0)[: len(front) - size]
        voice /= np.sqrt((voice**2).mean()) + 1e-9
        front[size : size + len(voice)] = voice
        size += len(voice)
    loud = np.sqrt((master**2).mean())
    both = master + front * loud * 10 ** (over / 20)
    return both / max(1, np.abs(both).max())


def under_a_voice(song: Song, leads: list[str], sound: Table) -> bool:
    """If more of the tune is heard once whoever sings is taken out."""
    tunes = []
    for whole in (True, False):
        found = hear.hear(Path("a voice"), sound, one=song.seconds(0), bpm=song.bpm, whole=whole)
        row = compare(song, leads, found)
        tunes.append(row["tune, any octave"])
        said = "whole" if whole else "apart"
        print(f"   a voice over it, {said}: " + "  ".join(f"{n} {v:.0%}" for n, v in row.items()))
    print(f"   plays: {found.plays(1, found.bars)}")
    return tunes[1] >= tunes[0]


def main(folder: Path | None, voices: list[Path]) -> bool:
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
        row = compare(song, leads, found) | taken_down(song, master)
        rows.append(row)
        print(f"{path.stem}: {song.bpm} bpm, {song.key}. Heard: {found.told().splitlines()[0]}")
        print("   " + "  ".join(f"{name} {value:.0%}" for name, value in row.items()))
        if voices:
            first = 11 * len(rows)  # others for each piece
            singers = voices[first % len(voices) :] + voices[: first % len(voices)]
            fair.append(under_a_voice(song, leads, sung_over(master, singers)))
    whole = {name: np.mean([row[name] for row in rows]) for name in rows[0]}
    print("all " + "  ".join(f"{name} {value:.0%}" for name, value in whole.items()))
    return bool(
        all(fair)
        and whole["beats"] > 0.9
        and whole["chords"] > 0.8
        and whole["notes of the bass"] > 0.6
    )


if __name__ == "__main__":
    ask = argparse.ArgumentParser()
    ask.add_argument("masters", type=Path, nargs="?")
    ask.add_argument("--voices", type=Path)
    said = ask.parse_args()
    singing = sorted(said.voices.rglob("vocadito_[0-9]*.wav")) if said.voices else []
    if said.voices and not singing:
        sys.exit(f"nobody sings in {said.voices}")
    sys.exit(not main(said.masters, singing))
