"""Scores that come from outside and go out to other programs: a MIDI file read as a `Song`, and a
`Song` written as one file, in bars and with its tempo, as a sequencer opens it."""

import cmath
import io
import re
from collections import defaultdict
from collections.abc import Iterator
from contextlib import suppress
from pathlib import Path
from statistics import median, pstdev
from typing import Any

import mido

from levare import taste
from levare.drums import GM, KITS, kit
from levare.errors import LevareError
from levare.score import MOST, REACH, USUAL, Note, Song, Track

TICKS = 480  # in a beat
DRUMS = 9  # the channel that plays a kit, whatever its program
BRUSHED, SWIRL = 40, 40  # the program of a kit with brushes, and the key of one that goes round
OUTSIDE = GM | dict.fromkeys(("stir", "stir_fast", "flutter"), SWIRL)  # what other programs read
PEDAL, WHEEL, SWELL = 64, 1, 11
KEPT = (PEDAL, WHEEL, SWELL)  # what a hand moves while it plays: the rest is the mixer of others
# A key with more than seven sharps or flats, or neither major nor minor, as one file in five
# hundred says. It goes under the name of what each program writes for itself, that nobody reads.
_NO_KEY = re.compile(rb"\xff\x59(?=.(?:[\x08-\xf8]|.[^\0\1]))", re.S)
# The keys of General MIDI that a kit here has under another one.
ALIKE = {35: 36, 43: 41, 45: 41, 47: 48, 50: 48, 52: 57, 59: 51, 70: 82, 80: 81}
# The sixteen families of eight programs in General MIDI.
FAMILIES = (
    *("piano", "bells", "organ", "guitar", "bass", "strings", "ensemble", "brass"),
    *("reed", "flute", "lead", "pad", "effect", "folk", "percussion", "noise"),
)


