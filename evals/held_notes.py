"""Whether a note can be held for longer than its recording, with nobody hearing where it goes
round. Each instrument holds a note for 20 seconds, and each of its samples goes round twice.

uv run python evals/held_notes.py [INSTRUMENT ...]

The change of the sound at a join, in 40 ms and by bands, is set beside the changes that the same
recording has by itself: vibrato, bow and breath.
"""

import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import soundfile

from levare import engine, held
from levare.score import Song
from levare.sfz import resolved

HELD = (
    *("ViolinEnsSusVib.sfz", "ViolaEnsSusVib.sfz", "CelloEnsSusVib.sfz", "ContrabassSusVB.sfz"),
    *("FHornSus", "TrumpetSusVib", "TromboneSus", "TubaSus"),
    *("FluteSusVib", "OboeSusVib", "ClarinetSus", "BassoonSus"),
)
SECONDS = 20


def changes(audio: np.ndarray, rate: int) -> tuple[np.ndarray, float]:
    """How many dB the sound moves in 40 ms, heard by thirds of an octave, and the step."""
    size, hop = 2048, 512
    parts = np.lib.stride_tricks.sliding_window_view(audio.mean(1), size)[::hop]
    power = np.abs(np.fft.rfft(parts * np.hanning(size))) ** 2
    power += (1e-6 * np.abs(audio).max() * size) ** 2
    grid = np.fft.rfftfreq(size, 1 / rate)
    edges = np.unique(np.searchsorted(grid, 100 * 2 ** (np.arange(22) / 3)))
    power = np.add.reduceat(power, edges[:-1], axis=1)
    weight = np.sqrt(power) / np.sqrt(power).sum(1, keepdims=True)
    level = 10 * np.log10(power)
    return (np.abs(level[4:] - level[:-4]) * weight[4:]).sum(1), hop / rate


def join(file: Path) -> tuple[float, float] | None:
    """The change at the join, and one that the recording passes once in a hundred times."""
    audio, rate = soundfile.read(file, dtype="float32", always_2d=True)
    if len(audio) < rate or not (loop := held.looped(audio, rate)):
        return None
    made = held.melted(audio, rate, loop)
    turn = made[loop.start : loop.end]
    here, step = changes(np.concatenate([made[: loop.end], turn, turn]), rate)
    own, _ = changes(audio[loop.start : loop.end], rate)
    times = np.arange(len(here)) * step
    ends = [loop.end / rate, (2 * loop.end - loop.start) / rate]
    worst = max(here[(times > end - 0.65) & (times < end + 0.1)].max() for end in ends)
    return float(worst), float(np.percentile(own, 99))


def samples(path: Path) -> list[Path]:
    inside, out = "", []
    for line in resolved(path):
        if found := held.FOLDER.search(line):
            inside = found[1].strip()
        names = [inside + name.strip() for name in held.SAMPLE.findall(line)]
        out += [(path.parent / name.replace("\\", "/")).resolve() for name in names]
    return [file for file in dict.fromkeys(out) if file.is_file()]


def fall(name: str) -> tuple[float, float]:
    """Seconds of the recording of a note, and dB between its third second and its last when it
    is held for 20."""
    song = Song("held", 60)
    kind = engine.Sfz(name)
    known = engine.facts(kind)
    still = [i for i, is_still in enumerate(known["still"]) if is_still]
    at = min(still, key=lambda i: known["lasts"][i])
    pitch = known["keys"][at] - known["octave"]
    song.track("one", kind).note(0, pitch, SECONDS, 80)
    audio = engine.render(song, lambda _: None)["one"]

    def level(second: float) -> float:
        part = audio[:, round((second - 0.5) * engine.RATE) : round((second + 0.5) * engine.RATE)]
        return float(10 * np.log10((part**2).mean() + 1e-12))

    return known["lasts"][at], level(SECONDS - 1) - level(3)


def main() -> None:
    bad = 0
    for name in sys.argv[1:] or HELD:
        lasts, fell = fall(name)
        with ProcessPoolExecutor(8) as pool:
            files = samples(engine.Sfz(name).path)
            joins = [found for found in pool.map(join, files) if found]
        worst, own = np.median(joins, 0) if joins else (0.0, 0.0)
        good = abs(fell) < 4 and len(joins) > len(files) / 2 and worst < own * 1.2
        bad += not good
        print(
            f"{'ok ' if good else 'BAD'} {name:20} {lasts:4.1f} s recorded, held 20 {fell:+.1f} dB"
            f"  {len(joins)} of {len(files)} go round, change {worst:.1f} dB, its own {own:.1f} dB",
            flush=True,
        )
    sys.exit(f"{bad} do not hold" if bad else 0)


if __name__ == "__main__":
    main()
