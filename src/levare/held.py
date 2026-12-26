"""Recordings that do not end. The samples of an orchestra last as long as the player had breath,
4 to 15 seconds, and a longer note stops with them. Here each one gets a loop: the longest and
calmest stretch whose end sounds like its beginning, with one melted into the other."""

import hashlib
import os
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, NamedTuple

import numpy as np
import soundfile
from scipy import signal

from levare.dsp import HANDS
from levare.sfz import resolved

type Table = Any

VERSION = "2"
SAMPLE = re.compile(r"\bsample=(.*?)(?=\s+\w+=|\s*<\w+>|$)")
FOLDER = re.compile(r"\bdefault_path=(.*?)(?=\s+\w+=|\s*<\w+>|$)")
OWN = re.compile(r"\b(loop_?start|loop_?end|end|loop_?mode=loop\w*)\b")  # it has its own ideas
CALM = 5.0, 9.0  # dB: a held note falls less than this under its usual level, or a slow vibrato
LEAST = 0.8  # seconds of calm that are worth a loop
SAME = 0.25  # seconds in which the end and the beginning are compared
SLOW = 4  # samples in one, to look for them


class Loop(NamedTuple):
    start: int  # samples
    end: int
    alike: float  # from 0 to 1: how much what comes before both is the same wave