def read(path: Path) -> Song:
    """A MIDI file as a song: its parts with their notes where they were played, the tempo, the
    bars and the sections if it names them. Whoever takes it gives each part its instrument."""
    try:
        kept = _NO_KEY.sub(b"\xff\x7f", path.read_bytes())
        file = mido.MidiFile(file=io.BytesIO(kept), clip=True)
    except (OSError, EOFError, ValueError, KeyError, IndexError) as error:
        raise LevareError(f"{path} is not a MIDI file that can be read: {error}") from error
    if file.type == 2 or file.ticks_per_beat <= 0:
        raise LevareError(f"{path} does not count in beats: it has no bars to read")
    told = sorted(_told(file), key=lambda said: said[0])
    first = next((m for _, m in told if m.type == "time_signature"), None)
    over, under = (first.numerator, first.denominator) if first else (4, 4)
    # Bars of seven eighths are counted in eighths, and those of six in three quarters.
    fine = under / 4 if over * 4 % under else 1.0
    song = Song(path.stem, 120 * fine, _key(told), round(over * 4 * fine / under))
    song.tempo = [
        (at * fine, mido.tempo2bpm(m.tempo) * fine) for at, m in told if m.type == "set_tempo"
    ]
    if song.tempo and song.tempo[0][0] == 0:
        song.bpm = song.tempo.pop(0)[1]
    marks = {at * fine: m.text.strip() for at, m in told if m.type == "marker" and m.text.strip()}
    song.sections = [(name, at) for at, name in marks.items()]
    for number, lane in enumerate(file.tracks):
        for name, track in _parts(lane, file.ticks_per_beat / fine):
            name = name or f"part {number + 1}"
            same = sum(part.rstrip(" 0123456789") == name for part in song.tracks)
            part = song.track(f"{name} {same + 1}" if same else name, track.instrument)
            part.notes, part.controls, part.bends = track.notes, track.controls, track.bends
    ends = [note.start + note.length for track in song.tracks.values() for note in track.notes]
    if not ends:
        raise LevareError(f"{path} has no notes")
    _on_the_beat(song)
    for track in song.tracks.values():
        if not kit(track):
            _straighten(track)
    song.end = -(-max(ends) // song.beats_per_bar) * song.beats_per_bar
    return song


def beside(path: Path) -> Song | None:
    """The score that a render leaves beside a piece, and over its stems."""
    own, folder = path.with_suffix(".mid"), path.resolve().parent
    if own.is_file():
        return read(own)
    # Where several pieces were made in one folder, the stems are of the last one.
    some = list(folder.parent.glob("*.mid")) if folder.name == "stems" else []
    return read(max(some, key=lambda one: one.stat().st_mtime_ns)) if some else None


def _told(file: mido.MidiFile) -> Iterator[tuple[float, Any]]:
    for lane in file.tracks:
        now = 0
        for message in lane:
            now += message.time
            if message.is_meta:
                yield now / file.ticks_per_beat, message


def _key(told: list[tuple[float, Any]]) -> str:
    """The key that it says, unless it is the one that programs write when nobody told them."""
    said = next((m.key for _, m in told if m.type == "key_signature"), "C")
    return "" if said == "C" else f"{said.removesuffix('m')} {('major', 'minor')[said[-1] == 'm']}"


def _parts(lane: mido.MidiTrack, ticks: float) -> Iterator[tuple[str, Track]]:
    """A part for each channel that plays in a track."""
    parts: dict[int, Track] = defaultdict(lambda: Track("", None))
    programs: dict[int, int] = {}
    asked: dict[int, dict[int, int]] = defaultdict(dict)  # the last of each control of REACH
    wide: dict[int, int] = defaultdict(lambda: USUAL)
    on: dict[tuple[int, int], list[tuple[float, int]]] = defaultdict(list)
    now, said = 0.0, " ".join(lane.name.replace("\0", " ").split())

    def off(channel: int, pitch: int) -> None:
        if begun := on[channel, pitch]:
            start, velocity = begun.pop(0)
            parts[channel].notes.append(Note(start, max(now - start, 1 / 48), pitch, velocity))

    for message in lane:
        now += message.time / ticks
        if message.type == "note_on" and message.velocity:
            on[message.channel, message.note].append((now, message.velocity))
        elif message.type in ("note_on", "note_off"):
            off(message.channel, message.note)
        elif message.type == "program_change":
            programs.setdefault(message.channel, message.program)
        elif message.type == "control_change" and message.control in KEPT:
            parts[message.channel].controls.append((now, message.control, message.value))
        elif message.type == "control_change" and message.control in REACH:
            reach = asked[message.channel]
            reach[message.control] = message.value
            if message.control == REACH[2] and reach.get(REACH[0]) == reach.get(REACH[1]) == 0:
                wide[message.channel] = message.value
        elif message.type == "pitchwheel":
            far = message.pitch / 8192 * wide[message.channel]
            parts[message.channel].bends.append((now, min(max(far, -MOST), MOST)))
    for channel, pitch in [key for key, begun in on.items() for _ in begun]:
        off(channel, pitch)
    playing = [channel for channel, track in parts.items() if track.notes]
    for channel in sorted(playing):
        track = parts[channel]
        track.notes.sort(key=lambda note: (note.start, note.pitch))
        family = FAMILIES[programs[channel] // 8] if channel in programs else ""
        if channel == DRUMS:
            track.instrument, family = KITS["jazz"][0], "drums"
            for note in track.notes:
                note.pitch = ALIKE.get(note.pitch, note.pitch)
        yield said if said and len(playing) == 1 else family or said, track


def _on_the_beat(song: Song) -> None:
    """All of it that comes late, or early, by the same is put where its bars are."""
    notes = [note for track in song.tracks.values() for note in track.notes]
    turn = sum(cmath.exp(8j * cmath.pi * note.start) for note in notes) / len(notes)
    if abs(turn) > 0.8 and abs(off := cmath.phase(turn) / (8 * cmath.pi)) > 0.03:
        for note in notes:
            note.start = max(0.0, note.start - off)


def _straighten(track: Track) -> None:
    """Eighths that swing are written as eighths, and how much they do is said once."""
    places = [(note.start + 0.1) % 1 - 0.1 for note in track.notes]
    on = [at for at in places if at < 0.1]
    late = [at for at in places if 0.53 < at < 0.76]
    others = [at for at in places if 0.17 < at <= 0.53 or 0.76 <= at < 0.9]
    if len(on) < 4 or len(late) < 6 or len(others) > len(late) / 6 or pstdev(late) > 0.05:
        return
    long = median(late) - median(on)
    if not 0.53 < long < 0.76:
        return
    track.swing = round(long / (1 - long), 2)

    def back(beat: float) -> float:
        whole, inside = divmod(beat, 1)
        if inside <= long:
            return whole + inside / long / 2
        return whole + 0.5 + (inside - long) / (1 - long) / 2

    for note in track.notes:
        begin, end = back(note.start), back(note.start + note.length)
        note.start, note.length = begin, end - begin


def loose(song: Song) -> bool:
    """Whether its notes do not know of its beats: it was played with no click, and has no bars."""
    starts = [note.start * 4 for track in song.tracks.values() for note in track.notes]
    thirds = [start * 3 / 4 for start in starts]
    off = min(median(abs(at - round(at)) for at in some) for some in (starts, thirds))
    return len(starts) > 40 and off > 0.17


def whole(song: Song, *only: str) -> bytes:
    """All the parts in one file, or `only` some, each with its feel, over the bars, the tempo and
    the sections."""
    file = mido.MidiFile(type=1, ticks_per_beat=TICKS)
    lead: list[tuple[float, Any]] = [
        (0, mido.MetaMessage("track_name", name=song.title)),
        (0, mido.MetaMessage("time_signature", numerator=song.beats_per_bar, denominator=4)),
        (0, mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(song.pace(0)))),
    ]
    with suppress(ValueError):
        # Any scale is written as the major or the minor that it leans to.
        inside = taste.key(song.key)
        lead.append((0, mido.MetaMessage("key_signature", key=inside.letter + "m" * inside.minor)))
    lead += [(at, mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(bpm)))
             for at, bpm in song.tempo if at > 0]  # fmt: skip
    lead += [(at, mido.MetaMessage("marker", text=name)) for name, at in song.sections]
    file.tracks.append(_lane(lead))
    channels = [channel for channel in range(16) if channel != DRUMS]
    for number, (part, track) in enumerate(song.tracks.items()):
        if only and part not in only:
            continue
        pieces = kit(track)
        channel = DRUMS if pieces else channels[number % len(channels)]
        events: list[tuple[float, Any]] = [(0, mido.MetaMessage("track_name", name=part))]
        if track.wide != USUAL:  # who opens the file has to turn the wheel as far
            events += [(0, message.copy(channel=channel)) for message in track.reach]
        if pieces and "stir" in pieces.values():
            events.append((0, mido.Message("program_change", channel=DRUMS, program=BRUSHED)))
        for second, message in song.events(track):
            if pieces and message.type in ("note_on", "note_off"):
                message = message.copy(note=OUTSIDE.get(pieces.get(message.note, ""), message.note))
            events.append((song.beat(second), message.copy(skip_checks=True, channel=channel)))
        file.tracks.append(_lane(events))
    out = io.BytesIO()
    file.save(file=out)
    return out.getvalue()


def _lane(events: list[tuple[float, Any]]) -> mido.MidiTrack:
    """A track of messages that were made for it."""
    lane, now = mido.MidiTrack(), 0
    for at, message in sorted(events, key=lambda event: event[0]):
        tick = max(now, round(at * TICKS))
        message.time = tick - now
        lane.append(message)
        now = tick
    return lane
