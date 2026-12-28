"""Makes the heavy guitars out of two instruments that Carbonthief recorded for Renoise and gave to
the public domain: chords of a fifth, muted by the palm and open, played twice each, and the single
notes of a guitar of seven strings. No amplifier: that is for the mix.

    https://files.renoise.com/forum/downloads/Instruments/Carbonthief-Power_Chords_Std_DI/
    https://files.renoise.com/forum/downloads/Instruments/Carbonthief-Seven_String_Guitar/

An .xrni is a zip, and its samples are FLAC in 32 bits, that few programs read: ffmpeg does.

uv run python tools/learn/heavy.py SIX_FOLDER SEVEN_FOLDER OUT, with the samples as WAV
"""

import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import scipy
import soundfile

type Table = Any

BEFORE = 0.003  # seconds left before the pick is on the string
LONGEST = {"muted": 1.8, "open": 9.0, "single": 9.0}  # seconds
LOUD = {"muted": -14.0, "open": -17.0, "single": -17.0}  # dB of the first 0.3 s, after `volume`
NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
SIX = range(38, 54)  # the roots that the first guitar does, two semitones past its ends
LICENCE = """Public domain, CC0 1.0: https://creativecommons.org/publicdomain/zero/1.0/

Recorded by Carbonthief, who gave them to the public domain in the library of Renoise:
  https://files.renoise.com/forum/downloads/Instruments/Carbonthief-Power_Chords_Std_DI/
  https://files.renoise.com/forum/downloads/Instruments/Carbonthief-Seven_String_Guitar/
Trimmed, tuned, evened and put in these SFZ for Levare, by tools/learn/heavy.py.
"""
HEAD = """// Heavy guitars by Carbonthief, public domain (CC0 1.0), put together for Levare.
// {what}
<control>
default_path=../samples/
<global>
loop_mode=no_loop
ampeg_release={release}
amp_veltrack=70
"""


@dataclass(frozen=True)
class Taken:
    """A stroke, as it was recorded."""

    file: str
    kind: str
    side: str  # "" when it was played once
    key: int  # of its root
    tune: float  # cents to be in tune
    volume: float


