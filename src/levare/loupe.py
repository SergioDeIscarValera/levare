"""A stretch of some recordings close up: how loud each is at each moment, its pitch, how much it
has of each octave and the notes that sound in it. What an agent would write a script for."""

import re
from collections.abc import Sequence
from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path
from typing import Any

import numpy as np

from levare.aside import aside
from levare.audition import fundamental
from levare.dsp import Audio
from levare.engine import RATE
from levare.errors import LevareError
from levare.files import stretch
from levare.page import place
from levare.score import NAMES, Song

MOST = 32  # columns
# The seconds that a column may last.
STEPS = [a * b for b in (0.01, 0.1, 1, 10, 100) for a in (1, 2, 5)]
OCTAVES = 31.25 * 2 ** np.arange(10)
FLOOR = 90.0  # dB under full scale: less than that is nothing
UNDER = 40.0  # dB under its loudest column: of what is softer the pitch is not asked
SHORT = 5.0  # seconds: in more than these there are too many notes to tell them apart at once
ONE = 0.5  # seconds: in a longer column there may be more than one note
FAINT = 36.0  # dB under the strongest line: another is not worth its name
SHARE = 0.4  # of the sound that lies on its lines: with less it is a noise
AGREE = 0.7  # of one: how far the pitches agree on where A is
LOOK = RATE // 2  # samples that are taken together to know their frequencies
HOP = RATE // 500  # samples: a blow is timed by these


@dataclass
class Grid:
    begin: float  # seconds
    edges: list[float]  # of the columns, in seconds from there
    names: list[str]  # of each column
    said: str


def by_seconds(begin: float, end: float) -> Grid:
    size = end - begin
    if size < STEPS[0]:
        raise LevareError(f"from {begin:g} to {end:g} there is nothing to look at")
    step = next((step for step in STEPS if size / step <= MOST + 0.01), size / MOST)
    edges = [*np.arange(0, size - step / 100, step).tolist(), size]
    if step < 1:
        names, unit = [f"{edge * 1000:.0f}" for edge in edges[:-1]], f"{step * 1000:.0f} ms"
    else:
        names, unit = [clock(begin + edge) for edge in edges[:-1]], f"{step:.0f} s"
    said = f"{clock(begin, 3)} to {clock(end, 3)}, a column for each {unit}"
    return Grid(begin, edges, names, said)


def by_bars(song: Song, where: Sequence[str]) -> Grid:
    """Some bars, a section, or all of it when nobody says."""
    size = song.beats_per_bar
    bars = max(1, int(np.ceil(song.end / size)))
    alone = [*where, *where] if len(where) == 1 and where[0].isdigit() else where
    first, last = place(song, alone, bars) if where else (1, bars)
    beats = (last - first + 1) * size
    steps = [0.25, 0.5, 1, *(size * 2**n for n in range(12))]
    step = next(step for step in steps if beats / step <= MOST)
    at = ((first - 1) * size + np.arange(0, beats, step)).tolist()
    begin = song.seconds(at[0])
    edges = [song.seconds(beat) - begin for beat in [*at, last * size]]
    if step < size:
        names = [f"{int(beat // size) + 1}.{beat % size + 1:g}" for beat in at]
        unit = "beat" if step == 1 else f"{step:g} beats"
    else:
        names = [f"{int(beat // size) + 1}" for beat in at]
        unit = "bar" if step == size else f"{step / size:g} bars"
    which = f"bar {first}" if first == last else f"bars {first} to {last}"
    return Grid(begin, edges, names, f"{which}, from {clock(begin, 3)}, a column for each {unit}")


def clock(seconds: float, digits: int = 0) -> str:
    wide = 3 + digits if digits else 2
    return f"{int(seconds // 60)}:{seconds % 60:0{wide}.{digits}f}"


def moment(said: str) -> float:
    """12.5 or 1:12.5, in seconds."""
    if not re.fullmatch(r"(\d+:)?\d+(\.\d+)?", said):
        raise LevareError(f"{said} is no moment: say 72.5 or 1:12.5")
    minutes, _, seconds = said.rpartition(":")
    return 60 * float(minutes or 0) + float(seconds)


