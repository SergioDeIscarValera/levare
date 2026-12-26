"""A record of one's own, cut up as those who made beats cut up the records of others.

A few bars are written and mixed as any song, pressed as one file, and handed over as an instrument
where each key plays the record from another place. What a listener takes for a sample is that: the
players, the room and the desk of another day, all in one piece, that nobody can turn down one by
one."""

import hashlib
import json
import re
import shutil
from dataclasses import replace

import soundfile

from levare.engine import RATE, RECORDS, Sfz, records, render
from levare.errors import LevareError
from levare.mix import Desk, mixdown
from levare.score import Song, Track
from levare.session import fitted, libraries

FIRST = 36  # C2, the key of the first cut
MOST = 20  # records that are kept: another edit of the song makes another


def chop(song: Song, desk: Desk, *cuts: float, pitch: int = 0, tune: float = 0) -> Sfz:
    """The record of a song, to be played from the beats in `cuts`: C2 is the first of them, C#2 the
    next, and so on. A key plays until its note ends or another begins, and goes on over the next
    cut if it is held: with no cuts, C2 for as long as it lasts is the loop as it was.

    With `pitch` the band plays so many semitones higher and as much faster, and the record is
    turned slower until it is back: the notes and the tempo are the ones that are written, and all
    of it sounds bigger, darker and slower to speak, the drums too. 3 to 5 is what the old samplers
    did for want of room.

    With `tune`, in hundredths of a semitone, it stays that much out of tune, as nearly every loop
    that was taken from vinyl, and still keeps the time."""
    cuts = cuts or (0.0,)
    if len(cuts) > 128 - FIRST or min(cuts) < 0 or (song.end and max(cuts) >= song.end):
        raise LevareError(f"a cut is a beat of the record, from 0 to {song.end:g}: {cuts}")
    if not isinstance(pitch, int) or abs(pitch) > 12:
        raise LevareError(f"a record goes 12 semitones up or down at most, and whole ones: {pitch}")
    if abs(tune) > 50:
        raise LevareError(f"a record is 50 hundredths out of tune at most, up or down: {tune}")
    fast = _faster(song, pitch, tune)
    made = mixdown(fast, fitted(fast, desk), render(fast, lambda *_: None)).master
    name = re.sub(r"\W+", "-", song.title.lower()).strip("-") or "record"
    said = json.dumps([cuts, pitch, tune, sorted(libraries(song))]).encode()
    folder = records() / f"{name}-{hashlib.sha256(made.tobytes() + said).hexdigest()[:16]}"
    path = folder / f"{name}.sfz"
    if path.is_file():
        folder.touch()
        return Sfz(str(path), tuned=False)
    folder.mkdir(parents=True, exist_ok=True)
    soundfile.write(folder / "record.wav", made.T, RATE, subtype="PCM_24")
    (folder / RECORDS).write_text(json.dumps(sorted(libraries(song))))
    lines = [
        "<group> sample=record.wav loop_mode=no_loop group=1 off_by=1",
        f"transpose={-pitch} tune={tune:g}",
        "ampeg_attack=0.002 ampeg_release=0.012",
    ]
    for key, beat in enumerate(cuts, FIRST):
        place = round(fast.seconds(beat) * RATE)
        lines.append(f"<region> key={key} pitch_keycenter={key} offset={place}")
    fresh = path.with_suffix(".part")
    fresh.write_text("\n".join(lines) + "\n")
    fresh.replace(path)  # last of all: with it there, the record is whole
    old = sorted(records().iterdir(), key=lambda place: -place.stat().st_mtime)[MOST:]
    for gone in old:
        shutil.rmtree(gone, ignore_errors=True)
    return Sfz(str(path), tuned=False)


def _faster(song: Song, by: int, off: float) -> Song:
    """The song so many semitones up, and as much faster as its record will be turned slower."""
    pace = 2 ** ((by - off / 100) / 12)

    def turned(track: Track) -> Track:
        up = by if getattr(track.instrument, "tuned", True) else 0
        notes = [replace(n, pitch=n.pitch + up, shift=n.shift / pace) for n in track.notes]
        return replace(track, notes=notes, late=track.late / pace)

    return replace(
        song,
        bpm=song.bpm * pace,
        tempo=[(beat, bpm * pace) for beat, bpm in song.tempo],
        tracks={name: turned(track) for name, track in song.tracks.items()},
    )
