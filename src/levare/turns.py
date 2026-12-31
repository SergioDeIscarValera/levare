"""Which of its recordings each note is. A player goes round them note by note, so a note taken out
of the first bar gave another recording to all that came after it: nobody tells one from the other,
but whoever asked for one thing got a piece where no bar was the same, and could not know what had
changed. Here each note that was there keeps its own, and only the new ones look for theirs."""

import base64
import json
import re
import zlib
from bisect import bisect_left
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import NamedTuple

import mido

from levare.score import Events
from levare.sfz import kept, placed, sections

NEAR = 0.06  # seconds that a note may be off from where it was, and be the same one
AHEAD = 0.2  # seconds that a player may be asked for a note before it is heard
STEP = 8  # between a turn and the next, in the control that says it
# Controls that mean nothing, the first ones that a file does not name.
SPARE = *range(102, 119), *range(85, 91), *range(20, 32)
_CC = re.compile(r"cc(\d+)")

type Turn = tuple[int, ...]  # of a note, in each wheel that has its key


class Wheel(NamedTuple):
    """The keys that go round the same recordings together: each of them moves it on."""

    low: int
    high: int
    many: int


class Part(NamedTuple):
    """The notes that a player was asked for, in order: when, which key, and in which turn if it
    was not left to the player."""

    at: list[float]
    keys: list[int]
    turns: list[Turn] | None = None

    def packed(self) -> str:
        when = [round(at * 1000) for at in self.at]
        steps = [now - then for then, now in zip([0, *when], when, strict=False)]
        said = json.dumps([steps, self.keys, self.turns], separators=(",", ":"))
        return base64.b85encode(zlib.compress(said.encode(), 9)).decode()


def unpacked(said: str) -> Part:
    steps, keys, turns = json.loads(zlib.decompress(base64.b85decode(said)))
    now, at = 0, []
    for step in steps:
        now += step
        at.append(now / 1000)
    return Part(at, keys, turns and [tuple(one) for one in turns])


@dataclass
class Turns:
    """The turns of a piece, for one that is made from it. `then` says at which second of the old
    one is what now sounds at a second, if it was there."""

    folder: Path
    was: Mapping[str, str] = field(default_factory=dict)
    then: Callable[[float], float | None] = lambda at: at
    now: dict[str, str] = field(default_factory=dict)

    def taken(self, name: str, path: Path, told: Events) -> tuple[Path, Events]:
        """The file and what its player is told, for the notes that were there to be as they were.
        Both as they came when that is what they are to be."""
        if not (struck := [(at, said.note) for at, said in told if said.type == "note_on"]):
            return path, told
        part = Part([at for at, _ in struck], [key for _, key in struck])
        same = part.packed()
        if (old := self.was.get(name)) and old != same:
            text = "\n".join(placed(path)) + "\n"
            wheels = _wheels(text)
            if turns := _given(part, unpacked(old), wheels, self.then):
                part = part._replace(turns=turns)
                same = part.packed()
                path, told = _asked(text, told, turns, wheels, self.folder) or (path, told)
        self.now[name] = same
        return path, told


def _wheels(text: str) -> list[Wheel]:
    found = (
        Wheel(one.low, one.high, one.turns)
        for one in sections(text)
        if one.header == "region" and one.turns and "seq_length" in one.said
    )
    return sorted(set(found))


def _counted(keys: Sequence[int], wheels: Sequence[Wheel]) -> list[Turn]:
    """The turns of a player that is left alone."""
    seen = [0] * len(wheels)
    out = []
    for key in keys:
        here = [i for i, one in enumerate(wheels) if one.low <= key <= one.high]
        out.append(tuple(seen[i] % wheels[i].many for i in here))
        for i in here:
            seen[i] += 1
    return out


