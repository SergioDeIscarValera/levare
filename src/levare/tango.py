"""Tango: how the band walks. It has no drums. The left hand of the piano, the bass and the
bandoneons are the beat, all of them on the same strokes, and what makes it a tango is which of the
ways to walk they take in each bar and how they drag their feet into the one."""

from collections.abc import Sequence
from itertools import groupby
from typing import NamedTuple

from levare.clay import changes
from levare.engine import Sfz
from levare.errors import LevareError
from levare.score import Note, Pitches, Song, Track, chord, loose, pitch, voiced

BAR = 4


class Way(NamedTuple):
    strokes: tuple[tuple[float, float, float], ...]  # beat, how long, how strong
    drags: tuple[tuple[float, float, float], ...] = ()  # beat, semitones under, beats before


WAYS = {
    # Marcato: four short ones, the first and the third heavier.
    "m": Way(((0, 0.42, 110), (1, 0.34, 86), (2, 0.42, 103), (3, 0.34, 86))),
    # Sincopa: short, long and leaned on, short, and the bow that brings them in.
    "s": Way(
        ((0, 0.4, 104), (0.5, 0.9, 116), (1.5, 0.35, 84), (2, 0.42, 102), (3, 0.36, 90)),
        ((0, 4, 0.4),),
    ),
    # Yumba: the first and the third thrown down, and after each a thud of the lowest strings.
    "y": Way(((0, 0.8, 114), (2, 0.8, 110)), ((0, 5, 0.5), (2, 3, 0.5))),
    # Three, three and two.
    "3": Way(
        ((0, 0.9, 114), (1.5, 0.9, 108), (3, 0.5, 102)),
        ((0, 3, 0.25), (1.5, 3, 0.25), (3, 3, 0.25)),
    ),
    # In two, under who sings: the bass walks and the right hand answers.
    "2": Way(((0, 0.9, 92), (2, 0.9, 90))),
}
THUD, SOFT = 50, 14  # how much softer: the thud of a yumba, and a right hand than a left one
LOW, REACH = pitch("E1"), (50, 66)  # the lowest string of the bass, and where a right hand plays
HIGH = pitch("A2")  # and as far up as that bass walks
ROLL = (-3, -2, -1)  # semitones: the left hand that rolls up into a yumba
STEP = 0.12  # beats for each of them
LEANED = 1  # beats: a tune leans on the notes that last as much
HURRY = 3  # notes: what sets out late is back in time after so many
LATE = 0.06  # beats
REST = 0.3  # beats of silence that part two groups


def drag(
    track: Track,
    beat: float,
    what: Pitches,
    long: float = 1,
    velocity: float = 104,
    by: float = 5,
    before: float = 0.5,
) -> None:
    """Arrastre: a bow, or a bellows, that leaves early and climbs into the beat from `by`
    semitones under. For who can slide: a bowed bass, a cello, a trombone."""
    if beat < before:  # nothing comes before the first beat of all
        track.note(beat, what, long, velocity)
        return
    track.note(beat - before, what, before + long, velocity)
    begin, near = beat - before, beat - 0.45 * before
    track.bend((begin, -by), (near, -0.6 * by), (beat - 0.02, 0))


