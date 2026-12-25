"""Listens with numbers and a picture: what can be wrong in a piece without anybody hearing it."""

import itertools
import re
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import soundfile
from scipy import signal

from levare.dynamics import Audio
from levare.engine import RATE
from levare.errors import LevareError
from levare.mix import SLOPES, bands, loudness, target
from levare.score import Song


class ListenError(LevareError):
    pass


@dataclass
class Finding:
    level: str  # fail, warn or ok
    check: str
    said: str


def load(path: Path) -> Audio:
    """Any file that ffmpeg reads, as (2, samples) at the rate of the studio."""
    with tempfile.TemporaryDirectory() as folder:
        plain = Path(folder) / "plain.wav"
        command: list[str | Path] = [
            "ffmpeg",
            "-v",
            "error",
            "-i",
            path,
            "-map",
            "0:a:0",
            "-ar",
            str(RATE),
        ]
        run = subprocess.run(
            [*command, "-c:a", "pcm_f32le", plain], check=False, capture_output=True, text=True
        )
        if run.returncode:
            said = (run.stderr.strip().splitlines() or ["ffmpeg failed"])[-1]
            raise ListenError(f"cannot listen to {path}: {said}")
        audio = soundfile.read(plain, dtype="float32", always_2d=True)[0].T
    if len(audio) > 2:
        raise ListenError(f"{path} has {len(audio)} channels: only mono and stereo are read")
    return audio if len(audio) == 2 else np.repeat(audio, 2, axis=0)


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


def short_term(audio: Audio, hop: float = 0.5) -> tuple[Audio, Audio]:
    size, step = 3 * RATE, round(hop * RATE)
    starts = np.arange(0, max(1, audio.shape[1] - size), step)
    return (starts + size / 2) / RATE, np.array([loudness(audio[:, s : s + size]) for s in starts])


def _rms(audio: Audio) -> float:
    return 10 * np.log10(np.mean(audio**2) + 1e-20)


def slope(audio: Audio) -> float:
    centres, power = bands(audio)
    inside = (centres >= 100) & (centres <= 4000)
    return float(np.polyfit(np.log2(centres[inside]), power[inside], 1)[0])


def measure(
    path: Path, genre: str = "pop", lufs: float | None = None, ceiling: float = -1.0
) -> list[Finding]:
    audio = load(path)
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
    tilt, wanted = slope(audio), SLOPES[genre]
    say(abs(tilt - wanted) <= 1.5, "tone", f"{tilt:.1f} dB/octave, {genre} is {wanted}", "warn")
    centres, power = bands(audio)
    gap = power - target(centres, genre)
    gap -= gap[(centres > 100) & (centres < 8000)].mean()
    off = [
        f"{c:.0f} Hz {g:+.0f}"
        for c, g in zip(centres, gap, strict=True)
        if abs(g) > 7 and c < 12000
    ]
    say(not off, "bands", f"far from {genre}: {', '.join(off) or 'none'}", "warn")
    left, right = audio
    match = float(np.corrcoef(left, right)[0, 1])
    say(match > 0.1, "phase", f"stereo correlation {match:.2f}", "warn")
    lost = _rms(audio) - _rms(audio.mean(0))
    say(lost < 3, "mono", f"a phone speaker loses {lost:.1f} dB", "warn")
    low = signal.sosfilt(signal.butter(4, 110, "low", fs=RATE, output="sos"), audio)
    side = _rms((low[0] - low[1]) / 2) - _rms(low.mean(0))
    say(side < -12, "bass", f"sides {side:.0f} dB under the centre below 110 Hz", "warn")
    say(abs(audio[:, -480:]).max() < 0.003, "ending", "the tail dies out before the file ends")
    clicks = _clicks(audio)
    say(clicks == 0, "clicks", f"{clicks} jumps in the wave")
    return out


def _clicks(audio: Audio) -> int:
    """Lone jumps far above what the wave around them does: a cut sample, a dropped buffer."""
    jump = np.abs(np.diff(audio.mean(0), n=2))
    usual = np.sqrt(signal.fftconvolve(jump**2, np.ones(961) / 961, "same").clip(0)) + 1e-4
    return int(np.sum((jump > 15 * usual) & (jump > 0.15)))


def compare_sections(audio: Audio, song: Song) -> list[tuple[str, float]]:
    ends = [start for _, start in song.sections[1:]] + [song.end]
    found = []
    for (name, start), end in zip(song.sections, ends, strict=True):
        a, b = (round(song.seconds(x) * RATE) for x in (start, end))
        found.append((name, round(loudness(audio[:, a:b]), 1)))
    return found


