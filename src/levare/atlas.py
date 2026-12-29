"""How every instrument sounds, in digits, so that one can be chosen by what it does and not by its
name.

Each of them was played alone, two notes at two strengths, and measured by `tools/learn/atlas.py`.
A digit is a place among all: 9 in `bright` is in the brightest tenth.
"""

from dataclasses import dataclass, replace
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import NDArray

from levare.dsp import Audio
from levare.engine import PATCHES, RATE, SOUNDS, Sfz, Surge, instruments
from levare.errors import LevareError
from levare.score import Song

type Table = NDArray[Any]

DATA = Path(__file__).parent / "data" / "atlas.npz"
HELD, WHOLE = 2.0, 3.5  # seconds that a key is down, and that are listened to
TRAITS = {
    "bright": "where the middle of its spectrum is",
    "quick": "how fast it speaks",
    "held": "how much is left of a note after two seconds",
    "tail": "how long it rings when the key goes up",
    "noise": "breath, hiss and grit next to its notes",
    "bell": "overtones that belong to no note",
    "rough": "beating and growl",
    "moves": "tremolo, vibrato and filters that travel",
    "wide": "how much of it is at the sides",
    "touch": "how much a stronger hand changes it",
}
# What people call a sound, as the traits it has more and less of.
WORDS: dict[str, dict[str, float]] = {
    "bright": {"bright": 1}, "dark": {"bright": -1}, "dull": {"bright": -1},
    "quick": {"quick": 1}, "fast": {"quick": 1}, "sharp": {"quick": 1, "bright": 0.5},
    "slow": {"quick": -1}, "swelling": {"quick": -1, "held": 0.5},
    "held": {"held": 1}, "sustained": {"held": 1}, "short": {"held": -1, "tail": -1},
    "plucked": {"quick": 1, "held": -1}, "plucky": {"quick": 1, "held": -1},
    "ringing": {"tail": 1}, "long": {"tail": 1, "held": 0.5}, "dry": {"tail": -1, "wide": -0.5},
    "noisy": {"noise": 1}, "breathy": {"noise": 1, "bright": -0.3},
    "airy": {"noise": 1, "quick": -0.5},
    "pure": {"noise": -1, "bell": -1, "rough": -1}, "clean": {"noise": -1, "rough": -1},
    "metallic": {"bell": 1, "bright": 0.5}, "glassy": {"bell": 1, "noise": -0.5, "bright": 0.3},
    "rough": {"rough": 1}, "dirty": {"rough": 1, "noise": 1},
    "smooth": {"rough": -1, "noise": -0.5},
    "aggressive": {"rough": 1, "bright": 1, "quick": 0.5},
    "moving": {"moves": 1}, "still": {"moves": -1}, "steady": {"moves": -1, "held": 0.5},
    "wide": {"wide": 1}, "narrow": {"wide": -1}, "expressive": {"touch": 1}, "even": {"touch": -1},
    "warm": {"bright": -1, "rough": -0.5, "noise": -0.5, "bell": -0.5},
    "soft": {"bright": -0.7, "quick": -0.7, "rough": -0.7},
    "lush": {"wide": 1, "held": 0.7, "moves": 0.5, "quick": -0.5},
    "thin": {"wide": -0.5, "bright": 0.7}, "percussive": {"quick": 1, "held": -1, "tail": -0.7},
    "punchy": {"quick": 1, "tail": -0.7, "bright": 0.3}, "swirling": {"moves": 1, "wide": 0.5},
    "spacey": {"moves": 1, "wide": 1, "held": 0.5},
}  # fmt: skip


@dataclass(frozen=True)
class Place:
    """An instrument on the map."""

    name: str  # as `levare find` says it
    digits: tuple[int, ...]  # in the order of TRAITS
    keys: tuple[int, int]  # the lowest and the highest that it was made for


def traits(notes: list[tuple[int, int, Audio]]) -> Table:
    """What is measured of some notes: (key, strength, audio), in the order of TRAITS and then
    the shape of the spectrum, a number for each octave."""
    each = np.array([_note(key, audio) for key, _, audio in notes])
    soft = [i for i, (_, strength, _) in enumerate(notes) if strength < 80]
    loud = [i for i, (_, strength, _) in enumerate(notes) if strength >= 80]
    out = each[loud].mean(0) if loud else each.mean(0)
    touch = 0.0
    if soft and loud:
        level, bright = each[loud].mean(0)[-1] - each[soft].mean(0)[-1], each[loud].mean(0)[0]
        touch = float(level + 6 * max(0.0, bright - each[soft].mean(0)[0]))
    at = len(TRAITS) - 1
    return np.r_[out[:at], touch, out[at:-1]]


