"""What a band does all together: it comes in before the bar, goes round, stops, and plays a tune in
as many voices as there are horns.

A program writes each part on its own, over the same bars, and so nothing ever goes over a bar line.
Here a hand is laid on all the parts once they are written, as whoever leads a rehearsal does."""

from collections.abc import Sequence

from levare.clay import changes
from levare.drums import Drums, kit
from levare.errors import LevareError
from levare.score import PEDAL, Note, Song, Track, chord

NEAR = 0.02  # beats: what is this close begins at the same time
LOWER = 65  # F4: over it a trombone is no longer under anybody
STRUCK = ("kick", "crash", "crash2", "splash")  # of a kit, what goes with the band: hands keep time


def push(song: Song, *beats: float, by: float = 0.5, but: Sequence[str] = ()) -> int:
    """The whole band comes in `by` beats before each of those, and holds over it. In each part what
    begins on the beat begins before, what it meets there gives way, and what was sounding ends. Of
    a kit, only the kick and the crashes. `but` are the parts that wait for the beat. It returns how
    many came in early."""
    tracks = _others(song, but)
    moved = 0
    for beat in beats:
        early = beat - by
        if early < 0:
            raise LevareError(f"beat {beat:g} has nothing before it to come in on")
        for track in tracks:
            pieces = kit(track)
            here = [n for n in track.notes if _at(n, beat) and _goes(n, pieces)]
            if not here:
                continue
            keys = {n.pitch for n in here}
            track.notes = [
                n
                for n in track.notes
                if not (early - NEAR < n.start < beat - NEAR and (not pieces or n.pitch in keys))
            ]
            for note in track.notes:
                if not pieces and note.start < early < note.start + note.length:
                    note.length = early - note.start
            end = beat + max(n.length for n in here)
            track.bends = [(at - by if beat <= at + NEAR < end else at, x) for at, x in track.bends]
            for note in here:
                note.start, note.length = note.start - by, note.length + by
            track.notes.sort(key=lambda n: (n.start, n.pitch))
            moved += 1
    return moved


def loop(song: Song, start: float, beats: float, until: float, but: Sequence[str] = ()) -> None:
    """What sounds in those beats, again and again until another one, to the last stroke the same: a
    break that a drummer played once, or two bars of a whole band. The last turn ends where it has
    to. Write the loop, call this, and then what goes over it. `but` are the parts that go on by
    themselves."""
    if beats <= 0:
        raise LevareError(f"a loop of {beats:g} beats")
    for track in _others(song, but):
        if there := [n for n in track.notes if start + beats - NEAR <= n.start < until - NEAR]:
            raise LevareError(
                f"{track.name} already plays on beat {min(n.start for n in there):g}, where the"
                " loop comes round: call `loop` before that is written, or leave the part in `but`"
            )
        at = start + beats
        while at < until - NEAR:
            track.copy(start - NEAR, start + min(beats, until - at) - NEAR, at - NEAR)
            at += beats


def stop(
    song: Song, beat: float, beats: float, but: Sequence[str] = (), silence: bool = False
) -> None:
    """Nobody plays from a beat on, for so many: what was sounding ends there, and what would have
    begun is not played, but for one that leans over the end: begun in the last beat and held past
    it, it belongs to what comes. `but` are the ones that go on, and are left alone in front.

    The rooms and a pedal still ring. With `silence` nothing at all is heard: the feet come up, and
    the tails, the noise of a record and the master shut until the beat where all of them are back.
    Write it after `breathe` and `hands`, that would phrase the notes around the hole."""
    end = beat + beats
    if silence:
        if but:
            raise LevareError("in a silence nobody goes on: `but` or `silence`, one of the two")
        song.silences.append((beat, beats))
        for track in song.tracks.values():
            _foot_up(track, beat, end)
    for track in _others(song, but):
        for note in track.notes if silence else ():
            if end - 1 <= note.start < end - NEAR < note.start + note.length - 2 * NEAR:
                note.start, note.length = end, note.start + note.length - end  # what leans waits
        track.notes = [
            n for n in track.notes
            if not beat - NEAR <= n.start < end - NEAR
            or (n.start >= max(end - 1, beat + NEAR) and n.start + n.length > end + NEAR)
        ]  # fmt: skip
        for note in track.notes:
            if note.start < beat < note.start + note.length:
                note.length = beat - note.start


def _foot_up(track: Track, beat: float, end: float) -> None:
    """Its pedal is up from one beat to the other, and then as it would have been."""
    feet = sorted(one for one in track.controls if one[1] == PEDAL and one[0] < end + NEAR)
    if not feet:
        return
    track.controls = [
        one for one in track.controls if one[1] != PEDAL or not beat - NEAR < one[0] < end - NEAR
    ]
    track.controls.append((beat, PEDAL, 0))
    if feet[-1][0] < end - NEAR:  # nobody moves it there
        track.controls.append((end, PEDAL, feet[-1][2]))


