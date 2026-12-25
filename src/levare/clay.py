"""A melody with holes in it, and the one who fills them.

You write what you know and leave the rest open. What comes back is not a guess: it is one of all
the lines that obey, drawn as often as people would sing it, or the best of them; with how many
there are, how free each note was, and a second look at every law. When there is none it says so,
and which of the things you asked for cannot live together.
"""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace
from functools import lru_cache
from itertools import pairwise
from types import SimpleNamespace
from typing import Any

import numpy as np

from levare import taste
from levare.errors import LevareError
from levare.lattice import Lattice, Memory
from levare.laws import (
    RELATIONS,
    Canon,
    Echo,
    Frame,
    Law,
    Near,
    Table,
    _seven,
    classes,
    degree,
    undegree,
)
from levare.score import CHORDS, NAMES, STEPS, parted, pitch
from levare.taste import Key

MEMBERS = {"1": (0,), "3": (3, 4, 2, 5), "5": (7, 6, 8), "7": (10, 11, 9)}
CHASERS = 12  # how many lines run side by side when a line chases itself
TRIES = 48  # how many motifs are tried when bars answer each other


class ClashError(LevareError):
    """No line obeys. It says what clashes."""


@dataclass(frozen=True)
class Word:
    name: str
    beats: float
    marks: str
    start: float


@dataclass(frozen=True)
class Asked:
    """All that was asked for, to ask for it again with a change."""

    text: str
    chords: str = ""
    key: str = "C"
    style: str = "folk"
    low: str | int = "G3"
    high: str | int = "E5"
    laws: tuple[Law, ...] = ()
    heat: float = 0.8
    seed: int = 0
    beats: float = 4
    upbeat: float = 0


@dataclass
class Told:
    """What is known of a line that was found."""

    count: float  # the base 2 logarithm of how many there are
    exact: bool  # or if that is only the most there can be
    bits: float  # what its notes cost, for each
    usual: float  # and what those of real tunes cost
    free: list[float]  # how many bits of choice each note had
    height: str  # a digit for each bar, as `laws.Height` takes them
    tension: str  # and as `laws.Tension` does
    gap: float  # bits between this one and the best there could be
    laws: list[str]


class Line(str):
    """The text of a melody, as `Track.line` plays it, that remembers where it came from."""

    asked: Asked
    told: Told
    pitches: tuple[tuple[float, int], ...]  # the beat and the note

    def again(self, text: str | None = None, keep: float = 3.0, **changes: Any) -> "Line":
        """The same, with another chord, law or hole, and as few new notes as that needs. `keep` is
        what each one of them costs, in bits."""
        asked = replace(self.asked, text=text or self.asked.text, **changes)
        laws = [law for law in asked.laws if not isinstance(law, Near)]
        return _solve(replace(asked, laws=(*laws, Near(self.pitches, keep))), 1)[0]

    def others(self, many: int = 5) -> list["Line"]:
        """More lines for the same words, none of them twice."""
        return _solve(replace(self.asked, seed=self.asked.seed + 1), many)

    def bars(self, first: int, last: int) -> str:
        """Some of its bars as text, counted from 1, both ends in."""
        size, out = self.asked.beats, list[str]()
        words = [word for word in self.split() if word != "|"]
        for word, said in zip(_words(self, self.asked.upbeat), words, strict=True):
            place = word.start + 1e-6
            if (first - 1) * size <= place < last * size:
                begins = out and abs((place + size / 2) % size - size / 2) < 1e-3
                out.append(f"| {said}" if begins else said)
        return " ".join(out)

    def why(self) -> str:
        """What is known of it, to read."""
        told, inside = self.told, taste.key(self.asked.key)
        out = [
            f"{'' if told.exact else 'at most '}2^{told.count:.1f} lines obey"
            f" · {told.bits:.1f} bits a note, a real {self.asked.style} tune has {told.usual:.1f}"
            f" · {told.gap:.0f} bits from the likeliest",
            "note    " + " ".join(f"{name(p, inside):>3}" for _, p in self.pitches),
        ]
        if told.free:
            out.append("freedom " + " ".join(f"{bits:3.1f}" for bits in told.free))
        out.append(f"by bar  height {told.height}  tension {told.tension}")
        return "\n".join([*out, *(f"held    {law}" for law in told.laws)])


