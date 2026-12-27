"""Teaches the ear which of the notes that are played is the tune.

uv run python tools/learn/tune.py hear FOLDER      takes the recordings of `band.py` apart and
                                                   writes down their notes: half a minute each
uv run python tools/learn/tune.py learn FOLDER [OTHER]     learns from them, and judges on others

Each recording is heard twice, as it is and only what is neither drums nor bass nor voice, so that
the same weights serve whoever has not brought what takes a recording apart.
"""

import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
from hearing import follow, one_tune

from levare import apart, engine, hear, notes
from levare.files import taped
from levare.lattice import Lattice
from levare.tones import SHORT, between, explained, gathered, onsets, pitches, slowed

type Table = Any


def heard(path: Path) -> None:
    said, audio = json.loads(path.read_text()), taped(path.with_suffix(".flac"))
    parts = apart.apart(audio)
    rest = ("rest",) if hear._voice(parts) else ("rest", "voice")
    # On the beats that were written: what is learnt here is the tune.
    beats = np.array(said["seconds"])
    half = hear.halved(onsets(slowed(audio)), beats)
    edges = between(beats, 4, half)
    out = {"edges": edges}
    for name, some in {"alone": apart.only(parts, *rest), "whole": audio}.items():
        _, spectrum, times = pitches(slowed(some), SHORT, 240)
        out[name] = explained(gathered(spectrum, times, edges), SHORT).astype(np.float32)
        out[f"{name}_notes"] = np.array(notes.played(some))
    np.savez_compressed(path.with_suffix(".npz"), **out)


def rows(path: Path) -> list[Any]:
    """For both ways to hear it: the signs, the right choice of each quarter, and its place."""
    melody = json.loads(path.read_text())["melody"]
    out, silent = [], len(hear.SUNG)
    with np.load(path.with_suffix(".npz")) as kept:
        for name in ("alone", "whole"):
            quarters = kept[name].astype(float)
            some = [
                notes.Played(float(a), float(b), int(p), int(h))
                for a, b, p, h in kept[f"{name}_notes"]
            ]
            signs = [hear.singing(quarters), hear.leading(hear.struck(some, kept["edges"]))]
            at = (np.arange(len(quarters)) + 0.5) / 4
            true = np.full(len(at), silent)
            for a, n, pitch, _ in sorted(melody):
                inside = hear.SUNG[0] <= pitch <= hear.SUNG[-1]
                true[(at >= a) & (at < a + n)] = pitch - hear.SUNG[0] if inside else -1
            keep = at < max(a + n for a, n, *_ in melody)
            right = np.arange(silent + 1) == true[:, None]
            right[true < 0] = True
            times = np.array([0, 2, 1, 2])[np.arange(len(at)) % 4]
            out.append((np.concatenate(signs, 2)[keep], right[keep], times[keep], true[keep]))
    return out


def judged(some: list[Any], weights: tuple[Table, Table, Table]) -> str:
    tune, step, when = weights
    kinds, moved = hear.steps()
    each, silent, out = [-(step[kinds] + w * moved) for w in when], len(hear.SUNG), []
    for signs, _, times, true in some:
        pairs = [None, *(each[i] for i in times[1:])]
        found = np.array(Lattice(list(-(signs @ tune)), pairs).best()[0])
        on, same = (true >= 0) & (true < silent), found == true
        hush = same[true == silent].mean() if (true == silent).any() else np.nan
        out.append([same[on].mean(), (same & on).sum() / max((found < silent).sum(), 1), hush])
    there, fair, hush = np.nanmean(out, 0)
    return f"{there:.1%} of the tune, {fair:.1%} of what is said is it, {hush:.1%} of the silence"


def learn(folder: Path, other: Path | None) -> None:
    teach = [row for path in sorted(folder.glob("*.json")) for row in rows(path)]
    kinds, _ = hear.steps()
    signs, many = teach[0][0].shape[2], kinds.max() + 1
    found = follow([row[:3] for row in teach], one_tune, signs + many + 3, 1e-4)
    weights = found[:signs], found[signs:-3], found[-3:]
    if other:
        judge = [row for path in sorted(other.glob("*.json")) for row in rows(path)]
        for name, some in (("alone", judge[::2]), ("whole", judge[1::2])):
            print(f"{len(some)} that it never heard, {name}: {judged(some, weights)}")
        return
    with np.load(hear.DATA) as kept:
        table = {name: kept[name] for name in kept.files}
    for name, value in zip(("tune_led", "step_led", "when_led"), weights, strict=True):
        table[name] = value.astype(np.float32)
    np.savez_compressed(hear.DATA, **table)


if __name__ == "__main__":
    act, where, *others = sys.argv[1:]
    if act == "hear":
        engine.CACHE = Path(where) / "takes"
        for recording in sorted(Path(where).glob("*.json")):
            if not recording.with_suffix(".npz").exists():
                heard(recording)
                print(recording.stem, flush=True)
    else:
        learn(Path(where), Path(others[0]) if others else None)