@dataclass
class Seen:
    levels: list[float]  # dB of each column
    pitches: list[float]  # hertz of each one, or nothing
    octaves: list[str]
    blow: str
    lines: list[tuple[float, float]]  # hertz, and dB under the first


def _seen(path: Path, grid: Grid) -> Seen:
    """What one file has there. Its sound is let go: a piece has thirty."""
    size = grid.edges[-1]
    audio = stretch(path, grid.begin, size)
    spans = list(pairwise(round(edge * RATE) for edge in grid.edges))
    levels = [float(db(np.square(audio[:, a:b]).mean())) if b > a else -np.inf for a, b in spans]
    if max(levels) < -FLOOR:
        return Seen(levels, [], [], "", [])
    pitches = _pitches(audio, spans, levels) if size / len(spans) <= ONE else []
    near = size <= SHORT
    blow, lines = (_blow(audio, grid.begin), _lines(audio)) if near else ("", [])
    return Seen(levels, pitches, _octaves(audio), blow, lines)


def look(paths: Sequence[Path], grid: Grid) -> str:
    names = [path.stem for path in paths]
    if len({*names}) < len(names):
        names = [str(path) for path in paths]
    files = dict(zip(names, paths, strict=True))
    seen = dict(aside(lambda name: _seen(files[name], grid), names))
    seen = {name: seen[name] for name in names}
    out = [grid.said, "", "level, dB under full scale"]
    out += _table(grid.names, {name: list(map(_level, one.levels)) for name, one in seen.items()})
    there = {name: one for name, one in seen.items() if one.octaves}
    if not there:
        return "\n".join(out)
    tuned = tuning([hz for one in there.values() for hz in one.pitches if hz])
    if notes := {
        name: [called(hz, tuned) if hz else "." for hz in one.pitches]
        for name, one in there.items()
        if any(one.pitches)
    }:
        off = f", all of it {tuned:+d} cents off A 440" if tuned else ""
        out += ["", f"pitch, where one note sounds{off}", *_table(grid.names, notes)]
    out += ["", "by octave, dB under full scale, and its sides against its centre"]
    heads = [*(f"{hz:.0f}" if hz < 1000 else f"{hz / 1000:.0f}k" for hz in OCTAVES), "sides"]
    out += _table(heads, {name: one.octaves for name, one in there.items()})
    if grid.edges[-1] <= SHORT:
        out += ["", "its loudest moment, and its strongest lines in dB under the first"]
        wide = max(map(len, there))
        for name, one in there.items():
            lines = [called(hz, tuned) + f" {under:.0f}" * (i > 0)
                     for i, (hz, under) in enumerate(one.lines)]  # fmt: skip
            out.append(f"  {name:{wide}}  {one.blow}; {', '.join(lines) or 'a noise, no lines'}")
    return "\n".join(out)


def db(power: Any) -> Any:
    return 10 * np.log10(np.asarray(power, float) + 1e-20)


def tuning(pitches: Sequence[float]) -> int:
    """How many cents all of them are over A 440, or under it, when they agree and it matters."""
    if len(pitches) < 4:
        return 0
    mean = np.exp(2j * np.pi * 12 * np.log2(np.array(pitches) / 440)).mean()
    cents = round(float(np.angle(mean)) * 50 / np.pi)
    return cents if abs(mean) > AGREE and abs(cents) >= 15 else 0


def called(hz: float, tuned: int = 0) -> str:
    """The nearest note, and how many cents it is off when it is any."""
    exact = 69 + 12 * np.log2(hz / 440) - tuned / 100
    note = round(exact)
    cents = round(100 * (exact - note))
    return f"{NAMES[note % 12]}{note // 12 - 1}" + f"{cents:+d}" * (abs(cents) >= 10)


def _level(level: float) -> str:
    return "." if level < -FLOOR else f"{level:.0f}"


def _table(heads: Sequence[str], rows: dict[str, list[str]]) -> list[str]:
    first = max(map(len, rows))
    wide = [max(map(len, column)) for column in zip(heads, *rows.values(), strict=True)]
    return [
        f"  {name:{first}}  " + " ".join(f"{cell:>{w}}" for cell, w in zip(row, wide, strict=True))
        for name, row in (("", heads), *rows.items())
    ]


