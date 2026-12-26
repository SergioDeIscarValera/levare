"""The desk: levels in LU, sends, buses, ducking and a master that lands on its loudness."""

import tempfile
from collections import deque
from collections.abc import Callable, Iterable, Iterator, Mapping
from concurrent.futures import Future, ThreadPoolExecutor
from contextlib import ExitStack
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from scipy import signal

from levare import aim, engine
from levare.aim import BASS, BODY, CENTRES, EMPTY, Aim, bands, halves, spread
from levare.balance import Balance, Wish, balanced, excites, looks
from levare.dsp import (
    HANDS,
    Audio,
    bent,
    convolved,
    silence,
    sounding,
    tops,
)
from levare.dynamics import compressor, held, limiter
from levare.engine import RATE
from levare.fx import Effect, db, low_cut, run
from levare.loudness import loudness
from levare.score import Song

REFERENCE = -20.0  # LUFS a channel at level 0 plays at, before the master
NEAR, ROUNDS = 0.5, 3  # LU that a section may be off its arc, and how many times it is put right

type Curve = Callable[[slice], Audio]  # the gain over some of the samples
type Taker = Callable[[str, Audio], object]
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
    lufs: float | None = None  # -12, or as loud as `like`
    ceiling: float = -1.0
    genre: str = "pop"
    match: float | None = None  # how much of the way: half to a genre, and all to `like`
    drive: float = 1.5
    fx: list[Effect] = field(default_factory=list)
    fade: tuple[float, float] | None = None  # beats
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
    ducks: dict[str, Duck] = field(default_factory=dict)
    # dB of the whole band by section, one value or (from, to): how the piece breathes.
    scenes: dict[str, Move] = field(default_factory=dict)
    # Or how loud each section comes out, in LU under the loudest: 0 for that one, every one named.
    arc: dict[str, Move] = field(default_factory=dict)
    master: Master = field(default_factory=Master)

    def wrong(self, song: Song) -> str:
        """What does not fit together in it, in a sentence, or nothing: before anybody plays."""
        names = [name for name, _ in song.sections]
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
        named: list[tuple[str, set[str], Iterable[str]]] = [
            ("sections", {*self.scenes, *self.arc}, names),
            ("returns", {where for channel in channels for where in channel.sends}, self.returns),
            ("buses", {channel.bus for channel in channels if channel.bus}, self.buses),
            ("channels", {*self.ducks, *(duck.by for duck in self.ducks.values())}, self.channels),
        ]
        for what, asked, there in named:
            if lost := asked - set(there):
                return f"no such {what}: {', '.join(sorted(lost))}. There are {[*there]}"
        return ""


def _panned(audio: Audio, pan: float) -> Audio:
    if not pan:
        return audio
    # A balance would lose one side of a stereo part: the far side folds into the near one.
    angle = abs(pan) * np.pi / 2
    near, far = (1, 0) if pan > 0 else (0, 1)
    out = silence(audio)
    for here in sounding(audio):
        out[near, here] = audio[near, here] + audio[far, here] * float(np.sin(angle) * 0.7)
        out[far, here] = audio[far, here] * float(np.cos(angle))
    return out


def _gain(level: Audio) -> Audio:
    """Decibels to gain, in single precision: a power of ten is slow in double."""
    return np.exp((level * (np.log(10) / 20)).astype(np.float32))


def _curve(points: list[tuple[float, float]], song: Song) -> Curve:
    times = [song.seconds(beat) for beat, _ in points]
    levels = [level for _, level in points]
    return lambda here: _gain(np.interp(np.arange(here.start, here.stop) / RATE, times, levels))


def _scenes(levels: Iterable[Move], song: Song) -> Curve:
    ends = [start for _, start in song.sections[1:]] + [song.end]
    points = []
    for (_, start), end, level in zip(song.sections, ends, levels, strict=True):
        first, last = _both(level)
        points += [(start - 0.05 if start else 0, first), (end - 0.1, last)]
    return _curve(points, song)


def _both(level: Move) -> tuple[float, float]:
    return level if isinstance(level, tuple) else (level, level)


