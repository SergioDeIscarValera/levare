"""Hears a recording and writes down what is in it: the beat, the key, the chords, the tune, the
form. All of it is one idea, taken from the solver: guesses at each moment, what usually follows
what, and the one path through them all that costs least.

What a beat, a chord or a tune looks like was not written by hand: `tools/learn/hearing.py` learnt
it from recordings of pieces whose score is known, as a few hundred weights. It is an estimate, and
it says so: `evals/heard_is_written.py` measures how good it is on pieces it never learnt from.

Whoever sings covers the notes that are asked for, so before anything else the recording is taken
`apart`, and each thing is looked for where it is: the chords under the voice and the drums, the
tune under the voice, and who plays (`cast`) in what is neither of them nor a bass.
"""

import itertools
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from functools import lru_cache
from pathlib import Path
from typing import Any, NamedTuple

import numpy as np
import scipy

from levare import apart, cast, character, feel, taste
from levare.aside import alone, tasks
from levare.clay import letters
from levare.clay import name as written
from levare.dsp import Audio, power
from levare.engine import RATE
from levare.errors import LevareError
from levare.feel import FITS
from levare.files import taped
from levare.lattice import Lattice
from levare.loops import Look, Loop
from levare.loudness import moved, moves
from levare.notes import Played
from levare.notes import listening as noted
from levare.score import CHORDS, Note, Song, chord, ranged, spelled
from levare.tape import flowing
from levare.taste import KINDS, Key
from levare.tones import (
    FRAMES,
    HIGH,
    LONG,
    LOW,
    SHORT,
    SLOW,
    between,
    explained,
    folded,
    gathered,
    onsets,
    pitches,
    slowed,
)  # fmt: skip

type Table = Any

DATA = Path(__file__).parent / "data" / "hearing.npz"
STEPS = 48  # tempos in an octave, from one to its double
SPEEDS = 47.5 * 2 ** (np.arange(2 * STEPS + 1) / STEPS)  # beats in a minute
SPANS = (1 / 4, 1 / 3, 1 / 2, 2 / 3, 1, 3 / 2, 2, 3, 4, 6, 8)  # beats after which it comes back
LOOK = 12  # seconds of each look at the tempo
METERS = ((4, 0), (4, 1), (4, 2), (4, 3), (3, 0), (3, 1), (3, 2))  # beats in a bar, the first one
HEARD = ("", "m", "7", "maj7", "m7", "m7b5", "dim", "sus4")  # the chords that can be told apart
CHOICES = [(root, kind) for root in range(12) for kind in HEARD]
SUNG = np.arange(52, 89)  # the pitches that a tune is looked for in
NEAR = 0.06  # octaves of tempo: what somebody taps and what it is
DEEP = 52 - LOW  # the pitches where a bass is looked for, E3 the last
TOLD = 1.5  # beats of tune in a bar: with less, nobody can say if it is followed
SHORTEST = 6  # seconds that there have to be
FAST = 125  # beats in a minute, from where a loop may be felt at half the tempo
JUMP = 0.06  # octaves of tempo from a second to the next: more is another tempo and no drift
BACK = 3  # jumps, from where it goes and comes back and does not only change once
LOST = (0.5, 2.0)  # of its odds in each second, that one tempo may leave where there are jumps
CLICK = 0.04  # seconds that a beat may be from where a machine has it
MACHINE = 0.75  # of the beats that have to be there, for it to be one
UNEVEN = 0.03  # of a beat: with more from one to the next, somebody slows down
EARLY = 0.06  # seconds before a recording begins where its first beat may be
HUSH = 0.02  # of its loudest: from here on a recording sounds
SAME = 0.08  # seconds that make no difference between a bar and what begins it
# What it says for a bar that it begins with the first sound. Most pieces begin on the one: half of
# that, for the ones that do not and for what was cut out of the middle of another.
AT_ONCE = 1.5
DOUBT = 0.05  # the chance from which another way to count is worth a word
FAR = 0.15  # how much two sections part for each step that their sounds are apart
TOLD_APART = 3.0  # dB in each digit of how loud a part is
SILENT = 27.0  # dB under the loudest bar, from where a part is as good as not there
LISTENED = 4.0  # seconds, at least, that it takes to know who plays
VOICED = 50  # moments, sixteen seconds in all, that tell whether somebody sings or raps
NAMED = 0.3  # the chance from which an instrument is worth a word
LATE = 0.04  # seconds before a quarter of a beat where what begins is on it
TOGETHER = 0.035  # seconds between two notes that begin at once
LEAPS = (0, 1, 2, 3, 4, 5, 7, 9, 12)  # semitones: from here on, another weight


class Count(NamedTuple):
    """One way to count a recording."""

    chance: float
    bpm: float
    meter: int
    one: float  # the second where its first bar begins


