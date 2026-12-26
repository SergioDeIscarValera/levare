"""Listens with numbers and a picture: what can be wrong in a piece without anybody hearing it."""

import re
import subprocess
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import soundfile
from scipy import signal

from levare.dsp import Audio, filtered, middle, spectra
from levare.engine import RATE
from levare.errors import LevareError
from levare.genres import SLOPES
from levare.loudness import energies, gated, loudness
from levare.mix import bands, target
from levare.score import NAMES, Song

FLAM = 0.035  # seconds: from here on two notes are not one


class ListenError(LevareError):
    pass


@dataclass
class Finding:
    level: str  # fail, warn or ok
    check: str
    said: str


def _ours(path: Path) -> bool:
    """Whether it is as a render leaves it, and nobody has to translate it."""
    try:
        found = soundfile.info(path)
    except soundfile.LibsndfileError:
        return False
    return found.format in ("WAV", "FLAC") and found.samplerate == RATE


def load(path: Path) -> Audio:
    """Any file that ffmpeg reads, as (2, samples) at the rate of the studio."""
    with tempfile.TemporaryDirectory() as folder:
        plain = path
        if not _ours(path):
            plain = Path(folder) / "plain.wav"
            command: list[str | Path] = ["ffmpeg", "-v", "error", "-i", path, "-map", "0:a:0"]
            command += ["-ar", str(RATE), "-c:a", "pcm_f32le", plain]
            run = subprocess.run(command, check=False, capture_output=True, text=True)
            if run.returncode:
                said = (run.stderr.strip().splitlines() or ["ffmpeg failed"])[-1]
                raise ListenError(f"cannot listen to {path}: {said}")
        audio = soundfile.read(plain, dtype="float32", always_2d=True)[0].T
    if len(audio) > 2:
        raise ListenError(f"{path} has {len(audio)} channels: only mono and stereo are read")
    return np.ascontiguousarray(audio) if len(audio) == 2 else np.repeat(audio, 2, axis=0)


def levels(path: Path) -> dict[str, float]:
    """Loudness, its range and the true peak of a file, as EBU R 128 measures them."""
    told = subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-nostats",
            "-i",
            path,
            "-af",
            "ebur128=peak=true",
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
        text=True,
        check=True,
    ).stderr.rsplit("Summary:", 1)[1]
    names = {
        "lufs": r"I:\s+(-?[\d.]+)",
        "lra": r"LRA:\s+(-?[\d.]+)",
        "peak": r"Peak:\s+(-?[\d.]+|-inf)",
    }
    return {name: float(re.findall(rule, told)[0]) for name, rule in names.items()}


def short_term(audio: Audio) -> tuple[Audio, Audio]:
    """The loudness of the three seconds around each half second."""
    steps = energies(audio)
    starts = np.arange(0, max(1, len(steps) - 30), 5)
    return starts / 10 + 1.5, np.array([gated(steps[start : start + 30]) for start in starts])


def _rms(audio: Audio) -> float:
    return 10 * np.log10(np.mean(audio**2) + 1e-20)


def slope(centres: Audio, power: Audio) -> float:
    inside = (centres >= 100) & (centres <= 4000)
    return float(np.polyfit(np.log2(centres[inside]), power[inside], 1)[0])


def measure(
    path: Path,
    genre: str = "pop",
    lufs: float | None = None,
    ceiling: float = -1.0,
    audio: Audio | None = None,
    lowest: float = 0,
    who: Callable[[float, float], str] | None = None,
) -> list[Finding]:
    """`audio` is what the file holds, for who has it at hand. Nothing is missed under the `lowest`
    note, in hertz, and `who` says which parts live between two frequencies."""
    audio = load(path) if audio is None else audio
    out = []

    def say(ok: Any, check: str, said: str, bad: str = "fail") -> None:
        out.append(Finding("ok" if ok else bad, check, said))

    level = levels(path)
    if lufs is not None:
        say(abs(level["lufs"] - lufs) <= 1, "loudness", f"{level['lufs']} LUFS, asked {lufs}")
    say(level["peak"] <= ceiling + 0.05, "true peak", f"{level['peak']} dBTP, ceiling {ceiling}")
    plr = level["peak"] - level["lufs"]
    say(plr >= 8, "punch", f"peak to loudness {plr:.1f} dB, squashed under 8", "warn")
    say(level["lra"] >= 3, "dynamics", f"loudness range {level['lra']} LU, flat under 3", "warn")
    centres, power = bands(audio)
    tilt, wanted = slope(centres, power), SLOPES[genre]
    say(abs(tilt - wanted) <= 1.5, "tone", f"{tilt:.1f} dB/octave, {genre} is {wanted}", "warn")
    gap = power - target(centres, genre)
    gap -= gap[(centres > 100) & (centres < 8000)].mean()
    off = [
        f"{low:.0f}{f' to {high:.0f}' if high > low else ''} Hz {much:+.0f} dB"
        + (f" ({who(low, high)})" if who else "")
        for low, high, much in _runs(centres, gap, lowest)
    ]
    say(not off, "bands", f"far from {genre}: {', '.join(off) or 'none'}", "warn")
    left, right = audio
    match = float(np.corrcoef(left, right)[0, 1])
    say(match > 0.1, "phase", f"stereo correlation {match:.2f}", "warn")
    mono = middle(audio)
    lost = _rms(audio) - _rms(mono)
    say(lost < 3, "mono", f"a phone speaker loses {lost:.1f} dB", "warn")
    low = filtered(signal.butter(4, 110, "low", fs=RATE, output="sos"), audio)
    side = _rms((low[0] - low[1]) / 2) - _rms(low.mean(0))
    say(side < -12, "bass", f"sides {side:.0f} dB under the centre below 110 Hz", "warn")
    say(abs(audio[:, -480:]).max() < 0.003, "ending", "the tail dies out before the file ends")
    clicks = _clicks(mono)
    say(clicks == 0, "clicks", f"{clicks} jumps in the wave")
    return out