def _given(
    now: Part, was: Part, wheels: Sequence[Wheel], then: Callable[[float], float | None]
) -> list[Turn] | None:
    """The turn of each note: its own if it was there, and if it is new one that is neither the
    last nor the next. None when that is what the player would do."""
    before = was.turns or _counted(was.keys, wheels)
    if any(
        len(turn) != sum(one.low <= key <= one.high for one in wheels)
        for key, turn in zip(was.keys, before, strict=True)
    ):
        return None  # it was another instrument
    old = [None if i is None else before[i] for i in _found(now, was, then)]
    own = [[one.low <= key <= one.high for one in wheels] for key in now.keys]
    out: list[list[int]] = [[] for _ in now.keys]
    for wheel, (*_, many) in enumerate(wheels):
        here = [i for i, some in enumerate(own) if some[wheel]]
        place = {i: sum(own[i][:wheel]) for i in here}
        last, follows = -1, None
        known = [(i, turn[place[i]]) for i in here if (turn := old[i]) is not None]
        for i in here:
            if known and known[0][0] == i:
                last = known.pop(0)[1]
            else:
                follows = known[0][1] if known else None
                last = (last + 1) % many
                if last == follows and many > 2:
                    last = (last + 1) % many
            out[i].append(last)
    turns = [tuple(one) for one in out]
    return turns if turns != _counted(now.keys, wheels) else None


def _found(now: Part, was: Part, then: Callable[[float], float | None]) -> list[int | None]:
    """Which of the notes that were there each one is."""
    there: dict[int, list[tuple[float, int]]] = {}
    for i, (at, key) in enumerate(zip(was.at, was.keys, strict=True)):
        there.setdefault(key, []).append((at, i))
    taken = set[int]()

    def one(at: float, key: int) -> int | None:
        some = there.get(key, [])
        # What is asked for before a section belongs to the one where it is heard.
        for ahead in (AHEAD, 0.0) if some else ():
            if (old := then(at + ahead)) is None:
                continue
            first = bisect_left(some, (old - ahead - NEAR, -1))
            near = [
                (abs(when - old + ahead), i)
                for when, i in some[first : first + 4]
                if when <= old - ahead + NEAR and i not in taken
            ]
            if near:
                taken.add(min(near)[1])
                return min(near)[1]
        return None

    return [one(at, key) for at, key in zip(now.at, now.keys, strict=True)]


def _asked(
    text: str, told: Events, turns: Sequence[Turn], wheels: Sequence[Wheel], folder: Path
) -> tuple[Path, Events] | None:
    """The file with a control in place of each wheel, and the score that moves them. None when it
    has more wheels on a key than there are controls that nobody uses."""
    taken = {int(number) for number in _CC.findall(text)}
    taken |= {said.control for _, said in told if said.type == "control_change"}
    spare = [number for number in SPARE if number not in taken]
    controls = dict[Wheel, int]()
    for one in wheels:
        beside = {
            control
            for other, control in controls.items()
            if other.low <= one.high and one.low <= other.high
        }
        if not (free := [number for number in spare if number not in beside]):
            return None
        controls[one] = free[0]
    out = []
    for part in sections(text):
        out.append(f"<{part.header}>{part.body}" if part.header else part.body)
        wheel = Wheel(part.low, part.high, part.turns)
        if part.header == "region" and part.turns and "seq_length" in part.said:
            cc, low = controls[wheel], STEP * (part.turn - 1)
            out.append(f"\nseq_length=1 seq_position=1 locc{cc}={low} hicc{cc}={low + STEP - 1}\n")
    events: Events = []
    where, last = dict.fromkeys(controls.values(), 0), dict[int, Turn]()
    waits = iter(turns)
    for at, said in told:
        if said.type in ("note_on", "note_off"):
            if said.type == "note_on":
                last[said.note] = next(waits)
            here = [one for one in wheels if one.low <= said.note <= one.high]
            for one, turn in zip(here, last.get(said.note, ()), strict=False):
                if where[control := controls[one]] != turn:
                    where[control] = turn
                    value = STEP * turn
                    message = mido.Message("control_change", control=control, value=value)
                    events.append((at, message))
        events.append((at, said))
    return kept("".join(out), folder), events
