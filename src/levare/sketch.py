"""From a tune to a song file: a first arrangement of it, to hear it at once and to change it."""

import json
import re
from pathlib import Path
from textwrap import wrap

from levare.clay import moved
from levare.errors import LevareError
from levare.score import Track

START = Path(__file__).parent / "data" / "arrangement.py"
MIDDLE = 67  # G4: around here a lead sings


def sketch(out: Path, source: str, bpm: float, beats: int, key: str, line: str, chords: str) -> str:
    """Writes the song file, and says its text. A tune out of the reach of the lead is carried some
    octaves."""
    if out.exists():
        raise LevareError(f"{out} is there already, and somebody may have changed it")
    notes = Track("tune", None).line(0, line).notes
    middle = sum(note.pitch * note.length for note in notes) / sum(note.length for note in notes)
    line = moved(line, key, 7 * round((MIDDLE - middle) / 12))
    title = re.sub(r"[^\w' ]+|_", " ", out.stem).strip().capitalize() or "Tune"
    text = START.read_text()
    for old, new in (
        ('KEY, BPM, BEATS, BARS = "C major", 100, 4, 1',
         f'KEY, BPM, BEATS, BARS = "{key}", {bpm:.0f}, {beats}, {chords.count("|") + 1}'),
        ('TUNE = "C4:4"', f"TUNE = {_wrapped(line)}"),
        ('CHORDS = "C"', f"CHORDS = {_wrapped(chords)}"),
        ('"OUT"', json.dumps(f"out/{out.stem}")),
        ("SOURCE", source),
        ("TITLE", title),
    ):  # fmt: skip
        text = text.replace(old, new)
    out.write_text(text)
    return text


def _wrapped(text: str) -> str:
    rows = wrap(text, 88)
    if len(rows) == 1:
        return f'"{text}"'
    return "(\n" + "\n".join(f'    "{row} "' for row in rows[:-1]) + f'\n    "{rows[-1]}"\n)'