def _runs(centres: Audio, gap: Audio, lowest: float) -> list[tuple[float, float, float]]:
    """The bands that are far from where they should be, those that lie together as one: from where,
    to where and by how much at most."""
    out: list[tuple[float, float, float]] = []
    last = -9
    for i, (hertz, much) in enumerate(zip(centres.tolist(), gap.tolist(), strict=True)):
        if abs(much) <= 7 or hertz > 12000 or hertz * 2 ** (1 / 6) < lowest:
            continue
        if i == last + 1 and out[-1][2] * much > 0:
            out[-1] = (out[-1][0], hertz, max(out[-1][2], much, key=abs))
        else:
            out.append((hertz, hertz, much))
        last = i
    return out


def _clicks(wave: Audio) -> int:
    """Lone jumps far above what the wave around them does: a cut sample, a dropped buffer."""
    jump = np.abs(np.diff(wave, n=2))
    high = np.flatnonzero(jump > 0.15)
    if not len(high):
        return 0
    so_far = np.concatenate([[0.0], np.cumsum(jump.astype(np.float64) ** 2)])
    around = so_far[np.minimum(high + 481, len(jump))] - so_far[np.maximum(high - 480, 0)]
    return int(np.sum(jump[high] > 15 * (np.sqrt(around / 961) + 1e-4)))


def compare_sections(audio: Audio, song: Song) -> list[tuple[str, float]]:
    ends = [start for _, start in song.sections[1:]] + [song.end] * bool(song.sections)
    found = []
    for (name, start), end in zip(song.sections, ends, strict=True):
        a, b = (round(song.seconds(x) * RATE) for x in (start, end))
        found.append((name, round(loudness(audio[:, a:b]), 1)))
    return found


WINDOW = 4096
THIRDS = 200 * 2 ** (np.arange(0, 16) / 3)


def presence(audio: Audio) -> Audio:
    """The energy of a part by thirds of an octave where melodies live, window by window."""
    starts = np.searchsorted(np.fft.rfftfreq(WINDOW, 1 / RATE), THIRDS)
    found = []
    for rows in spectra(middle(audio), WINDOW, around=True):
        energy = np.abs(rows[:, starts[0] : starts[-1]] * (2 / WINDOW)) ** 2
        found.append(np.add.reduceat(energy, starts[:-1] - starts[0], axis=1))
    return np.concatenate(found).T


def masking(parts: dict[str, Audio], lead: str) -> list[tuple[str, float]]:
    """Who covers the lead, by the presence of each part: how much of what the lead plays has the
    other over it, in the bands of the lead."""
    own = parts[lead]
    on = own.sum(0) > np.percentile(own.sum(0), 95) * 0.02
    own = own[:, on]
    main = own > own.max(0) * 0.25
    found = []
    for name, part in parts.items():
        if name != lead:
            over = part[:, on][main] > own[main]
            found.append((name, round(float(over.mean()) * 100)))
    return sorted(found, key=lambda f: -f[1])


def _flams(song: Song) -> list[str]:
    """What is written on the same beat and does not fall together: one part swings, and somebody
    forgot to tell the other."""
    straight = {n: t for n, t in song.tracks.items() if t.swing == 1 and t.notes}
    out = []
    for name, track in song.tracks.items():
        if track.swing < 1.2:
            continue
        mine = {round(note.start, 2) for note in track.notes}
        late = {beat: abs(song.seconds(track.swung(beat)) - song.seconds(beat)) for beat in mine}
        with_ = []
        for other, its in straight.items():
            shared = [beat for beat in {round(n.start, 2) for n in its.notes} if beat in mine]
            apart = [late[beat] for beat in shared if late[beat] > FLAM]
            if len(apart) >= 4 and len(apart) > len(shared) / 8:
                with_.append(other)
        if with_:
            out.append(
                f"{name} swings and {', '.join(with_)} do not: what they play together off the "
                f"beat falls {1000 * max(late.values()):.0f} ms apart. Give them its "
                f"swing={track.swing:g}"
            )
    return out


def score_findings(song: Song) -> list[Finding]:
    """What the written notes give away: clashes, machine dynamics, a form that never returns."""
    out = []
    tonal = {
        n: t for n, t in song.tracks.items()
        if not any(w in n for w in ("kick", "snare", "hats", "toms", "cymbals", "perc"))
        and getattr(t.instrument, "tuned", True)
    }  # fmt: skip
    clashes = []
    for bar in range(int(song.end // song.beats_per_bar)):
        beat = bar * song.beats_per_bar
        sounding = [
            (name, n.pitch, f"{NAMES[n.pitch % 12]}{n.pitch // 12 - 1}")
            for name, t in tonal.items()
            for n in t.notes
            if n.start <= beat + 0.05 < n.start + n.length
        ]
        for i, (a, x, one) in enumerate(sounding):
            for b, y, other in sounding[i + 1 :]:
                if a != b and abs(x - y) == 1:
                    clashes.append(f"bar {bar + 1} {a} {one} / {b} {other}")
    out.append(
        Finding(
            "warn" if clashes else "ok", "clashes", f"semitones on the one: {clashes[:8] or 'none'}"
        )
    )
    out += [Finding("warn", "flam", said) for said in _flams(song)]
    for name, track in song.tracks.items():
        speeds = {n.velocity for n in track.notes}
        if len(track.notes) > 16 and len(speeds) < 4:
            out.append(Finding("warn", "touch", f"{name} plays at {len(speeds)} strengths only"))
    return out
