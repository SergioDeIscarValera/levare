"""The desk: levels in LU, sends, buses, ducking and a master that lands on its loudness."""

from collections.abc import Callable, Collection, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from importlib import import_module
from itertools import pairwise
from pathlib import Path
from typing import Any

import numpy as np

from levare import aim
from levare.again import at_once
from levare.aim import BASS, BODY, CENTRES, EMPTY, Aim, bands, shaped, smoothed, spread
from levare.aside import aside
from levare.balance import Balance, Wish, balanced, excites, looks, sounded, toned
from levare.dsp import Audio, bent, each, halves, sounding, tops, traced
from levare.dynamics import compressor, held, limiter
from levare.engine import RATE
from levare.fx import Effect, db, low_cut, ours, run
from levare.left import Fader, Left, Press, of_chain, of_channel, of_master, pushes_of
from levare.loudness import loudness
from levare.score import Song
from levare.tape import Tape, between, flowing, whole, wound

REFERENCE = -20.0  # LUFS a channel at level 0 plays at, before the master
BUS, RETURN = "bus ", "return-"  # before their names, that may be the ones of a part
SHUTS, OPENS = 0.01, 0.005  # seconds that a silence takes to come and to go: no click
SOON = 0.05  # beats: a fader that moves at once
LET_GO = 0.5  # seconds: what still rings at the end of a master with a length
NEAR, ROUNDS = 0.5, 3  # LU that a section may be off its arc, and how many times it is put right

type Curve = Callable[[slice], Audio]  # the gain over some of the samples
type Taker = Callable[[str, Audio], Any]
type Move = float | tuple[float, float]  # one value, or from one to another


@dataclass
class Channel:
    level: float = -9.0  # LU against the reference: how loud it is while it plays
    pan: float = 0.0  # -1 left, 1 right
    fx: list[Effect] = field(default_factory=list)
    sends: dict[str, float] = field(default_factory=dict)  # return: dB
    bus: str = ""
    ride: list[tuple[float, float]] = field(default_factory=list)  # (beat, dB) automation
    # In place of a level: how much it is heard among the rest, 9 in front and 1 behind. One digit,
    # or one for some sections and "" for the others. In all the channels or in none.
    heard: Wish | None = None
    # Rain, a street, the dust of a record: as loud in all of the piece, whatever the band does.
    still: bool = False


@dataclass
class Bus:
    fx: list[Effect] = field(default_factory=list)
    gain: float = 0.0


@dataclass
class Duck:
    by: str  # the channel that pushes this one down
    depth: float = 4.0
    release: float = 120.0


@dataclass
class Master:
    lufs: float | None = None  # -14, or as loud as `like` up to -13
    ceiling: float = -1.0
    genre: str = "pop"
    match: float | None = None  # how much of the way: half to a genre, and all to `like`
    drive: float = 1.5
    fx: list[Effect] = field(default_factory=list)
    fade: tuple[float, float] | None = None  # beats
    length: float | None = None  # seconds: it lasts that, and what still rings then is let go
    like: Path | str | None = None  # a file to sound like, instead of a genre

    @property
    def aim(self) -> Aim:
        return aim.of_file(self.like) if self.like else aim.of_genre(self.genre)

    @property
    def loud(self) -> float:
        return aim.loudness_of(self.aim) if self.lufs is None else self.lufs


