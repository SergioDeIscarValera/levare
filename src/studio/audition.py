"""Plays an instrument alone and says what it does: in tune, how fast it speaks, how it answers."""

from dataclasses import dataclass

import numpy as np

from studio.engine import RATE, Sfz, Surge, render
from studio.mix import loudness
from studio.score import NAMES, Song
from studio.sfz import inspect

STRENGTHS = (40, 80, 115)


@dataclass
class Heard:
    pitch: int
    cents: float | None  # off the written note; None when no pitch is clear
    onset: float  # milliseconds from the written start to the attack
    loud: tuple[float, ...]  # LUFS at each strength
    lasts: float  # seconds until a held note falls 30 dB


def fundamental(audio: np.ndarray) -> float | None:
    """The pitch in Hz by autocorrelation, or None when the sound has none."""
    wave = audio - audio.mean()
    size = len(wave)
    power = np.abs(np.fft.rfft(wave, 2 * size)) ** 2
    own = np.fft.irfft(power)[:size] / (np.arange(size, 0, -1))
    own /= own[0] + 1e-20
    low, high = RATE // 4500, RATE // 27
    inside = own[low:high]
    peaks = np.flatnonzero((inside[1:-1] > inside[:-2]) & (inside[1:-1] >= inside[2:])) + 1
    if not len(peaks) or inside[peaks].max() < 0.4:
        return None
    first = next(p for p in peaks if inside[p] > 0.9 * inside[peaks].max()) + low
    a, b, c = own[first - 1 : first + 2]
    return RATE / (first + (a - c) / (2 * (a - 2 * b + c) + 1e-20))


def audition(instrument: Sfz | Surge, keys: list[int] | None = None) -> list[Heard]:
    if keys is None:
        range_ = (
            sorted(inspect(instrument.path)["keys"]) if isinstance(instrument, Sfz) else [36, 84]
        )
        middle = [k for k in range_ if 28 <= k <= 96] or range_
        keys = sorted(
            {int(np.quantile(middle, q, method="nearest")) for q in (0.05, 0.35, 0.65, 0.95)}
        )
    song = Song("audition", 60)
    track = song.track("solo", instrument)
    for index, key in enumerate(keys):
        for turn, strength in enumerate(STRENGTHS):
            track.note((index * 3 + turn) * 4, key, 2.5, strength)
    song.end = len(keys) * 12
    audio = render(song, say=lambda _: None)["solo"]
    found = []
    for index, key in enumerate(keys):
        takes = [audio[:, (index * 3 + t) * 4 * RATE :][:, : 4 * RATE] for t in range(3)]
        mono = takes[1].mean(0)
        level = np.sqrt(np.convolve(mono**2, np.ones(480) / 480, "same"))
        top = int(np.argmax(level))
        onset = np.argmax(np.abs(mono) > 0.1 * np.abs(mono).max()) / RATE * 1000
        start = round(onset / 1000 * RATE) + RATE // 12
        hz = fundamental(mono[start : start + RATE // 2])
        cents = None if hz is None else 1200 * np.log2(hz / 440) - 100 * (key - 69)
        quiet = np.flatnonzero(level[top:] < level[top] / 31.6)
        lasts = (quiet[0] if len(quiet) else 4 * RATE - top) / RATE
        found.append(Heard(key, cents, onset, tuple(round(loudness(t), 1) for t in takes), lasts))
    return found


def report(instrument: Sfz | Surge) -> str:
    lines = [f"{instrument.path.name}: pitch, off by, attack, LUFS at {STRENGTHS}, lasts"]
    for h in audition(instrument):
        name = f"{NAMES[h.pitch % 12]}{h.pitch // 12 - 1} ({h.pitch})"
        off = "no clear pitch" if h.cents is None else f"{h.cents:+.0f} cents"
        flag = "  <-- OUT OF TUNE" if h.cents is not None and abs(h.cents) > 25 else ""
        flag += "  <-- LATE" if h.onset > 60 else ""
        lines.append(f"  {name:10} {off:15} {h.onset:4.0f} ms  {h.loud}  {h.lasts:.1f} s{flag}")
    return "\n".join(lines)
