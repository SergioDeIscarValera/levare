"""A piece that is written, made shorter, longer or in another key, and the rest of it as it was.

Whoever writes the form again gets another performance: how each hand is late and how hard it falls
come from where the note is. These move what was already played. They go after the last note and
after `breathe` and `hands`, and before the desk, that asks for its beats again."""

from collections.abc import Callable
from typing import Any

from levare.engine import Sfz, facts
from levare.errors import LevareError
from levare.score import PEDAL, VOLUME, Song, Track, ranged, spelled
from levare.sfz import sounding
from levare.taste import key

NEAR = 0.02  # beats: what is this close begins at the same time
RINGS = 1.4  # seconds that a last note has to die away
RESTS = {PEDAL: 0, VOLUME: 100}  # where a foot and a volume are when nobody moves them
REST = 0.4  # beats: a shorter hole between two notes is a breath, and no rest
TELLS = 0.05  # of a tempo: further than that, whoever likes the piece hears that it is another one


def cut(song: Song, beat: float, beats: float) -> dict[str, float]:
    """Takes so many beats out, whole bars, and sews what comes after to what came before: a solo at
    half its length, a verse less. Returns the first beat of each section, as `form` does."""
    end = beat + beats
    if beats <= 0 or beats % song.beats_per_bar or beat < 0 or end > song.end + NEAR:
        raise LevareError(
            f"a cut takes whole bars, of {song.beats_per_bar} beats, from inside the piece: it ends"
            f" on beat {song.end:g}"
        )

    def held(steps: list[Any], who: Callable[[Any], object] = lambda one: "") -> list[Any]:
        """What is left of some steps. Where one inside had left a foot, a wheel or the tempo is
        where it is after the cut."""
        out = [one for one in steps if one[0] < beat - NEAR]
        inside = {who(one): one for one in sorted(steps) if beat - NEAR <= one[0] < end - NEAR}
        after = [(one[0] - beats, *one[1:]) for one in steps if one[0] >= end - NEAR]
        there = {who(one) for one in after if one[0] < beat + NEAR}
        out += [(beat, *one[1:]) for whose, one in inside.items() if whose not in there]
        return out + after

    for track in song.tracks.values():
        kept = []
        for note in track.notes:
            stop = note.start + note.length
            if note.start < beat - NEAR:
                if stop > beat:  # what rang over the first edge rings over the seam, if it did last
                    note.length = beat - note.start + max(0.0, stop - end)
                kept.append(note)
            elif note.start >= end - NEAR:
                note.start -= beats
                kept.append(note)
        track.notes = kept
        track.controls = held(track.controls, lambda one: one[1])
        track.bends = held(track.bends)
    song.tempo = held(song.tempo)
    song.silences = [
        (at - beats if at >= end - NEAR else at, long)
        for at, long in song.silences
        if not beat - NEAR <= at < end - NEAR
    ]
    ends = [at for _, at in song.sections[1:]] + [song.end]
    were = {name for name, _ in song.sections}
    song.sections = [
        (name, start if start < beat else max(beat, start - beats))
        for (name, start), stop in zip(song.sections, ends, strict=True)
        if start < beat - NEAR or stop > end + NEAR
    ]
    song.gone |= were - {name for name, _ in song.sections}
    song.end -= beats
    song.sewn.append((beat, -beats))
    return dict(song.sections)


def widen(song: Song, before: str, *sections: tuple[str, int]) -> dict[str, float]:
    """Opens room before a section, "" for the end, for others with their bars, and nobody plays
    there yet: `widen(song, "bridge", ("solo", 8))`. Returns the first beat of each section."""
    there = dict(song.sections)
    if before and before not in there:
        raise LevareError(f"no section called {before}: there are {', '.join(there)}")
    if twice := [name for name, _ in sections if name in there]:
        raise LevareError(f"there is a section called {twice[0]}: give each a name of its own")
    at = there[before] if before else song.end
    more = sum(bars for _, bars in sections) * song.beats_per_bar
    for track in song.tracks.values():
        for note in track.notes:
            if note.start >= at - NEAR:
                note.start += more
        foot = max((one for one in track.controls if one[1] == PEDAL and one[0] < at - NEAR),
                   default=None)  # fmt: skip
        bend = max((one for one in track.bends if one[0] < at - NEAR), default=None)
        track.controls = [
            (when + more if when >= at - NEAR else when, number, value)
            for when, number, value in track.controls
        ]
        track.bends = [(when + more if when >= at - NEAR else when, by) for when, by in track.bends]
        if foot and foot[2]:  # what rang does not ring through what is new
            track.controls += [(at, PEDAL, 0), (at + more, PEDAL, foot[2])]
        if bend and bend[1]:
            track.bends += [(at, 0.0), (at + more, bend[1])]
    song.tempo = [(when + more if when >= at - NEAR else when, bpm) for when, bpm in song.tempo]
    song.silences = [(w + more if w >= at - NEAR else w, long) for w, long in song.silences]
    starts, now = [], at
    for name, bars in sections:
        starts.append((name, now))
        now += bars * song.beats_per_bar
    song.sections = [
        *(one for one in song.sections if one[1] < at - NEAR),
        *starts,
        *((name, start + more) for name, start in song.sections if start >= at - NEAR),
    ]
    song.end += more
    song.sewn.append((at, more))
    return dict(song.sections)