def mould(
    text: str,
    chords: str = "",
    key: str = "C",
    style: str = "folk",
    low: str | int = "G3",
    high: str | int = "E5",
    laws: Iterable[Law] = (),
    heat: float = 0.8,
    seed: int = 0,
    beats: float = 4,
    upbeat: float = 0,
) -> Line:
    """Fills the holes of a line.

    `_` is any note, `*` one of the chord, `1`, `3`, `5` or `7` that one of it, `E` any E,
    `E4/G4` one of them, `^` one higher than the last, `v` lower, `^^` and `vv` by a leap, `=` the
    same. Notes, rests, lengths and marks are as in `Track.line`. The heat is how far from the
    usual it may go: 0 takes the likeliest line."""
    asked = Asked(text, chords, key, style, low, high, tuple(laws), heat, seed, beats, upbeat)
    return _solve(asked, 1)[0]


def fit(line: str, chords: str, key: str = "C", keep: float = 3.0, **more: Any) -> Line:
    """Any line over other chords, with its rhythm and as few new notes as that needs. The rest is
    as in `mould`."""
    beats, upbeat = more.get("beats", 4), more.get("upbeat", 0)
    sung = [word for word in _words(line, upbeat) if word.name != "-"]
    notes = [max(pitch(each) for each in word.name.split("+")) for word in sung]
    holes = " ".join(
        word if word == "|" or word[0] == "-" else "_" + "".join(word.partition(":")[1:])
        for word in line.replace("|", " | ").split()
    )
    near = Near(tuple((word.start, note) for word, note in zip(sung, notes, strict=True)), keep)
    more = {"low": min(notes) - 2, "high": max(notes) + 2, "beats": beats} | more
    return mould(holes, chords, key, laws=(*more.pop("laws", ()), near), **more)


def moved(line: str, key: str, steps: int = 0, later: float = 0) -> str:
    """A line so many steps of the key higher, note by note, and some beats later: a second voice in
    thirds, or the answer of a canon."""
    inside, said = taste.key(key), [f"-:{later:g}"] if later else []
    for word in line.replace("|", " | ").split():
        what, colon, rest = word.partition(":")
        if word != "|" and what != "-":
            up = []
            for each in what.split("+"):
                place = degree(inside, pitch(each))
                bent = 0 if place is not None else 1  # what is out of the key goes a step beside
                place = degree(inside, pitch(each) - bent) if place is None else place
                up.append(name(undegree(inside, (place or 0) + steps) + bent, inside))
            what = "+".join(up)
        said.append(f"{what}{colon}{rest}")
    return " ".join(said)


def name(note: int, inside: Key | None = None) -> str:
    """A note as it is written in a key: the third of E major is G# and never Ab."""
    letter = letters(inside)[note % 12] if inside else NAMES[note % 12]
    bent = letter.count("#") - letter[1:].count("b")
    return f"{letter}{(note - bent) // 12 - 1}"


@lru_cache(maxsize=32)
def letters(inside: Key) -> list[str]:
    """How the twelve notes are written in a key: a letter for each step of a scale of seven, and
    what is out of it with marks of the same kind."""
    scale, said = _seven(inside), {}
    if len(scale) == 7:
        order = "CDEFGAB" * 2
        for step, letter in zip(scale, order[order.index(inside.letter[0]) :], strict=False):
            note = (inside.tonic + step) % 12
            bent = (note - STEPS[letter.lower()] + 6) % 12 - 6
            said[note] = letter + "#" * bent + "b" * -bent
    marks = "".join(said.values())
    other = {"Eb": "D#"} if "#" in marks else {"C#": "Db", "F#": "Gb", "G#": "Ab"}
    names = [other.get(each, each) if marks.strip("CDEFGAB") else each for each in NAMES]
    out = [said.get(note, names[note]) for note in range(12)]
    # The note that leads home is a letter under it, also where the scale does not have it.
    lead, under = (inside.tonic - 1) % 12, "CDEFGAB"["CDEFGAB".index(inside.letter[0]) - 1]
    if len(scale) == 7 and lead not in said:
        bent = (lead - STEPS[under.lower()] + 6) % 12 - 6
        out[lead] = under + "#" * bent + "b" * -bent
    return out