def _pitches(audio: Audio, spans: list[tuple[int, int]], levels: list[float]) -> list[float]:
    """Of each moment, in hertz: nothing where none is clear, or it is hardly heard."""
    mono, out = audio.mean(0), []
    for (a, b), level in zip(spans, levels, strict=True):
        middle, half = (a + b) // 2, max((b - a) // 2, RATE // 40)  # two turns of the lowest E
        piece = mono[max(0, middle - half) : middle + half]
        loud = level > max(max(levels) - UNDER, -FLOOR) and len(piece) > RATE // 40
        out.append((fundamental(piece) or 0.0) if loud else 0.0)
    return out


def _spectrum(audio: Audio, window: Audio, hop: int, wide: int) -> Audio:
    """The mean power of each frequency, that adds up to that of the sound. The squares of the
    windows add up to the same everywhere, so a blow counts as much at an edge as in the middle."""
    size, total = len(window), np.zeros(wide // 2 + 1)
    around = np.pad(audio, ((0, 0), (size, size)))
    # One at a time: a few of them together do not fit in the memory that a processor has at hand.
    for at in range(0, around.shape[1] - size + 1, hop):
        waves = np.fft.rfft(around[:, at : at + size] * window, wide)
        total += (waves.real**2 + waves.imag**2).sum(0)
    return total * 2 * hop / np.square(window).sum() / wide / audio.size


def _octaves(audio: Audio) -> list[str]:
    window = np.sin(np.pi * (np.arange(LOOK) + 0.5) / LOOK).astype(np.float32)
    power = _spectrum(audio, window, LOOK // 2, LOOK)
    cuts = np.ceil(np.r_[OCTAVES, 2 * OCTAVES[-1]] / 2**0.5 * LOOK / RATE).astype(int)
    some = [float(db(power[a:b].sum())) for a, b in pairwise(cuts.tolist())]
    sides, centre = (float(np.square(some).sum()) for some in (audio[0] - audio[1], audio.sum(0)))
    apart = "mono" if sides < 1e-6 * centre else f"{db(sides) - db(centre):+.0f}"
    return [*map(_level, some), apart]


def _blow(audio: Audio, begin: float) -> str:
    """When it is loudest, and how long it takes to come up to there and to fall 20 dB."""
    tops = np.abs(audio[:, : audio.shape[1] // HOP * HOP]).max(0).reshape(-1, HOP).max(1)
    at = int(tops.argmax())
    soft = tops < tops[at] / 10
    before = np.flatnonzero(soft[:at])
    rise = f"up from -20 dB in {2 * (at - before[-1])} ms" if len(before) else "there before"
    # Low notes go through nothing at each turn: it is down when it stays there for 20 ms.
    stays = np.convolve(soft[at:], np.ones(10), "valid") == 10
    fall = f"down again {2 * stays.argmax()} ms later" if stays.any() else "still there at the end"
    peak = float(db(tops[at] ** 2))
    return f"{peak:.1f} dB at {clock(begin + at * HOP / RATE, 3)}, {rise}, {fall}"


def _lines(audio: Audio) -> list[tuple[float, float]]:
    """The strongest frequencies, each a note away from the others, unless it is all noise."""
    wide = 1 << 16
    window = np.hanning(LOOK + 1)[:-1].astype(np.float32)
    hz, power = np.fft.rfftfreq(wide, 1 / RATE), _spectrum(audio, window, LOOK // 4, wide)
    inside = (hz > 27) & (hz < 8000)
    hz, power = hz[inside], power[inside]
    blur = 2 * RATE / min(LOOK, audio.shape[1])  # hertz: as wide as a pure tone comes out
    found: list[tuple[float, float]] = []
    left, held, most = power.copy(), 0.0, float(power.max())
    while len(found) < 8 and left.max() > most / 10 ** (FAINT / 10):
        top = int(left.argmax())
        near = np.abs(hz - hz[top])
        if 0 < top < len(hz) - 1 and power[top] >= max(power[top - 1], power[top + 1]):
            found.append((float(hz[top]), min(-0.0, float(db(power[top] / most)))))
            held += float(left[near < max(blur, 0.02 * hz[top])].sum())
        left[near < max(blur, 0.04 * hz[top])] = 0
    return found if held > SHARE * power.sum() else []
