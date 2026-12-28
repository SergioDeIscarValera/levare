"""Any audio file, as the studio hears it and as a meter reads it."""

import re
import subprocess
import tempfile
from importlib import import_module
from pathlib import Path
from typing import Any
from unicodedata import combining, normalize

import numpy as np
import soundfile

from levare.dsp import Audio
from levare.engine import RATE
from levare.errors import LevareError
from levare.tape import BLOCK, Tape, whole


class ListenError(LevareError):
    pass


def named(title: str) -> str:
    """The name of the files of a piece, that any server and any system takes: its title without its
    accents. A title in another alphabet stays as it is."""
    plain = "".join(c for c in normalize("NFKD", title.lower()) if not combining(c))
    kept = plain if plain.isascii() else title.lower()
    return "".join(c if c.isalnum() else "-" for c in kept).strip("-") or "piece"


def _ours(path: Path) -> bool:
    """Whether it is as a render leaves it, and nobody has to translate it."""
    try:
        with path.open("rb") as file:
            if file.read(4) not in (b"RIFF", b"fLaC"):
                return False  # who reads an MP3 here complains of its tags on the screen
        found = soundfile.info(path)
    except (OSError, soundfile.LibsndfileError):
        return False
    return found.format in ("WAV", "FLAC") and found.samplerate == RATE


def load(path: Path) -> Audio:
    """Any file that ffmpeg reads, as (2, samples) at the rate of the studio."""
    return whole(taped(path))


def taped(path: Path, most: int = 2) -> Any:
    """The same on a tape, for who looks at a block of it and then at the next one."""
    with tempfile.TemporaryDirectory() as folder:
        plain = path
        if not _ours(path):
            plain = Path(folder) / "plain.wav"
            command: list[str | Path] = ["ffmpeg", "-v", "error", "-i", path, "-map", "0:a:0"]
            command += ["-ar", str(RATE), "-c:a", "pcm_f32le", plain]
            with subprocess.Popen(
                command, stdin=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True
            ) as run:
                # Whoever reads a recording filters it next, and to load what does it takes as long.
                import_module("scipy.signal")
                told = run.communicate()[1]
            if run.returncode:
                said = (told.strip().splitlines() or ["ffmpeg failed"])[-1]
                raise ListenError(f"cannot listen to {path}: {said}")
        with soundfile.SoundFile(plain) as file:
            if file.channels > most:
                raise ListenError(
                    f"{path} has {file.channels} channels: only mono and stereo are read"
                )
            out = Tape((max(2, file.channels), file.frames))
            for at in range(0, file.frames, BLOCK):
                out[:, at : at + BLOCK] = file.read(BLOCK, "float32", always_2d=True).T
    return out


def stretch(path: Path, begin: float, seconds: float) -> Audio:
    """So many seconds of a file from there on, in stereo, without reading the rest of it. Where it
    ends before that, there is silence."""
    size, start = round(seconds * RATE), round(begin * RATE)
    out = np.zeros((2, size), np.float32)
    if _ours(path):
        with soundfile.SoundFile(path) as file:
            file.seek(min(start, file.frames))
            some = file.read(size, "float32", always_2d=True).T
    else:
        command = ["ffmpeg", "-v", "error", "-ss", str(begin), "-t", str(seconds), "-i", str(path)]
        command += ["-map", "0:a:0", "-ar", str(RATE), "-ac", "2", "-f", "f32le", "-"]
        run = subprocess.run(command, stdin=subprocess.DEVNULL, capture_output=True)
        if run.returncode:
            said = (run.stderr.decode(errors="replace").strip().splitlines() or ["it failed"])[-1]
            raise ListenError(f"cannot listen to {path}: {said}")
        some = np.frombuffer(run.stdout, np.float32).reshape(-1, 2).T[:, :size]
    out[:, : some.shape[1]] = some[:2]
    return out


def lasts(path: Path) -> float:
    """The seconds of a file."""
    if _ours(path):
        return float(soundfile.info(path).duration)
    command = ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0"]
    run = subprocess.run(
        [*command, str(path)], stdin=subprocess.DEVNULL, capture_output=True, text=True
    )
    if run.returncode or not run.stdout.strip():
        said = (run.stderr.strip().splitlines() or ["it says no length"])[-1]
        raise ListenError(f"cannot listen to {path}: {said}")
    return float(run.stdout)


def save(path: Path, audio: Audio, subtype: str = "PCM_16") -> None:
    """The audio in a file, a block at a time."""
    with soundfile.SoundFile(path, "w", RATE, len(audio), subtype) as file:
        for at in range(0, audio.shape[1], BLOCK):
            file.write(audio[:, at : at + BLOCK].T)


def meter(path: Path | str) -> list[str | Path]:
    """The command that measures a file, or what comes to it when the path is "-"."""
    command: list[str | Path] = ["ffmpeg", "-hide_banner", "-nostats", "-i", path]
    return [*command, "-af", "ebur128=peak=true", "-f", "null", "-"]


def levels(path: Path) -> dict[str, float]:
    """Loudness, its range and the true peak of a file, as EBU R 128 measures them."""
    return measured(
        subprocess.run(
            meter(path), stdin=subprocess.DEVNULL, capture_output=True, text=True, check=True
        ).stderr
    )


def measured(said: str) -> dict[str, float]:
    """The same, from what the meter said."""
    names = {
        "lufs": r"I:\s+(-?[\d.]+)",
        "lra": r"LRA:\s+(-?[\d.]+)",
        "peak": r"Peak:\s+(-?[\d.]+|-inf)",
    }
    told = said.rsplit("Summary:", 1)[1]
    return {name: float(re.findall(rule, told)[0]) for name, rule in names.items()}