def calm(audio: Table, rate: int, depth: float = CALM[0]) -> tuple[int, int]:
    """The longest stretch at the usual level, without the attack and without the end."""
    hop = rate // 20
    power = (audio[: len(audio) // hop * hop] ** 2).reshape(-1, hop * audio.shape[1]).mean(1)
    level = np.sqrt(np.convolve(power, np.ones(5) / 5, "same")) + 1e-9
    usual = np.median(level[level > level.max() / 10])
    edges = np.flatnonzero(np.diff(np.r_[False, level > usual * 10 ** (-depth / 20), False]))
    runs = edges.reshape(-1, 2)
    first, last = runs[np.argmax(runs[:, 1] - runs[:, 0])].tolist()
    return first * hop + rate // 4, last * hop - rate // 20


def looped(audio: Table, rate: int) -> Loop | None:
    """The best way round, or nothing when the note dies away or is too short."""
    for depth in CALM:
        first, last = calm(audio, rate, depth)
        if last - first >= max(LEAST * rate, 0.4 * len(audio)):
            break
    else:
        return None
    wave = audio.mean(1)
    small = signal.resample_poly(wave, 1, SLOW)
    size = round(min(SAME * rate, (last - first) / 4) / SLOW)
    best, found = -9.0, None
    for end in np.linspace(first + 0.6 * (last - first), last, 24):
        stop = int(end) // SLOW
        after = small[stop - size : stop]
        before = small[first // SLOW : int(end - 0.4 * (last - first)) // SLOW]
        if len(before) < size + 8:
            continue
        shared = signal.fftconvolve(before, after[::-1], "valid")
        power = np.maximum(np.convolve(before**2, np.ones(size), "valid"), 1e-12)
        own = float((after**2).sum()) + 1e-12
        alike = shared / np.sqrt(power * own)
        # As long as can be, so that nobody hears it come back, and as loud at both ends.
        long = (stop - (first // SLOW + np.arange(len(alike)) + size)) * SLOW / rate
        worth = alike - 0.03 * np.abs(10 * np.log10(power / own)) + 0.02 * np.minimum(long, 6)
        at = int(np.argmax(worth))
        if worth[at] > best:
            best = float(worth[at])
            found = (first // SLOW + at + size) * SLOW, stop * SLOW
    if not found:
        return None
    start, stop = found
    # To the sample.
    size *= SLOW
    after = wave[stop - size : stop]
    near = [_alike(wave[start + d - size : start + d], after) for d in range(-SLOW, SLOW + 1)]
    return Loop(start + int(np.argmax(near)) - SLOW, stop, max(near))


def _alike(one: Table, other: Table) -> float:
    if len(one) != len(other):
        return -1.0
    return float((one * other).sum() / np.sqrt((one**2).sum() * (other**2).sum() + 1e-20))


def melted(audio: Table, rate: int, loop: Loop) -> Table:
    """The audio up to the end of the loop, where it has become what comes before its start."""
    start, end, alike = loop
    size = round(min(0.6 - 0.48 * np.clip((alike - 0.5) / 0.4, 0, 1), 0.9 * start / rate,
                     (end - start) / rate / 2) * rate)  # fmt: skip
    out = audio[: end + rate // 10].astype(np.float64)
    before, after = out[start - size : start], out[end - size : end]
    # Whatever it has grown or lost on the way is given back on the way.
    fall = 10 * np.log10((before**2).mean() / (after**2).mean() + 1e-20)
    out[start:end] *= 10 ** (np.linspace(0, fall, end - start)[:, None] / 20)
    turn = np.linspace(0, np.pi / 2, size)[:, None]
    gone, come = np.cos(turn), np.sin(turn)
    # Two waves that are the same add up to more than two that are not.
    whole = np.sqrt(1 + 2 * gone * come * np.clip(alike, 0, 1))
    out[end - size : end] = (out[end - size : end] * gone + before * come) / whole
    # What a player reads past the end, to draw the last samples.
    rest = out[start : start + len(out) - end]
    out[end : end + len(rest)] = rest
    return out


def _kept(file: Path, folder: Path) -> str:
    """Writes the sample with its loop. What an SFZ has to say to go round it, or nothing."""
    if b"smpl" in file.read_bytes():
        return ""  # it says where it goes round
    audio, rate = soundfile.read(file, dtype="float32", always_2d=True)
    if len(audio) < LEAST * rate or not (loop := looped(audio, rate)):
        return ""
    name = hashlib.sha256(f"{VERSION} {file} {file.stat().st_mtime_ns}".encode()).hexdigest()[:24]
    out = folder / f"{name}.flac"
    fresh = folder / f"{name}.{os.getpid()}"
    soundfile.write(fresh, melted(audio, rate, loop), rate, format="FLAC", subtype="PCM_24")
    fresh.replace(out)
    return f"{out} loop_mode=loop_continuous loop_start={loop.start} loop_end={loop.end - 1}"


def endless(path: Path, folder: Path) -> Path | None:
    """The same instrument with a loop in each sample that is held, made once and kept in the
    folder. Nothing when it has none."""
    folder = folder.resolve()
    said = f"{VERSION} {path} {path.stat().st_mtime_ns}"
    name = hashlib.sha256(said.encode()).hexdigest()[:24]
    made, none = folder / f"{name}.sfz", folder / f"{name}.none"
    if made.is_file():
        return made
    if none.is_file():
        return None
    folder.mkdir(parents=True, exist_ok=True)
    lines, inside, places = resolved(path), "", []
    for line in lines:
        if found := FOLDER.search(line):
            inside = found[1].strip()
        for sample in SAMPLE.findall(line):
            places.append((path.parent / (inside + sample.strip()).replace("\\", "/")).resolve())
    if any(OWN.search(line) for line in lines):
        none.touch()
        return None
    with ThreadPoolExecutor(HANDS) as pool:
        files = [place for place in dict.fromkeys(places) if place.is_file()]
        ways = dict(zip(files, pool.map(lambda file: _kept(file, folder), files), strict=True))
    # In a piano some soft string looks calm: it is not held for that.
    if sum(map(bool, ways.values())) <= len(ways) / 2:
        none.touch()
        return None
    order = iter(places)

    def put(said: re.Match[str]) -> str:
        place = next(order)
        return f"sample={ways.get(place) or place}" if place.is_file() else said[0]

    text = [SAMPLE.sub(put, FOLDER.sub("", line)) for line in lines]
    fresh = made.with_suffix(f".{os.getpid()}")
    fresh.write_text("\n".join(text) + "\n")
    fresh.replace(made)
    return made
