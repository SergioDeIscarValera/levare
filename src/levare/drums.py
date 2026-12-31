"""Drum kits by the name of each piece, and grooves played by human drummers."""

import csv
import zlib
from collections.abc import Mapping, Sequence
from dataclasses import replace
from pathlib import Path

from levare import drummer
from levare.drummer import LEVELS, performance, root
from levare.engine import Instrument, Sfz
from levare.errors import LevareError
from levare.score import Note, Song, Track, pitch

type Own = tuple[
    Instrument, int | str
]  # a sound that is in no kit, and the key that it is struck on

GM = {
    "kick": 36, "snare": 38, "rimshot": 40, "sidestick": 37, "hat": 42, "hat_open": 46,
    "hat_pedal": 44, "tom_high": 48, "tom_mid": 48, "tom_low": 41, "crash": 49, "crash2": 57,
    "ride": 51, "bell": 53, "splash": 55, "tambourine": 54, "cowbell": 56, "bongo_high": 60,
    "bongo_low": 61, "conga_mute": 62, "conga": 63, "conga_low": 64, "cabasa": 69, "shaker": 82,
    "claves": 75, "guiro": 73, "triangle": 81, "clap": 39, "timbale_high": 65, "timbale_low": 66,
}  # fmt: skip
ROCK = {
    "kick": 49, "snare": 50, "rimshot": 51, "sidestick": 65, "hat": 52, "hat_open": 53,
    "hat_pedal": 52, "tom_high": 61, "tom_mid": 62, "tom_low": 63, "crash": 58, "crash2": 59,
    "ride": 56, "bell": 57, "splash": 58, "china": 60,
}  # fmt: skip
VIRTUOSITY = {piece: key for piece, key in GM.items() if piece != "clap"}
VINTAGE = {piece: key for piece, key in VIRTUOSITY.items() if piece in ROCK}
MACHINE = GM | {"rimshot": 38, "tom_mid": 47, "crash2": 49}  # its rim is the side stick
BRUSHES = {
    "kick": 36, "snare": 38, "rimshot": 40, "sidestick": 40, "hat": 42, "hat_open": 46,
    "hat_pedal": 44, "tom_high": 48, "tom_mid": 47, "tom_low": 41, "crash": 49, "crash2": 49,
    "ride": 51, "bell": 51, "splash": 55, "stir": 60, "stir_fast": 62, "flutter": 64,
}  # fmt: skip
KITS = {
    "jazz": (Sfz("virtuosity-drums/Programs/01-basic-kit.sfz", tuned=False), VIRTUOSITY),
    "jazz-full": (Sfz("virtuosity-drums/Programs/02-full-kit.sfz", tuned=False), VIRTUOSITY),
    "vintage": (Sfz("virtuosity-drums/Programs/08-vintage-mic.sfz", tuned=False), VINTAGE),
    "rock": (
        Sfz("muldjordkit/MuldjordKit SFZ+FLAC-20201018/MuldjordKit 20201018.sfz", tuned=False),
        ROCK,
    ),
    "brushes": (Sfz("Brushes.sfz", tuned=False), BRUSHES),
    "808": (Sfz("machines/Programs/808.sfz", tuned=False), MACHINE),
    "909": (Sfz("machines/Programs/909.sfz", tuned=False), MACHINE),
    "eighties": (Sfz("machines/Programs/Eighties.sfz", tuned=False), MACHINE | {"rimshot": 40}),
    "dembow": (
        Sfz("machines/Programs/Dembow.sfz", tuned=False),
        MACHINE | {"rimshot": 40, "snare_tight": 40},
    ),
}
PARTS = {  # one drum and no kit, to put in one: {"snare": "aluminium"}
    "aluminium": (
        Sfz("Aluminium Snare.sfz", tuned=False),
        {"snare": 38, "rimshot": 40, "sidestick": 37},
    ),
    "maple": (
        Sfz("Maple Snare.sfz", tuned=False),
        {"snare": 38, "rimshot": 38, "sidestick": 37, "snare_tight": 41},
    ),
    "piccolo": (
        Sfz("Piccolo Snare.sfz", tuned=False),
        {"snare": 38, "rimshot": 38, "sidestick": 37},
    ),
    "deep": (Sfz("Deep Snare.sfz", tuned=False), {"snare": 38, "rimshot": 38, "sidestick": 37}),
    "people": (Sfz("People Clap.sfz", tuned=False), {"clap": 39}),
}
ALL = KITS | PARTS
LENT = {"percussion": "jazz-full", "clap": "909"}  # whose the kits play that have none
GROUPS = {
    "kick": ("kick",),
    "snare": ("snare", "rimshot", "sidestick", "snare_tight", "stir", "stir_fast", "flutter"),
    "clap": ("clap",),
    "hats": ("hat", "hat_open", "hat_pedal"),
    "toms": ("tom_high", "tom_mid", "tom_low"),
    "cymbals": ("crash", "crash2", "ride", "bell", "splash", "china"),
}


