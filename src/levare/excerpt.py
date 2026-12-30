"""Some bars of a song, and some of its parts, played as if they were all of it.

The base goes first and alone, and a change in a chorus is judged by the chorus: to render three
minutes for eight bars is time, and to write a second file that takes the first one to pieces is
where things break. The song and the desk stay as they are written, and here they are cut."""

from collections.abc import Sequence
from dataclasses import dataclass, field, replace

from levare.errors import LevareError
from levare.mix import Desk
from levare.page import place
from levare.rounds import reached
from levare.score import Song, Track

NEAR = 1e-6  # beats


@dataclass
class There(Song):
    """The whole song as the effects of an excerpt see it: their beats are the ones that somebody
    wrote, and its first second is the one where the excerpt begins."""

    first: float = 0.0
    last: float = 0.0

    def seconds(self, beat: float) -> float:
        return super().seconds(beat) - super().seconds(self.first)

    def beat(self, second: float) -> float:
        return super().beat(second + super().seconds(self.first))

    def repeated(self, beats: Sequence[float]) -> Sequence[float]:
        return [beat for beat in beats if self.first - NEAR <= beat < self.last - NEAR]


@dataclass
class Excerpt(Song):
    """Those bars, counted from 0."""

    there: There = field(default_factory=lambda: There("", 120))

    @property
    def seen(self) -> Song:
        return self.there


def only(
    song: Song, desk: Desk, where: Sequence[str] = (), parts: Sequence[str] = ()
) -> tuple[Excerpt, Desk]:
    """The song and the desk of those bars, "25 32" or a section, and of those parts: all of them
    where nobody says. What rang from before is not heard."""
    size, end = song.beats_per_bar, song.end or 0.0
    if where:
        bars = place(song, where, most=10**6)
        first, last = (bars[0] - 1) * size, min(bars[1] * size, end)
    else:
        first, last = 0, end
    if lost := [name for name in parts if name not in song.tracks]:
        raise LevareError(f"no part called {', '.join(lost)}: there are {', '.join(song.tracks)}")
    kept = {
        name: _between(track, first, last)
        for name, track in song.tracks.items()
        if not parts or name in parts
    }
    kept = {name: track for name, track in kept.items() if track.notes}
    if not kept:
        raise LevareError(f"nobody of {', '.join(parts or song.tracks)} plays there")
    began = [step for step in song.tempo if step[0] <= first + NEAR]
    begins = [begin for _, begin in song.sections]
    sections = [
        (name, max(0.0, begin - first))
        for (name, begin), then in zip(song.sections, [*begins[1:], end], strict=True)
        if begin < last - NEAR and then > first + NEAR
    ]
    names = [name for name, _ in sections]
    there = There(
        song.title, song.bpm, song.key, size, song.tempo, song.sections, song.tracks,
        song.sources, end, first, last,
    )  # fmt: skip
    out = Excerpt(
        " ".join([song.title, *(where or ["parts"])]), max(began)[1] if began else song.bpm,
        song.key, size, [(at - first, bpm) for at, bpm in song.tempo if first < at < last],
        sections, {}, song.sources, last - first, there,
    )  # fmt: skip
    out.tracks = {name: replace(track, song=out) for name, track in kept.items()}
    out.silences = [
        (max(at, first) - first, min(at + beats, last) - max(at, first))
        for at, beats in song.silences
        if at < last - NEAR and at + beats > first + NEAR
    ]
    # whoever is not there keeps a channel, that a duck may name: the session leaves both out
    channels = {
        name: replace(channel, ride=_shifted(channel.ride, first, last))
        for name, channel in desk.channels.items()
    }
    fade = desk.master.fade
    fades = fade and fade[0] >= first and fade[1] <= last + NEAR
    return out, replace(
        desk,
        channels=channels,
        scenes={name: move for name, move in desk.scenes.items() if name in names},
        arc={name: move for name, move in desk.arc.items() if name in names},
        master=replace(
            desk.master,
            fade=(fade[0] - first, fade[1] - first) if fade and fades else None,
            length=None,
        ),
    )


def _between(track: Track, first: float, last: float) -> Track:
    """What it plays there. A foot and a wheel are where they had been left."""
    controls = [
        (at - first, number, value) for at, number, value in track.controls if first <= at < last
    ]
    for number in {number for at, number, _ in track.controls if at < first}:
        held = max((c for c in track.controls if c[1] == number and c[0] < first), key=_when)
        controls.insert(0, (0.0, number, held[2]))
    bends = [(at - first, value) for at, value in track.bends if first <= at < last]
    if held_ := [bend for bend in track.bends if bend[0] < first]:
        bends.insert(0, (0.0, max(held_, key=_when)[1]))
    notes = [
        replace(note, start=note.start - first)
        for note in track.notes
        if first - NEAR <= note.start < last - NEAR
    ]
    return replace(track, notes=notes, controls=controls, bends=bends)


def _when(what: tuple[float, ...]) -> float:
    return what[0]


def _shifted(
    points: list[tuple[float, float]], first: float, last: float
) -> list[tuple[float, float]]:
    if not points:
        return []
    inside = [(at - first, value) for at, value in points if first < at < last]
    return [(0.0, reached(points, first)), *inside, (last - first, reached(points, last))]