def _note(key: int, audio: Audio) -> Table:
    size = RATE // 200  # a step of five milliseconds
    steps = audio.shape[1] // size
    power = (audio[:, : steps * size] ** 2).mean(0).reshape(steps, size).mean(1)
    level = np.sqrt(np.convolve(power, np.ones(3) / 3, "same")) + 1e-7
    top = float(level.max())
    begin = int(np.argmax(level > 0.05 * top))
    full = begin + int(np.argmax(level[begin:] > 0.8 * top))
    off = min(int(HELD * 200), steps - 1)
    held = 20 * np.log10(level[off - 20 : off - 2].mean() / top)
    # The part that is still falling after the key is up.
    after = level[off:] < level[off - 5] / 10
    tail = float(np.argmax(after) if after.any() else len(after)) / 200
    tail = tail if held > -40 else 0.0
    alive = np.flatnonzero(level > top / 30)
    a, b = full * size, min(int(alive[-1] + 1), off) * size
    b = max(b, a + RATE // 5)
    body = audio[:, a:b]
    mid, side = body.mean(0), (body[0] - body[1]) / 2
    wide = float(np.sqrt((side**2).mean() / ((mid**2).mean() + (side**2).mean() + 1e-15)))
    frame = 8192
    runs = np.lib.stride_tricks.sliding_window_view(np.pad(mid, (0, frame)), frame)[:: frame // 4]
    seen = np.abs(np.fft.rfft(runs * np.hanning(frame), axis=1)) ** 2
    mean = seen.mean(0) + 1e-18
    freqs = np.fft.rfftfreq(frame, 1 / RATE)
    keep = freqs > 30
    centre = np.log2((mean[keep] * freqs[keep]).sum() / mean[keep].sum())
    travel = np.log2((seen[:, keep] * freqs[keep]).sum(1) / (seen[:, keep].sum(1) + 1e-18) + 1)
    # What lies on the overtones of the key, in whatever octave, is the note. The rest is a peak or
    # it is noise.
    hz = 440 * 2 ** ((key - 69) / 12) / 4
    order = freqs / hz
    near = np.abs(order - np.round(order)) * hz < np.maximum(freqs * 0.012, 2.2 * RATE / frame)
    rest = np.where(near | ~keep, 0, mean)
    share = float(rest.sum() / mean[keep].sum())
    peaks = np.sort(rest)[::-1]
    peaky = float(peaks[:24].sum() / (rest.sum() + 1e-18))
    env = level[full:off] if off - full > 40 else level[full : full + 40]
    decibels = 20 * np.log10(env / top + 1e-4)
    slope = np.convolve(np.pad(decibels, 20, "edge"), np.ones(41) / 41, "valid")[: len(decibels)]
    sway = float((decibels - slope).std())
    fine = np.abs(audio[:, a:b]).max(0)
    quick = fine[: len(fine) // 240 * 240].reshape(-1, 240).max(1)
    quick = quick / (np.convolve(np.pad(quick, 10, "edge"), np.ones(21) / 21, "valid") + 1e-9)
    octaves = np.searchsorted(freqs, [30, 125, 250, 500, 1000, 2000, 4000, 8000])
    bands = np.add.reduceat(mean, octaves)
    shape = 10 * np.log10(bands / bands.sum() + 1e-6)
    return np.r_[
        centre, -np.log10((full - begin) * 5 + 5), max(held, -60.0), np.log10(tail + 0.02),
        np.log10(share * (1 - peaky) + 1e-5), np.log10(share * peaky + 1e-5),
        float(quick.std()), sway + 6 * float(travel.std()), wide, shape,
        20 * np.log10(top),
    ]  # fmt: skip


@lru_cache(maxsize=1)
def _kept() -> tuple[list[str], Table, Table, Table]:
    with np.load(DATA) as kept:
        names = str(kept["names"]).split("\n")
        return names, kept["digits"], kept["keys"], kept["shape"].astype(float)


def places() -> list[Place]:
    names, digits, keys, _ = _kept()
    return [
        Place(name, tuple(map(int, row)), (int(low), int(high)))
        for name, row, (low, high) in zip(names, digits, keys, strict=True)
    ]


def search(paths: list[str], qualities: str) -> list[Place]:
    """Those whose name holds every one of the first words, from the one that sounds most as the
    others say to the one that does least. A word that is not of sounds is one of names: in "warm
    dark pad" the last one is."""
    wanted, paths = np.zeros(len(TRAITS)), list(paths)
    for word in qualities.replace(",", " ").lower().split():
        if word not in WORDS and word not in TRAITS:
            if not any(word in place.name.lower() for place in places()):
                raise LevareError(f"no word for a sound: {word!r}. There are {', '.join(WORDS)}")
            paths.append(word)
            continue
        for trait, much in WORDS.get(word, {word: 1.0}).items():
            wanted[list(TRAITS).index(trait)] += much
    found = [p for p in places() if all(word.lower() in p.name.lower() for word in paths)]
    # What it lacks counts more than what it has to spare: a sound is all that was asked at once.
    want = np.sign(wanted) * 4.5 + 4.5

    def off(place: Place) -> float:
        return float((np.abs(wanted) * (np.array(place.digits) - want) ** 2).sum())

    return sorted(found, key=off)


def like(what: str, paths: list[str]) -> list[Place]:
    """From the nearest sound to the farthest: like an instrument, by its name, or like one note
    in an audio file."""
    names, digits, _, shape = _kept()
    if what in names:
        at = names.index(what)
        own, form, known = digits[at].astype(float), shape[at], np.ones(len(TRAITS), bool)
    elif Path(what).is_file():
        own, form, known = _of_a_file(Path(what))
    else:
        some = [name for name in names if what.lower() in name.lower()]
        if len(some) != 1:
            raise LevareError(
                f"{what!r} is no file, and names {len(some)} instruments: `levare find` says them"
            )
        return like(some[0], paths)
    far = (((digits - own)[:, known] / 3) ** 2).mean(1) + (((shape - form) / 8) ** 2).mean(1)
    order = np.argsort(far, kind="stable")
    every = places()
    return [
        every[i]
        for i in order
        if every[i].name != what and all(word.lower() in every[i].name.lower() for word in paths)
    ]


def of(instrument: Sfz | Surge) -> Place | None:
    """Where an instrument is, if it was measured."""
    if isinstance(instrument, Sfz):
        name = instruments(SOUNDS, ".sfz").get(instrument.path, "")
    else:
        name = f"surge:{instruments(PATCHES, '.fxp').get(instrument.path, '')}"
    return next((place for place in places() if place.name == name), None)


def cast(song: Song) -> list[Place]:
    """The instruments of a piece under the names of their tracks. Not the drums: each of their keys
    is another sound."""
    return [
        replace(place, name=name)
        for name, track in song.tracks.items()
        if isinstance(track.instrument, Sfz | Surge) and track.instrument.tuned
        if (place := of(track.instrument))
    ]


def _of_a_file(path: Path) -> tuple[Table, Table, Table]:
    from levare.audition import fundamental
    from levare.files import taped

    audio = taped(path)[:, : int(WHOLE * RATE)]
    if not audio.size or np.abs(audio).max() < 1e-4:
        raise LevareError(f"nothing sounds in {path}")
    audio = np.pad(audio, ((0, 0), (0, int(WHOLE * RATE) - audio.shape[1])))
    begin = int(np.argmax(np.abs(audio).max(0) > 0.1 * np.abs(audio).max()))
    hz = fundamental(audio.mean(0)[begin + RATE // 12 :][: RATE // 2])
    key = 60 if hz is None else round(69 + 12 * np.log2(hz / 440))
    measured = traits([(key, 100, audio)])
    with np.load(DATA) as kept:
        edges = kept["edges"]
    tenths = zip(edges, measured[: len(TRAITS)], strict=True)
    own = np.array([np.searchsorted(row, value) for row, value in tenths])
    known = np.array([trait != "touch" for trait in TRAITS])
    return own.astype(float), measured[len(TRAITS) :], known


def table(some: list[Place]) -> str:
    """The digits of each one under the names of the traits."""
    out = [" ".join(TRAITS)]
    for place in some:
        pairs = zip(TRAITS, place.digits, strict=True)
        row = " ".join(f"{digit:^{len(trait)}}" for trait, digit in pairs)
        out.append(f"{row}  {place.name}")
    return "\n".join(out)
