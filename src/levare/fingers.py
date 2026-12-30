"""More than one recording for each note, where whoever recorded the instrument made only one.

A key that is struck again plays the same recording, to the last sample, and the ear knows a machine
by it. But the key beside it is another stroke of the same hand. Moved by a semitone or two, as
tuned and as loud as the one it stands in for, it is the second finger, and the one on the other
side is the third.
"""

import hashlib
import json
from collections.abc import Mapping
from functools import cache, lru_cache
from pathlib import Path
from typing import Any, NamedTuple

import numpy as np
import soundfile

from levare.sfz import kept, key_of, placed, sections

type Said = Mapping[str, str]

VERSION = 1  # of how the file is written
FAR = 4  # semitones that a recording is moved, at most
BODY = 0.4  # seconds of a stroke that say how loud it is
LOUDER = 18.0  # dB that one is evened to the one it stands in for, at most
SHARPER = 80.0  # cents, over which it is not a string out of tune but a pitch heard wrong
LATER = 0.06  # seconds
SOON = 0.6  # seconds: the same recording again so soon is heard as the same
STRENGTHS = 8  # recordings by strength from which a hand, never twice as hard, changes them itself
ONCE = 0.03  # seconds: two that begin so near are heard as one
OWN = ("seq_length", "seq_position", "lorand", "hirand")


class Stroke(NamedTuple):
    """A recording as it is on the disk."""

    begins: float  # seconds until it speaks
    loud: float  # dB
    hz: float | None


class Region(NamedTuple):
    body: str
    said: Said  # all that counts for it, wherever it was written
    low: int
    high: int


def _regions(path: Path) -> list[Region]:
    return [
        Region(one.body, one.said, one.low, one.high)
        for one in sections("\n".join(placed(path)) + "\n")
        if one.header == "region"
    ]


def _struck(region: Region) -> bool:
    said = region.said
    return (
        said.get("trigger", "attack") == "attack"
        and Path(said.get("sample", "*")).is_file()  # some libraries name one that they lack
        and said.get("pitch_keytrack", "100") == "100"
    )


@lru_cache(maxsize=32)
def alone(path: Path) -> bool:
    """Whether each key has one recording, or one for each strength, whoever strikes it again."""
    some = [region for region in _regions(path) if _struck(region)]
    return len(some) > 1 and not any(name in region.said for region in some for name in OWN)


def repeated(notes: list[tuple[float, int, int]], path: Path) -> int:
    """How many times a recording is heard again before anybody forgot it, of what plays an
    instrument: (second, key, strength)."""
    if not alone(path):
        return 0
    layers = [(one.low, one.high, int(one.said.get("lovel", 0)), int(one.said.get("hivel", 127)))
              for one in _regions(path) if _struck(one)]  # fmt: skip
    if len({(soft, hard) for *_, soft, hard in layers}) >= STRENGTHS:
        return 0

    @cache
    def played(key: int, strength: int) -> tuple[int, ...]:
        return tuple(at for at, (low, high, soft, hard) in enumerate(layers)
                     if low <= key <= high and soft <= strength <= hard)  # fmt: skip

    last: dict[int, tuple[float, tuple[int, ...]]] = {}
    again = 0
    for at, key, strength in sorted(notes):
        now = played(key, strength)
        before, same = last.get(key, (-9.0, ()))
        again += now == same and 0.02 < at - before < SOON
        last[key] = at, now
    return again


def twins(one: list[tuple[float, int]], other: list[tuple[float, int]]) -> int:
    """How many notes two players begin at once on the same key: (second, key)."""
    at, there = 0, sorted(other)
    seconds = np.array([when for when, _ in there])
    for when, key in one:
        near = range(*np.searchsorted(seconds, (when - ONCE, when + ONCE)))
        at += any(there[i][1] == key for i in near)
    return at


def fingered(path: Path, many: int, folder: Path, first: int = 0) -> Path:
    """The same instrument with `many` recordings for each key, that take turns: its own, and those
    of the keys nearest to it, from the `first` one on. One that has takes of its own is left as it
    is."""
    if many < 2 or not alone(path):
        return path
    said = json.dumps([VERSION, str(path), path.stat().st_mtime_ns, many, first % many])
    note = folder.resolve() / f"{hashlib.sha256(said.encode()).hexdigest()[:24]}.fingers"
    if note.is_file() and (made := folder.resolve() / note.read_text()).is_file():
        return made
    made = kept(_written(path, many, first % many), folder)
    note.write_text(made.name)
    return made