def masking(stems: dict[str, Audio], lead: str) -> list[tuple[str, float]]:
    """Who covers the lead: for each part, how far it is over the lead in the lead's own bands."""
    edges = 200 * 2 ** (np.arange(0, 16) / 3)
    _, _, voice = signal.stft(stems[lead].mean(0), RATE, nperseg=4096)
    freqs = np.fft.rfftfreq(4096, 1 / RATE)
    pick = [np.flatnonzero((freqs >= a) & (freqs < b)) for a, b in itertools.pairwise(edges)]

    def energy(spectrum: Audio) -> Audio:
        return np.array([(np.abs(spectrum[p]) ** 2).sum(0) for p in pick])

    own = energy(voice)
    on = own.sum(0) > np.percentile(own.sum(0), 95) * 0.02
    main = own[:, on] > own[:, on].max(0) * 0.25

    def over(name: str) -> tuple[str, float]:
        other = energy(signal.stft(stems[name].mean(0), RATE, nperseg=4096)[2])[:, on]
        gap = 10 * np.log10((other[main] + 1e-12) / (own[:, on][main] + 1e-12))
        return name, round(float((gap > 0).mean()) * 100)

    with ThreadPoolExecutor(4) as pool:
        found = list(pool.map(over, [name for name in stems if name != lead]))
    return sorted(found, key=lambda f: -f[1])


def score_findings(song: Song) -> list[Finding]:
    """What the written notes give away: clashes, machine dynamics, a form that never returns."""
    out = []
    tonal = {
        n: t for n, t in song.tracks.items()
        if not any(w in n for w in ("kick", "snare", "hats", "toms", "cymbals", "perc"))
    }  # fmt: skip
    clashes = []
    for bar in range(int(song.end // song.beats_per_bar)):
        beat = bar * song.beats_per_bar
        sounding = [
            (name, n.pitch)
            for name, t in tonal.items()
            for n in t.notes
            if n.start <= beat + 0.05 < n.start + n.length
        ]
        for i, (a, x) in enumerate(sounding):
            for b, y in sounding[i + 1 :]:
                if a != b and abs(x - y) == 1:
                    clashes.append(f"bar {bar + 1} {a}/{b}")
    out.append(
        Finding(
            "warn" if clashes else "ok", "clashes", f"semitones on the one: {clashes[:8] or 'none'}"
        )
    )
    for name, track in song.tracks.items():
        speeds = {n.velocity for n in track.notes}
        if len(track.notes) > 16 and len(speeds) < 4:
            out.append(Finding("warn", "touch", f"{name} plays at {len(speeds)} strengths only"))
    return out


def picture(path: Path, out: Path, song: Song | None = None) -> Path:
    """One image to read a piece by: waveform and loudness, spectrogram, form and tone."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    audio = load(path)
    mono = audio.mean(0)
    figure = plt.figure(figsize=(15, 10), layout="constrained")
    grid = figure.add_gridspec(3, 3, height_ratios=[1, 1.6, 1.8])
    top, middle = figure.add_subplot(grid[0, :]), figure.add_subplot(grid[1, :])
    form, tone = figure.add_subplot(grid[2, 0]), figure.add_subplot(grid[2, 1:])
    seconds = audio.shape[1] / RATE
    step = max(1, len(mono) // 4000)
    wave = np.abs(mono[: len(mono) // step * step]).reshape(-1, step).max(1)
    top.fill_between(np.linspace(0, seconds, len(wave)), wave, -wave, color="0.75")
    top.set(xlim=(0, seconds), title="waveform, and short-term LUFS in red")
    times, levels = short_term(audio)
    right = top.twinx()
    right.plot(times, np.maximum(levels, -45), color="crimson")
    freqs, frames, power = signal.stft(mono, RATE, nperseg=4096, noverlap=2048)
    power = 20 * np.log10(np.abs(power) + 1e-7)
    middle.pcolormesh(
        frames[::2], freqs[2:1366], power[2:1366, ::2], cmap="magma", vmin=-100, vmax=-25
    )
    middle.set(yscale="log", ylim=(30, 16000), title="spectrogram")
    for name, at in [(n, song.seconds(b)) for n, b in song.sections] if song else []:
        for axis in (top, middle):
            axis.axvline(at, color="tab:blue", lw=1)
        top.text(at, 0.98, " " + name, transform=top.get_xaxis_transform(), va="top")
    chroma = np.zeros((12, power.shape[1]))
    for index in np.flatnonzero((freqs > 80) & (freqs < 4000)):
        chroma[round(12 * np.log2(freqs[index] / 440)) % 12] += 10 ** (power[index] / 20)
    hop = max(1, round(RATE / 2048))
    chroma = chroma[:, : chroma.shape[1] // hop * hop].reshape(12, -1, hop).mean(2)
    chroma /= np.linalg.norm(chroma, axis=0) + 1e-9
    form.imshow(chroma.T @ chroma, origin="lower", extent=(0, seconds, 0, seconds), vmin=0.5)
    form.set_title("form: stripes off the diagonal are returns")
    centres, tones = bands(audio)
    tone.semilogx(centres, tones - tones.mean(), "k", lw=2, label="this piece")
    for genre in ("electronic", "rock", "jazz"):
        line = target(centres, genre)
        tone.semilogx(centres, line - line.mean(), "--", label=genre)
    tone.legend()
    tone.set_title("spectrum against genres")
    figure.savefig(out, dpi=80)
    plt.close(figure)
    return out