def changes(chords: str, beats: float = 4) -> list[tuple[float, str]]:
    """'Em | Am D7 | G:3 B7:1 | %' as (first beat, chord): those of a bar share it out evenly."""
    out: list[tuple[float, str]] = []
    said: list[str] = []
    for index, bar in enumerate(b for b in chords.split("|") if b.strip()):
        said = said if bar.strip() == "%" else bar.split()
        at = index * beats
        for word in said:
            chord, _, long = word.partition(":")
            out.append((at, chord))
            at += float(long) if long else beats / len(said)
    return out


def root(chord: str) -> tuple[int, str]:
    name, kind = parted(chord)
    return classes(name), kind


def _words(text: str, upbeat: float) -> list[Word]:
    out, at = [], -upbeat
    for said in text.replace("|", " ").split():
        what, _, rest = said.partition(":")
        beats = float(rest.rstrip("!?~") or 1)
        out.append(Word(what, beats, rest.lstrip("0123456789."), at))
        at += beats
    return out


def _frame(asked: Asked) -> Frame:
    """When the notes fall and over what, with every note of the range open."""
    inside = taste.key(asked.key)
    sung = [word for word in _words(asked.text, asked.upbeat) if word.name != "-"]
    if not sung:
        raise ValueError("a line needs a note")
    moves = [(at, root(chord)) for at, chord in changes(asked.chords, asked.beats)]
    whole = asked.beats * len([bar for bar in asked.chords.split("|") if bar.strip()])
    under = []
    for word in sung:
        at = word.start % whole if whole else 0
        under.append(next((c for when, c in reversed(moves) if when <= at + 1e-6), None))
    notes = np.arange(pitch(asked.low), pitch(asked.high) + 1)
    return Frame(
        inside, asked.beats, [w.start for w in sung], [w.beats for w in sung], under,
        [_open(word.name, notes) for word in sung],
    )  # fmt: skip


def _open(said: str, notes: Table) -> Table:
    """Which notes a word leaves open, before anybody looks at the chord or at the last one."""
    if said in ("_", "*") or said in RELATIONS or said in MEMBERS:
        return notes
    if "+" in said:
        return np.array([max(pitch(each) for each in said.split("+"))])
    found: set[int] = set()
    for each in said.split("/"):
        if each[-1:].isdigit():
            found.add(pitch(each))
        elif each[:1].lower() in STEPS and not each[1:].strip("#b"):
            found |= {int(note) for note in notes if note % 12 == classes(each)}
        else:
            raise ValueError(f"not a note nor a hole: {said!r}")
    if not found:
        raise ClashError(f"{said} is not between {name(int(notes[0]))} and {name(int(notes[-1]))}")
    return np.array(sorted(found))


@dataclass(frozen=True)
class Written(Law):
    """The word itself, when it speaks of the chord or of the note before."""

    note: int
    said: str

    def _of_chord(self, frame: Frame) -> set[int]:
        if self.said == "*":
            return frame.tones(self.note)
        root_, kind = frame.chords[self.note] or (0, "")
        steps = [step for step in MEMBERS[self.said] if step in CHORDS[kind]][:1]
        return {(root_ + step) % 12 for step in steps} if frame.chords[self.note] else set()

    def bind(self, frame: Frame) -> None:
        if self.said == "*" or self.said in MEMBERS:
            good = list(self._of_chord(frame))
            frame.forbid(self.note, ~np.isin(frame.choices[self.note] % 12, good))
        elif self.said in RELATIONS and self.note:
            last = frame.choices[self.note - 1][:, None]
            frame.forbid(self.note, ~RELATIONS[self.said](last, frame.choices[self.note]))

    def kept(self, frame: Frame, notes: Sequence[int]) -> bool:
        note = notes[self.note]
        if self.said == "*" or self.said in MEMBERS:
            return note % 12 in self._of_chord(frame)
        up = note - notes[self.note - 1] if self.note else 0
        return not self.note or {
            "^": up > 0, "v": up < 0, "^^": up > 2, "vv": up < -2, "=": up == 0
        }.get(self.said, True)  # fmt: skip

    def __repr__(self) -> str:
        return f"note {self.note + 1}, {self.said!r}"


# What people would sing, as tables.


