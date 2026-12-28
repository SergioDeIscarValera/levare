"""Plays every instrument alone and keeps how it sounds in `src/levare/data/atlas.npz`.

uv run python tools/learn/atlas.py [HOW MANY]
uv run python tools/learn/atlas.py new      # only the samplers that it does not know, in seconds
"""

import io
import json
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import mido
import numpy as np
import soundfile

from levare.atlas import DATA, HELD, TRAITS, WHOLE, traits
from levare.audition import hand
from levare.drums import KITS
from levare.engine import PATCHES, RATE, SOUNDS, SURGE, Sfz, _sfizz, instruments
from levare.sfz import sounding
from levare.sounds import ROOT
from levare.touch import evened

HANDS, LOT = 6, 20
STRENGTHS = (50, 110)


def written(keys: list[int]) -> bytes:
    """Each key at each strength, one after another."""
    file = mido.MidiFile(ticks_per_beat=1000)  # at 120, a tick is half a millisecond
    track = mido.MidiTrack()
    file.tracks.append(track)
    wait = 0
    for key in keys:
        for strength in STRENGTHS:
            track.append(mido.Message("note_on", note=key, velocity=strength, time=wait))
            track.append(mido.Message("note_off", note=key, time=int(HELD * 2000)))
            wait = int((WHOLE - HELD) * 2000)
    data = io.BytesIO()
    file.save(file=data)
    return data.getvalue()


def heard(path: Path, keys: list[int]) -> Any:
    audio, _ = soundfile.read(path, dtype="float32", always_2d=True)
    path.unlink()
    audio = audio.T if audio.shape[1] == 2 else np.repeat(audio.T, 2, 0)
    size, notes = int(WHOLE * RATE), []
    for i, key in enumerate(keys):
        for j, strength in enumerate(STRENGTHS):
            at = (i * len(STRENGTHS) + j) * size
            piece = audio[:, at : at + size]
            if piece.shape[1] < size:
                piece = np.pad(piece, ((0, 0), (0, size - piece.shape[1])))
            notes.append((key, strength, piece))
    if max(np.abs(note[2]).max() for note in notes) < 1e-4:
        return None
    return traits(notes)


def sampled(name: str, folder: Path) -> Any:
    path = SOUNDS / name
    every = sorted(sounding(path))
    if not every:
        return None
    near = np.array(every)
    keys = sorted({int(near[np.argmin(np.abs(near - goal))]) for goal in (50, 67)})
    out = folder / f"{abs(hash(name))}.wav"
    # As a piece plays it, with its strengths evened. A kit is not: its keys are pieces.
    middle = [key for key in every if 28 <= key <= 96] or every
    four = sorted({middle[int(q * (len(middle) - 1))] for q in (0.05, 0.35, 0.65, 0.95)})
    kit = name.split("/")[0] in {sound.name.split("/")[0] for sound, _ in KITS.values()}
    path = evened(path, {None: [] if kit else hand(Sfz(name), four)}, folder)
    _sfizz(path, written(keys), out)
    return heard(out, keys), (every[0], every[-1])


def synths(names: list[str], folder: Path) -> list[Any]:
    """Some patches in one process: it takes longer to start it than to play."""
    keys, out = [50, 67], []
    length = WHOLE * len(keys) * len(STRENGTHS)
    midi = written(keys).hex()
    jobs = [
        {"patch": str(PATCHES / name), "set": [], "midi": midi, "length": length,
         "out": str(folder / f"{abs(hash(name))}.wav")} for name in names
    ]  # fmt: skip
    asked = {"home": str(ROOT / "surge" / "home"), "jobs": jobs}
    run = subprocess.run(
        [sys.executable, "-m", "levare.surge", str(SURGE), str(RATE)],
        input=json.dumps(asked), text=True, capture_output=True, check=False,
    )  # fmt: skip
    if run.returncode:
        print(run.stderr[-300:], file=sys.stderr)
    for job in jobs:
        path = Path(str(job["out"]))
        out.append((heard(path, keys), (0, 127)) if path.exists() else None)
    return out


def grow() -> None:
    """Adds what has come since. The tenths stay where they were: a few more would not move them."""
    with np.load(DATA) as had:
        kept = dict(had)
    names = str(kept["names"]).split("\n")
    there = list(instruments(SOUNDS, ".sfz").values())
    with tempfile.TemporaryDirectory() as folder:
        rows = {name: sampled(name, Path(folder)) for name in there if name not in names}
    rows = {name: row for name, row in rows.items() if row and row[0] is not None}
    table = np.array([row[0] for row in rows.values()])
    traits_, many = table[:, : len(TRAITS)], len(rows)
    digits = [
        np.searchsorted(edge, col, "right")
        for edge, col in zip(kept["edges"], traits_.T, strict=True)
    ]
    more = {
        "names": np.array("\n".join([*names, *rows])),
        "digits": np.array(digits, np.uint8).T,
        "keys": np.array([row[1] for row in rows.values()], np.uint8),
        "shape": np.round(table[:, len(TRAITS) :]).clip(-60, 0).astype(np.int8),
    }
    kept["names"] = more.pop("names")
    kept |= {name: np.concatenate([kept[name], rows_]) for name, rows_ in more.items()}
    np.savez_compressed(DATA, **kept)
    print(many, "more:", *rows, sep="\n")


def main(many: int) -> None:
    sounds = list(instruments(SOUNDS, ".sfz").values())[:many]
    patches = list(instruments(PATCHES, ".fxp").values())[:many]
    found: dict[str, Any] = {}
    with tempfile.TemporaryDirectory() as folder, ThreadPoolExecutor(HANDS) as hands:
        here = Path(folder)
        lots = [patches[i : i + LOT] for i in range(0, len(patches), LOT)]
        for lot, rows in zip(lots, hands.map(lambda lot: synths(lot, here), lots), strict=True):
            found |= {f"surge:{name}": row for name, row in zip(lot, rows, strict=True)}
            print(len(found), "patches", flush=True)

        def one(name: str) -> Any:
            try:
                return sampled(name, here)
            except Exception as error:
                print(name, str(error)[:120], file=sys.stderr)
                return None

        found |= dict(zip(sounds, hands.map(one, sounds), strict=True))
    kept = {name: row for name, row in found.items() if row and row[0] is not None}
    print(len(kept), "of", len(found), "sound")
    table = np.array([row[0] for row in kept.values()])
    np.save("out/atlas-raw.npy", table)
    Path("out/atlas-names.txt").write_text("\n".join(kept))
    many_ = len(TRAITS)
    # A digit is the tenth of all that it falls in; those that measure the same share it.
    places = np.array([np.searchsorted(np.sort(col), col, "left") for col in table[:, :many_].T]).T
    digits = np.minimum(places * 10 // len(table), 9).astype(np.uint8)
    # Where each tenth begins, to place a sound that is not here.
    edges = np.quantile(table[:, :many_], np.arange(1, 10) / 10, axis=0).T
    np.savez_compressed(
        DATA,
        edges=edges.astype(np.float32),
        names=np.array("\n".join(kept)),
        digits=digits,
        keys=np.array([row[1] for row in kept.values()], np.uint8),
        shape=np.round(table[:, many_:]).clip(-60, 0).astype(np.int8),
    )
    print(DATA.stat().st_size, "bytes")


if __name__ == "__main__":
    if sys.argv[1:] == ["new"]:
        grow()
    else:
        main(int(sys.argv[1]) if len(sys.argv) > 1 else 1 << 20)