def _moved(level: Move, by: float) -> Move:
    first, last = _both(level)
    return first + by, last + by


def _steps(rides: list[float], song: Song) -> Curve:
    """A fader that gets to its place in each section during the last beat of the one before."""
    starts = [start for _, start in song.sections] or [0.0]
    ends = [start - 1 for start in starts[1:]] + [song.end]
    places = zip(starts, ends, rides, strict=True)
    return _curve([(b, ride) for a, z, ride in places for b in (a, max(a, z))], song)


def _ducking(key: Audio, duck: Duck) -> Curve:
    hop = 64
    peaks = tops(key[:, : key.shape[1] // hop * hop], hop).max(0).astype(np.float64)
    peaks = np.minimum(1, peaks / (np.percentile(peaks[peaks > 1e-4], 90) + 1e-9))
    fall = hop / RATE / (duck.release / 1000)
    level = np.exp(held(np.log(peaks + 1e-30), fall))
    at = np.arange(len(level)) * hop
    return lambda here: _gain(-duck.depth * np.interp(np.arange(here.start, here.stop), at, level))


def _ridden(audio: Audio, level: float, *curves: Curve) -> Audio:
    """The audio at a level, under every hand that moves it."""
    out = silence(audio)
    for here in sounding(audio):
        out[:, here] = audio[:, here] * np.float32(level)
        for curve in curves:
            out[:, here] *= curve(here)
    return out


def _add(total: Audio, audio: Audio, level: float = 1.0) -> None:
    for here in sounding(audio):
        total[:, here] += audio[:, here] * np.float32(level)


def _matched(audio: Audio, to: Aim, amount: float) -> Audio:
    """The audio with the tone of a genre, 3 dB at most, or with the tone and the width of a file,
    6 dB at most."""
    if to.sides is None:
        gap = to.curve - bands(audio)[1]
        return _toned(audio, np.clip(_smooth(gap - gap[BODY].mean(), 5) * amount, -3, 3))
    now, sides = spread(audio)
    wanted = np.where(sides < EMPTY, sides, np.minimum(to.sides, 0))
    # Of a tone, what is in the middle is the rest of what is at the sides.
    middles = [10 * np.log10(1 + 10 ** (over / 10)) for over in (sides, wanted)]
    gap = to.curve - now
    tone = _smooth(gap - gap[BODY].mean() + middles[0] - middles[1], 3)
    wider = _smooth(wanted - sides, 3)
    wider = np.where(CENTRES < BASS, np.minimum(wider, 0), wider)
    tone, wider = (np.clip(moves * amount, -6, 6) for moves in (tone, wider))
    centre, side = _toned(halves(audio), np.stack([tone, tone + wider]))
    return np.stack([centre + side, centre - side])


def _smooth(gap: Audio, many: int) -> Audio:
    return np.convolve(np.pad(gap, many // 2, "edge"), np.ones(many) / many, "valid")


def _toned(audio: Audio, gains: Audio) -> Audio:
    """The audio with so many dB more in each band, or in each band of each channel."""
    grid = np.linspace(0, RATE / 2, 2049)
    at, bend = np.log2(np.maximum(grid, 20)), np.log2(CENTRES)
    taps = [
        signal.firwin2(4097, grid, db(np.interp(at, bend, row)), fs=RATE)
        for row in np.atleast_2d(gains)
    ]
    return convolved(audio, np.stack(taps), early=2048)


def master(audio: Audio, how: Master, song: Song) -> Audio:
    audio = run(audio, [low_cut(28, 1), *how.fx], song)
    to, loud = how.aim, how.loud
    match = (1.0 if how.like else 0.5) if how.match is None else how.match
    if match:
        audio = _matched(audio, to, match)
    if how.fade:
        ends = [round(song.seconds(beat) * RATE) for beat in how.fade]

        def fade(here: slice) -> Audio:
            return np.interp(np.arange(here.start, here.stop), ends, [1, 0]) ** 1.7

        audio = _ridden(audio, 1, fade)
    peak = float(tops(audio, 64).max(initial=0)) + 1e-9
    glued = compressor(audio, RATE, -11 + 20 * np.log10(peak), 1.4, 30, 200)
    del audio
    # Only the tips bend: a wave at half its height passes almost straight.
    push = float(db(how.drive))
    for here in sounding(glued):
        glued[:, here] /= peak
        if how.drive:
            glued[:, here] = np.tanh(glued[:, here] * push) / push
    gain = loud - loudness(glued)
    for _ in range(12):
        out = limiter(_rounded(glued, gain, how.ceiling), RATE, how.ceiling - 0.1)
        miss = loud - loudness(out)
        if abs(miss) < 0.1 or gain > 30:
            break
        # What the limiter takes back has to be asked for again, and then some.
        gain += miss * 1.3
    return out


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
    starts = [round(song.seconds(start) * RATE) for _, start in song.sections]
    ends = [*starts[1:], round(song.seconds(song.end) * RATE)]
    loud = np.array([loudness(made[:, a:b]) for a, b in zip(starts, ends, strict=True)])
    aims = _aims(song, arc)
    miss = aims - (loud - loud[aims.argmax()])
    return [float(some) if np.isfinite(some) else 0.0 for some in miss]


@dataclass
class Mixed:
    master: Audio
    stems: dict[str, Audio]  # as they sit in the mix, effects in and master out
    returns: dict[str, Audio]
    balance: Balance | None = None  # what the faders came to, when they were asked for


class _Shelf:
    """Where the parts wait, on the disk, until all of them have been heard: a balance needs them
    all, and they would not fit in memory together."""

    def __enter__(self) -> "_Shelf":
        engine.CACHE.mkdir(parents=True, exist_ok=True)
        self.folder = tempfile.TemporaryDirectory(dir=engine.CACHE)
        self.stirs: dict[str, Audio] = {}
        return self

    def __exit__(self, *_: object) -> None:
        self.folder.cleanup()

    def put(self, name: str, audio: Audio) -> Audio:
        self.stirs[name] = excites(audio)
        np.save(Path(self.folder.name) / f"{name}.npy", audio)
        return self.stirs[name]

    def get(self, name: str) -> Audio:
        return np.asarray(np.load(Path(self.folder.name) / f"{name}.npy", mmap_mode="r"))


def _in_turn(
    pool: ThreadPoolExecutor, work: Callable[[str], Audio], names: Iterable[str]
) -> Iterator[tuple[str, Audio]]:
    """What the work makes of each name, in order. Two may wait for a slow one, and no more: each
    takes memory."""
    going: deque[tuple[str, Future[Audio]]] = deque()
    for name in names:
        going.append((name, pool.submit(work, name)))
        if len(going) == HANDS + 2:
            first, made = going.popleft()
            yield first, made.result()
    while going:
        first, made = going.popleft()
        yield first, made.result()


def mixdown(
    song: Song, desk: Desk, takes: Mapping[str, Audio], taker: Taker | None = None
) -> Mixed:
    """Every channel through its effects to the master. With a `taker`, each stem and each return
    is handed to it when it is done and let go, at its whole length: 20 parts of some minutes do
    not have to be in memory together."""
    if set(desk.channels) != set(takes):
        raise ValueError(f"tracks and channels differ: {set(desk.channels) ^ set(takes)}")
    if wrong := desk.wrong(song):
        raise ValueError(wrong)
    size = getattr(takes, "size", 0) or next(iter(takes.values())).shape[1]
    names = [name for name, _ in song.sections]
    wishes = {name: c.heard for name, c in desk.channels.items() if c.heard is not None}
    scenes = [_scenes([desk.scenes.get(n, 0.0) for n in names], song)] if desk.scenes else []
    waits = bool(wishes or desk.arc)  # its faders come from what all of them sound like
    push: dict[str, Curve] = {}
    done: dict[str, Audio] = {}
    kept: dict[str, Audio] = {}

    def strip(name: str) -> Audio:
        channel = desk.channels[name]
        audio = _panned(run(takes[name], channel.fx, song), channel.pan)
        heard = loudness(audio)
        if not np.isfinite(heard):
            raise ValueError(f"channel {name} came out of its effects silent")
        if wishes:  # its level and what moves it come later, over what is solved
            return _ridden(audio, db(REFERENCE - heard), *scenes)
        rides = [_curve(channel.ride, song)] if channel.ride else []
        return _ridden(audio, db(REFERENCE + channel.level - heard), *scenes, *rides)

    def give(name: str, audio: Audio) -> Audio:
        if taker:
            taker(name, audio)
        else:
            kept[name] = audio
        return audio

    def finish(name: str) -> Audio:
        audio = done.pop(name) if name in done else strip(name)
        audio = _ridden(audio, 1, push[name]) if name in push else audio
        return audio if waits else give(name, audio)

    sent = {name: np.zeros((2, size), np.float32) for name in desk.returns}
    groups = {c.bus: np.zeros((2, size), np.float32) for c in desk.channels.values()}
    total = groups.pop("", None)
    total = np.zeros((2, size), np.float32) if total is None else total

    def wet(name: str) -> Audio:
        # A return is as loud as what was sent to it, so that a send reads in dB for any space.
        dry = loudness(sent[name])
        out = run(sent.pop(name), desk.returns[name], song)
        heard = loudness(out)
        level = db(dry - heard) if np.isfinite(heard) else 1.0
        return give(f"return-{name}", _ridden(out, level))

    with ThreadPoolExecutor(HANDS) as pool, ExitStack() as held_back:
        # The ones that push others down come first, and a push is worked out in its order.
        keys = {duck.by for duck in desk.ducks.values()}
        done.update(_in_turn(pool, strip, [name for name in desk.channels if name in keys]))
        for name, duck in desk.ducks.items():
            push[name] = _ducking(done[duck.by], duck)
            if name in done:
                done[name] = _ridden(done[name], 1, push.pop(name))
        order = sorted(desk.channels, key=lambda name: name not in keys)
        parts = _in_turn(pool, finish, order)
        balance = None
        if waits:
            shelf = held_back.enter_context(_Shelf())
            for _ in _in_turn(pool, lambda name: shelf.put(name, finish(name)), order):
                pass
            found = balance = balanced(song, shelf.stirs, wishes) if wishes else None
            arc = [_scenes(arched(song, shelf.stirs, desk.arc, found), song)] if desk.arc else []

            def placed(name: str) -> Audio:
                if not found:
                    return give(name, _ridden(shelf.get(name), 1, *arc))
                rides = [*arc, _steps(found.rides[name], song)]
                if desk.channels[name].ride:
                    rides.append(_curve(desk.channels[name].ride, song))
                return give(name, _ridden(shelf.get(name), db(found.levels[name]), *rides))

            parts = _in_turn(pool, placed, order)
        for name, audio in parts:
            channel = desk.channels[name]
            _add(groups[channel.bus] if channel.bus else total, audio)
            for where, level in channel.sends.items():
                _add(sent[where], audio, db(level))
        for _, audio in _in_turn(pool, wet, desk.returns):
            _add(total, audio)
    del audio
    for bus in sorted(groups):
        _add(total, run(groups.pop(bus), desk.buses[bus].fx, song), db(desk.buses[bus].gain))
    made = master(total, desk.master, song)
    for _ in range(ROUNDS if desk.arc else 0):
        # What the master holds down in the loud sections is asked for again.
        miss = off_arc(song, made, desk.arc)
        if max(map(abs, miss)) < NEAR:
            break
        total = _ridden(total, 1, _scenes(miss, song))
        made = master(total, desk.master, song)
    end = _last_sound(made)
    stems = {name: kept[name][:, :end] for name in desk.channels if name in kept}
    returns = {n: kept[f"return-{n}"][:, :end] for n in desk.returns if f"return-{n}" in kept}
    return Mixed(made[:, :end], stems, returns, balance)


def _last_sound(audio: Audio, floor: float = -66.0, rest: float = 0.4) -> int:
    """Where to cut: `rest` seconds after the last sample over `floor` dBFS."""
    size = audio.shape[1]
    for here in reversed(list(sounding(audio))):
        loud = np.flatnonzero(np.abs(audio[:, here]).max(0) > db(floor))
        if len(loud):
            return min(size, here.start + int(loud[-1]) + round(rest * RATE))
    return size
