"""Counts what happens inside a held note: how much it grows or dies from its first moment to its
last, by what comes before and after it. What `breath.DIES` and `breath.GROWS` say.

OpenMIC-2018 has clips of ten seconds in which three people heard a violin or a flute. Where one
voice alone sounds, its pitch and its strength can be followed: https://zenodo.org/records/1432913

uv run python tools/learn/bow.py OPENMIC [INSTRUMENT...]
"""

import csv
import itertools
import sys
from pathlib import Path
from typing import Any

import numpy as np
from scipy.signal import resample_poly

from levare.aside import aside
from levare.engine import RATE
from levare.errors import LevareError
from levare.files import load

type Table = Any

STRINGS, WINDS = ("violin", "cello"), ("flute", "clarinet", "saxophone", "trumpet")
SLOW, WIDE, HOP = 22050, 1024, 220  # samples in a second, in a look, and from one to the next
LOOK = HOP / SLOW  # seconds
LONG = (0.5, 0.8, 1.4, 9.0)  # seconds: three lengths of a note
GONE = -12  # dB: what is this much softer than the note is a rest


def followed(mono: Table) -> tuple[Table, Table, Table]:
    """At each look, the pitch, how unlike itself the wave is one period later, and its dB."""
    at = np.arange((len(mono) - 2 * WIDE) // HOP) * HOP
    seen = np.lib.stride_tricks.sliding_window_view(mono, 2 * WIDE)[at]
    whole, half = np.fft.rfft(seen, 4 * WIDE), np.fft.rfft(seen[:, :WIDE], 4 * WIDE)
    alike = np.fft.irfft(whole * np.conj(half), 4 * WIDE)[:, :WIDE]
    power = np.cumsum(np.pad(seen**2, ((0, 0), (1, 0))), 1)
    odd = power[:, WIDE : WIDE + 1] + power[:, WIDE : 2 * WIDE] - power[:, :WIDE] - 2 * alike
    odd[:, 0] = 0
    odd /= np.maximum(np.cumsum(odd, 1) / np.maximum(np.arange(WIDE), 1), 1e-12)
    odd[:, 0] = 1
    low, high = SLOW // 1400, SLOW // 60
    some = odd[:, low:high]
    dips = (some[:, 1:-1] < 0.15) & (some[:, 1:-1] <= some[:, :-2])
    dips &= some[:, 1:-1] <= some[:, 2:]
    lag = np.where(dips.any(1), dips.argmax(1) + 1, some.argmin(1)) + low
    each = np.arange(len(lag))
    before, here, after = odd[each, lag - 1], odd[each, lag], odd[each, lag + 1]
    off = np.clip((before - after) / (2 * (before - 2 * here + after) + 1e-12), -1, 1)
    middle = seen[:, WIDE // 2 : WIDE + WIDE // 2]
    loud = 10 * np.log10((middle**2).mean(1) + 1e-12)
    loud = np.convolve(np.pad(loud, 4, mode="edge"), np.full(9, 1 / 9), "valid")
    return 69 + 12 * np.log2(SLOW / (lag + off) / 440), here, loud


def held(path: str) -> list[tuple[float, float, float, float]]:
    """Each note that one voice holds: seconds, dB from its beginning to its end, and how far under
    it is what comes before and after."""
    try:
        mono = resample_poly(load(Path(path)).mean(0), 1, RATE // SLOW)
    except LevareError:
        return []
    if len(mono) < 3 * SLOW:
        return []
    pitch, odd, loud = followed(mono)
    out, start = [], 0
    while start < len(pitch):
        end, middle = start + 1, pitch[start]
        while odd[start] <= 0.12 and end < len(pitch) and odd[end] < 0.2:
            if abs(pitch[end] - middle) >= 0.8:
                break
            end += 1
            middle = np.median(pitch[max(start, end - 31) : end])
        inside = start > 25 and end < len(pitch) - 40 and (end - start) * LOOK >= LONG[0]
        if inside and np.median(odd[start:end]) < 0.08:
            note = loud[start + 6 : end - 6]
            place = np.linspace(-1, 1, len(note))
            grows = 2 * (note * place).mean() / (place**2).mean()
            top = np.median(note)
            was, then = (
                np.median(loud[a:b]) - top
                for a, b in ((start - 25, start - 8), (end + 8, end + 25))
            )
            out.append(((end - start) * LOOK, float(grows), float(was), float(then)))
        start = end
    return out


def main(folder: Path, only: list[str]) -> None:
    with (folder / "openmic-2018-aggregated-labels.csv").open() as file:
        rows = [r for r in csv.DictReader(file) if float(r["relevance"]) > 0.9]
    for family in [(one,) for one in only] or (STRINGS, WINDS):
        keys = sorted({r["sample_key"] for r in rows if r["instrument"] in family})
        files = [f"{folder}/audio/{key[:3]}/{key}.ogg" for key in keys]
        notes = np.array([note for _, some in aside(held, files) for note in some])
        long, grows, was, then = notes.T
        rests = {
            "before a rest": then < GONE,
            "after a rest": (was < GONE) & (then >= GONE),
            "between notes": (was >= GONE) & (then >= GONE),
        }
        print(f"{' and '.join(family)}: {len(notes)} notes held")
        for low, high in itertools.pairwise(LONG):
            for said, these in rests.items():
                some = grows[these & (long >= low) & (long < high)]
                if len(some) > 4:
                    three = " ".join(f"{x:+6.1f}" for x in np.quantile(some, (0.25, 0.5, 0.75)))
                    print(f"  {low} to {high} s, {said:13} {len(some):4}: {three} dB", flush=True)


if __name__ == "__main__":
    main(Path(sys.argv[1]), sys.argv[2:])