@dataclass
class Desk:
    channels: dict[str, Channel]
    returns: dict[str, list[Effect]] = field(default_factory=dict)
    buses: dict[str, Bus] = field(default_factory=dict)
    ducks: dict[str, Duck | Sequence[Duck]] = field(default_factory=dict)
    # dB of the whole band by section, one value or (from, to): how the piece breathes.
    scenes: dict[str, Move] = field(default_factory=dict)
    # Or how loud each section comes out, in LU under the loudest: 0 for that one, every one named.
    arc: dict[str, Move] = field(default_factory=dict)
    master: Master = field(default_factory=Master)

    @property
    def dusty(self) -> bool:
        """Whether the dust of a record is on some of its chains."""
        chains = [one.fx for one in self.channels.values()]
        chains += [self.master.fx, *(one.fx for one in self.buses.values()), *self.returns.values()]
        return any(getattr(effect, "pops", False) for chain in chains for effect in chain)

    @property
    def pushed(self) -> dict[str, list[Duck]]:
        """Who pushes each one down: one, or several. A bus goes down by way of all that goes to it,
        but for the one that pushes."""
        out: dict[str, list[Duck]] = {}
        for name, by in self.ducks.items():
            some = [by] if isinstance(by, Duck) else list(by)
            if name in self.channels or name not in self.buses:
                out[name] = [*out.get(name, []), *some]
                continue
            for inside, channel in self.channels.items():
                if channel.bus == name and (others := [duck for duck in some if duck.by != inside]):
                    out[inside] = [*out.get(inside, []), *others]
        return out

    def wrong(self, song: Song) -> str:
        """What does not fit together in it, in a sentence, or nothing: before anybody plays."""
        if self.master.like:
            aim.there(self.master.like)
        names = [name for name, _ in song.sections]
        for name, channel in self.channels.items():
            if not isinstance(channel.level, int | float):
                return f"the digits of {name} go by their name: `Channel(heard={channel.level})`"
            if channel.still and isinstance(channel.heard, dict):
                return f"{name} is `still`, so it has one digit and not one for each section"
        long, ends = self.master.length, song.seconds(song.end)
        if long and ends > long + 0.01:
            return (
                f"the form ends at {ends:.2f} s and `length` is {long:g}: fewer bars, or"
                f" {song.bpm * ends / long:.2f} bpm"
            )
        if self.arc and (self.scenes or set(names) - set(self.arc)):
            return f"an `arc` goes alone, with no `scenes`, and names every section: {names}"
        wishes = {name for name, channel in self.channels.items() if channel.heard is not None}
        if wishes and (left := set(self.channels) - wishes):
            return f"`heard` goes in every channel or in none: it is missing in {left}"
        channels = self.channels.values()
        if len(channels) > 1 and not wishes and all(channel.level >= 1 for channel in channels):
            return (
                "every level is over the reference: `Channel(-8)` is LU, `Channel(heard=8)` a digit"
            )
        for name, bus in self.buses.items():
            if not isinstance(bus.gain, int | float):
                return (
                    f"a bus has effects and a gain: the sends go in its channels, not in {name!r}"
                )
        pushing = {duck.by for some in self.pushed.values() for duck in some}
        named: list[tuple[str, set[str], Iterable[str]]] = [
            ("sections", {*self.scenes, *self.arc}, names),
            ("returns", {where for channel in channels for where in channel.sends}, self.returns),
            ("buses", {channel.bus for channel in channels if channel.bus}, self.buses),
            ("channels", {*self.pushed, *pushing}, self.channels),
        ]
        for what, asked, there in named:
            # An arc may go on naming what a cut took out.
            if lost := asked - set(there) - (song.gone if what == "sections" else set()):
                return f"no such {what}: {', '.join(sorted(lost))}. There are {[*there]}"
        return ""


def _panned(audio: Audio, pan: float) -> Audio:
    if not pan:
        return audio
    # A balance would lose one side of a stereo part: the far side folds into the near one.
    angle = abs(pan) * np.pi / 2
    folds, stays = float(np.sin(angle) * 0.7), float(np.cos(angle))

    def turn(_: slice, some: Audio) -> Audio:
        near, far = some[::-1] if pan > 0 else some
        both = near + far * folds, far * stays
        return np.stack(both[::-1] if pan > 0 else both)

    return each(audio, turn)


def _gain(level: Audio) -> Audio:
    """Decibels to gain, in single precision: a power of ten is slow in double."""
    return np.exp((level * (np.log(10) / 20)).astype(np.float32))


