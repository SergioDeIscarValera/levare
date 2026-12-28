"""Who plays the short notes. A note that somebody held for the recording speaks late and swells,
and cut short it is a sigh: a library has other recordings for what the tongue or the bow strikes.
Here one part plays both, each note with its own, and as loud."""

import re
from bisect import bisect_right
from collections.abc import Iterable
from dataclasses import replace
from operator import itemgetter
from pathlib import Path

import mido

from levare.score import Events, Note, Song, Track
from levare.sfz import everywhere, kept, placed

BRIEF = 0.3  # seconds: a shorter one is struck
GATE = 119  # the control that says which of the two is to play, and that no instrument uses
LATE = 30.0  # milliseconds: from here on a recording is slow to speak
MANY = 12  # short notes in it, for somebody to be told
# What the libraries call a note that was held, and one that was struck.
_HELD = re.compile(
    r"(sustain|sus ?vib|sus ?vb|sus ?nv|sus|vibrato|vib|nv|plain)(-quiet)?$", re.IGNORECASE
)
_STRUCK = "Stac", "Spic", "Staccato", "Spiccato"
_CURVE = re.compile(r"\bcurve_index=(\d+)")


def brother(path: Path) -> Path | None:
    """The file with the short notes of an instrument, beside the one with its long ones."""
    stem = _HELD.sub("", path.stem)
    found = (path.with_name(f"{stem}{word}.sfz") for word in _STRUCK if stem != path.stem)
    return next((file for file in found if file.is_file()), None)


def brief(song: Song, track: Track) -> tuple[Track, Track]:
    """The part without its short notes, and with them alone. One that is tied to another is played
    in the same breath, however short."""
    notes = sorted(track.notes, key=lambda note: note.start)
    starts = [note.start for note in notes]
    tied = set[int]()
    for note in notes:
        end = note.start + note.length - 1e-6
        # The next one to begin, and all that begin with it.
        after = bisect_right(starts, note.start)
        if after < len(notes) and starts[after] < end:
            tied |= {id(note), *(id(one) for one in _with(notes, after))}

    def short(note: Note) -> bool:
        return id(note) not in tied and song.lasts(note) < BRIEF

    struck = [note for note in track.notes if short(note)]
    held = [note for note in track.notes if not short(note)]
    return replace(track, notes=held), replace(track, notes=struck, controls=[], bends=[])


def _with(notes: list[Note], first: int) -> Iterable[Note]:
    for note in notes[first:]:
        if note.start > notes[first].start:
            return
        yield note


def together(held: Events, struck: Events) -> Events:
    """What the two are asked for, as one player hears it: before each note, whose it is. A key is
    one key: whoever takes it, the other lets it go."""
    out: Events = []
    down: dict[int, int] = {}
    now = 0
    both = [(at, who, said) for who, some in enumerate((held, struck)) for at, said in some]
    for at, who, said in sorted(both, key=itemgetter(0)):
        if said.type == "note_off":
            if down.get(said.note) != who:
                continue
            del down[said.note]
        elif said.type == "note_on":
            if said.note in down:
                out.append((max(0.0, at - 0.002), mido.Message("note_off", note=said.note)))
            down[said.note] = who
            if who != now:
                value = 127 * who
                out.append((at, mido.Message("control_change", control=GATE, value=value)))
            now = who
        out.append((at, said))
    return sorted(out, key=itemgetter(0))


def joined(held: Path, struck: Path, louder: float, folder: Path) -> Path:
    """One file with both, and a control that says which is to play."""
    text = "\n".join(placed(struck)) + "\n"
    # Their curves have numbers of their own.
    ours = set(_CURVE.findall(text))

    def other(said: re.Match[str]) -> str:
        return f"{said[1]}={int(said[2]) + 100}" if said[2] in ours else said[0]

    text = re.sub(r"\b(curve_index|\w+_curvecc\d+)=(\d+)", other, text)
    first = everywhere("\n".join(placed(held)) + "\n", f"locc{GATE}=0 hicc{GATE}=63")
    last = f"locc{GATE}=64 hicc{GATE}=127 global_volume={louder:g}"
    zero = "<control> note_offset=0 octave_offset=0\n"
    return kept(first + zero + everywhere(text, last), folder)
