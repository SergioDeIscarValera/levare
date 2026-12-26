"""Any audio file, as the studio hears it and as a meter reads it."""

import re
import subprocess
import tempfile
from pathlib import Path

import numpy as np
import soundfile

from levare.dsp import Audio
from levare.engine import RATE
from levare.errors import LevareError


class ListenError(LevareError):
    pass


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