def kit(track: Track) -> dict[int, str]:
    """The piece that each key plays, if it is a part of a drum kit."""
    if track.piece:
        return dict.fromkeys((note.pitch for note in track.notes), track.piece)
    for sound, keys in ALL.values():
        if track.instrument == sound:
            return {key: piece for piece, key in reversed(keys.items())}
    return {}


def _struck(own: Own) -> tuple[Instrument, int]:
    """It plays as it is, for a drum has no pitch to be put right."""
    return replace(own[0], tuned=False), pitch(own[1])


def _doubled(notes: Sequence[Note], keys: Mapping[int, int], gain: float) -> list[Note]:
    """The same strokes on the keys of another drum, if it has them."""
    return [
        replace(note, pitch=keys[key], velocity=max(1, min(127, round(note.velocity * gain))))
        for note in notes
        if (key := int(note.pitch)) in keys
    ]


class Drums:
    """A kit spread over one track for each part, so that the mix can treat them apart."""

    def __init__(
        self,
        song: Song,
        kit: str = "jazz",
        swap: Mapping[str, str | Own] | None = None,
        prefix: str = "",
        **feel: float,
    ) -> None:
        """`swap` takes a part from another kit: Drums(song, "vintage", {"kick": "rock"}). Or a
        piece from anywhere, with the key that it is struck on, on a track with the name of the
        piece: {"snare": (Surge("T9 Snare"), "C3")}."""
        self.song, self.prefix, self.feel = song, prefix, feel
        self.own: dict[str, tuple[Instrument, int]] = {}
        # Who doubles each part: on which key what each of its keys plays, and how hard.
        self.under: dict[str, dict[str, tuple[dict[int, int], float]]] = {}
        parts = dict.fromkeys([*GROUPS, "percussion"], kit)
        for part, whose in (swap or {}).items():
            if isinstance(whose, str):
                parts[part] = whose
            elif part in GM:
                self.own[part] = _struck(whose)
            else:
                raise LevareError(f"a kit has no {part}: there are {', '.join(GM)}")
        if kit in PARTS:
            part = next(g for g, pieces in GROUPS.items() if {*pieces} & {*PARTS[kit][1]})
            raise LevareError(
                f'{kit} is a {part} and no kit: Drums(song, "rock", {{"{part}": "{kit}"}})'
            )
        if wrong := {*parts.values()} - {*ALL}:
            raise LevareError(f"no kit called {', '.join(wrong)}: there are {', '.join(ALL)}")
        for part, whose in parts.items():
            if whose in PARTS and not {*GROUPS.get(part, ())} & {*PARTS[whose][1]}:
                raise LevareError(f"{whose} has no {part}: it has {', '.join(PARTS[whose][1])}")
        for part, piece in (("percussion", "shaker"), ("clap", "clap")):
            if part not in (swap or {}) and piece not in KITS[kit][1]:
                parts[part] = LENT[part]
        self.kits = {part: ALL[whose] for part, whose in parts.items()}

    def __getattr__(self, name: str) -> Track:
        """`drums.kick` is the track of the kick, once something is played on it."""
        if name not in (*GROUPS, "percussion", *(GM if vars(self).get("own") else ())):
            raise AttributeError(f"a kit has no {name}: there are {', '.join(GROUPS)}, percussion")
        if self.prefix + name not in self.song.tracks:
            raise AttributeError(f"nobody has played the {name} yet")
        return self.song.tracks[self.prefix + name]

    def hit(
        self,
        piece: str,
        beat: float,
        velocity: float = 90,
        shift: float = 0.0,
        length: float = 0.2,
    ) -> None:
        if piece in self.own:
            sound, key = self.own[piece]
            self._strike(self._track(piece, sound, piece), beat, key, length, velocity, shift)
            return
        part = next((g for g, pieces in GROUPS.items() if piece in pieces), "percussion")
        sound, keys = self.kits[part]
        if piece not in keys:
            if whose := [f'"{name}"' for name, (_, there) in KITS.items() if piece in there]:
                raise LevareError(f"only Drums(song, {' / '.join(whose)}) has {piece}")
            raise LevareError(f"a kit has no {piece}: there are {', '.join(GM)}")
        # The side stick of a kit whose snare is another one is on a track of its own.
        track = self._track(piece if part in self.own else part, sound)
        self._strike(track, beat, keys[piece], length, velocity, shift)

    def _strike(self, track: Track, *note: float) -> None:
        """A stroke, and the same on who doubles that part from before."""
        beat, key, length, velocity, shift = note
        track.note(beat, int(key), length, velocity, shift)
        for name, how in self.under.get(track.name, {}).items():
            if name in self.song.tracks:
                self.song.tracks[name].notes += _doubled(track.notes[-1:], *how)

    def _track(self, name: str, sound: Instrument, piece: str = "") -> Track:
        name = self.prefix + name
        track = self.song.tracks.get(name) or self.song.track(name, sound, **self.feel)
        track.piece = piece
        return track

    def roll(
        self,
        piece: str,
        beat: float,
        beats: float,
        many: int,
        velocity: tuple[float, float] = (56, 104),
    ) -> None:
        """So many strokes in the room of those beats, from one strength to another: the hats of
        trap in threes and sixes, a snare that grows into a drop."""
        first, last = velocity
        for one in range(many):
            level = first + (last - first) * one / max(1, many - 1)
            self.hit(piece, beat + beats * one / many, level, length=min(0.2, beats / many))

    def stir(
        self,
        beat: float,
        beats: float,
        every: float = 2,
        velocity: float = 60,
        piece: str = "stir",
    ) -> None:
        """A brush goes round on the snare, a turn for every so many beats, the second of each two
        a little stronger. The other hand writes its own strokes over it. `piece` can be
        "stir_fast" too, or "flutter"."""
        for turn in range(round(beats / every)):
            hard = velocity * (1 if turn % 2 else 0.85)
            self.hit(piece, beat + turn * every, hard, length=every)

    def layer(self, part: str, other: str | Own, gain: float = 1.0, name: str = "") -> Track:
        """The strokes of a part on the drum of another kit too, on a track of its own, with its
        channel: layer("snare", "rock") puts the body of one under the crack of the other, in what
        is written of that part and in what this kit plays later. The new track is called as both,
        `snare_rock`, or as you say. `other` may be a sound from anywhere, with its key:
        (Surge("Clap"), "C2")."""
        own: Track = getattr(self, part)
        sound: Instrument
        if isinstance(other, str):
            if not ALL.get(other, (None, {}))[1].keys() & {*GROUPS.get(part, ())}:
                raise LevareError(f"no {part} of {other}: {', '.join(GROUPS)}, of {', '.join(ALL)}")
            sound, there = ALL[other]
            called, piece = other, ""
            # No other kit has a brush that goes round.
            keys = {key: there[its] for key, its in kit(own).items() if its in there}
        else:
            sound, one = _struck(other)
            called, piece = "two", own.piece or GROUPS.get(part, (part,))[0]
            keys = dict.fromkeys(range(128), one)
        name = name or f"{self.prefix}{part}_{called}"
        track = self.song.track(name, sound, own.late, own.swing, own.grid)
        track.piece = piece
        track.notes = _doubled(own.notes, keys, gain)
        self.under.setdefault(own.name, {})[name] = keys, gain
        return track

    def steps(self, start: float, step: float = 0.25, **lanes: str) -> None:
        """steps(0, kick='X...x...', snare='..g.X...'): X accent, x hit, o soft, g ghost."""
        for piece, text in lanes.items():
            for index, mark in enumerate(text.replace(" ", "").replace("|", "")):
                if mark in LEVELS:
                    # The hand is lighter on the way up, and never twice the same. Not in time:
                    # a steady beat is heard as the better one.
                    beat = start + index * step
                    loose = zlib.crc32(f"{piece}{beat}".encode()) % 9 - 4
                    self.hit(piece, beat, LEVELS[mark] - (index % 2) * 5 + loose)

    def play(
        self,
        at: float,
        bars: int,
        style: str = "",
        step: float = 0.25,
        fill: bool = False,
        take: int = 0,
        loose: float = 1.0,
        **lanes: str,
    ) -> drummer.Take:
        """A human drummer plays what is written. Of 500 performances, the bars that come nearest to
        these lanes give their hands: strength, time and ghost notes. What is written sounds where
        it is written, and a lane that is not named is up to the drummer; "-" keeps it silent.

        `style` is a word of theirs, as in `grooves`. With `fill` the last two beats are the
        drummer's own. `take` 1, 2... is somebody else. `loose` is how much of their time is kept:
        0.3 stands with a bass and with machines that are on the beat, and 0 is on it."""
        self.song.sources.add("grooves")
        wanted = {p: t.replace(" ", "").replace("|", "") for p, t in lanes.items()}
        beats = self.song.beats_per_bar
        # One hand keeps the time, on the hats or on the ride: with no ride it is on the hats.
        turned = dict[str, str]()
        timed = {"hat", "hat_open", "ride", "bell"} & set(wanted)
        if timed == {"ride"} and not set(wanted["ride"]) & set(drummer.LEVELS):
            turned = {"ride": "hat", "bell": "hat"}
            del wanted["ride"]
        found = drummer.seek(wanted, bars, beats, step, self.song.pace(at), style, fill, take)
        swung = self.feel.get("swing", 1.0) != 1
        for hit in drummer.played(found, wanted, step, fill, swung):
            piece = turned.get(hit.piece, hit.piece)
            self.hit(piece, at + hit.beat, hit.velocity, hit.shift * loose)
        return found

    def groove(
        self,
        path: str | Path,
        at: float,
        beats: float,
        start: float = 0.0,
        gain: float = 1.0,
        pieces: dict[str, str] | None = None,
    ) -> None:
        """Lays `beats` of a human performance at a beat, from `start` in the recording. `pieces`
        plays some of it on others, or leaves it out: {"ride": "hat", "kick": ""}."""
        self.song.sources.add("grooves")
        turned = pieces or {}
        for name in {*turned, *turned.values()} - {*GM, ""}:
            raise LevareError(f"a kit has no {name}: there are {', '.join(GM)}")
        for beat, played, velocity in performance(str(path)):
            piece = turned.get(played, played)
            if piece and start <= beat < start + beats:
                self.hit(piece, at + beat - start, max(1, min(127, velocity * gain)))


def grooves(
    style: str = "", low: float = 0, high: float = 999, kind: str = "beat"
) -> list[dict[str, str]]:
    with (root() / "info.csv").open() as rows:
        return [
            row
            for row in csv.DictReader(rows)
            if style in row["style"]
            and low <= float(row["bpm"]) <= high
            and row["beat_type"] == kind
        ]
