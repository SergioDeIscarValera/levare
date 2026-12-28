"""What a band does all together: it comes in before the bar, goes round and stops.

A program writes each part on its own, over the same bars, and so nothing ever goes over a bar line.
Here a hand is laid on all the parts once they are written, as whoever leads a rehearsal does."""

from collections.abc import Sequence

from levare.drums import kit
from levare.errors import LevareError
from levare.score import Note, Song, Track

NEAR = 0.02  # beats: what is this close begins at the same time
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


def stop(song: Song, beat: float, beats: float, but: Sequence[str] = ()) -> None:
    """Nobody plays from a beat on, for so many: what was sounding ends there, and what would have
    begun is not played, but for one that leans over the end: begun in the last beat and held past
    it, it belongs to what comes. `but` are the ones that go on, and are left alone in front."""
    end = beat + beats
    for track in _others(song, but):
        track.notes = [
            n for n in track.notes
            if not beat - NEAR <= n.start < end - NEAR
            or (n.start >= max(end - 1, beat + NEAR) and n.start + n.length > end + NEAR)
        ]  # fmt: skip
        for note in track.notes:
            if note.start < beat < note.start + note.length:
                note.length = beat - note.start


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
