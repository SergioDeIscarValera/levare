"""The same score is the same sound, to the bit, whoever plays it and however many play at once.
A minute, and no take is kept.

uv run python evals/same_twice.py
"""

import hashlib
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import soundfile

from levare.engine import (
    CACHE,
    PATCHES,
    SOUNDS,
    WORKERS,
    Instrument,
    RenderError,
    Sfz,
    Surge,
    _take,
    instruments,
)
from levare.score import Song
from levare.sfz import inspect

SAMPLERS, SYNTHS, TIMES = 16, 48, 3


def played(kind: Instrument) -> str:
    """A bar and a half, some of it in chords: what came out, in a few letters."""
    song = Song("twice", 120)
    track = song.track("part", kind)
    keys = sorted(inspect(kind.path)["keys"]) if isinstance(kind, Sfz) else range(48, 72)
    near = keys[len(keys) // 3 : len(keys) // 3 + 12]
    for i in range(12):
        track.note(i / 2, near[i * 5 % len(near)], 1, 50 + 6 * i)
    with tempfile.TemporaryDirectory(dir=CACHE.parent) as folder:
        kept = Path(folder) / "take.wav"
        (work := Path(folder) / "work").mkdir()
        _take(kind, kind.path, song.midi(track), 5.0, kept, work)
        audio, _ = soundfile.read(kept, dtype="float32")
    return hashlib.sha256(audio.tobytes()).hexdigest()[:8]


def spread(root: Path, suffix: str, many: int) -> list[str]:
    """Some of the instruments of a folder, from its beginning to its end."""
    names = [*instruments(root, suffix).values()]
    return names[:: max(1, len(names) // many)][:many]


def main() -> int:
    parts: list[Instrument] = [Sfz(name) for name in spread(SOUNDS, ".sfz", SAMPLERS)]
    parts += [Surge(name) for name in spread(PATCHES, ".fxp", SYNTHS)]
    failed = silent = 0
    with ThreadPoolExecutor(WORKERS) as pool:
        # In turns, so that no two takes of a part are played together.
        going = [[pool.submit(played, kind) for kind in parts] for _ in range(TIMES)]
        for kind, takes in zip(parts, zip(*going, strict=True), strict=True):
            try:
                found = {take.result() for take in takes}
            except RenderError as error:
                silent += "is silent" in str(error)
                failed += "is silent" not in str(error)
                continue
            failed += len(found) > 1
            if len(found) > 1:
                print(f"[FAIL] {kind.name}: {len(found)} sounds in {TIMES} takes")
    heard = len(parts) - silent
    print(f"[{'FAIL' if failed else 'ok':4}] {heard - failed} of {heard} parts play the same twice")
    return bool(failed)


if __name__ == "__main__":
    sys.exit(main())