def _taste(frame: Frame, style: str, low: int, high: int) -> None:
    """The cost of each note after the two before it: a true chance over the whole range."""
    notes = np.arange(low, high + 1)
    weights = _bent(style, frame.key)
    for i in range(len(frame)):
        size = [len(notes)] * min(i, 2)
        under = frame.roles(i)
        where = SimpleNamespace(
            roles=under,
            tonic=frame.key.tonic,
            minor=frame.key.minor,
            strength=taste.strength(frame.starts[i], frame.beats),
            long=int(frame.longs[i] >= 1),
        )
        cells = taste.alone(where, notes, (low + high) // 2)
        if i == len(frame) - 1:
            cells |= taste.closing(where, notes)
        if style == "walk" and frame.chords[i]:
            cells |= taste.walking(_under(frame, i), notes)
        total = np.zeros((*size, len(notes)))
        for what, cell in cells.items():
            total = total + weights[what][cell]
        if i:
            last = notes[:, None]
            before = frame.roles(i - 1)[last % 12]
            for what, cell in taste.after(where, last, before, notes).items():
                total = total + weights[what][cell]
        if i > 1:
            for what, cell in taste.turning(notes[:, None, None], notes[:, None], notes).items():
                total = total + weights[what][cell]
        top = total.max(-1, keepdims=True)
        bits = (np.log(np.exp(total - top).sum(-1, keepdims=True)) + top - total) / np.log(2)
        for axis, choice in enumerate(frame.choices[i - len(size) : i + 1]):
            bits = bits.take(np.clip(choice - low, 0, len(notes) - 1), axis)
        (frame.cost, frame.pair, frame.triple)[len(size)](i, bits)


def _under(frame: Frame, note: int) -> SimpleNamespace:
    """The chord of a moment as a bass sees it: how long it has been there, and what comes. After
    the last one comes the first, as in a chorus that goes round."""
    here, many = frame.chords[note], len(frame)
    first = next((i + 1 for i in range(note, -1, -1) if frame.chords[i] != here), 0)
    then = next((i for i in range(note, many) if frame.chords[i] != here), many)
    end = frame.starts[then] if then < many else frame.starts[-1] + frame.longs[-1]
    left = int(np.ceil(end - frame.starts[note] - 0.01)) - 1
    comes = frame.chords[then % many]
    if not here or not comes or comes == here or left > 2:
        left, comes = -1, comes or (0, "")
    root_, kind = here or (0, "")
    since = int(frame.starts[note] - frame.starts[first] + 0.01)
    return SimpleNamespace(
        since=since, third=taste.third(kind), root=root_, left=left, then=comes[0]
    )


@lru_cache(maxsize=32)
def _bent(style: str, inside: Key) -> dict[str, Table]:
    """The weights, for a scale that nobody taught: a step that is bent keeps the taste of the one
    it was, and what is out of this scale is as strange as what was out of the other."""
    known = dict(taste.weights(style))
    usual = taste.SCALES[("major", "minor")[inside.minor]]
    for table in ("degree", "close"):
        learnt = known[table][inside.minor]
        strange = np.mean([learnt[step] for step in range(12) if step not in usual])
        bent = np.minimum(learnt, strange)
        for step in inside.scale:
            bent[step] = learnt[
                min(usual, key=[abs(near - step) for near in range(12)].__getitem__)
            ]
        known[table] = np.stack([bent, bent])
    return known


# The solver.


def _solve(asked: Asked, many: int) -> list[Line]:
    laws = _all(asked)
    frame, chain = _bound(asked, laws)
    echoes = [law for law in laws if isinstance(law, Echo)]
    canons = [law for law in laws if isinstance(law, Canon)]
    if echoes and canons:
        raise ValueError("a line that chases itself cannot answer itself as well: Canon or Echo")
    if canons:
        found, count, best = _chased(asked, laws, canons, many)
    elif not echoes:
        found, count, best = _drawn(chain, asked, many)
    else:
        found, count, best = _answered(frame, chain, echoes, asked, many)
    if not found:
        raise ClashError(_clash(asked, laws))
    free = [] if echoes or canons else [_entropy(odds) for odds in chain.odds()]
    out = []
    for path in found[:many]:
        notes = [int(choice[x]) for choice, x in zip(frame.choices, path, strict=True)]
        broken = [str(law) for law in laws if not law.kept(frame, notes)]
        if broken:  # The solver and the plain reading do not agree: never a melody.
            raise AssertionError(f"{notes} breaks {broken}")
        out.append(_line(asked, frame, notes))
        cost = chain.cost(path)
        sung = _bound(replace(asked, laws=()), [], frame.choices)[1].cost(path) / len(path)
        out[-1].told = Told(
            count, not echoes and not canons, sung, taste.USUAL[asked.style], free,
            *_strips(asked, frame, notes), max(0.0, cost - best),
            [str(law) for law in laws if not law.soft and not isinstance(law, Written)],
        )  # fmt: skip
    return out


def _strips(asked: Asked, frame: Frame, notes: list[int]) -> tuple[str, str]:
    low, high = pitch(asked.low), pitch(asked.high)
    rows: tuple[list[list[float]], ...] = tuple([[] for _ in range(frame.bars() + 1)] for _ in "ht")
    for i, note in enumerate(notes):
        rows[0][frame.bar(i)].append(min(9, max(0, 9 * (note - low) / (high - low))))
        rows[1][frame.bar(i)].append(float(frame.unrest(i, np.array(note))))
    said = ["".join(f"{np.mean(bar):.0f}" if bar else "-" for bar in row[1:]) for row in rows]
    return said[0], said[1]


def _all(asked: Asked) -> list[Law]:
    sung = [word.name for word in _words(asked.text, asked.upbeat) if word.name != "-"]
    spoken = [
        Written(i, said) for i, said in enumerate(sung) if said in ("*", *RELATIONS, *MEMBERS)
    ]
    return [*spoken, *asked.laws]


def _bound(
    asked: Asked, laws: Sequence[Law], choices: list[Table] | None = None
) -> tuple[Frame, Lattice]:
    frame = _frame(asked)
    if choices is not None:
        frame = replace(frame, choices=choices)
    low, high = pitch(asked.low), pitch(asked.high)
    said = [int(note) for choice in frame.choices for note in (choice.min(), choice.max())]
    _taste(frame, asked.style, min(low, *said), max(high, *said))
    for law in laws:
        law.bind(frame)
    chain = frame.lattice()
    # What one note may not be on its own is out before anybody looks at two of them.
    left = [np.flatnonzero(np.isfinite(cost)) for cost in chain.alone]
    if all(len(some) for some in left):
        frame.choices = [c[some] for c, some in zip(frame.choices, left, strict=True)]
        chain = _cut(chain, left)
    return frame, chain


def _drawn(chain: Lattice, asked: Asked, many: int) -> tuple[list[list[int]], float, float]:
    path, best = chain.best()
    if not np.isfinite(best):
        return [], -np.inf, best
    if asked.heat <= 0:
        return [path], chain.count(), best
    paths = chain.draw(asked.heat, many * (3 if many > 1 else 1), asked.seed)
    return [list(p) for p in dict.fromkeys(map(tuple, paths))], chain.count(), best


def _answered(
    frame: Frame, chain: Lattice, echoes: list[Echo], asked: Asked, many: int
) -> tuple[list[list[int]], float, float]:
    """Bars that answer others tie notes that are far apart, and no chain can hold that. So each
    note that answers is folded over the one it answers, and pays there; what joins the folds is
    left out, which can only make things cheaper. Motifs drawn from that are tried one by one with
    everything else solved around them, exactly."""
    ties = _ties(frame, echoes)
    folded = _fold(chain, ties)
    bound = folded.best()[1]
    if not np.isfinite(bound):
        return [], -np.inf, bound
    heat = max(asked.heat, 0.3)
    roots = {root for t, (root, _) in enumerate(ties) if root != t}
    tried: dict[tuple[int, ...], None] = {}
    for path in folded.draw(heat, TRIES * 4, asked.seed):
        tried.setdefault(tuple(path[r] for r in sorted(roots)))
        if len(tried) == TRIES:
            break
    done = []
    for index, motif in enumerate(tried):
        said = dict(zip(sorted(roots), motif, strict=True))
        held: list[int | None] = []
        for root_, image in ties:
            held.append(int(image[said[root_]]) if root_ in said else None)
        rest = _held(chain, held)
        if asked.heat <= 0:
            path, _ = rest.best()
            paths = [path] if len(path) == len(chain) else []
            weight = 0.0
        else:
            weight = rest.sums(asked.heat)[1]
            paths = rest.draw(asked.heat, 1, asked.seed + index)
        for path in paths:
            full = [x if h is None else h for x, h in zip(path, held, strict=True)]
            done.append((-weight if asked.heat > 0 else chain.cost(full), full))
    if asked.heat > 0 and done:
        # Each motif is worth all that can be done around it: that is how often it should win.
        dice = np.random.default_rng(asked.seed)
        done = [(cost - float(dice.gumbel()) / np.log(2), path) for cost, path in done]
    done.sort(key=lambda pair: pair[0])
    return [path for _, path in done], folded.count(), bound


def _chased(
    asked: Asked, laws: list[Law], canons: list[Canon], many: int
) -> tuple[list[list[int]], float, float]:
    """A line that has to go with itself some beats later. What it has sung is the other voice of
    what it has still to sing, so it is found a stretch at a time: each stretch knows all that is to
    come but for the chase, and the ones that leave most ways on are the ones that go on."""
    frame, chain = _bound(asked, laws)
    count, bound = chain.count(), chain.best()[1]
    if not np.isfinite(bound):
        return [], count, bound
    for wide in (1, 2, 4):  # a chase that fails is worth another with more lines side by side
        found = _chase(frame, chain, canons, asked, wide * max(CHASERS, many), wide)
        if found:
            break
    return found, count, bound


def _chase(
    frame: Frame, chain: Lattice, canons: list[Canon], asked: Asked, many: int, turn: int
) -> list[list[int]]:
    dice = np.random.default_rng((asked.seed, turn))
    heat, size = max(asked.heat, 0.3), min(canon.later for canon in canons)
    stretches = [int((start - frame.starts[0]) // size) for start in frame.starts]
    whole: list[tuple[int, ...]] = [()] * many
    for stretch in range(stretches[-1] + 1):
        upto = sum(s <= stretch for s in stretches)
        ways: list[tuple[float, tuple[int, ...]]] = []
        for start in dict.fromkeys(whole):
            sung = [int(frame.choices[i][x]) for i, x in enumerate(start)]
            beside = replace(frame, memory=None)
            for canon in canons:
                canon.company(frame, sung).bind(beside)
            now = Lattice(
                [a + b for a, b in zip(chain.alone, beside.alone, strict=True)],
                [_both(a, b) for a, b in zip(chain.pairs, beside.pairs, strict=True)],
                chain.triples,
                chain.memory,
            )
            rest = _held(now, [*start, *([None] * (len(chain) - len(start)))])
            weight = rest.sums(heat)[1]
            for path in rest.draw(heat, CHASERS, int(dice.integers(2**31))):
                full = (*start, *path[len(start) : upto])
                ways.append((weight + float(dice.gumbel()) / np.log(2), full))
        ways.sort(reverse=True)
        whole = [path for _, path in ways][:many]
    return [list(path) for path in dict.fromkeys(whole)]


def _both(one: Table | None, two: Table | None) -> Table | None:
    return two if one is None else one if two is None else one + two


def _ties(frame: Frame, echoes: list[Echo]) -> list[tuple[int, Table]]:
    """For each note, the one it hangs from, and which of its own choices each of those means."""
    ties: list[tuple[int, Table]] = [
        (t, np.arange(len(choice))) for t, choice in enumerate(frame.choices)
    ]
    for echo in sorted(echoes, key=lambda e: e.bar):
        pairs = echo.pairs(frame)
        mirror = min(its for _, its in pairs)
        if echo.upside_down and len(frame.choices[mirror]) > 1:
            raise ValueError(f"{echo}: write the first note of bar {echo.of}, it is the mirror")
        first = int(frame.choices[mirror][0])
        for mine, its in pairs:
            root_, image = ties[its]
            place = {int(note): x for x, note in enumerate(frame.choices[mine])}
            onto = []
            for x in image:
                said = echo.image(frame, int(frame.choices[its][x]), first) if x >= 0 else None
                onto.append(-1 if said is None else place.get(said, -1))
            ties[mine] = (root_, np.array(onto))
    return ties


def _fold(chain: Lattice, ties: list[tuple[int, Table]]) -> Lattice:
    alone = [np.zeros(len(costs)) for costs in chain.alone]
    pairs: list[Table | None] = [None] * len(chain)
    triples: list[Table | None] = [None] * len(chain)

    def seen(table: Table, *steps: int) -> Table:
        for axis, t in enumerate(steps):
            image = ties[t][1]
            shape = [1] * table.ndim
            shape[axis] = len(image)
            table = np.where(
                (image < 0).reshape(shape), np.inf, table.take(np.maximum(image, 0), axis)
            )
        return table

    for t in range(len(chain)):
        root_ = ties[t][0]
        alone[root_] = alone[root_] + seen(chain.alone[t], t)
        for back, whole, onto in ((1, chain.pairs[t], pairs), (2, chain.triples[t], triples)):
            if whole is None:
                continue
            steps = tuple(range(t - back, t + 1))
            roots = [ties[s][0] for s in steps]
            if {b - a for a, b in pairwise(roots)} not in ({1}, {-1}):
                continue
            table = seen(whole, *steps)
            if roots[0] > roots[-1]:
                table = table.transpose()
            top = max(roots)
            old = onto[top]
            onto[top] = table if old is None else old + table
    # The notes that hang from others have said all they had to say.
    for t, (root_, _) in enumerate(ties):
        if root_ != t:
            alone[t] = np.where(np.arange(len(alone[t])) == 0, 0.0, np.inf)
    return Lattice(alone, pairs, triples)


def _held(chain: Lattice, held: list[int | None]) -> Lattice:
    """The same chain with some notes already chosen."""
    whole = [np.arange(len(costs)) for costs in chain.alone]
    return _cut(chain, [w if x is None else w[[x]] for w, x in zip(whole, held, strict=True)])


def _cut(chain: Lattice, left: list[Table]) -> Lattice:
    """The same chain with only some choices left in each step."""

    def cut(table: Table | None, *steps: int) -> Table | None:
        for axis, t in enumerate(steps):
            place = axis - len(steps)
            if table is not None and len(left[t]) < table.shape[place] > 1:
                table = table.take(left[t], place)
        return table

    count = range(len(chain))
    memory = chain.memory
    assert memory
    steps = [
        np.asarray(cut(step, t - 1, t) if t else cut(step, t))
        for t, step in enumerate(memory.steps)
    ]
    return Lattice(
        [np.asarray(cut(chain.alone[t], t)) for t in count],
        [cut(chain.pairs[t], t - 1, t) if t else None for t in count],
        [cut(chain.triples[t], t - 2, t - 1, t) if t > 1 else None for t in count],
        Memory(memory.states, steps, memory.ends, memory.start),
    )


def _entropy(odds: Table) -> float:
    some = odds[odds > 0]
    return float(-(some * np.log2(some)).sum()) + 0.0


def _line(asked: Asked, frame: Frame, notes: list[int]) -> Line:
    left = iter(notes)
    said = []
    for word in asked.text.replace("|", " | ").split():
        what, colon, rest = word.partition(":")
        if word == "|" or what == "-":
            said.append(word)
        else:
            note = next(left)
            said.append(f"{what if '+' in what else name(note, frame.key)}{colon}{rest}")
    line = Line(" ".join(said))
    line.asked = asked
    line.pitches = tuple(zip(frame.starts, notes, strict=True))
    return line


def _clash(asked: Asked, laws: list[Law]) -> str:
    """The fewest things that cannot live together: without any one of them, there is a way."""

    def lives(some: Sequence[Law], choices: list[Table]) -> bool:
        frame, chain = _bound(asked, some, choices)
        echoes = [law for law in some if isinstance(law, Echo)]
        if not np.isfinite(chain.count()):
            return False
        return not echoes or bool(np.isfinite(_fold(chain, _ties(frame, echoes)).count()))

    frame = _frame(asked)
    choices = list(frame.choices)
    kept = [law for law in laws if not law.soft]
    if lives(kept, choices):
        return (
            "no line found that keeps all of it, and no proof that there is none: give more room to"
            " the bars that answer each other, chords that share notes, or another seed"
        )
    for law in list(kept):
        without = [other for other in kept if other is not law]
        if not lives(without, choices):
            kept = without
    whole = np.arange(pitch(asked.low), pitch(asked.high) + 1)
    said = [word for word in _words(asked.text, asked.upbeat) if word.name != "-"]
    fixed = []
    for i, choice in enumerate(choices):
        if len(choice) < len(whole):
            opened = [*choices[:i], whole, *choices[i + 1 :]]
            if lives(kept, opened):
                fixed.append(f"note {i + 1}, {said[i].name!r}, in bar {frame.bar(i)}")
            else:
                choices = opened
    return "no line can obey all of it. These cannot live together: " + "; ".join(
        [*map(str, kept), *fixed]
    )
