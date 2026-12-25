"""Drum kits by the name of each piece, and grooves played by human drummers."""

import csv
from functools import lru_cache
from pathlib import Path

import mido

from studio.engine import Sfz
from studio.score import Song, Track
from studio.sounds import HOME

GM = {
    "kick": 36, "snare": 38, "rimshot": 40, "sidestick": 37, "hat": 42, "hat_open": 46,
    "hat_pedal": 44, "tom_high": 48, "tom_mid": 48, "tom_low": 41, "crash": 49, "crash2": 57,
    "ride": 51, "bell": 53, "splash": 55, "tambourine": 54, "cowbell": 56, "bongo_high": 60,
    "bongo_low": 61, "conga_mute": 62, "conga": 63, "conga_low": 64, "cabasa": 69, "shaker": 82,
    "claves": 75, "guiro": 73, "triangle": 81,
}  # fmt: skip
ROCK = {
    "kick": 49, "snare": 50, "rimshot": 51, "sidestick": 65, "hat": 52, "hat_open": 53,
    "hat_pedal": 52, "tom_high": 61, "tom_mid": 62, "tom_low": 63, "crash": 58, "crash2": 59,
    "ride": 56, "bell": 57, "splash": 58,
}  # fmt: skip
KITS = {
    "jazz": (Sfz("virtuosity-drums/Programs/01-basic-kit.sfz"), GM),
    "jazz-full": (Sfz("virtuosity-drums/Programs/02-full-kit.sfz"), GM),
    "vintage": (Sfz("virtuosity-drums/Programs/08-vintage-mic.sfz"), GM),
    "rock": (Sfz("muldjordkit/MuldjordKit SFZ+FLAC-20201018/MuldjordKit 20201018.sfz"), ROCK),
}
GROUPS = {
    "kick": ("kick",),
    "snare": ("snare", "rimshot", "sidestick"),
    "hats": ("hat", "hat_open", "hat_pedal"),
    "toms": ("tom_high", "tom_mid", "tom_low"),
    "cymbals": ("crash", "crash2", "ride", "bell", "splash"),
}
ROLAND = {
    36: "kick", 38: "snare", 40: "rimshot", 37: "sidestick", 42: "hat", 22: "hat",
    46: "hat_open", 26: "hat_open", 44: "hat_pedal", 48: "tom_high", 50: "tom_high",
    45: "tom_mid", 47: "tom_mid", 43: "tom_low", 58: "tom_low", 49: "crash", 55: "crash",
    57: "crash2", 52: "crash2", 51: "ride", 59: "ride", 53: "bell",
}  # fmt: skip


class Drums:
    """A kit spread over one track for each part, so that the mix can treat them apart."""

    def __init__(self, song: Song, kit: str = "jazz", prefix: str = "", **feel) -> None:
        self.song, self.prefix, self.feel = song, prefix, feel
        self.sound, self.keys = KITS[kit]

    def _track(self, piece: str) -> Track:
        part = next((g for g, pieces in GROUPS.items() if piece in pieces), "percussion")
        name = self.prefix + part
        return self.song.tracks.get(name) or self.song.track(name, self.sound, **self.feel)

    def hit(self, piece: str, beat: float, velocity: float = 90, shift: float = 0.0) -> None:
        self._track(piece).note(beat, self.keys[piece], 0.2, velocity, shift)

    def steps(self, start: float, step: float = 0.25, **lanes: str) -> None:
        """steps(0, kick='X...x...', snare='..g.X...'): X accent, x hit, o soft, g ghost."""
        levels = {"X": 112, "x": 92, "o": 70, "g": 34}
        for piece, text in lanes.items():
            for index, mark in enumerate(text.replace(" ", "").replace("|", "")):
                if mark in levels:
                    # The hand is lighter on the way up: every second step gives a little.
                    self.hit(piece, start + index * step, levels[mark] - (index % 2) * 5)

    def groove(self, path: str | Path, at: float, beats: float, start: float = 0.0, gain=1.0):
        """Lays `beats` of a human performance at a beat, from `start` in the recording."""
        for beat, piece, velocity in performance(str(path)):
            if start <= beat < start + beats and piece in self.keys:
                self.hit(piece, at + beat - start, max(1, min(127, velocity * gain)))


@lru_cache(maxsize=32)
def performance(path: str) -> list[tuple[float, str, int]]:
    file = mido.MidiFile(grooves_root() / path)
    found, now = [], 0
    for message in mido.merge_tracks(file.tracks):
        now += message.time
        if message.type == "note_on" and message.velocity and message.note in ROLAND:
            found.append((now / file.ticks_per_beat, ROLAND[message.note], message.velocity))
    return found


def grooves_root() -> Path:
    return next((HOME / "grooves").rglob("info.csv")).parent


def grooves(style: str = "", low: float = 0, high: float = 999, kind: str = "beat") -> list[dict]:
    with (grooves_root() / "info.csv").open() as rows:
        return [
            row
            for row in csv.DictReader(rows)
            if style in row["style"]
            and low <= float(row["bpm"]) <= high
            and row["beat_type"] == kind
        ]
