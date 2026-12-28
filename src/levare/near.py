"""Who sounds like one stroke of a recording.

Ten digits tell a pad from a pluck, and not the snare that a song has from another. The digits were
measured on notes held for two seconds, and what is cut from a recording lasts for a quarter of
one: the snare that was chosen in the end was the tenth by its digits, and the synth not there at
all. So here each one plays that very note, for as long as it lasts there, and both are laid one
over the other: what they have at each height when they begin, a little later, and in their tail.
"""

import re
from collections.abc import Iterator, Sequence
from itertools import batched, pairwise
from pathlib import Path
from typing import Any, NamedTuple

import numpy as np

from levare.dsp import Audio
from levare.engine import RATE, Sfz, SilentError, Surge, render
from levare.errors import LevareError
from levare.score import NAMES, Song

type Table = Any

EDGES = (30, 60, 90, 120, 180, 250, 350, 500, 700, 1000, 1400, 2000, 2800, 4000, 5600, 8000, 11000,
         16000)  # fmt: skip
PARTS = (0.0, 0.04, 0.12, 0.25)  # seconds: its stroke, its body and its tail
DEEP = 45.0  # dB under its loudest: what is softer is not heard in a stroke
HIGHEST = 100  # E7: over it, what comes back is no note but a cymbal
SHORTEST = 0.03  # seconds
LONG = 0.25  # seconds that are listened to, if nobody says until when
MOST = 500  # of them, that take a minute and a half
TOGETHER = 40  # tracks in a render
DRUMS = ("Drums", "Percussion")
KEYS = (36, 48, 60)  # where a synthetic drum is struck
APART = 2  # beats of 120 from a stroke to the next


class Near(NamedTuple):
    far: float  # dB, between the two
    name: str
    key: int


def said(what: str) -> tuple[Path, float, float] | None:
    """The file, and from which second to which, of `song.wav@12.5` or `song.wav@12.5-12.8`."""
    found = re.fullmatch(r"(.+)@(\d+(?:\.\d+)?)(?:-(\d+(?:\.\d+)?))?", what)
    if not found or not Path(found[1]).is_file():
        return None
    begin = float(found[2])
    return Path(found[1]), begin, float(found[3]) if found[3] else begin + LONG


def near(what: tuple[Path, float, float], names: Sequence[str]) -> tuple[int | None, list[Near]]:
    """The key of what sounds there, if it has one, and those names from the nearest to the
    farthest."""
    from levare.audition import fundamental
    from levare.files import taped

    path, begin, end = what
    if not SHORTEST <= end - begin <= 4:
        raise LevareError(f"a stroke lasts from {SHORTEST} to 4 seconds")
    if len(names) > MOST:
        raise LevareError(f"{len(names)} have to play it, {MOST} at most: more words, as in `bass`")
    audio = taped(path)[:, round(begin * RATE) : round(end * RATE)]
    if not audio.size or np.abs(audio).max() < 1e-4:
        raise LevareError(f"nothing sounds in {path} at {begin:g} s")
    stroke = _from_its_stroke(np.asarray(audio).mean(0))
    if len(stroke) < SHORTEST * RATE:
        raise LevareError(f"the loudest of {path} there begins at {end:g} s: end before it")
    hz = fundamental(stroke[RATE // 50 :])
    key = None if hz is None else round(69 + 12 * np.log2(hz / 440))
    key = None if key is None or key > HIGHEST else key
    goal = _seen(stroke, end - begin)
    found: dict[str, Near] = {}
    for name, struck, wave in _played(names, key, end - begin):
        own = _seen(wave, end - begin)
        own -= (np.maximum(own, -DEEP) - np.maximum(goal, -DEEP)).mean()  # as loud as it is
        far = float(np.abs(own.clip(-DEEP, 0) - goal).mean())
        if name not in found or far < found[name].far:
            found[name] = Near(far, name, struck)
    return key, sorted(found.values())


def table(some: Sequence[Near]) -> str:
    rows = [
        f"{one.far:4.1f} {NAMES[one.key % 12]}{one.key // 12 - 1:<3} {one.name}" for one in some
    ]
    return "\n".join(["dB away, and the key that is the nearest", *rows])


def _asked(name: str, key: int | None) -> tuple[Sfz | Surge, list[int]]:
    """How that one is to be played: a drum on a few of its keys, and the rest on the note."""
    if patch := name.startswith("surge:"):
        kind: Sfz | Surge = Surge(name.removeprefix("surge:").removesuffix(".fxp"))
        drum = kind.path.parent.name in DRUMS
    else:
        from levare.sfz import inspect, sounding

        kind = Sfz(name)
        drum = bool(inspect(kind.path)["pieces"])
        has = sounding(kind.path, kind.switch)
        if drum:
            return kind, sorted(has)
    keys = list(KEYS) if drum or key is None else [key]
    return kind, keys if patch else [one for one in keys if one in has]


def _played(names: Sequence[str], key: int | None, long: float) -> Iterator[tuple[str, int, Any]]:
    asked = [(name, *_asked(name, key)) for name in names]
    for some in batched((one for one in asked if one[2]), TOGETHER):
        song = Song("near", 120, "C")
        for at, (_, kind, keys) in enumerate(some):
            track = song.track(str(at), kind)
            for turn, one in enumerate(keys):
                track.note(turn * APART, one, min(long * 2, APART - 0.2), 104)
        takes = _sounding(song)
        for at, (name, _, keys) in enumerate(some):
            if str(at) not in song.tracks:
                continue
            wave = takes[str(at)].mean(0)
            for turn, one in enumerate(keys):
                begin = round(turn * APART / 2 * RATE)
                own = wave[begin : begin + RATE * APART // 2]
                if len(own) and np.abs(own).max() > 1e-4:
                    yield name, one, _from_its_stroke(own)


def _sounding(song: Song) -> Any:
    """What is played in it, without whoever says nothing in so short a note."""
    while song.tracks:
        try:
            return render(song, say=lambda _: None, raw=True)
        except SilentError as silent:
            del song.tracks[silent.track]
    return {}


def _from_its_stroke(wave: Audio) -> Table:
    """From where it begins to sound."""
    return wave[int(np.argmax(np.abs(wave) > 0.2 * np.abs(wave).max())) :]


def _seen(wave: Audio, long: float) -> Table:
    """(parts, heights): dB under the loudest of all."""
    size, out = 1 << 14, []
    hertz = np.searchsorted(np.fft.rfftfreq(size, 1 / RATE), EDGES)
    for begin, end in pairwise(PARTS):
        if begin and end > long + 0.02:
            break
        some = wave[round(begin * RATE) : round(end * RATE)]
        some = np.pad(some, (0, round((end - begin) * RATE) - len(some)))
        power = np.abs(np.fft.rfft(some * np.hanning(2 * len(some))[len(some) :], size)) ** 2
        out.append(np.add.reduceat(power, hertz)[:-1])
    level = 10 * np.log10(np.array(out) + 1e-12)
    return np.maximum(level - level.max(), -DEEP)