def walk(song: Song, beat: float, plan: str, gain: float = 0, also: Sequence[Track] = ()) -> float:
    """The band that keeps the beat, a bar for each `|` of the plan, its chords and then how it
    walks: "Em y | F#m7b5 s | B7 m | Em C7 3 | B7 -". `m` is marcato, `s` sincopa, `y` yumba, `3`
    three, three and two, `2` in two, under who sings, and `-` leaves the bar empty. It plays the
    tracks "piano", "bass", that is plucked, and "bow", the same one when he drags, and whoever is
    in `also`, two bandoneons say, has the chords of the right hand. `gain` is added to each
    strength. It returns the beat where it ends."""
    piano = song.tracks.get("piano") or song.track("piano", Sfz("salamander"))
    bass = song.tracks.get("bass") or song.track("bass", Sfz("d_smolken_rubner_bass_pizz"))
    bow = song.tracks.get("bow") or song.track("bow", Sfz("d_smolken_rubner_bass_arco"))
    before = [n for n in piano.notes if n.start < beat and REACH[0] <= n.pitch <= REACH[1]]
    last = max((n.start for n in before), default=0.0)
    near = sorted({n.pitch for n in before if n.start == last})

    def play(track: Track, at: float, what: Pitches, long: float, hard: float) -> None:
        hard += gain + loose(f"{track.name}{at}", 3)
        track.note(at, what, long, max(1, min(127, hard)))

    bars = [bar.split() for bar in plan.strip(" |").split("|")]
    for index, said in enumerate(bars):
        ways = [word for word in said if word in {*WAYS, "-"}]
        if len(ways) != 1 or said[-1] not in ways or said == ways != ["-"]:
            raise LevareError(
                f"bar {index + 1} of the plan is {' '.join(said)!r}: it takes its chords and then"
                f" one way to walk, {' '.join(WAYS)} or -"
            )
        if said[-1] == "-":
            continue
        start, how, chords = beat + BAR * index, said[-1], changes(" ".join(said[:-1]), BAR)
        way = WAYS[how]

        def under(at: float, chords: list[tuple[float, str]] = chords) -> str:
            return next(name for when, name in reversed(chords) if when <= at + 1e-6)

        def root(name: str) -> int:
            """The bass of a chord, on the lowest string of all."""
            low = name.partition("/")[2] or name[: 2 if name[1:2] in ("#", "b") else 1]
            return LOW + (pitch(f"{low}2") - LOW) % 12

        for at, long, hard in way.strokes:
            name, now = under(at), start + at
            low = root(name)
            near = voiced(name, near, *REACH)
            if how == "2":
                # The bass goes to the fifth in the middle of a bar with one chord.
                notes = chord(name)
                stays = at == 0 or len(chords) > 1 or "/" in name or notes[0] + 7 not in notes
                walks = low if stays else low + 7 - 12 * (low + 7 > HIGH)
                play(bass, now, walks, 1.3, hard)
                play(piano, now, walks + 12, long, hard - 18)
                play(piano, now + 1, near, 0.4, hard - 30)
                for track in also:
                    play(track, now + 1, near, 0.35, hard - 30)
                continue
            play(piano, now, [low, low + 12], long, hard)
            play(piano, now, near, long, hard - SOFT)
            play(bass, now, low, min(long * 1.4, 0.8), hard - 2)
            for track in also:
                play(track, now, near, long * 0.9, hard - SOFT)
            if how == "y":
                play(piano, now + 1, low, 0.5, hard - THUD)
                play(bass, now + 1, low, 0.4, hard - THUD)
                for i, step in enumerate(ROLL if now >= 1 else ()):
                    ahead = (len(ROLL) - i) * STEP
                    play(piano, now - ahead, low + step, STEP + 0.01, 62 + 8 * i)
        for at, by, ahead in way.drags:
            hard = 104 + gain + loose(f"bow{start + at}", 3)
            long = next(long for when, long, _ in way.strokes if when == at)
            drag(bow, start + at, root(under(at)), long, max(1, min(127, hard)), by, ahead)
    return beat + BAR * len(bars)


def fraseo(
    song: Song, *names: str, start: float = 0, end: float | None = None, much: float = 1
) -> None:
    """How a tango is said, once the tune is written: the short notes that lead somewhere set out
    late and hurry, and the long one they lead to comes in behind the beat, while the band goes on
    as a clock. For who has the tune, from `start` to `end`. `much` 1 is to dance and 2 to sit and
    listen. After `breathe`."""
    for name in names:
        if name not in song.tracks:
            raise LevareError(f"no track called {name}: there are {', '.join(song.tracks)}")
        run, ends, long = 0, -9.0, True  # the short notes since a rest or a long one
        for beat, together in groupby(sorted(song.tracks[name].notes, key=_when), key=_when):
            notes = list(together)
            run = 0 if long or beat - ends > REST else run + 1
            leads = beat - ends <= REST and not long
            length = max(note.length for note in notes)
            ends, long = beat + length, length >= LEANED
            late = LATE * leads if long else LATE * max(HURRY - run, 0) / HURRY
            if start <= beat and (end is None or beat < end):
                for note in notes:
                    note.shift += late * much * 60_000 / song.pace(beat)


def _when(note: Note) -> float:
    return note.start
