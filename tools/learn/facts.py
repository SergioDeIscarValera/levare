"""Plays every instrument of the library key by key and keeps what a render needs to know of it in
`src/levare/data/facts.json.xz`: whoever installs Levare does not have to wait for it.

uv run python tools/learn/facts.py [WHERE IT WORKS]


What an instrument already has there is let be: to learn one thing again, take it out of them all.
"""

import json
import lzma
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

from levare import engine, tonewheel
from levare.drums import KITS
from levare.engine import LEARNT, SOUNDS, Sfz, facts, instruments, signed
from levare.sfz import inspect
from levare.sounds import ROOT


def learnt(name: str, work: Path, old: dict[str, object]) -> tuple[str, dict[str, object], float]:
    """By a process with a catalogue and takes of its own."""
    begun, path = time.time(), ROOT / name
    engine.CACHE = work / str(os.getpid()) / "takes"
    engine.CATALOGUE = work / str(os.getpid()) / "catalogue.json"
    engine.CACHE.mkdir(parents=True, exist_ok=True)
    engine.CATALOGUE.write_text(json.dumps({name: old} if old else {}))
    kit = path in {sound.path for sound, _ in KITS.values()}
    struck = sorted(inspect(path)["keys"]) if kit else ()
    try:
        facts(Sfz(name.removeprefix("sounds/"), tuned=not kit), struck)
        found = json.loads(engine.CATALOGUE.read_text())[name]
    except (engine.RenderError, ValueError) as error:
        return name, {"error": str(error)}, time.time() - begun
    for take in engine.CACHE.glob("*.wav"):
        take.unlink()
    return name, found, time.time() - begun


def main(work: Path) -> None:
    work.mkdir(parents=True, exist_ok=True)
    kept = work / "facts.jsonl"
    every = [path for path in instruments(SOUNDS, ".sfz") if path.stem != tonewheel.NAME]
    names = [str(path.relative_to(ROOT)) for path in every]
    there = json.loads(lzma.decompress(LEARNT.read_bytes())) if LEARNT.exists() else {}
    known = {n: there[n] for n in names if n in there and there[n]["file"] == signed(ROOT / n)}
    if kept.exists():  # a run that was cut goes on where it was
        said = (json.loads(line) for line in kept.open())
        known |= {name: found for name, found in said if "error" not in found}
    LEARNT.unlink(missing_ok=True)  # what was learnt before would be taken for learnt now
    with ProcessPoolExecutor(3) as pool, kept.open("a") as out:
        jobs = [
            pool.submit(learnt, name, work, known.get(name, {}))
            for name in names
            if "late" not in known.get(name, {})
        ]
        for job in as_completed(jobs):
            name, found, took = job.result()
            known[name] = found
            out.write(json.dumps([name, found]) + "\n")
            out.flush()
            print(f"{took:5.1f} s  {name}  {found.get('error', '')}", flush=True)
    good = {
        name: {**known[name], "file": signed(ROOT / name)}
        for name in sorted(names)
        if "error" not in known[name]
    }
    LEARNT.write_bytes(lzma.compress(json.dumps(good, separators=(",", ":")).encode()))
    print(f"{len(good)} of {len(names)} instruments, {LEARNT.stat().st_size >> 10} KB")


if __name__ == "__main__":
    main(Path(sys.argv[1] if len(sys.argv) > 1 else "out/facts"))