@dataclass
class Heard:
    seconds: float
    beats: Table  # when each one falls, in seconds
    meter: int  # beats in a bar
    first: int  # which beat is the first one of a bar
    half: float  # where the second half of a beat begins: 0.5 when nothing swings
    key: Key
    cents: float  # how sharp it is tuned
    chords: list[tuple[int, str]]  # the beat where each one begins, from the first bar
    tune: list[tuple[float, float, int]]  # beat, length and pitch, from the first bar
    sections: list[tuple[str, int]]  # a letter and its first bar, from 1
    rows: dict[str, list[int]]  # a digit for each bar, as in `feel`
    sure: float = 1.0  # how likely it is that the beats and the bars are these
    others: tuple["Count", ...] = ()  # what else they could be, the likeliest first
    under: tuple[float, ...] = ()  # LU of each section under the loudest: an `arc` for a desk
    loops: tuple[Loop | None, ...] = ()  # the beat that each section goes round, if it does
    voice: str = ""  # what whoever is in front does: sings or raps
    # The chance that each instrument plays, bar by bar: of the ones that are named in some.
    players: dict[str, list[float]] = field(default_factory=dict)
    whole: bool = True  # it was heard as it is, and nobody took it apart
    asked: bool = False  # who plays was asked of somebody who knows
    like: Table | None = None  # what it is like, as `character` says it
    likes: Table | None = None  # what each section is like
    moves: float = 0.0  # dB from its quiet moments to its loud ones, without whoever sings

    @property
    def bpm(self) -> float:
        far = min(16, len(self.beats) - 1)  # one beat alone is known to a hundredth of a second
        return float(60 * far / np.median(self.beats[far:] - self.beats[:-far]))

    @property
    def bars(self) -> int:
        return max(1, (len(self.beats) - self.first) // self.meter)

    def harmony(self, first: int, last: int) -> str:
        """The chords of some bars, counted from 1, both ends in, as `mould` and `voices` read
        them."""
        each = np.empty(self.bars * self.meter, object)
        for beat, name in self.chords:
            each[beat:] = name
        bars = range((first - 1) * self.meter, last * self.meter, self.meter)
        return " | ".join(shared(list(each[at : at + self.meter])) for at in bars)

    def melody(self, first: int, last: int) -> str:
        """The tune of some bars as `Track.line` and `mould` read it. What goes over a bar line is
        tied."""
        begin, end = (first - 1) * self.meter, last * self.meter
        cuts = [(at, at + long, pitch) for at, long, pitch in self.tune]
        out, now = [], float(begin)

        def put(until: float, name: str) -> None:
            nonlocal now
            while now < until:
                if now > begin and now % self.meter == 0:
                    out.append("|")
                stop = min(until, now - now % self.meter + self.meter)
                tied = "~" if stop < until and name != "-" else ""
                out.append(f"{name}:{stop - now:g}".replace(":0.", ":.") + tied)
                now = stop

        names = letters(self.key)
        for at, stop, pitch in cuts:
            if stop > begin and at < end:
                put(max(at, begin), "-")
                put(min(stop, end), f"{names[pitch % 12]}{octave(names[pitch % 12], pitch)}")
        put(end, "-")
        return " ".join(out)

    def plays(self, first: int, last: int) -> str:
        """Who plays in some bars, the surest first, and in which of them if not in all."""
        out = []
        for name, chances in self.players.items():
            some = chances[first - 1 : last]
            bars = [first + i for i, chance in enumerate(some) if chance >= NAMED]
            if bars:
                where = "" if len(bars) == len(some) else f" in {ranged(bars)}"
                out.append((-max(some), f"{name} {max(some):.0%}{where}"))
        return ", ".join(said for _, said in sorted(out)) or "nobody that it can name"

    def _how(self) -> str:
        if self.whole:
            said = "Heard whole: a voice covers what plays under it."
            # Whoever installed it before there were ears reads it here.
            lacks = not (apart.ready() and cast.ready())
            return f"{said} What does both is not here: {apart.BRING}." if lacks else said
        bars = [i + 1 for i, digit in enumerate(self.rows["voice"]) if digit > 3]
        if not bars:
            return "Taken apart to be heard. Nobody sings."
        where = "" if len(bars) == self.bars else f" in bars {ranged(bars)}"
        return f"Taken apart to be heard. Somebody {self.voice}{where}: the rest is without them."

    def strip(self, *names: str) -> str:
        """A digit for each bar, under the section where it is, of some rows or of all."""
        marks = [(letter, (bar - 1) * float(self.meter)) for letter, bar in self.sections]
        shape = Song("", self.bpm, beats_per_bar=self.meter, sections=marks)
        return feel.told(shape, {n: r for n, r in self.rows.items() if not names or n in names})

    def told(self) -> str:
        """All of it, to read."""
        slow = self.bpm > FAST and any(self.loops)
        minutes, seconds = divmod(round(self.seconds), 60)
        concert = 440 * 2 ** (self.cents / 1200)
        tuned = "" if abs(self.cents) < 8 else f", tuned to A = {concert:.0f} Hz"
        swings = f", swing {self.half / (1 - self.half):.1f}" if self.half > 0.54 else ""
        out = [
            f"{minutes}:{seconds:02d}, {self.bpm:.1f} bpm, {self.meter}/4, {self.key.letter} "
            f"{self.key.name}{swings}{tuned}. Bar 1 begins at {self.beats[self.first]:.2f} s.",
            *([f"{self.sure:.0%} sure of the beat and the bars. Or else:"] if self.others else []),
            *(
                f"  {o.chance:3.0%}  {o.bpm:.0f} bpm, {o.meter}/4, bar 1 at {o.one:.2f} s: "
                f"--bpm {o.bpm:.0f} --one {o.one:.2f}"
                for o in self.others
            ),
            *([f"If it is felt slow, half of it: --bpm {self.bpm / 2:.0f}"] if slow else []),
            self._how(),
            "",
            *(
                character.told(self.like)
                if self.like is not None
                else [f"What tells its character is not here: {apart.BRING}."]
            ),
            f"  moves   {self.moves:.1f} dB from its quiet moments to its loud ones, more than"
            f" {moved(self.moves):.0f} of a hundred songs",
            "",
            self.strip(),
        ]
        ends = [bar - 1 for _, bar in self.sections[1:]] + [self.bars]
        for i, ((letter, first), last) in enumerate(zip(self.sections, ends, strict=True)):
            under = f", {-self.under[i]:.0f} LU" if self.under else ""
            out += [
                "",
                f"{letter}, bars {first} to {last}{under}".replace("-0 LU", "0 LU"),
                *([f"  like    {character.most(self.likes[i])}"] if self.likes is not None else []),
                *([f"  plays   {self.plays(first, last)}"] if self.asked else []),
                f"  chords  {self.harmony(first, last)}",
            ]
            out.append(f"  tune    {self.melody(first, last)}")
            if self.loops and (loop := self.loops[i]) and loop not in self.loops[:i]:
                out += loop.told(self.meter)
        return "\n".join(out)


def shared(names: list[str]) -> str:
    """The chords of a bar, one for each beat, as few as say the same: they share it evenly."""
    many = len(names)
    sizes = [size for size in range(many, 0, -1) if many % size == 0]
    same = (s for s in sizes if all(names[i] == names[i - i % s] for i in range(many)))
    return " ".join(names[:: next(same)])


def octave(name: str, pitch: int) -> int:
    """The number that goes after a letter: B#3 is the C over it, and Cb4 the B under it."""
    return (pitch - name.count("#") + name[1:].count("b")) // 12 - 1


@dataclass
class Sound:
    """A recording that is about to be listened to, with the parts that it was taken in, if it was,
    and what whoever is in front does."""

    audio: Audio
    parts: Audio | None = None
    voice: str = ""

    def __post_init__(self) -> None:
        self._mixed: dict[tuple[str, ...], Audio] = {}
        # What was taken for a voice, and is none, goes back.
        self.kept = ("rest",) if self.voice else ("rest", "voice")

    def only(self, *names: str) -> Audio:
        """Some of the parts together, or all of it if nobody took it apart."""
        if self.parts is None:
            return self.audio
        if names not in self._mixed:
            self._mixed[names] = apart.only(self.parts, *names)
        return self._mixed[names]

    def alone(self) -> Audio:
        """The rest, that is neither the drums, nor the bass nor whoever sings."""
        return self.only(*self.kept)

    def band(self) -> Audio:
        return self.only("drums", "bass", *self.kept)

    def bare(self) -> Audio:
        """All of it but whoever sings, if somebody does."""
        return self.band() if self.voice else self.audio


def sound(
    path: Path,
    audio: Audio | None = None,
    whole: bool = False,
    say: Callable[[str], object] = lambda _: None,
) -> Sound:
    """A recording taken apart, unless it is to be heard `whole` or who takes it is not here."""
    audio = taped(path) if audio is None else audio
    if not any(some is not None and np.abs(some).max() >= 1e-3 for _, some in flowing(audio)):
        raise LevareError(f"nothing sounds in {path}")
    if audio.shape[1] < SHORTEST * RATE:
        raise LevareError(
            f"{path} lasts less than {SHORTEST} seconds: too little to have a beat. What sounds in"
            f" it: levare zoom {path}"
        )
    if whole or not (apart.ready() and cast.ready()):
        return Sound(audio)
    parts = apart.apart(audio, say, path)
    return Sound(audio, parts, _voice(parts))


def hear(
    path: Path | str,
    audio: Audio | None = None,
    one: float | None = None,
    bpm: float | None = None,
    whole: bool = False,
    say: Callable[[str], object] = lambda _: None,
    score: Song | None = None,
) -> Heard:
    """What is played in a recording. For who knows them, `one` is a second where some bar begins
    and `bpm` its tempo, and the `score` of the piece has all its beats. To take it apart takes a
    while, the first time: `whole` hears it as it is, and so does who has not brought what it
    takes."""
    from levare import loops

    path = Path(path)
    here = sound(path, audio, whole, say)
    alone_, band, asked, likened = here.alone(), here.band(), cast.ready(), character.ready()
    # Each one listens for something else and none waits for another, so all of them go at once.
    # The longest go first, so that they are under way while what the first one brings is used.
    made = tasks([
        alone(lambda: barred(here, one, bpm, score)),
        *([character.listening(here.bare())] if likened else []),
        noted(alone_),
        *([cast.listening(alone_)] if asked else []),
        alone(lambda: loops.levels(band)),
    ])  # fmt: skip
    found, begins, notes = next(made)
    beats, first, meter = found.beats, found.first, found.meter
    found.rows = _rows(here.audio, begins, beats[first::meter])
    found.under = _under(
        here.audio, [beats[first + (bar - 1) * meter] for _, bar in found.sections]
    )
    found.moves = moves(band)
    _, spectrum, times = pitches(slowed(alone_), SHORT, 240)
    edges = between(beats[first:], 4, found.half)
    quarters = singing(explained(gathered(spectrum, times, edges), SHORT))
    del spectrum
    if likened:
        found.like = next(made)
    lead = leading(struck(next(made), edges))
    found.tune = _tune(np.concatenate([quarters, lead], 2), "_led")
    if asked:
        _who(found, here, next(made))
    found.loops = _loops(next(made), notes, beats[first:], meter, found.sections, found.key)
    if likened:
        starts = [float(beats[first + (bar - 1) * meter]) for _, bar in found.sections]
        spans = [*itertools.pairwise([*starts, found.seconds])]
        found.likes = next(tasks([character.passing(here.bare(), spans)]))
    return found


def barred(
    here: Sound, one: float | None = None, bpm: float | None = None, score: Song | None = None
) -> tuple[Heard, Table, Table]:
    """The beats, the bars, the chords and the form of it, that is what a page needs. And how much
    begins in each moment, and which notes sound in each beat from the first bar."""
    audio, under = here.audio, here.only("bass", *here.kept)
    mono = slowed(audio)
    begins = onsets(mono)
    cents, spectrum, times = pitches(slowed(under), LONG, 480)
    loud = np.abs(mono)
    sounds = float(np.argmax(loud > loud.max() * HUSH)) * SLOW / RATE
    if score and score.beats_per_bar in dict(METERS):
        counted = _scored(score, audio.shape[1] / RATE, begins, spectrum, times)
    else:
        counted = _counted(begins, spectrum, times, sounds, one, bpm)
    beats, notes, half, meter, first, odds = counted
    notes = notes[first:]
    inside, names = _harmony(notes, meter)
    changes = [(i, name) for i, name in enumerate(names) if not i or name != names[i - 1]]
    sections = _sections(notes, names, audio, beats[first:], meter)
    found = Heard(
        *(audio.shape[1] / RATE, beats, meter, first, half, inside, cents, changes, [], sections),
        *({}, odds[0].chance, tuple(o for o in odds[1:4] if o.chance > DOUBT)),
        voice=here.voice, whole=here.parts is None, asked=cast.ready(),
    )  # fmt: skip
    return found, begins[0], notes


def bare(
    path: Path, audio: Audio | None = None, say: Callable[[str], object] = lambda _: None
) -> Audio:
    """A recording without whoever sings in it, if somebody does and what tells it is here."""
    audio = taped(path) if audio is None else audio
    if not (apart.ready() and cast.ready()):
        return audio
    parts = apart.apart(audio, say, path)
    return Sound(audio, parts, _voice(parts)).bare()


def _voice(parts: Audio) -> str:
    """What the voice does, from the moments where it is loudest. Nothing if they are as good as
    silent, for that is what others leave in its part."""
    voice, long = apart.only(parts, "voice"), cast.MOMENT
    starts = range(0, voice.shape[1], long)
    best = sorted(starts, key=lambda at: -power(voice[:, at : at + long]))[:VOICED]
    here = voice[:, best[0] : best[0] + long]
    if power(here) < loudest(parts) * 10 ** (-SILENT / 10):
        return ""
    return cast.does(next(tasks([cast.listening(voice, [at // long for at in best])])))


def loudest(audio: Audio) -> float:
    """The power of its loudest third of a second, in the channel that has it."""
    long = cast.MOMENT
    return max(
        power(audio[row : row + 1, at : at + long])
        for row in range(audio.shape[0])
        for at in range(0, audio.shape[1], long)
    )


def _who(found: Heard, here: Sound, known: Table) -> None:
    """How loud each part is in each bar, and who plays the ones that have no name: or who plays in
    all of it, if nobody took it apart. From what is `known` of each moment of them."""
    starts = found.beats[found.first :: found.meter][: found.bars]
    edges = np.append(starts, found.beats[-1] if len(starts) < 2 else 2 * starts[-1] - starts[-2])
    long = here.audio.shape[1]  # the last bar can begin after the last sample
    spans = [(int(a * RATE), min(int(b * RATE), long)) for a, b in itertools.pairwise(edges)]
    parts = {"drums": ("drums",), "bass": ("bass",), "voice": ("voice",), "rest": here.kept}
    rows = {name: [apart.PARTS.index(part) for part in some] for name, some in parts.items()}
    power = np.zeros((len(spans), 1 + len(rows)))  # of all of it, and of each
    for i, (a, b) in enumerate(spans):
        if b > a:
            some = [here.audio[:, a:b].mean(0)]
            if here.parts is not None:
                each = here.parts[:, a:b]
                some += [each[those].sum(0) for those in rows.values()]
            power[i, : len(some)] = [float((one**2).mean()) for one in some]
    loud = 10 * np.log10(power + 1e-10)
    top, last = loud[:, 0].max(), 0
    if here.parts is not None:
        last = len(rows)  # the rest
        for name, own in zip(rows, loud.T[1:], strict=True):
            digits = np.clip(np.round(9 + (own - top) / TOLD_APART), 0, 9)
            found.rows[name] = [int(digit) for digit in digits]
        if not found.voice:
            found.rows["voice"] = [0] * len(spans)
    there = loud[:, last] > top - SILENT
    said = []
    for a, b in spans:
        more = max(0.0, LISTENED * RATE - (b - a)) / 2
        near = slice(max(0, round((a - more) / cast.MOMENT)), round((b + more) / cast.MOMENT) + 1)
        said.append(cast.players(known[:, near]))
    for name in said[0]:
        chances = [row[name] if on else 0.0 for row, on in zip(said, there, strict=True)]
        if max(chances) >= NAMED:
            found.players[name] = chances


def _loops(
    look: Look, notes: Table, beats: Table, meter: int, sections: list[tuple[str, int]], key: Key
) -> tuple[Loop | None, ...]:
    """The beat of each section, and the bass that goes round with it."""
    from levare import loops

    edges = [(bar - 1) * meter for _, bar in sections] + [len(notes) // meter * meter]
    out = []
    for a, b in itertools.pairwise(edges):
        found = loops.loop(look, beats[a : b + 1], meter, notes[a:b])
        if found:
            turns = notes[a:b][: (b - a) // (found.bars * meter) * found.bars * meter]
            low = np.median(turns.reshape(-1, found.bars * meter, notes.shape[1]), 0)[:, :DEEP]
            there = low.max(1) > 0.25 * low.max()
            tops = LOW + low.argmax(1)
            bass = tuple(
                written(int(top), key) if on else "-" for top, on in zip(tops, there, strict=True)
            )
            found = replace(found, bass=bass)
        out.append(found)
    return tuple(out)


def _under(audio: Audio, starts: Table) -> tuple[float, ...]:
    """How much quieter than the loudest each section is, in LU."""
    from levare.loudness import loudness

    edges = [round(at * RATE) for at in starts] + [audio.shape[1]]
    loud = np.array([loudness(audio[:, a:b]) for a, b in itertools.pairwise(edges)])
    loud = np.where(np.isfinite(loud), loud, -70)
    return tuple((loud.max() - loud).round(1).tolist())


@lru_cache(maxsize=1)
def known() -> dict[str, Table]:
    with np.load(DATA) as kept:
        return {name: kept[name].astype(float) for name in kept.files}


# When.


def speeds(begins: Table) -> Table:
    """For each second and each tempo, how much of what begins comes back after so many beats."""
    size, step = int(LOOK * FRAMES), int(FRAMES)
    window = np.hanning(size)
    own = np.fft.irfft(np.abs(np.fft.rfft(window, 2 * size)) ** 2)[:size]
    lags = 60 * FRAMES / SPEEDS[:, None] * np.array(SPANS)
    out = []
    padded = [np.pad(each, size // 2) for each in begins]
    for at in range(0, max(1, begins.shape[1]), step):
        found = []
        for each in padded:
            piece = each[at : at + size]
            piece = (piece - piece.mean()) * window
            back = np.fft.irfft(np.abs(np.fft.rfft(piece, 2 * size)) ** 2)[:size]
            back = back / (back[0] + 1e-9) / np.maximum(own / own[0], 0.1)
            back = scipy.ndimage.maximum_filter1d(back, 3)
            found.append(np.interp(lags, np.arange(size), back, right=0))
        out.append(np.concatenate(found, 1))
    usual = np.log2(SPEEDS / 110)[:, None]
    usual = np.broadcast_to(np.concatenate([usual, usual**2], 1), (len(out), len(SPEEDS), 2))
    return np.concatenate([np.array(out), usual], 2)


def pulse(begins: Table, bpm: float | None = None) -> Table:
    """The fastest pulse that could be counted, in seconds: the tempo that explains most of what
    begins, let to drift, between 95 and 190. Whether it is the beat or its half comes later."""
    fits = speeds(begins) @ known()["speed"]
    fits = np.logaddexp(fits[:, :STEPS], fits[:, STEPS:-1])
    cells = np.arange(STEPS)
    if bpm is not None:
        off = np.log2(SPEEDS[:STEPS] / bpm)
        fits = fits - 1e3 * (np.abs(off - np.round(off)) > NEAR)
    apart = np.abs((cells[:, None] - cells[None] + STEPS / 2) % STEPS - STEPS / 2) / STEPS
    pairs: list[Table | None] = [None, *([40 * apart] * (len(fits) - 1))]
    path = _steady(fits, np.array(Lattice(list(-fits), pairs).best()[0]))
    turns = np.unwrap(path / STEPS, period=1)
    speed = 95 * 2 ** (turns - np.floor(np.median(turns)))
    at = np.arange(len(speed)) * int(FRAMES)
    every = np.interp(np.arange(begins.shape[1]), at, speed)
    return clicked(_on_the_beat(begins[0], 60 * FRAMES / every))


def _steady(fits: Table, path: Table) -> Table:
    """One tempo for all of it, where it explains nearly as much as a path that jumps. A tune in
    pairs over a drum in threes takes the beat to three quarters of itself and back, again and
    again, and nobody who dances to it does."""
    jumps = np.abs((np.diff(path) + STEPS / 2) % STEPS - STEPS / 2) / STEPS > JUMP
    if not jumps.any():
        return path
    near = np.max([np.roll(fits, off, 1) for off in (-1, 0, 1)], 0).sum(0)
    lost = (fits[np.arange(len(fits)), path].sum() - near.max()) / len(fits)
    if lost >= LOST[int(jumps.sum() >= BACK)]:
        return path
    among = (near.argmax() + np.arange(-1, 2)) % STEPS
    return np.full_like(path, among[fits.sum(0)[among].argmax()])


def clicked(beats: Table) -> Table:
    """The beats of who plays to a click, with none half a beat off. Whoever taps along with an
    introduction that is all syncopation taps between the beats, and slips to them when the drums
    come in: the machine did not. Beats that nobody clicked stay as they are."""
    many = len(beats)
    if many < 32:
        return beats
    long, start = float(np.median(beats[16:] - beats[:-16]) / 16), 0.0
    for _ in range(3):
        # The place that most of them share, seen from a few at a time, and then the line they draw.
        phases = [np.angle(np.exp(2j * np.pi * beats[i : i + 16] / long).mean()) / 2 / np.pi * long
                  for i in range(0, many - 15, 8)]  # fmt: skip
        off = [np.abs((beats - phase + long / 2) % long - long / 2) < CLICK for phase in phases]
        near, phase = max(zip(off, phases, strict=True), key=lambda each: each[0].sum())
        turns = np.round((beats[near] - phase) / long)
        long, start = (float(some) for some in np.polyfit(turns, beats[near], 1))
    near = np.abs((beats - start + long / 2) % long - long / 2) < CLICK
    if near.mean() < MACHINE:
        return beats
    edges = np.flatnonzero(np.diff(np.r_[True, near, True]))
    out, last = [], 0
    for a, b in itertools.batched(edges.tolist(), 2):
        # A stretch that is off and as regular as the rest is a slip. One that is not, a ritard.
        if b - a < 3 or np.median(np.abs(np.diff(beats[a:b]) / long - 1)) > UNEVEN:
            continue
        low = beats[a - 1] + long / 2 if a else -EARLY
        high = beats[b] - long / 2 if b < many else beats[-1] + long / 2
        turns = np.arange(np.ceil((low - start) / long), np.ceil((high - start) / long))
        out += [beats[last:a], np.maximum(start + turns * long, 0)]
        last = b
    return np.concatenate([*out, beats[last:]])


def _on_the_beat(begins: Table, period: Table) -> Table:
    """Beats that fall where things begin and that keep the time between them."""
    smooth = scipy.ndimage.gaussian_filter1d(begins, 2.0)
    score, back = smooth.copy(), np.full(len(begins), -1)
    for t in range(len(begins)):
        long = period[t]
        a, b = t - round(1.6 * long), t - round(0.6 * long)
        if b <= 0:
            continue
        a = max(a, 0)
        gaps = t - np.arange(a, b)
        value = score[a:b] - 60 * np.log2(gaps / long) ** 2
        best = int(np.argmax(value))
        if value[best] > 0:
            score[t] += value[best]
            back[t] = a + best
    tail = int(period[-1] * 1.5)
    at = len(score) - tail + int(np.argmax(score[-tail:]))
    out = [at]
    while back[out[-1]] >= 0:
        out.append(back[out[-1]])
    found = np.array(out[::-1], float)
    # It goes on before the first thing that begins and after the last one.
    while found[0] > 0.7 * period[0]:
        found = np.append(found[0] - period[int(found[0])], found)
    return np.maximum(found, 0) / FRAMES


def _counted(
    begins: Table,
    spectrum: Table,
    times: Table,
    sounds: float,
    one: float | None,
    bpm: float | None,
) -> tuple[Table, Table, float, int, int, list[Count]]:
    """The beats, the notes in each one, where the second half of a beat is, how many there are in a
    bar and which one is the first. And the chance of each way to count, that one before any. A
    recording that `sounds` from some second on begins its first bar there more often than not."""
    ways = countings(begins, pulse(begins, bpm), spectrum, times)
    fits = np.array([downbeats(begins, *way) @ known()["bars"] for way in ways])
    ones = np.array([[beats[first] for _, first in METERS] for beats, *_ in ways])
    fits += AT_ONCE * (np.abs(ones - sounds) < SAME)
    paces = np.array([60 / np.median(np.diff(beats)) for beats, *_ in ways])
    # Out of the ways that have that tempo, and a bar near there, if there is any.
    if bpm is not None:
        far = np.abs(np.log2(paces / bpm))
        fits[far > max(NEAR, far.min())] = -np.inf
    if one is not None:
        gaps = np.array(
            [[np.abs(beats[first::meter] - one).min() for meter, first in METERS]
             for beats, *_ in ways]
        )  # fmt: skip
        gaps[np.isinf(fits)] = np.inf
        fits[gaps > max(0.1, gaps.min())] = -np.inf
    chances = np.exp(fits - np.logaddexp.reduce(fits, None))
    order = [divmod(int(i), len(METERS)) for i in np.argsort(-chances, None, "stable")]
    odds = [
        Count(float(chances[w, m]), float(paces[w]), METERS[m][0], float(ones[w, m]))
        for w, m in order
    ]
    way, best = order[0]
    return *ways[way], *METERS[best], odds


def _scored(
    score: Song, long: float, begins: Table, spectrum: Table, times: Table
) -> tuple[Table, Table, float, int, int, list[Count]]:
    """The same as the score says it, with nothing to guess: where its beats are, however its tempo
    goes, and that it begins with its first bar."""
    many = next(beat for beat in itertools.count(1) if score.seconds(beat) >= long)
    beats = np.array([score.seconds(beat) for beat in range(many)])
    half, meter = halved(begins, beats), int(score.beats_per_bar)
    parts = explained(gathered(spectrum, times, between(beats, 4, half)), LONG)
    notes = parts[: len(parts) // 4 * 4].reshape(len(parts) // 4, 4, -1).mean(1)
    sure = Count(1.0, 60 / float(np.median(np.diff(beats))), meter, 0.0)
    return beats, notes, half, meter, 0, [sure]


def halved(begins: Table, beats: Table) -> float:
    """Where, from one beat to the next, the rest of what happens falls: in the middle, or somewhere
    else when it swings."""
    gaps = np.append(np.diff(beats), np.median(np.diff(beats)))
    places = np.arange(0.32, 0.685, 0.02)
    at = ((beats + places[:, None] * gaps) * FRAMES).astype(int)
    near = np.clip(at[..., None] + np.arange(-1, 3), 0, begins.shape[1] - 1)
    much = begins[0, near].max(2).mean(1)
    middle_ = much[np.abs(places - 0.5) < 0.03].max()
    if much.max() <= max(1.3 * middle_, 0.1):
        return 0.5
    # A moment is seen from a few places around it: the one in the middle of them.
    top = (much >= 0.97 * much.max()) & (np.abs(places - places[much.argmax()]) < 0.09)
    return float(places[top].mean())


def countings(
    begins: Table, beats: Table, spectrum: Table, times: Table
) -> list[tuple[Table, Table, float]]:
    """A pulse can be counted in six ways: as it is, from the other half of it, and twice as slow
    from four places. Each with the notes that sound in its beats, and where their half is."""
    half = halved(begins, beats)
    # From a beat before the first one: the half of that may be where it all begins.
    quarters = between(np.r_[2 * beats[0] - beats[1], beats], 4, half)
    there = quarters > -EARLY
    quarters = np.maximum(quarters, 0)
    notes = explained(gathered(spectrum, times, quarters), LONG)
    out = []
    for first, step in ((0, 4), (2, 4), (0, 8), (2, 8), (4, 8), (6, 8)):
        early = (first + 4) % step
        begin = early if there[early] else early + step
        many = (len(notes) - begin) // step
        here = notes[begin : begin + many * step].reshape(many, step, -1).mean(1)
        middle_ = 0.5 if step == 8 else 1 - half if first else half
        out.append((quarters[begin::step][:many], here, middle_))
    return out


def downbeats(begins: Table, beats: Table, notes: Table, half: float) -> Table:
    """For each way to put the bars, what speaks for it: how much more happens on the first beat
    than on the others, how many of the chords change there, and how much a bar is like the next.
    And, the same for all of them, what tells a beat from what is not one."""
    ends = np.r_[beats, beats[-1] + np.median(np.diff(beats))]
    strong = []
    for part in (0, half / 2, half, (1 + half) / 2):
        at = ((ends[:-1] * (1 - part) + ends[1:] * part) * FRAMES).astype(int)
        near = np.clip(at[:, None] + np.arange(-3, 5), 0, begins.shape[1] - 1)
        strong.append(begins[:, near].max(2))
    chroma, deep, path = folded(notes), folded(notes[:, : 52 - LOW]), _path(notes)
    turn, walk = (np.r_[0, 1 - (each[1:] * each[:-1]).sum(1)] for each in (chroma, deep))
    fresh = np.r_[0, np.maximum(notes[1:] - notes[:-1], 0).sum(1)]
    change = np.r_[0.0, np.diff(path) != 0]
    # A chord that begins here and stays says more than one that passes.
    edges = np.flatnonzero(np.r_[True, change[1:] > 0, True])
    lasts = np.zeros(len(path))
    lasts[edges[:-1]] = np.minimum(np.diff(edges), 8)
    signs = _even(np.stack([*strong[0], turn, walk, fresh, change, lasts]))
    pace = np.log2(60 / np.median(np.diff(ends)) / 110)
    steady = np.r_[
        *(each.mean(1) for each in (strong[0], strong[2], strong[1] + strong[3])),
        [turn.mean(), change.mean(), pace, pace**2],
        # A kick on nearly every beat, and on hardly any place between two: people dance to it.
        np.quantile(strong[0][1], 0.3) - np.quantile(strong[2][1], 0.7),
        # In a swing the first half is the long one.
        half - 0.5,
    ]
    again = _again(_even(np.concatenate(strong)), chroma)
    out = []
    for meter, first in METERS:
        place, three = (np.arange(len(path)) - first) % meter, meter == 3
        means = np.stack([signs[:, place == i].mean(1) if (place == i).any() else signs[:, 0] * 0
                          for i in range(4)])  # fmt: skip
        share = [change[place == i].sum() / max(change.sum(), 1) for i in (0, 2)]
        out.append(np.r_[
            means[0], means[2] * (not three), means[0] * three, steady, share[0],
            share[1] * (not three), again[meter], again[2 * meter], again[meter] * three,
            again[2 * meter] * three, float(three), three * pace,
        ])  # fmt: skip
    return np.array(out)


def _even(rows: Table) -> Table:
    return (rows - rows.mean(1, keepdims=True)) / (rows.std(1, keepdims=True) + 1e-9)


def _again(rhythm: Table, chroma: Table) -> dict[int, Table]:
    """How much each beat is like the one so many beats after it, in rhythm and in harmony, over
    what it is like any other."""
    rhythm = rhythm / (np.linalg.norm(rhythm, axis=0, keepdims=True) + 1e-9)
    found = {}
    for gap in (1, 2, 3, 4, 5, 6, 8, 12, 16):
        found[gap] = np.zeros(2)
        if len(chroma) > gap + 4:
            beats_ = (rhythm[:, gap:] * rhythm[:, :-gap]).sum(0).mean()
            found[gap] = np.array([beats_, (chroma[gap:] * chroma[:-gap]).sum(1).mean()])
    mean = np.mean(list(found.values()), 0)
    return {gap: value - mean for gap, value in found.items()}


def _path(notes: Table) -> Table:
    """The chords as they sound, before there is a bar or a key."""
    alone = (chords(notes) @ known()["chord"].T).reshape(len(notes), -1)
    stays = np.eye(len(CHOICES), dtype=bool)
    change = np.where(stays, 0, known()["turn"][:3].mean() + 5 * known()["turn"][3])
    return np.array(Lattice(list(-alone), [None, *([change] * (len(alone) - 1))]).best()[0])


# What.


def _harmony(notes: Table, meter: int) -> tuple[Key, list[str]]:
    """The key and a chord for each beat. Each of them helps to hear the other."""
    alone = chords(notes) @ known()["chord"].T
    alone = alone.reshape(len(notes), -1)
    loud = folded(notes).sum(0)
    fits = [np.corrcoef(loud, np.roll(FITS[minor], tonic))[0, 1] for tonic, minor in KEYS]
    inside = KEYS[int(np.argmax(fits))]
    for _ in range(3):
        path = Lattice(list(-alone), turns(len(notes), meter, *inside)).best()[0]
        better = KEYS[int(np.argmax(keys(loud, path) @ known()["key"]))]
        if better == inside:
            break
        inside = better
    said = taste.key(f"{spelled(*inside)} {('major', 'minor')[inside[1]]}")
    return said, [letters(said)[CHOICES[i][0]] + CHOICES[i][1] for i in path]


KEYS = [(tonic, minor) for tonic in range(12) for minor in range(2)]


def chords(notes: Table) -> Table:
    """For each beat and each root, what sounds counted from it: in the bass, in the middle and on
    top. (beats, roots, signs)"""
    pitch = np.arange(LOW, HIGH + 1)
    parts = []
    for low, high in ((LOW, 52), (48, 76), (72, HIGH)):
        inside = np.clip((pitch - low + 3) / 4, 0, 1) * np.clip((high - pitch + 3) / 4, 0, 1)
        parts.append(folded(notes * inside))
    out = np.stack(
        [np.concatenate([np.roll(p, -root, 1) for p in parts], 1) for root in range(12)], 1
    )
    return np.concatenate([out, np.ones((*out.shape[:2], 1))], 2)


@lru_cache(maxsize=48)
def usual(tonic: int, minor: int, style: str = "pop") -> Table:
    """The bits that each chord costs after each other one, in that key."""
    model = taste.weights(style)
    places = np.array([(r - tonic) % 12 * len(KINDS) + KINDS.index(k) for r, k in CHOICES])
    cells = taste.moves(minor, 3, 0, False, np.full(1, -1), places[:, None], places)
    score = sum(model[name][cells[name]] for name in ("path", "motion", "home"))
    score = np.where(np.eye(len(places), dtype=bool), -np.inf, score)
    return -(score - np.log(np.exp(score).sum(1, keepdims=True))) / np.log(2)


def turned(place: int, meter: int) -> int:
    """Where a chord changes: on the first beat, in the middle of the bar, or elsewhere."""
    return 0 if place == 0 else 1 if place * 2 == meter else 2


def turns(many: int, meter: int, tonic: int, minor: int) -> list[Table | None]:
    weights = known()["turn"]
    stays = np.eye(len(CHOICES), dtype=bool)
    moves = np.where(stays, 0, usual(tonic, minor)) * weights[3]
    each = [np.where(stays, 0, moves + weights[i]) for i in range(3)]
    return [None, *(each[turned(beat % meter, meter)] for beat in range(1, many))]


def keys(loud: Table, path: Table) -> Table:
    """For each key, how well it fits the notes and the chords."""
    held = np.zeros((12, 2))
    for i in path:
        held[CHOICES[i][0], int(3 in CHORDS[CHOICES[i][1]])] += 1 / len(path)
    edges = np.array(path)[np.r_[True, np.diff(path) != 0]]
    out = []
    for tonic, minor in KEYS:
        bits = usual(tonic, minor)[edges[:-1], edges[1:]].mean() if len(edges) > 1 else 0.0
        ends = [float(CHOICES[edges[i]][0] == tonic) for i in (0, -1)]
        signs = [np.corrcoef(loud, np.roll(FITS[minor], tonic))[0, 1], bits, *ends, float(minor)]
        rows = np.zeros((2, 48))
        rows[minor] = np.r_[np.roll(held, -tonic, 0).reshape(-1), np.zeros(24)]
        out.append(np.r_[signs, rows[:, :24].reshape(-1)])
    return np.array(out)


def singing(notes: Table) -> Table:
    """What tells the note of a tune from the rest that sounds, for each quarter of a beat and each
    pitch, and at the end for nobody. (moments, choices, signs)"""
    lead = notes[:, SUNG[0] - LOW : SUNG[-1] + 1 - LOW]
    top = np.percentile(lead.max(1), 85) + 1e-9
    lead = lead / top
    here = lead.max(1, keepdims=True) + 0.1
    wide = np.pad(notes / top, ((0, 0), (12, 12)))
    at = SUNG - LOW + 12
    above = np.maximum.accumulate(wide[:, ::-1], 1)[:, ::-1][
        :, np.minimum(at + 3, wide.shape[1] - 1)
    ]
    below = np.maximum.accumulate(lead, 1)
    before = np.pad(lead, ((1, 0), (0, 0)))[:-1]
    after = np.pad(lead, ((0, 1), (0, 0)))[1:]
    height = np.broadcast_to((SUNG - 69) / 12, lead.shape)
    signs = [
        lead / here, np.minimum(lead, 1), np.sqrt(lead), np.log(lead + 0.02),
        wide[:, at + 12] / here, wide[:, at - 12] / here, above / here, below / here,
        np.clip(lead - before, -1, 1), np.clip(after - lead, -1, 1),
        np.minimum(np.minimum(before, after), lead), np.broadcast_to(lead.mean(0), lead.shape),
        height, height**2,
    ]  # fmt: skip
    own = np.stack(signs, 2)
    quiet = np.zeros((len(notes), 1, 3))
    level = np.minimum(lead.max(1), 1.5)
    quiet[:, 0] = np.stack([np.ones(len(notes)), level, np.maximum(lead - before, 0).max(1)], 1)
    out = np.zeros((len(notes), len(SUNG) + 1, own.shape[2] + 3))
    out[:, :-1, :-3], out[:, -1:, -3:] = own, quiet
    return out


def struck(some: list[Played], edges: Table) -> Table:
    """For each quarter of a beat and each pitch, the note that sounds there: how strong it is,
    whether it begins, how many others began with it and how long it is. (moments, pitches, 4)"""
    many = len(edges) - 1
    out = np.zeros((many, HIGH - LOW + 1, 4))
    begins = np.array([note.begins for note in some])
    beat = 4 * float(np.median(np.diff(edges)))
    for note in some:
        # What begins a little before a quarter belongs to it.
        first, last = np.searchsorted(edges, (note.begins + LATE, note.ends - LATE), "right") - 1
        last = max(first, last)
        if last < 0 or first >= many or not LOW <= note.pitch <= HIGH:
            continue
        others = int((np.abs(begins - note.begins) < TOGETHER).sum()) - 1
        long = min((note.ends - note.begins) / beat, 4) / 4
        first = max(first, 0)
        cells = out[first : last + 1, note.pitch - LOW]
        said = np.tile([(note.hard / 127) ** 2, 0, min(others, 6) / 6, long], (len(cells), 1))
        said[0, 1] = 1
        wins = (cells[:, 0] <= said[:, 0]) | (said[:, 1] > 0)
        cells[wins] = said[wins]
    return out


def leading(notes: Table) -> Table:
    """What tells the note of a tune from the others that were played with it, in the places of
    `singing`: how strong it is, whether it is on top and what else sounds."""
    loud = notes[..., 0] / (np.percentile(notes[..., 0].max(1), 85) + 1e-9)
    loud = np.minimum(loud, 2)
    at = SUNG - LOW
    lead, (begins, others, long) = loud[:, at], np.moveaxis(notes[:, at, 1:], 2, 0)
    most = loud.max(1, keepdims=True)
    wide = np.pad(loud, ((0, 0), (24, 24)))
    over = np.maximum.accumulate(wide[:, ::-1], 1)[:, ::-1][:, at + 25]
    under = np.maximum.accumulate(wide, 1)[:, at + 23]
    above = np.minimum((wide > 0)[:, ::-1].cumsum(1)[:, ::-1][:, at + 25], 4) / 4
    on = (lead > 0) * 1.0
    own = [
        on, np.sqrt(lead), lead / (most + 1e-3), begins, begins * np.sqrt(lead), others * on,
        long * on, on * above, on * (above == 0), on * (over > lead), on * np.sqrt(over),
        on * (wide[:, at + 36] > 0), on * (wide[:, at + 12] > 0), on * (under > 0),
    ]  # fmt: skip
    quiet = [most[:, 0] > 0, np.sqrt(most[:, 0]), begins.max(1), lead.max(1) > 0]
    out = np.zeros((len(notes), len(SUNG) + 1, len(own) + len(quiet)))
    out[:, :-1, : len(own)], out[:, -1, len(own) :] = np.stack(own, 2), np.stack(quiet, 1)
    return out


def steps() -> tuple[Table, Table]:
    """Which weight each step takes: stay, by how far it goes, to silence, from silence."""
    gap = np.abs(SUNG[:, None] - SUNG[None])
    out = np.zeros((len(SUNG) + 1,) * 2, int)
    out[:-1, :-1] = np.searchsorted(LEAPS, gap, "right") - 1
    out[:-1, -1], out[-1, :-1], out[-1, -1] = len(LEAPS), len(LEAPS) + 1, 0
    return out, out > 0


def _tune(signs: Table, taught: str = "") -> list[tuple[float, float, int]]:
    """The line on top: in each quarter of a beat the note that stands out, as long as it does not
    jump about, or nobody. By the weights that were `taught` with those signs."""
    tune, step, when = (known()[name + taught] for name in ("tune", "step", "when"))
    cost = -(signs @ tune)
    kinds, moved = steps()
    each = [-(step[kinds] + when[i] * moved) for i in range(3)]
    pairs: list[Table | None] = [None, *(each[(0, 2, 1, 2)[i % 4]] for i in range(1, len(cost)))]
    cells = Lattice(list(cost), pairs).best()[0]
    out: list[tuple[float, float, int]] = []
    start = 0
    for i in range(1, len(cells) + 1):
        if i == len(cells) or cells[i] != cells[start]:
            if cells[start] < len(SUNG):
                out.append((start / 4, (i - start) / 4, int(SUNG[cells[start]])))
            start = i
    return out


def followed(song: Song, lead: list[Note], audio: Audio) -> list[int]:
    """How much of its tune somebody who has never heard the piece would follow in the mix: a
    digit for each bar, 9 for all of it, and -1 where there is no tune, or too little to tell."""
    mono = slowed(audio)
    quarter = np.arange(round(song.end * 4) + 1) / 4
    _, spectrum, times = pitches(mono, SHORT, 240)
    edges = np.array([song.seconds(beat) for beat in quarter])
    line = _tune(singing(explained(gathered(spectrum, times, edges), SHORT)))
    sung = np.zeros(len(quarter), int)
    for at, long, pitch in line:
        sung[round(at * 4) : round((at + long) * 4)] = pitch
    size = song.beats_per_bar * 4
    bars = max(1, round(song.end / song.beats_per_bar))
    there, found = np.zeros(bars), np.zeros(bars)
    for note in lead:
        begin = round(note.start * 4)
        for i in range(begin, max(begin + 1, round((note.start + note.length) * 4))):
            if i // size < bars:
                there[i // size] += 1
                # An octave off is still the same tune.
                near = sung[max(0, i - 1) : i + 2]
                found[i // size] += bool(((near > 0) & ((near - note.pitch) % 12 == 0)).any())
    share = found / np.maximum(there, 1)
    enough = 4 * TOLD
    return [round(9 * float(s)) if t >= enough else -1 for s, t in zip(share, there, strict=True)]


# Form, and how it feels.


def _sections(
    notes: Table, names: list[str], audio: Audio, beats: Table, meter: int
) -> list[tuple[str, int]]:
    """Where it turns into something else, and what comes back: the same letter goes to the same
    chords in a like sound."""
    many = len(notes) // meter
    if many < 8:
        return [("A", 1)]
    tone, harmony = _dressed(notes, audio, beats, meter, many)
    roots = np.array([chord(name)[0] % 12 for name in names[: many * meter]]).reshape(many, meter)
    same = (roots[:, None] == roots[None]).mean(2)
    cuts = _best_cuts(_alike(tone, harmony), same, many)
    parts = list(zip(cuts, [*cuts[1:], many], strict=True))
    said: list[str] = []
    for i, (a, b) in enumerate(parts):
        likes = []
        for j, (c, d) in enumerate(parts[:i]):
            size = min(b - a, d - c)
            chords_ = float(same[np.arange(a, a + size), np.arange(c, c + size)].mean())
            far = float(((tone[a:b].mean(0) - tone[c:d].mean(0)) ** 2).mean())
            likes.append((chords_ - FAR * far, j))
        close, j = max(likes, default=(0.0, 0))
        said.append(said[j] if close > 0.7 else chr(ord("A") + len({*said})))
    return [(letter, a + 1) for letter, (a, _) in zip(said, parts, strict=True)]


def _dressed(
    notes: Table, audio: Audio, beats: Table, meter: int, many: int
) -> tuple[Table, Table]:
    """The colour and the harmony of each bar."""
    chroma = folded(notes[: many * meter]).reshape(many, -1)
    edges = np.r_[beats[::meter][:many], beats[min(many * meter, len(beats) - 1)]]
    colour = []
    for a, b in itertools.pairwise(edges):
        piece = audio[:, int(a * RATE) : max(int(b * RATE), int(a * RATE) + 8192)].mean(0)
        rows = np.lib.stride_tricks.sliding_window_view(np.pad(piece, (0, 8192)), 4096)[::4096]
        power = (np.abs(np.fft.rfft(rows * np.hanning(4096), axis=1)) ** 2).mean(0)
        cuts = np.geomspace(4, 1500, 13).astype(int)
        colour.append(10 * np.log10(np.add.reduceat(power, cuts)[:12] + 1e-9))
    tone = np.array(colour)
    tone = (tone - tone.mean(0)) / (tone.std() + 1e-9)
    return tone, chroma / (np.linalg.norm(chroma, axis=1, keepdims=True) + 1e-9)


def _alike(tone: Table, harmony: Table, colour: float = 0.5) -> Table:
    far = ((tone[:, None] - tone[None]) ** 2).mean(2)
    return 0.5 * harmony @ harmony.T + colour * np.exp(-4 * far)


def _best_cuts(
    alike: Table,
    same: Table,
    many: int,
    cut: float = 0.8,
    odd: float = 0.3,
    again: float = 0.3,
    most: int = 32,
) -> list[int]:
    """The cuts that leave each section most like itself, and most like another one from end to
    end. A cut costs, and an odd number of bars costs more."""
    whole = np.zeros((many + 1, many + 1))
    whole[1:, 1:] = alike.cumsum(0).cumsum(1)
    best, back = np.full(many + 1, -np.inf), np.zeros(many + 1, int)
    best[0] = 0
    level = float(np.median(alike))
    # How well some bars match as many others, for each distance between the two.
    slides = np.zeros((many, many + 1))
    for gap in range(1, many):
        row = np.diagonal(same, gap)
        slides[gap, 1 : len(row) + 1] = row.cumsum()
    for end in range(1, many + 1):
        for start in range(max(0, end - most), end):
            size = end - start
            inside = whole[end, end] - whole[start, end] - whole[end, start] + whole[start, start]
            value = inside / size - level * size - cut
            value -= 0 if size % 8 == 0 else odd if size % 4 == 0 else 3 * odd
            gaps = np.arange(size, many - end + 1)
            later = slides[gaps, end] - slides[gaps, start]
            before = np.arange(size, start + 1)
            sooner = slides[before, end - before] - slides[before, start - before]
            found = max(later.max(initial=0), sooner.max(initial=0)) / size
            value += again * size * max(0.0, float(found) - 0.7)
            if best[start] + value > best[end]:
                best[end], back[end] = best[start] + value, start
    cuts = [many]
    while cuts[-1]:
        cuts.append(int(back[cuts[-1]]))
    return cuts[::-1][:-1]


def _rows(audio: Audio, begins: Table, starts: Table) -> dict[str, list[int]]:
    from levare.loudness import loudness

    # The last one is as long as the others: one that is alone lasts as long as there is sound.
    size = np.median(np.diff(starts)) if len(starts) > 1 else np.inf
    ends = np.r_[starts[1:], min(audio.shape[1] / RATE, starts[-1] + size)]
    loud, bright, busy, wide = [], [], [], []
    for a, b in zip(starts, ends, strict=True):
        piece = audio[:, int(a * RATE) : int(b * RATE)]
        if piece.shape[1] < 4096:
            piece = np.pad(piece, ((0, 0), (0, 4096 - piece.shape[1])))
        loud.append(max(loudness(np.pad(piece, ((0, 0), (0, max(0, RATE - piece.shape[1]))))), -70))
        power = np.abs(np.fft.rfft(piece.mean(0))) ** 2
        freqs = np.fft.rfftfreq(piece.shape[1], 1 / RATE)
        bright.append(np.log2((power @ freqs) / (power.sum() + 1e-12) + 1))
        here = begins[int(a * FRAMES) : int(b * FRAMES)]
        tops = (here[1:-1] > here[:-2]) & (here[1:-1] >= here[2:]) & (here[1:-1] > 0.8)
        busy.append(tops.sum() / max(b - a, 0.1))
        side = (piece[0] - piece[1]) / 2
        wide.append(np.sqrt((side**2).mean() / ((piece**2).mean() + 1e-12)))
    top = max(loud)

    def digits(values: Table, low: float, high: float) -> list[int]:
        return [
            int(x) for x in np.clip(np.round((np.array(values) - low) / (high - low) * 9), 0, 9)
        ]

    return {
        "loud": digits(loud, top - 24, top),
        "bright": digits(bright, 8, 12.5),
        "busy": digits(busy, 0, 10),
        "wide": digits(wide, 0, 0.7),
    }