def onset(wave: Table, rate: int) -> int:
    """Where the string is let go: the steepest rise of the level in the first tenth of a second."""
    hop = rate // 1000
    level = np.sqrt([np.mean(wave[at : at + 2 * hop] ** 2) for at in range(0, rate // 7, hop)])
    top = level.max()
    return int(np.argmax(level > 0.25 * top)) * hop


def pitch(wave: Table, rate: int, near: int) -> float:
    """The key of what sounds, within half a semitone of the one that it should be."""
    size = 1 << 19
    some = wave[int(0.08 * rate) : int(1.6 * rate)]
    spectrum = np.abs(np.fft.rfft(some * np.hanning(len(some)), size))
    keys = np.arange(near - 0.5, near + 0.5, 0.01)

    def fits(key: float) -> float:
        hertz = 440 * 2 ** ((key - 69) / 12)
        out = 0.0
        for partial in range(1, 9):
            at = round(hertz * partial * size / rate)
            out += np.log(1e-6 + spectrum[at - 1 : at + 2].max() / spectrum.max()) / partial**0.5
        return out

    return float(keys[int(np.argmax([fits(key) for key in keys]))])


def take(path: Path, kind: str, side: str, key: int, out: Path) -> Taken:
    wave, rate = soundfile.read(path)
    start = max(0, onset(wave, rate) - round(BEFORE * rate))
    wave = wave[start : start + round(LONGEST[kind] * rate)]
    wave = scipy.signal.sosfilt(scipy.signal.butter(2, 30, "high", fs=rate, output="sos"), wave)
    wave[: rate // 1000] *= np.linspace(0, 1, rate // 1000)
    gone = min(rate // 2, len(wave) // 3)
    wave[-gone:] *= np.cos(np.linspace(0, np.pi / 2, gone)) ** 2
    level = 20 * np.log10(np.sqrt(np.mean(wave[: round(0.3 * rate)] ** 2)))
    name = f"{kind} {NAMES[key % 12]}{key // 12 - 1}{' ' + side if side else ''}.flac"
    wave = 0.89 * wave / np.abs(wave).max()
    now = 20 * np.log10(np.sqrt(np.mean(wave[: round(0.3 * rate)] ** 2)))
    soundfile.write(out / name, wave, rate, subtype="PCM_24")
    cents = 100 * (key - pitch(wave, rate, key))
    print(f"{name:20} {level:6.1f} dB {-cents:+5.0f} cents, {start / rate * 1000:3.0f} ms before")
    return Taken(name, kind, side, key, cents, LOUD[kind] - now)


def takes(six: Path, seven: Path, out: Path) -> list[Taken]:
    """The first folder has twelve open chords from E2, each to the left and to the right, and then
    the muted ones. The second, from B1, 21 muted chords, 21 open and 54 single notes."""
    found = []
    for path in sorted(six.glob("*.wav")):
        at, side = int(path.stem[6:8]), path.stem[-2]
        kind, key = ("open", 40 + at // 2) if at < 24 else ("muted", 40 + (at - 25) // 2)
        found.append(take(path, kind, side, key, out))
    for path in sorted(seven.glob("*.wav")):
        at = int(path.stem[6:8])
        kind = "muted" if at < 21 else "open" if at < 42 else "single"
        key = 35 + (at % 21 if at < 42 else at - 42)
        if kind == "single" or key not in SIX:
            found.append(take(path, kind, "", key, out))
    return found


def strokes(some: list[Taken], key: int, side: str, turns: int) -> list[Taken]:
    """What a side plays each time that it comes to a key. Never what the other plays then, and
    never the same twice: chords beside it moved by a semitone or two are as many hands more."""
    pool = sorted(
        (t for t in some if abs(t.key - key) <= 4 and bool(t.side) == (key in SIX)),
        key=lambda t: (abs(t.key - key), -t.key, t.side),
    )
    if some[0].kind == "single":
        pool = sorted(some, key=lambda t: (abs(t.key - key), -t.key))[: 2 * turns]
    pool = pool[: 2 * turns]
    one, two = pool[::2], pool[1::2]
    many = min(len(one), len(two))
    # Left and right change hands at each turn: L has the first of a pair, and then the second.
    pairs = [
        (a, b) if i % 2 == 0 else (b, a) for i, (a, b) in enumerate(zip(one, two, strict=False))
    ]
    return [pair[side == "R"] for pair in pairs[:many]]


def written(some: list[Taken], side: str, turns: int, what: str, release: float) -> str:
    lines = [HEAD.format(what=what, release=release)]
    low, high = min(t.key for t in some), max(t.key for t in some)
    if some[0].kind != "single":
        low, high = min(low, SIX[0]), max(high, SIX[-1])
    for key in range(low, high + 1):
        there = strokes(some, key, side, turns)
        for turn, t in enumerate(there, 1):
            place = f" seq_length={len(there)} seq_position={turn}" * (len(there) > 1)
            lines.append(
                f"<region> sample={t.file} key={key} pitch_keycenter={t.key} "
                f"tune={round(t.tune)} volume={t.volume:.1f}{place}"
            )
    return "\n".join(lines) + "\n"


def main() -> None:
    six, seven, out = map(Path, sys.argv[1:4])
    (out / "samples").mkdir(parents=True, exist_ok=True)
    (out / "Programs").mkdir(exist_ok=True)
    (out / "LICENCE.txt").write_text(LICENCE)
    found = takes(six, seven, out / "samples")
    for kind, name, turns, what, release in (
        (
            "muted",
            "Muted",
            4,
            "Each key is a chord: a root and its fifth, muted by the palm.",
            0.03,
        ),
        ("open", "Open", 2, "Each key is a chord: a root and its fifth, that rings.", 0.05),
        ("single", "Single", 1, "Single notes.", 0.06),
    ):
        some = [t for t in found if t.kind == kind]
        for side in "LR":
            text = written(some, side, turns, what, release)
            (out / "Programs" / f"Heavy {name} {side}.sfz").write_text(text)


if __name__ == "__main__":
    main()