def harmony(
    tracks: Sequence[Track | tuple[Track, int]],
    beat: float,
    line: str,
    chords: str,
    velocity: float = 90,
    gate: float | None = None,
    slide: Sequence[float] = (),
    up: int = 0,
    pickup: float = 0,
) -> None:
    """A tune for a section, of horns or of whoever moves as one: the first track plays the line and
    each of the next the nearest note of the chord that is a third or more under the one before. A
    pair, `(trombone, -12)`, plays the tune itself so many semitones away, and who comes after it is
    under that. The chord that a note leans into is the one that counts. Into the beats of `slide`,
    counted from the first of the line, all of them come from a semitone under: the note before is
    the same chord down there. The tune and its chords go `up` so many semitones, or down. With a
    `pickup` the line comes in so many beats before `beat`, where the first of its chords is."""
    if not tracks or isinstance(tracks[0], tuple):
        raise LevareError("the first of a section has the tune as it is written: name its track")
    lead, said = tracks[0], changes(chords)
    old = {id(n) for n in lead.notes}
    begins = beat - pickup
    lead.line(begins, line, velocity, gate, up=up)
    for note in [n for n in lead.notes if id(n) not in old]:
        steps = _under(note, note.start - beat, said, up)
        key = note.pitch
        for each in tracks[1:]:
            track, away = each if isinstance(each, tuple) else (each, None)
            if away is None:
                key = next(k for k in range(key - 3, key - 16, -1) if k % 12 in steps)
            else:
                key = note.pitch + away
            track.note(note.start, key, note.length, note.velocity - 4)
    for track in (each[0] if isinstance(each, tuple) else each for each in tracks):
        for at in slide:
            here = next((n for n in track.notes if _at(n, begins + at)), None)
            before = [n for n in track.notes if begins - NEAR <= n.start < begins + at - NEAR]
            if not here or not before:
                raise LevareError(f"{track.name} has no two notes to slide with into beat {at:g}")
            last = max(before, key=lambda n: n.start)
            last.pitch, last.length = here.pitch - 1, here.start - last.start


def brass(
    high: Sequence[Track],
    low: Sequence[Track],
    beat: float,
    line: str,
    chords: str,
    velocity: float = 104,
    slide: Sequence[float] = (),
    up: int = 0,
    pickup: float = 0,
) -> None:
    """The shout of a big band: the trumpets play a tune close together, as in `harmony`, and the
    trombones say the same chord an octave under it, from the top down."""
    old = {id(n) for track in high for n in track.notes}
    harmony(high, beat, line, chords, velocity, slide=slide, up=up, pickup=pickup)
    over: dict[float, list[Note]] = {}
    for note in (n for track in high for n in track.notes if id(n) not in old):
        over.setdefault(note.start, []).append(note)
    for start, notes in sorted(over.items()):
        keys = {note.pitch - down for note in notes for down in (12, 24)}
        under = sorted((key for key in keys if key <= LOWER), reverse=True)
        for track, key in zip(low, under, strict=False):
            track.note(start, key, notes[0].length, velocity - 4)


def catch(drums: Drums, *beats: float, crash: Sequence[float] = (), velocity: float = 104) -> None:
    """The drummer plays the figure of the band with it, the snare over the kick, and a cymbal
    where it opens: call it after `drums.play`, for the hits that everybody has."""
    for beat in beats:
        drums.hit("snare", beat, velocity - 10)
        drums.hit("kick", beat, velocity)
    for beat in crash:
        drums.hit("crash", beat, velocity)


def _under(note: Note, at: float, said: list[tuple[float, str]], up: int = 0) -> set[int]:
    """The notes of the chord that is under this one, or that it comes in on before the bar."""
    now = next((name for start, name in reversed(said) if start <= at + NEAR), said[0][1])
    steps = {(key + up) % 12 for key in chord(now)}
    near = [name for start, name in said if at + NEAR < start <= at + 0.5 + NEAR]
    if near:
        after = {(key + up) % 12 for key in chord(near[0])}
        start = next(start for start, name in said if start > at + NEAR)
        if at + note.length > start + 0.2 or note.pitch % 12 not in steps - after:
            return after
    return steps


def _others(song: Song, but: Sequence[str]) -> list[Track]:
    but = [but] if isinstance(but, str) else but
    if unknown := [name for name in but if name not in song.tracks]:
        raise LevareError(
            f"no part called {', '.join(unknown)}: there are {', '.join(song.tracks)}"
        )
    return [track for name, track in song.tracks.items() if name not in but]


def _at(note: Note, beat: float) -> bool:
    return abs(note.start - beat) < NEAR


def _goes(note: Note, pieces: dict[int, str]) -> bool:
    return not pieces or pieces.get(note.pitch) in STRUCK