def give(song: Song, old: str, new: str, start: float, end: float, joined: bool = False) -> int:
    """What a part plays from one beat to another is for another track, "" for nobody: a viola in
    place of the horn at the beginning, and the horn of the end as it was. Each note goes as it was
    played, with its strength and its breath. `joined`, for a bow in place of a wind: a note lasts
    until the next one, but where there is a rest. Returns how many."""
    if wrong := [name for name in (old, new) if name and name not in song.tracks]:
        raise LevareError(f"no track called {wrong[0]}: there are {', '.join(song.tracks)}")
    here, there = song.tracks[old], song.tracks[new] if new else Track("", None)

    def goes(beat: float) -> bool:
        return start - NEAR <= beat < end - NEAR

    given = [note for note in here.notes if goes(note.start)]
    if not given:
        plays = ranged(sorted({int(note.start // song.beats_per_bar) + 1 for note in here.notes}))
        raise LevareError(f"{old} plays nothing there: its bars are {plays}")
    here.notes = [note for note in here.notes if not goes(note.start)]
    if joined:
        for note in given:
            stop = note.start + note.length
            following = [other.start for other in given if other.start > note.start + NEAR]
            if following and 0 < min(following) - stop < REST:
                note.length = min(following) - note.start
    there.notes += given
    # The old one keeps its foot and its wheel, that what rang before goes by.
    moved = [one for one in sorted(here.controls) if goes(one[0])]
    bent = [one for one in sorted(here.bends) if goes(one[0])]
    left = {number: value for _, number, value in moved}
    after = [
        (end, number, rest) for number, rest in RESTS.items() if left.get(number, rest) != rest
    ]
    there.controls += moved + after
    there.bends += bent + ([(end, 0.0)] if bent and bent[-1][1] else [])
    return len(given)


def fit(song: Song, seconds: float, rings: float = RINGS) -> float:
    """Makes it end with a film of so many seconds, by a tempo that nobody tells from the one it
    had: its form ends there at the latest, and its last note is that long before, for it to ring.
    Returns the bpm. If it would take more than that, it says how many bars to `cut` or to `widen`.
    """
    last = max((n.start for one in song.tracks.values() for n in one.notes), default=0.0)
    many = max(song.seconds(song.end) / seconds, song.seconds(last) / (seconds - rings))
    if abs(many - 1) > TELLS:
        bars = abs(1 - 1 / many) * song.end / song.beats_per_bar
        raise LevareError(
            f"to end at {seconds:g} s it would go at {song.bpm * many:.1f} bpm, and that is another"
            f" piece: {'`cut`' if many > 1 else '`widen` it by'} about {max(1, round(bars))} bars"
            " first"
        )
    song.bpm *= many
    song.tempo = [(beat, bpm * many) for beat, bpm in song.tempo]
    return song.bpm


def transpose(song: Song, semitones: int) -> dict[str, int]:
    """All of it so many semitones up, or down, but for what has no notes: drums, and what is
    `tuned=False`. A note that its instrument does not have there goes an octave back, and what
    returns is how many of each part did."""
    back = {}
    for name, track in song.tracks.items():
        kind = track.instrument
        if not getattr(kind, "tuned", True):
            continue
        has = _keys(track)
        many = 0
        for note in track.notes:
            to = note.pitch + semitones
            if has and note.pitch in has and to not in has:
                octave = -12 if semitones > 0 else 12
                to = to + octave if to + octave in has else to
                many += to != note.pitch + semitones
            note.pitch = to
        if many:
            back[name] = many
    if song.key:
        was = key(song.key)
        song.key = f"{spelled((was.tonic + semitones) % 12, was.minor)} {was.name}"
    return back


def _keys(track: Track) -> set[int]:
    """The notes that a sampled instrument has. Nothing for a synth, that has all of them."""
    kind = track.instrument
    if not isinstance(kind, Sfz):
        return set()
    off = kind.transpose + facts(kind)["octave"]
    return {there - off for there in sounding(kind.path, kind.switch)}
