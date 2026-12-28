"""The wheel that bends a note, and what a patch does between two of them. Whoever made an
instrument chose how far its wheel goes: two semitones in most, five in a saxophone, twelve in a
guitar, none in some. A bend is written in semitones, so here each one is told how far it has to go
for them to be what is heard."""

import re
from dataclasses import replace
from operator import attrgetter
from pathlib import Path

from levare.score import MOST, USUAL, Note, Track
from levare.sfz import everywhere, kept, placed

_PATCH = re.compile(rb'<([ab])_pbrange_(up|dn)\b[^>]*?\bvalue="([^"]+)"([^>]*)')
_SFZ = re.compile(r"\bbend_(up|down)=(-?[\d.]+)")


def turned(patch: Path, wide: int) -> tuple[tuple[str, float], ...]:
    """What to set on top of a Surge patch for its wheel to go that far, if it goes elsewhere."""
    found = _PATCH.findall(patch.read_bytes())
    fine = b'extend_range="1"'  # it counts in hundredths
    if len(found) == 4 and all(float(at) == wide and fine not in more for *_, at, more in found):
        return ()
    return tuple(
        (f"{half}_pitch_bend_{way}_range", wide / MOST) for half in "ab" for way in ("up", "down")
    )


def voices(patch: Path) -> str:
    """How many notes a patch plays at once, and what it does between two of them."""
    said = {
        name.decode(): float(value)
        for name, value in re.findall(
            rb'<a_(polymode|portamento)\b[^>]*?\bvalue="([^"]+)"', patch.read_bytes()
        )
    }
    many = "one voice" if 1 <= said.get("polymode", 0) <= 4 else "many voices"
    slow = said.get("portamento", -8.0)
    return f"{many}, slides {1000 * 2**slow:.0f} ms from note to note" if slow > -8 else many


def bent(path: Path, wide: int, folder: Path) -> Path:
    """The same SFZ with a wheel that goes that far, made once and kept in the folder. What it
    keeps still, as the noise of a finger, stays still."""
    text = "\n".join(placed(path)) + "\n"
    reach = {"up": 100 * wide, "down": -100 * wide}
    if wide == USUAL and all(float(at) in (0, reach[way]) for way, at in _SFZ.findall(text)):
        return path

    def far(said: re.Match[str]) -> str:
        """Some guitars go up whichever way it is turned, and each string by its own."""
        return f"bend_{said[1]}={reach[said[1]]}" if float(said[2]) else said[0]

    ours = f"bend_up={reach['up']} bend_down={reach['down']}"
    return kept(everywhere(_SFZ.sub(far, text), ours), folder)


def slid(track: Track, ms: float) -> Track:
    """The same part for a sampler that plays with one voice: notes that touch are one recording,
    whose wheel goes to each of them in so many milliseconds. What is written stays as it is."""
    out = replace(track, notes=[], bends=[*track.bends], graced=True)
    now: Note | None = None
    for note in sorted(track.notes, key=attrgetter("start", "pitch")):
        touches = now and now.start < note.start <= now.start + now.length + 1e-3
        away = note.pitch - out.notes[-1].pitch if out.notes else 0
        if now and touches and note.pitch != now.pitch and abs(away) <= MOST:
            first = out.notes[-1]
            over = min(ms / 60_000 * track.pace(note.start), 0.9 * note.length)
            out.bend((note.start, now.pitch - first.pitch), (note.start + over, away))
            first.length = note.start + note.length - first.start
        else:
            if out.bends and out.bends[-1][1]:  # it is back before the next one is struck
                out.bend((note.start - 0.005, 0))
            out.notes.append(replace(note))
        now = note
    return out
