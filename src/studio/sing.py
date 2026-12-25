"""Sung songs from words and a description, by ACE-Step 1.5 on this machine's processor."""

import difflib
import json
import os
import re
import resource
import shutil
import subprocess
import time
import unicodedata
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import soundfile
from scipy import signal

from studio import ear
from studio.engine import RATE, STUDIO
from studio.mix import Master, master
from studio.score import Song

ACE = STUDIO / "bin" / "acestep"
MODELS = STUDIO / "models"
MEMORY = "5G"


class SingError(Exception):
    pass


@dataclass
class Take:
    path: Path
    words: float  # share of the lyrics a listener makes out, None for an instrumental
    heard: str
    findings: list[ear.Finding]


def _run(tool: str, request: Path) -> None:
    command = [ACE / tool, "--models", MODELS, "--request", request]
    if shutil.which("systemd-run"):
        # A model that outgrows its share ends alone, and the sessions beside it go on.
        cage = ["systemd-run", "--user", "--scope", "-q", "-p", f"MemoryMax={MEMORY}"]
        command = [*cage, "-p", "MemorySwapMax=0", "-p", "CPUWeight=40", *command]
    env = os.environ | {"LD_LIBRARY_PATH": str(ACE)}
    done = subprocess.run(command, check=False, capture_output=True, text=True, env=env)
    if done.returncode:
        raise SingError(f"{tool} failed ({done.returncode}): {done.stderr[-600:]}")


def plain(text: str) -> list[str]:
    """The words that are sung: no [section] marks, no accents, no case."""
    text = re.sub(r"\[[^\]]*\]", " ", text)
    text = unicodedata.normalize("NFD", text.lower())
    return re.findall(r"[a-z0-9]+", "".join(c for c in text if not unicodedata.combining(c)))


def understood(lyrics: str, heard: str) -> float:
    """Share of the words that come through in their order. A near miss counts for half."""
    asked, got = plain(lyrics), plain(heard)
    if not asked:
        return 1.0
    score = 0.0
    for kind, a, b, c, d in difflib.SequenceMatcher(None, asked, got, False).get_opcodes():
        if kind == "equal":
            score += b - a
        elif kind == "replace":
            for x, y in zip(asked[a:b], got[c:d], strict=False):
                score += 0.5 * (difflib.SequenceMatcher(None, x, y).ratio() > 0.6)
    return score / len(asked)


def transcribe(audio: np.ndarray, language: str) -> str:
    from faster_whisper import WhisperModel

    model = WhisperModel(
        "small", device="cpu", compute_type="int8", download_root=str(MODELS / "whisper")
    )
    mono = signal.resample_poly(audio.mean(0), 1, RATE // 16000).astype(np.float32)
    parts, _ = model.transcribe(mono, language=language or None, condition_on_previous_text=False)
    return " ".join(part.text.strip() for part in parts)


def sing(
    folder: Path | str,
    caption: str,
    lyrics: str = "[Instrumental]",
    language: str = "es",
    seconds: float = 120,
    bpm: int = 0,
    key: str = "",
    takes: int = 2,
    seed: int = 1,
    genre: str = "pop",
    lufs: float = -13.0,
) -> list[Take]:
    """Makes the takes, masters each and returns them best first."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    found = []
    for number in range(1, takes + 1):
        begun = time.monotonic()
        request = folder / f"take{number}.json"
        said = {
            "caption": caption,
            "lyrics": lyrics,
            "duration": seconds,
            "bpm": bpm,
            "keyscale": key,
            "timesignature": "4",
            "vocal_language": language,
            "seed": seed + number - 1,
            "output_format": "wav32",
        }
        request.write_text(json.dumps(said, ensure_ascii=False, indent=1))
        _run("ace-lm", request)
        _run("ace-synth", planned := folder / f"take{number}0.json")
        raw = folder / f"take{number}00.wav"
        audio, rate = soundfile.read(raw, dtype="float32", always_2d=True)
        if rate != RATE:
            raise SingError(f"the model gave {rate} Hz")
        audio = audio.T
        heard = transcribe(audio, language) if plain(lyrics) else ""
        done = master(audio, Master(lufs=lufs, genre=genre, match=0.3, drive=0), Song("", 60))
        path = folder / f"take{number}.wav"
        soundfile.write(path, done.T, RATE, subtype="PCM_24")
        subprocess.run(
            ["ffmpeg", "-v", "error", "-y", "-i", path, "-b:a", "320k", path.with_suffix(".mp3")],
            check=True,
        )
        ear.picture(path, path.with_suffix(".png"))
        raw.unlink()
        planned.unlink()
        take = Take(path, understood(lyrics, heard), heard, ear.measure(path, genre, lufs))
        found.append(take)
        wrong = [f"{f.check} ({f.said})" for f in take.findings if f.level != "ok"]
        top = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss / 1e6
        print(
            f"[take {number}] {take.words:.0%} of the words, {time.monotonic() - begun:.0f} s, "
            f"{top:.1f} GB at most; {'; '.join(wrong) or 'nothing wrong'}\n  heard: {heard}",
            flush=True,
        )
    found.sort(
        key=lambda t: (-round(t.words, 1), sum(f.level == "fail" for f in t.findings), -t.words)
    )
    print(f"[best] {found[0].path}")
    return found