def _written(path: Path, many: int, first: int = 0) -> str:
    every = [
        (one.header, one.body, one.said, one.low, one.high)
        for one in sections("\n".join(placed(path)) + "\n")
    ]
    # The regions of each key in the order of the file, which is that of their strengths.
    there: dict[int, list[int]] = {}
    for at, (header, body, own, low, high) in enumerate(every):
        if header == "region" and _struck(Region(body, own, low, high)):
            for key in range(low, high + 1):
                there.setdefault(key, []).append(at)
    turns = {key: _turns(key, there, every, many) for key in there}
    written: dict[int, list[str]] = {}
    for key, takes in turns.items():
        for turn, take in enumerate(takes):
            for own_, at in zip(there[key], take, strict=True):
                body = f"{every[at][1].rstrip()}\nlokey={key} hikey={key}\n"
                if len(takes) > 1:
                    place = (turn - first) % len(takes) + 1
                    body += f"seq_length={len(takes)} seq_position={place}\n"
                if turn:
                    body += _like(every[own_][2], every[at][2])
                written.setdefault(at, []).append(f"<region>{body}")
    out = []
    for at, (header, body, *_) in enumerate(every):
        out.append("".join(written[at]) if at in written else f"<{header}>{body}" * bool(header))
        if not header:
            out.append(body)
    return "".join(out)


def _turns(key: int, there: dict[int, list[int]], every: list[Any], many: int) -> list[list[int]]:
    """The regions that a key plays each time, its own first."""

    def heard(some: list[int]) -> set[str]:
        return {every[at][2]["sample"] for at in some}

    def layers(some: list[int]) -> list[tuple[str, str]]:
        return [(every[at][2].get("lovel", "0"), every[at][2].get("hivel", "127")) for at in some]

    takes = [there[key]]
    known = heard(there[key])
    # From the nearest, and at the same distance from above: a string that is pressed lower and
    # played faster is brighter, as a second finger is.
    for far in sorted(range(-FAR, FAR + 1), key=lambda step: (abs(step), -step)):
        other = there.get(key + far, [])
        if len(takes) == many or not other or heard(other) & known:
            continue
        if layers(other) == layers(there[key]) and all(_near(key, every[at][2]) for at in other):
            takes.append(other)
            known |= heard(other)
    return takes


def _centre(said: Said) -> int:
    centre = key_of(said.get("pitch_keycenter", said.get("key", "60")))
    return 60 if centre is None else centre


def _near(key: int, said: Said) -> bool:
    return abs(key - _centre(said)) <= FAR


def _like(own: Said, other: Said) -> str:
    """What makes a recording as loud, as tuned and as early as the one it stands in for."""
    one, two = _stroke(own["sample"]), _stroke(other["sample"])

    def number(said: Said, name: str) -> float:
        return float(said.get(name, 0))

    louder = number(own, "volume") + one.loud - two.loud
    louder = float(
        np.clip(louder, number(other, "volume") - LOUDER, number(other, "volume") + LOUDER)
    )
    out = f"volume={louder:.1f}\n"
    if (first := _cents(one, own)) is not None and (second := _cents(two, other)) is not None:
        off = first - second
        off -= 1200 * round(off / 1200)
        if abs(off) < SHARPER:
            out += f"tune={round(number(own, 'tune') + off)}\n"
    late = two.begins - one.begins
    if 0.001 < abs(late) < LATER and "offset" not in own and "offset" not in other:
        rate = soundfile.info(other["sample"]).samplerate
        out += f"offset={round(late * rate)}\n" if late > 0 else f"delay={-late:.4f}\n"
    return out


def _cents(stroke: Stroke, said: Said) -> float | None:
    """How far it was recorded from the key that it says to be of."""
    if not stroke.hz:
        return None
    return float(1200 * np.log2(stroke.hz / 440) - 100 * (_centre(said) - 69))


@lru_cache(maxsize=1024)
def _stroke(sample: str) -> Stroke:
    from levare.audition import fundamental
    from levare.engine import RATE

    with soundfile.SoundFile(sample) as file:
        rate = file.samplerate
        audio = file.read(round(2 * rate), dtype="float32", always_2d=True).T
    top = np.abs(audio).max(0)
    begin = int(np.argmax(top > 0.1 * top.max()))
    body = audio[:, begin : begin + round(BODY * rate)]
    loud = 10 * np.log10(float((body**2).mean()) + 1e-12)
    wave = audio[:, begin + rate // 12 :][:, : rate // 2].mean(0)
    # It is told in the rate of Levare, whatever the one of the file.
    hz = fundamental(wave) if len(wave) > rate // 8 else None
    return Stroke(begin / rate, loud, hz * rate / RATE if hz else None)