def _curve(points: Sequence[tuple[float, float]], song: Song) -> Curve:
    level = traced(*zip(*song.timed(points), strict=True))
    return lambda here: _gain(level(np.arange(here.start, here.stop) / RATE))


def _scenes(levels: Iterable[Move], song: Song) -> Curve:
    ends = [start for _, start in song.sections[1:]] + [song.end]
    points = []
    for (_, start), end, level in zip(song.sections, ends, levels, strict=True):
        first, last = _both(level)
        soon, late = (min(song.leads, beats) for beats in (SOON, 0.1))
        points += [(start - soon if start else 0, first), (end - late, last)]
    return _curve(points, song)


def _both(level: Move) -> tuple[float, float]:
    return level if isinstance(level, tuple) else (level, level)


def _moved(level: Move, by: float) -> Move:
    first, last = _both(level)
    return first + by, last + by


def _steps(rides: list[float], song: Song, was: Collection[str] = ()) -> Curve:
    """A fader that gets to its place in each section during the last beat of the one before, or
    at once where they are pieces apart. A section that `was` there, in a mix that is held, stays
    as it was to its end, whatever new one is written after it."""
    starts = [start for _, start in song.sections] or [0.0]
    old = [name in was for name, _ in song.sections]
    soon = [min(song.leads, SOON) if a and not b else song.leads for a, b in pairwise(old)]
    ends = [start - by for start, by in zip(starts[1:], soon, strict=True)] + [song.end]
    places = zip(starts, ends, rides, strict=True)
    return _curve([(b, ride) for a, z, ride in places for b in (a, max(a, z))], song)


