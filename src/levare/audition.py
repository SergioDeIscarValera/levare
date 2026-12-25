"""Plays an instrument alone and says what it does: in tune, how fast it speaks, how it answers."""

from dataclasses import dataclass
from typing import Any

import numpy as np

from levare.dsp import Audio
from levare.engine import RATE, Instrument, Sfz, facts, render
from levare.loudness import loudness
from levare.score import NAMES, Song
from levare.sfz import inspect

STRENGTHS = (40, 80, 115)


@dataclass
class Heard:
    pitch: int
    cents: float | None  # off the written note; None when no pitch is clear
    onset: float  # milliseconds from the written start to the attack
    loud: tuple[float, ...]  # LUFS at each strength
    lasts: float  # seconds until a held note falls 30 dB


def fundamental(audio: Audio) -> float | None:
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
    first = next(p for p in peaks if inside[p] > 0.8 * inside[peaks].max()) + low
    a, b, c = own[first - 1 : first + 2]
    hz = float(RATE / (first + (a - c) / (2 * (a - 2 * b + c) + 1e-20)))
    # A bar of metal has overtones that belong to no note. There the ear takes the one that carries
    # nearly all of the sound.
    tone = np.abs(np.fft.rfft(wave * np.hanning(size), 1 << 18)) ** 2
    top = int(np.argmax(tone))
    strongest, near = top * RATE / (1 << 18), slice(int(top * 0.97), int(top * 1.03) + 1)
    times = strongest / hz
    strange = 0.8 < times < 8 and abs(times - max(1, round(times))) > 0.015 * times
    return strongest if strange and tone[near].sum() > 0.8 * tone.sum() else hz


def audition(instrument: Instrument, keys: list[int] | None = None) -> list[Heard]:
    if keys is None:
        # The longest run of keys is the instrument; what lies apart is noises and extras.
        every = sorted(inspect(instrument.path)["keys"]) if isinstance(instrument, Sfz) else []
        runs = np.split(every, np.flatnonzero(np.diff(every) > 1) + 1) if every else []
        range_ = [int(k) for k in max(runs, key=len)] if runs else [36, 52, 68, 84]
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
    audio = render(song, say=lambda _: None, raw=True)["solo"]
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


def octave_off(cents: list[float | None]) -> int:
    """Semitones to add so that what is written is what sounds. Only when nearly every key tells
    the same: the extremes of a real instrument mislead, and a drum has no octave at all."""
    clear = [c for c in cents if c is not None and abs(c - 1200 * round(c / 1200)) < 30]
    octaves = [round(c / 1200) for c in clear]
    most = max(set(octaves), key=octaves.count, default=0)
    return -12 * most if octaves.count(most) >= max(3, len(cents) - 1) else 0


def learn(instrument: Instrument) -> dict[str, Any]:
    """What a render needs to know of an instrument. The octave counts when every key agrees."""
    heard = audition(instrument)
    octave = octave_off([h.cents for h in heard])
    return {
        "octave": octave,
        "way": 2,  # of listening: what an older one found out of tune is heard again
        # Bowed and blown notes swell: only the part that is lateness is made up for.
        "attack": round(min(60.0, float(np.median([h.onset for h in heard]))), 1),
        "cents": [None if h.cents is None else round(h.cents + 100 * octave) for h in heard],
        "keys": [h.pitch for h in heard],
        "loud": [h.loud for h in heard],
        "lasts": [round(h.lasts, 1) for h in heard],
    }


def _lasts(seconds: float) -> str:
    """How long a note goes on while the key is held."""
    return "holds as long as you want" if seconds >= 3.5 else f"dies away in {seconds} s"


def report(instrument: Instrument) -> str:
    found = facts(instrument)
    said = f"{instrument.path.name}: attack {found['attack']} ms, octave moved by {found['octave']}"
    lines = [said + f" (both made up for); LUFS at {STRENGTHS}"]
    for key, cents, loud, lasts in zip(
        found["keys"], found["cents"], found["loud"], found["lasts"], strict=True
    ):
        off = "no clear pitch" if cents is None else f"{cents:+d} cents"
        flag = "  <-- OUT OF TUNE" if cents is not None and abs(cents) > 25 else ""
        name = f"{NAMES[key % 12]}{key // 12 - 1} ({key})"
        lines.append(f"  key {name:10} {off:15} {loud}  {_lasts(lasts)}{flag}")
    return "\n".join(lines)
