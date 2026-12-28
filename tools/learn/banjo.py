"""Makes the banjo out of `ganjo`, a guitar banjo of six strings that itsclipping recorded and gave
to the public domain: https://github.com/sfzinstruments/ganjo

    uv run python tools/learn/banjo.py GANJO OUT

It was recorded with its strings nearly a quarter of a tone sharp, each stroke in its own way, and
some much stronger than their neighbours. Here every stroke is measured, tuned and evened.
"""

import re
import sys
from pathlib import Path
from typing import Any

import numpy as np
import scipy
import soundfile

from levare.loudness import WEIGHTING

type Table = Any

HEAD = """// Guitar banjo by itsclipping, public domain (CC0 1.0), tuned for Levare.
<control>
default_path=../samples/
<global>
loop_mode=no_loop
ampeg_release=0.12
amp_veltrack=100
"""
LICENCE = """Public domain, CC0 1.0: https://creativecommons.org/publicdomain/zero/1.0/

Recorded by itsclipping: https://github.com/sfzinstruments/ganjo
Tuned and evened for Levare, by tools/learn/banjo.py.
"""
OVER = 5  # semitones over the last fret that was recorded: from there on it is another banjo
FAR = 90.0  # cents: nobody looks for a string further than this from its name


def cents(wave: Table, rate: int, key: int) -> float:
    """How far a string is from its key: where all of its harmonics together say."""
    begins = int(np.argmax(np.abs(wave))) + round(0.03 * rate)
    some = wave[begins : begins + round(0.5 * rate)]
    size = 1 << 19
    power = np.abs(np.fft.rfft(some * np.hanning(len(some)), size))
    offs, first = np.arange(-FAR, FAR + 1), 440 * 2 ** ((key - 69) / 12)
    votes = np.zeros(len(offs))
    for harmonic in range(1, 7):
        places = harmonic * first * 2 ** (offs / 1200) * size / rate
        votes += np.interp(places, np.arange(len(power)), power) / power.max()
    return float(offs[votes.argmax()])


def loud(wave: Table, rate: int) -> float:
    begins = max(0, int(np.argmax(np.abs(wave))) - round(0.01 * rate))
    some = scipy.signal.sosfilt(WEIGHTING, wave[begins : begins + round(0.3 * rate)])
    return float(10 * np.log10((some**2).mean()))


def main(folder: Path, out: Path) -> None:
    (out / "samples").mkdir(parents=True, exist_ok=True)
    (out / "Programs").mkdir(exist_ok=True)
    found: dict[tuple[int, int, int], list[tuple[Path, float, float]]] = {}
    for region in re.split(r"<region>", (folder / "ganjo.sfz").read_text())[1:]:
        said = dict(re.findall(r"^(\w+)=(.*?)\s*$", region, re.M))
        path = folder / said["sample"].replace("\\", "/")
        low, high = int(said["lokey"]), int(said["hikey"])
        keys = low, high, int(said.get("pitch_keycenter", low))
        wave, rate = soundfile.read(path, always_2d=True)
        mono = wave.mean(1)
        found.setdefault(keys, []).append((path, cents(mono, rate, keys[2]), loud(mono, rate)))
    usual = np.median([level for takes in found.values() for _, _, level in takes])
    lines, off, last = [HEAD], [], max(high for _, high, _ in found)
    for (low, high, centre), takes in sorted(found.items()):
        high += OVER * (high == last)
        for turn, (path, sharp, level) in enumerate(takes, 1):
            name = f"{path.stem.removeprefix('Banjo_Common - ')}.flac"
            wave, rate = soundfile.read(path, always_2d=True)
            soundfile.write(out / "samples" / name, wave, rate, "PCM_16")
            off.append(sharp)
            lines.append(
                f"<region> lokey={low} hikey={high} pitch_keycenter={centre} tune={-sharp:.0f}"
                f" volume={usual - level:.1f} seq_length={len(takes)} seq_position={turn}"
                f" sample={name}\n"
            )
    print(
        f"{len(off)} strokes, {np.median(off):+.0f} cents, from {min(off):+.0f} to {max(off):+.0f}"
    )
    (out / "Programs" / "Banjo.sfz").write_text("".join(lines))
    (out / "LICENCE.txt").write_text(LICENCE)


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