def _blow(key: Audio, hop: int = 64) -> tuple[Audio, float]:
    """How high it goes from moment to moment, and how high is one of its blows."""
    peaks = tops(key, hop)[:, : key.shape[1] // hop].max(0).astype(np.float64)
    return peaks, float(np.percentile(peaks[peaks > 1e-4], 90)) + 1e-9


def _ducking(peaks: Audio, blow: float, duck: Duck, hop: int = 64) -> Curve:
    peaks = np.minimum(1, peaks / blow)
    fall = hop / RATE / (duck.release / 1000)
    loud = np.exp(held(np.log(peaks + 1e-30), fall))
    level = traced(np.arange(len(loud)) * hop, loud)
    return lambda here: _gain(-duck.depth * level(np.arange(here.start, here.stop)))


def _silences(song: Song) -> list[Curve]:
    """What shuts all that sounds in the silences of a song, if it has any."""
    if not song.silences:
        return []
    seconds, open_ = [0.0], [1.0]
    for beat, beats in sorted(song.silences):
        start, back = song.seconds(beat), song.seconds(beat + beats)
        seconds += [start, start + SHUTS, back - OPENS, back]
        open_ += [1.0, 0.0, 0.0, 1.0]
    return [lambda here: np.interp(np.arange(here.start, here.stop) / RATE, seconds, open_)]


def _ridden(audio: Audio, level: float, *curves: Curve) -> Audio:
    """The audio at a level, under every hand that moves it."""

    def moved(here: slice, some: Audio) -> Audio:
        out = some * np.float32(level)
        for curve in curves:
            out *= curve(here)
        return out

    return each(audio, moved)


@dataclass
class _Strip:
    """A channel after its effects, and the faders that nobody has to move until it is heard."""

    audio: Audio
    faders: list[tuple[float, list[Curve]]]

    def sound(self) -> Audio:
        audio = self.audio
        for level, curves in self.faders:
            audio = _ridden(audio, level, *curves)
        return audio


def _add(audio: Audio, *places: tuple[Audio, float]) -> None:
    """The audio over what there is in some places, at a level in each, in one pass."""
    for here, some in flowing(audio):
        if some is not None:
            for place, level in places:
                place[:, here] += some * np.float32(level)


def _lacks(audio: Audio, to: Aim, amount: float) -> Audio:
    """What the audio lacks for the tone of a genre, 3 dB at most, or for the tone and the width of
    a file, 6 dB at most: then in two rows, the middle and the sides."""
    if to.sides is None:
        gap = to.curve - bands(audio)[1]
        return np.asarray(np.clip(smoothed(gap - gap[BODY].mean(), 5) * amount, -3, 3))
    now, sides = spread(audio)
    wanted = np.where(sides < EMPTY, sides, np.minimum(to.sides, 0))
    # Of a tone, what is in the middle is the rest of what is at the sides.
    middles = [10 * np.log10(1 + 10 ** (over / 10)) for over in (sides, wanted)]
    gap = to.curve - now
    tone = smoothed(gap - gap[BODY].mean() + middles[0] - middles[1], 3)
    wider = smoothed(wanted - sides, 3)
    wider = np.where(CENTRES < BASS, np.minimum(wider, 0), wider)
    tone, wider = (np.clip(moves * amount, -6, 6) for moves in (tone, wider))
    return np.stack([tone, tone + wider])


def master(audio: Audio, how: Master, song: Song) -> Audio:
    return pressed(audio, how, song)[0]


def pressed(audio: Audio, how: Master, song: Song, was: Press | None = None) -> tuple[Audio, Press]:
    """The master and what it came to, or as one before it `was`."""
    kind, bare = of_master(how), of_master(how, True)
    if was and was.kind != kind and was.bare != bare:
        was = None  # with other filters and no more it is the same one
    audio = run(audio, [low_cut(28, 1), *how.fx], song)
    to, loud = how.aim, how.loud
    match = (1.0 if how.like else 0.5) if how.match is None else how.match
    tone = np.zeros(0)
    if match:
        audio = wound(audio)
        tone = np.array(was.tone) if was else _lacks(audio, to, match)
        audio = shaped(audio, tone) if tone.ndim == 1 else halves(shaped(halves(audio), tone), 1)
    if how.fade:
        ends = [round(song.seconds(beat) * RATE) for beat in how.fade]

        def fade(here: slice) -> Audio:
            return np.interp(np.arange(here.start, here.stop), ends, [1, 0]) ** 1.7

        audio = _ridden(audio, 1, fade)
    audio = wound(audio)
    peak = was.peak if was else float(tops(audio, 64).max(initial=0)) + 1e-9
    push = float(db(how.drive))

    def driven(_: slice, some: Audio) -> Audio:
        some = some / peak
        # Only the tips bend: a wave at half its height passes almost straight.
        return np.tanh(some * push) / push if how.drive else some

    glued = compressor(audio, RATE, -11 + 20 * np.log10(peak), 1.4, 30, 200)
    del audio
    glued = wound(each(glued, driven))
    gain = was.gain if was else loud - loudness(glued)
    for _ in range(12):
        out = wound(limiter(_rounded(glued, gain, how.ceiling), RATE, how.ceiling - 0.1))
        miss = 0.0 if was else loud - loudness(out)
        if abs(miss) < 0.1 or gain > 30:
            break
        # What the limiter takes back has to be asked for again, and then some.
        gain += miss * 1.3
    return out, Press(kind, tone.tolist(), peak, float(gain), bare)


def _rounded(audio: Audio, gain: float, ceiling: float, knee: float = 0.65) -> Audio:
    """Turns it up and bends the tips over the knee, so that one drum does not make the limiter
    duck the band."""
    push, top = float(db(gain - ceiling)), float(db(ceiling))

    def curve(wave: Audio) -> Audio:
        wave = wave * push
        high = np.flatnonzero(np.abs(wave) > knee)
        tips = wave[high]
        size = knee + (1 - knee) * np.tanh((np.abs(tips) - knee) / (1 - knee))
        wave[high] = np.copysign(size, tips)
        return wave * top

    return bent(audio, curve)


def _aims(song: Song, arc: Mapping[str, Move]) -> Audio:
    """How loud each section is to be, against the loudest."""
    asked = np.array([sum(_both(arc[name])) / 2 for name, _ in song.sections])
    return np.asarray(asked - asked.max())


def arched(
    song: Song, parts: Mapping[str, Audio], arc: Mapping[str, Move], how: Balance | None
) -> list[Move]:
    """What moves each section, from what its parts stir to where the arc wants it."""
    where = looks(song, next(iter(parts.values())).shape[1])
    loud = np.zeros(len(where))
    for i, here in enumerate(where):
        faders = {n: how.levels[n] + how.rides[n][i] if how else 0.0 for n in parts}
        power = np.sum([some[:, here].sum(0) * db(2 * faders[n]) for n, some in parts.items()], 0)
        # As a meter does, without what is far under the rest.
        loud[i] = 10 * np.log10(power[power >= power.mean() / 10].mean() + 1e-20)
    aims = _aims(song, arc)
    moves = aims - loud
    moves = np.clip(moves - moves[aims.argmax()], -40, 24) - aims
    return [_moved(arc[n], by) for (n, _), by in zip(song.sections, moves.tolist(), strict=True)]


def off_arc(song: Song, made: Audio, arc: Mapping[str, Move]) -> list[float]:
    """How many LU each section lacks to be where the arc wants it, against the loudest."""
    spans = [[round(at * RATE) for at in span] for span in song.spans()]
    loud = np.array([loudness(between(made, a, b)) for a, b in spans])
    aims = _aims(song, arc)
    miss = aims - (loud - loud[aims.argmax()])
    return [float(some) if np.isfinite(some) else 0.0 for some in miss]


@dataclass
class Mixed:
    master: Audio
    stems: dict[str, Audio]  # as they sit in the mix, effects in and master out
    returns: dict[str, Audio]
    taken: dict[str, Any]  # or what the taker made of each: a return is `return-` and its name
    balance: Balance | None = None  # what the faders came to, when they were asked for
    left: Left | None = None  # all that another mix has to know to stay as this one


def _asked(arc: list[tuple[float, float]]) -> Audio:
    some = np.array(arc).mean(1)
    return np.asarray(some - some.max())


def _held(moves: list[Move], arc: list[tuple[float, float]], was: Left) -> list[Move]:
    """What moves each section as it did, and by as much more as the arc now asks for."""
    if not was.moves:
        return moves
    if arc == was.arc:
        return [*was.moves]
    here = [i for i, pair in enumerate(was.moves) if not np.isnan(pair[0])]
    now, then = [arc[i] for i in here], [was.arc[i] for i in here]
    more = np.mean(now, 1) - np.mean(then, 1)
    if np.all(np.abs(more) > 1e-6):  # it was written again, and what counts is the shape
        more = _asked(now) - _asked(then)
    out = {
        i: _moved(arc[i], sum(was.moves[i]) / 2 + float(by) - sum(arc[i]) / 2)
        for i, by in zip(here, more, strict=True)
    }
    # A section that was not there moves as it would alone, and as much more as the rest do.
    by = float(np.mean([sum(_both(out[i])) - sum(_both(moves[i])) for i in here])) / 2
    return [out[i] if i in out else _moved(move, by) for i, move in enumerate(moves)]


def mixdown(
    song: Song, desk: Desk, takes: Mapping[str, Audio], taker: Taker | None = None,
    was: Left | None = None,
) -> Mixed:  # fmt: skip
    """Every channel through its effects to the master. What was rendered is mixed on tapes, some
    parts at once, each in a process of its own. With a `taker`, each stem and each return goes
    to it there, at its whole length and to be heard once, and what it makes of it is in `taken`.
    What another mix `was` left stays there, but for who has changed."""
    if set(desk.channels) != set(takes):
        raise ValueError(f"tracks and channels differ: {set(desk.channels) ^ set(takes)}")
    if wrong := desk.wrong(song):
        raise ValueError(wrong)
    import_module("scipy.signal")  # all need the filters: once here, and not in each process
    size = getattr(takes, "size", 0) or next(iter(takes.values())).shape[1]
    # What was rendered is read from the disk by slices, and what somebody holds is an array.
    take: Callable[[str], Audio] = getattr(takes, "tape", takes.__getitem__)
    taped = hasattr(takes, "tape")
    names, starts = [name for name, _ in song.sections], [at for _, at in song.sections] or [0.0]
    there = was.sections if was else []
    was = was.formed(names) if was else None
    kinds = {name: of_channel(song, name, channel) for name, channel in desk.channels.items()}
    bares = {name: of_channel(song, name, one, True) for name, one in desk.channels.items()}
    rooms = {name: of_chain(chain) for name, chain in desk.returns.items()}
    # Who sounds as it did is as loud as it was, though now it plays more, or less.
    louds = {
        name: was.channels[name].loud for name, kind in kinds.items()
        if was and was.as_loud(name, kind, bares[name])
    }  # fmt: skip
    ends = [*starts, song.end]
    left = Left(names, [song.seconds(at) for at in ends], ends, song.key)
    left.pushed = pushes_of(desk)
    wishes = {name: c.heard for name, c in desk.channels.items() if c.heard is not None}
    scenes = [_scenes([desk.scenes.get(n, 0.0) for n in names], song)] if desk.scenes else []
    later = bool(wishes or desk.arc)  # its faders come from what all of them sound like
    push: dict[str, list[Curve]] = {}
    ready: dict[str, _Strip] = {}

    # What passes by an effect that somebody wrote stays in this process, until it is known to leave
    # nothing behind: its noise may go on from one part to the next, and each process would begin
    # with the same one.
    chains = [
        *((name, channel.fx) for name, channel in desk.channels.items()),
        *((RETURN + name, chain) for name, chain in desk.returns.items()),
        *((BUS + name, bus.fx) for name, bus in desk.buses.items()),
    ]
    theirs = {name: [some for some in chain if not ours(some)] for name, chain in chains}
    heavy = {name for name, some in theirs.items() if some}
    pair = at_once(effect for some in theirs.values() for effect in some)

    # The ones that push others down come first, and a push is worked out in its order.
    keys = {duck.by for some in desk.pushed.values() for duck in some}
    order = sorted(desk.channels, key=lambda name: name not in keys)
    # What goes to each return and to each bus, until it is there.
    owed = {RETURN + to: {n for n, c in desk.channels.items() if to in c.sends}
            for to in desk.returns}  # fmt: skip
    buses = sorted({channel.bus for channel in desk.channels.values()} - {""})
    owed |= {BUS + to: {n for n, c in desk.channels.items() if c.bus == to} for to in buses}

    def waits(name: str) -> bool:
        if name in desk.channels:
            return name in desk.pushed and name not in push
        return bool(owed[name])

    def each_of[Made](
        work: Callable[[str], Made], names: Iterable[str]
    ) -> Iterator[tuple[str, Made]]:
        # An array would have to travel from one process to another, and a tape does not.
        if taped:
            here = () if pair else heavy
            return aside(work, names, here=here, waits=waits, heavy=heavy, pair=pair)
        return ((name, work(name)) for name in names)

    def played(name: str) -> tuple[Audio, float]:
        """The part after its effects, and how loud it came out of them."""
        channel = desk.channels[name]
        audio = wound(_panned(run(take(name), channel.fx, song), channel.pan))
        loud = louds[name] if name in louds else loudness(audio)
        if not np.isfinite(loud):
            raise ValueError(f"channel {name} came out of its effects silent")
        return audio, loud

    def strip(name: str, audio: Audio, loud: float) -> _Strip:
        channel = desk.channels[name]
        left.channels[name] = Fader(kinds[name], loud, channel.heard, bare=bares[name])
        if wishes:  # its level and what moves it come later, over what is solved
            faders = [(db(REFERENCE - loud), scenes)]
        else:
            rides = [_curve(channel.ride, song)] if channel.ride else []
            faders = [(db(REFERENCE + channel.level - loud), [*scenes, *rides])]
        if name in push:
            faders.append((1, push[name]))
        return _Strip(audio, faders)

    def ridden(name: str, audio: Audio, loud: float) -> _Strip:
        """Its strip, and once all that push are there, what they do to the others."""
        if name not in ready:
            ready[name] = strip(name, audio, loud)
        if not push and keys <= ready.keys():
            pushes()
        return ready[name]

    def pushes() -> None:
        struck = {name: _blow(ready[name].sound()) for name in sorted(keys)}
        left.blows = {name: blow for name, (_, blow) in struck.items()}
        if was:
            left.blows |= {name: was.blows[name] for name in keys & louds.keys() & was.blows.keys()}
        for name, ducks in desk.pushed.items():
            push[name] = [_ducking(struck[duck.by][0], left.blows[duck.by], duck) for duck in ducks]
            if name in ready:
                ready[name].faders.append((1, push[name]))

    silences = _silences(song)

    def handed(name: str, sound: Audio) -> Any:
        sound = _ridden(sound, 1, *silences) if silences else sound
        return taker(name, sound) if taker else wound(sound)

    def plain(name: str) -> tuple[Any, float, Any]:
        """All of it: the part before its faders, how loud it is there, and what is made of it."""
        if name in ready:
            return None, 0.0, handed(name, ready[name].sound())
        audio, loud = played(name)
        return audio, loud, handed(name, strip(name, audio, loud).sound())

    def stirred(name: str) -> tuple[Audio, float, Audio]:
        audio, loud = (ready[name].audio, 0.0) if name in ready else played(name)
        return audio, loud, excites((ready.get(name) or strip(name, audio, loud)).sound())

    def room() -> Any:
        return Tape((2, size)) if taped else np.zeros((2, size), np.float32)

    sent = {name: room() for name in desk.returns}
    groups = {name: room() for name in buses}
    total = room()

    def last(name: str) -> tuple[Audio, float, Any]:
        """A return or a bus: none of them waits for another."""
        if name.startswith(BUS):
            bus = desk.buses[name.removeprefix(BUS)]
            return wound(run(groups[name.removeprefix(BUS)], bus.fx, song)), db(bus.gain), None
        # A return is as loud as what was sent to it, so that a send reads in dB for any space.
        name_ = name.removeprefix(RETURN)
        dry = sent[name_]
        out = wound(run(dry, desk.returns[name_], song))
        kind, level = was.returns.get(name_, ("", 1.0)) if was else ("", 1.0)
        if kind != rooms[name_]:
            heard = loudness(out)
            level = db(loudness(dry) - heard) if np.isfinite(heard) else 1.0
        return out, level, handed(name, _ridden(out, level))

    if keys & desk.pushed.keys():  # one that pushes and is pushed cannot be done in one go
        for name, some in each_of(played, order[: len(keys)]):
            ready[name] = strip(name, *some)
        pushes()
    balance = None
    if later:
        stirs = {}
        for name, (audio, loud, stirs[name]) in each_of(stirred, order):
            ridden(name, audio, loud)
        balance = balanced(song, stirs, wishes) if wishes else None
        sounds = sounded(song, stirs)
        if balance and was:
            balance = was.balance(balance, wishes, sounds, toned(song, stirs, was.press.tone))
        if balance:
            fixed = [name for name in balance.rides if desk.channels[name].still]
            balance.rides |= {name: [0.0] * len(balance.rides[name]) for name in fixed}
            for name, one in left.channels.items():
                one.level, one.rides = balance.levels[name], balance.rides[name]
                one.sounds = sounds[name]
            if was:
                was.put_back(left)
                balance.levels |= {name: one.level for name, one in left.channels.items()}
        arc = []
        if desk.arc:
            left.arc = [_both(desk.arc[name]) for name in names]
            moves = arched(song, stirs, desk.arc, balance)
            moves = _held(moves, left.arc, was) if was else moves
            left.moves = [_both(move) for move in moves]
            arc = [_scenes(moves, song)]
        for name, part in ready.items():
            rides = [] if desk.channels[name].still else [*arc]
            if balance:
                rides.append(_steps(balance.rides[name], song, there))
                if desk.channels[name].ride:
                    rides.append(_curve(desk.channels[name].ride, song))
            part.faders.append((db(balance.levels[name]) if balance else 1, rides))
    taken: dict[str, Any] = {}
    for name, (audio, loud, made) in each_of(
        lambda name: plain(name) if name in desk.channels else last(name), [*order, *owed]
    ):
        if not name.startswith(BUS):
            taken[name] = made
        if name in owed:
            if name.startswith(RETURN):
                left.returns[name.removeprefix(RETURN)] = rooms[name.removeprefix(RETURN)], loud
            _add(audio, (total, loud))
            continue
        channel, part = desk.channels[name], ridden(name, audio, loud)
        places = [(groups[channel.bus] if channel.bus else total, 1.0)]
        _add(part.sound(), *places, *((sent[to], db(level)) for to, level in channel.sends.items()))
        for others in owed.values():
            others.discard(name)
        if push or not keys:  # nobody else needs it
            ready.pop(name)
    ready.clear()
    sent.clear()
    groups.clear()
    del audio, part
    press = was.press if was else None
    risen = bool(was and was.moves and desk.arc)
    if was and risen:
        left.rounds = was.rounds
        for miss in left.rounds:
            total = wound(_ridden(total, 1, _scenes(miss, song)))
    made, left.press = pressed(total, desk.master, song, press)
    for _ in range(ROUNDS if desk.arc and not risen else 0):
        # What the master holds down in the loud sections is asked for again.
        miss = off_arc(song, made, desk.arc)
        if max(map(abs, miss)) < NEAR:
            break
        left.rounds.append(miss)
        total = wound(_ridden(total, 1, _scenes(miss, song)))
        made, left.press = pressed(total, desk.master, song, press)
    if balance:
        for name, tones in toned(song, stirs, left.press.tone).items():
            left.channels[name].toned = tones
    made = wound(_ridden(made, 1, *silences)) if silences else made
    end = _last_sound(made)
    if desk.master.length:
        end = min(end, round(desk.master.length * RATE))
    made = between(made, 0, end)
    if desk.master.length:
        made = _lasting(made, round(desk.master.length * RATE))
    if taker:  # who takes the parts one by one does not want all of the master at once either
        return Mixed(made, {}, {}, taken, balance, left)
    kept = {name: whole(between(audio, 0, end)) for name, audio in taken.items()}
    stems = {name: kept[name] for name in desk.channels}
    returns = {name: kept[f"return-{name}"] for name in desk.returns}
    return Mixed(whole(made), stems, returns, {}, balance, left)


def _lasting(audio: Audio, size: int) -> Audio:
    """Just so many samples of it: what rings over the end is let go before, and what ends
    before has silence after it."""
    out = np.zeros((audio.shape[0], size), np.float32)
    some = whole(audio)[:, :size]
    out[:, : some.shape[1]] = some
    if some.shape[1] == size:
        down = np.cos(np.linspace(0, np.pi / 2, round(LET_GO * RATE), dtype=np.float32)) ** 2
        out[:, size - len(down) :] *= down
    return out


def _last_sound(audio: Audio, floor: float = -66.0, rest: float = 0.4) -> int:
    """Where to cut: `rest` seconds after the last sample over `floor` dBFS."""
    size = audio.shape[1]
    for here in reversed(list(sounding(audio))):
        loud = np.flatnonzero(np.abs(audio[:, here]).max(0) > db(floor))
        if len(loud):
            return min(size, here.start + int(loud[-1]) + round(rest * RATE))
    return size
