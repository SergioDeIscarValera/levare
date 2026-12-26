"""Turns a voice into a line of a score: somebody hums, sings or whistles a tune into a telephone,
and out come its notes, its beat, its bars, its key and the chords that would carry it.

Nobody sings in tune, nor in time, and nobody has to. Each step looks for the one row of choices
that costs least, added up along the whole tune: the pitch of the voice, where one note ends and
the next begins, the notes that were meant and not the ones that came out, and the rhythm that
somebody would have written. What people usually write tells them apart, learnt from 2,500 tunes by
`tools/learn/humming.py`.
"""

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np
from scipy import ndimage, signal

from levare import taste
from levare.clay import letters
from levare.dsp import Audio, middle
from levare.engine import RATE
from levare.errors import LevareError
from levare.files import load
from levare.harmony import progression
from levare.hear import Count, octave
from levare.score import NAMES, Track
from levare.taste import Key
from levare.tones import HOP, SLOW

type Table = Any

DATA = Path(__file__).parent / "data" / "humming.npz"
SLOWED = RATE // SLOW
LOOK = 512  # samples of a look at the pitch, at the slow rate
LOW, HIGH, FINE = 38, 98, 5  # the pitches of a voice or a whistle, and the parts of a semitone
GRID = LOW + np.arange((HIGH - LOW) * FINE + 1) / FINE
LONGEST = 2.6  # seconds of one note
METERS = ((4, 1.0), (3, 1.0), (3, 1.5))  # beats in a bar and beats in a pulse, as in `taste`
PLACES = tuple(round(4 * beats) for beats, _ in METERS)  # sixteenths in each bar
STEPS = 32  # and in the longest way from one note to the next
TEMPOS = np.geomspace(48, 208, 52)
OFFS = np.arange(-20, 21) / 20  # semitones that a voice may be off
MISS, LOST = 0.28, 8.0  # semitones that a note misses, and what the wildest one costs
DRIFT = 0.12  # semitones that a voice goes off from one note to the next
LOOSE = 0.055  # seconds that a note falls out of its place, and a share of its length
USUAL = 1.6  # how much what people write weighs against what was sung
FEWEST = 4  # notes
DOUBT = 0.08  # the chance from which another way to count is worth a word
EXTRA = 9  # signs that do not depend on the place


@dataclass
class Hummed:
    seconds: float
    sung: Table  # each note as it was sung: when it begins, when it ends and its pitch
    bpm: float
    beats: int  # in a bar
    key: Key
    line: str  # whole bars, as `Track.line` and `mould` read them
    chords: str
    one: float  # a second where a bar begins
    sure: float
    others: tuple[Count, ...]

    @property
    def bars(self) -> int:
        return self.chords.count("|") + 1

    def told(self) -> str:
        minutes, seconds = divmod(round(self.seconds), 60)
        out = [
            f"{minutes}:{seconds:02d}, {len(self.sung)} notes, {self.bpm:.0f} bpm, "
            f"{self.beats}/4, {self.key.letter} {self.key.name}, {self.bars} bars. "
            f"One of them begins at {self.one:.2f} s.",
        ]
        if self.others:
            out.append(f"{self.sure:.0%} sure of the beat and the bars. Or else:")
            out += [
                f"  {o.chance:3.0%}  {o.bpm:.0f} bpm, {o.meter}/4, a bar at {o.one:.2f} s: "
                f"--bpm {o.bpm:.0f} --beats {o.meter} --one {o.one:.2f}"
                for o in self.others
            ]
        return "\n".join([*out, "", f"tune    {self.line}", f"chords  {self.chords}"])


def hum(
    path: Path,
    audio: Audio | None = None,
    bpm: float | None = None,
    beats: int | None = None,
    one: float | None = None,
    key: str = "",
) -> Hummed:
    """The tune that somebody hums, sings or whistles alone. For who knows them: its tempo, the
    beats in a bar, a second where some bar begins and the key."""
    audio = load(path) if audio is None else audio
    if not audio.size or np.abs(audio).max() < 1e-3:
        raise LevareError(f"nothing sounds in {path}")
    mono = signal.resample_poly(middle(audio), 1, SLOW).astype(np.float32)
    sung = notes(mono)
    if len(sung) < FEWEST:
        raise LevareError(f"{len(sung)} notes are sung in {path}: a tune needs {FEWEST}")
    written, inside = meant(sung, taste.key(key) if key else None)
    ways = counted(sung[:, 0], written, inside, bpm, beats, one)
    way = ways[0]
    many = round(METERS[way.meter][0])
    line, bars = _line(way, _lengths(sung, way), written, inside)
    chords = carried(line, bars, many, inside)
    others = [w.said(sung) for w in ways[1:4] if w.chance > DOUBT]
    return Hummed(
        *(audio.shape[1] / RATE, sung, way.said(sung).bpm, many, inside, line, chords),
        *(way.said(sung).one, way.chance, tuple(others)),
    )


@lru_cache(maxsize=1)
def known() -> dict[str, Table]:
    with np.load(DATA) as kept:
        return {name: kept[name].astype(float) for name in kept.files}


# The voice.


def notes(mono: Audio) -> Table:
    """The notes of one voice alone: when each begins and ends, in seconds, and its pitch."""
    odd, loud = salience(mono)
    return _cut(_followed(odd, loud), _risen(mono, len(odd)))


def salience(mono: Audio) -> tuple[Table, Table]:
    """For each look and each pitch, how unlike itself the wave is one period later, as in YIN: 0
    where it repeats. And how loud each look is."""
    most = int(SLOWED / (440 * 2 ** ((LOW - 69.5) / 12))) + 2
    many, size = len(mono) // HOP + 1, LOOK + most
    padded = np.pad(mono, ((LOOK + most) // 2, 2 * size)).astype(np.float64)
    runs = np.lib.stride_tricks.sliding_window_view(padded, size)[::HOP][:many]
    both = np.fft.irfft(np.conj(np.fft.rfft(runs[:, :LOOK], 2048)) * np.fft.rfft(runs, 2048), 2048)
    so_far = np.concatenate([np.zeros((many, 1)), np.cumsum(runs**2, 1)], 1)
    energy = so_far[:, LOOK : LOOK + most] - so_far[:, :most]
    unlike = np.maximum(energy[:, :1] + energy - 2 * both[:, :most], 0)
    mean = np.cumsum(unlike, 1) / np.maximum(np.arange(most), 1)
    unlike = unlike / (mean + 1e-12)
    # A parabola through three lags says what is between them.
    lags = SLOWED / (440 * 2 ** ((GRID - 69) / 12))
    near = np.round(lags).astype(int)
    a, b, c = unlike[:, near - 1], unlike[:, near], unlike[:, near + 1]
    off = lags - near
    out = b + off * (c - a) / 2 + off**2 * (a - 2 * b + c) / 2
    return np.clip(out, 0, 1.5), np.sqrt(energy[:, 0] / LOOK)


def _followed(odd: Table, loud: Table) -> Table:
    """The pitch of the voice at each look, and 0 where there is none: it slides, and seldom
    jumps."""
    many, pitches = odd.shape
    level = np.clip(1 + 20 * np.log10(loud / np.percentile(loud, 95) + 1e-9) / 45, 0, 1)
    cost = odd + 0.3 * (1 - level)[:, None]
    slides = np.arange(-12, 13)
    best = np.zeros(pitches + 1)
    back = np.zeros((many, pitches + 1), int)
    here = np.arange(pitches)
    for t in range(many):
        padded = np.pad(best[:-1], 12, constant_values=np.inf)
        ways = np.stack([padded[12 + s : 12 + s + pitches] + 0.04 * abs(s) for s in slides])
        slide = ways.argmin(0)
        value, came = ways[slide, here], here + slides[slide]
        top = int(best[:-1].argmin())
        for other, price in ((top, best[top] + 1.2), (pitches, best[-1] + 0.6)):
            came = np.where(price < value, other, came)
            value = np.minimum(value, price)
        hush = best[top] + 0.6 < best[-1]
        back[t, :-1], back[t, -1] = came, top if hush else pitches
        best = np.append(value + cost[t], min(best[-1], best[top] + 0.6) + 0.45)
    path = [int(best.argmin())]
    for t in range(many - 1, 0, -1):
        path.append(back[t, path[-1]])
    return np.append(GRID, 0)[np.array(path[::-1])]


def _risen(mono: Audio, many: int) -> Table:
    """How much begins at each look, from 0 to about 1: a consonant, a new breath."""
    size = 512
    runs = np.lib.stride_tricks.sliding_window_view(np.pad(mono, (size // 2, size)), size)
    power = np.abs(np.fft.rfft(runs[::HOP][:many] * np.hanning(size), axis=1)) ** 2
    edges = np.unique(np.geomspace(3, size // 2, 20).astype(int))
    level = np.add.reduceat(power[:, : edges[-1]], edges[:-1], axis=1)
    level = np.log10(level / (power.sum(1).max() + 1e-12) + 1e-6)
    out = np.zeros(many)
    out[3:-3] = np.maximum(level[6:] - level[:-6], 0).mean(1)
    out = ndimage.maximum_filter1d(out, 5)
    return np.minimum(out / (np.percentile(out, 97) + 1e-9), 1.2)


def _cut(voice: Table, risen: Table) -> Table:
    """The voice in notes: the stretches of one pitch, more or less, that explain it with the
    fewest of them. A note that begins with a consonant is cheap, and one too short is not."""
    on, many = voice > 0, len(voice)
    if not on.any():
        return np.zeros((0, 3))
    most = round(LONGEST * SLOWED / HOP)
    grid = np.arange(voice[on].min() - 1, voice[on].max() + 1, 0.4)
    odd = np.where(on[:, None], 0.3 * np.minimum((voice[:, None] - grid) ** 2, 1.2), 0.5)
    odd = np.concatenate([np.zeros((1, len(grid))), odd.cumsum(0)]).astype(np.float32)
    hush = np.r_[0, np.where(on, 0.36, 0).cumsum()]
    start = np.append(2.5 - 3 * risen, 2.5)
    short = 3.4 * np.maximum(0, 1 - np.arange(most + 1) / 18)
    best, back = np.zeros(many + 1), [(0, False)] * (many + 1)
    least, since = 0.0, 0
    for end in range(1, many + 1):
        if best[end - 1] - hush[end - 1] < least:
            least, since = best[end - 1] - hush[end - 1], end - 1
        best[end], back[end] = least + hush[end], (since, False)
        begins = np.arange(max(0, end - most), end - 3)
        if len(begins):
            price = (odd[end] - odd[begins]).min(1) + best[begins] + start[begins]
            price += short[end - begins]
            i = int(price.argmin())
            if price[i] < best[end]:
                best[end], back[end] = price[i], (int(begins[i]), True)
    out, end = [], many
    while end:
        begin, note = back[end]
        inside = voice[begin:end]
        inside = inside[inside > 0]
        if note and len(inside):
            # What slides into it and out of it does not say where it is.
            edge = len(inside) // 5
            out.append((begin, end, np.median(inside[edge : len(inside) - edge])))
        end = begin
    return np.array(out[::-1]) * [HOP / SLOWED, HOP / SLOWED, 1] if out else np.zeros((0, 3))


# The notes that were meant.


def meant(sung: Table, inside: Key | None = None) -> tuple[Table, Key]:
    """The semitones and the key that explain best what was sung: a voice is some cents off, goes
    flat little by little, misses a note, and all that costs. So does a note that nobody would
    write there."""
    ways, keys = in_each_key(sung, inside)
    if inside is None:
        tonic, minor = keys[int((homes(sung, ways, keys) @ known()["home"]).argmax())]
        name = NAMES[tonic]
        sharp = {"Db": "C#", "Ab": "G#"} if minor else {"C#": "Db"}
        inside = taste.key(f"{sharp.get(name, name)} {('major', 'minor')[minor]}")
    return ways[keys.index((inside.tonic, inside.minor))][1], inside


def in_each_key(
    sung: Table, inside: Key | None = None
) -> tuple[list[tuple[float, Table]], list[tuple[int, int]]]:
    """What it costs to have meant some notes in each key, and those notes. And the keys."""
    pitch = sung[:, 2]
    gaps = np.append(np.diff(sung[:, 0]), np.inf)
    breath = gaps > 1.8 * np.median(gaps)
    near = np.round(pitch[:, None] - OFFS)[:, :, None] + np.array([-1, 0, 1])
    near = near.astype(int)
    own = np.minimum(((pitch[:, None, None] - OFFS[:, None] - near) / MISS) ** 2 / 2, LOST)
    drift = np.minimum((np.subtract.outer(OFFS, OFFS) / DRIFT) ** 2 / 4, 8)
    keys = [
        (tonic, minor)
        for tonic in range(12)
        for minor in range(2)
        if inside is None or (inside.tonic, inside.minor) == (tonic, minor)
    ]
    return [_sung_in(near, own, drift, breath, *one) for one in keys], keys


def homes(sung: Table, ways: list[tuple[float, Table]], keys: list[tuple[int, int]]) -> Table:
    """What speaks for each key: what it costs to have sung in it, the note where the tune begins,
    the one where it ends, and how long it stays on each."""
    gaps = np.diff(sung[:, 0])
    long = np.sqrt(np.clip(np.append(gaps, np.median(gaps)) / np.median(gaps), 0, 4))
    least = min(cost for cost, _ in ways)
    out = np.zeros((len(ways), 2 + 2 * 3 * 12))
    for row, (cost, path), (tonic, minor) in zip(out, ways, keys, strict=True):
        degree = (path - tonic) % 12
        row[:2] = (cost - least) / 10, minor
        table = row[2 + 36 * minor :][:36].reshape(3, 12)
        table[0, degree[0]] = table[1, degree[-1]] = 1
        np.add.at(table[2], degree, 3 * long / long.sum())
    return out


def _sung_in(
    near: Table, own: Table, drift: Table, breath: Table, tonic: int, minor: int
) -> tuple[float, Table]:
    many, wide = len(near), near.shape[1]
    step, leap = known()["step"][minor], known()["leap"]
    first, last = known()["first"][minor], known()["last"][minor]
    cost = own[0] + first[(near[0] - tonic) % 12] + 2 * OFFS[:, None] ** 2
    back = []
    for i in range(1, many):
        before, here = near[i - 1][:, :, None, None], near[i][None, None]
        move = USUAL * step[(before - tonic) % 12, (here - tonic) % 12]
        move = move + USUAL * leap[np.clip(here - before, -13, 13) + 13]
        if breath[i - 1]:
            move = move + USUAL * last[(before - tonic) % 12]
        ways = (cost[:, :, None, None] + drift[:, None, :, None] + move).reshape(-1, wide, 3)
        back.append(ways.argmin(0))
        cost = ways.min(0) + own[i]
    cost = cost + last[(near[-1] - tonic) % 12]
    path = [int(cost.argmin())]
    for came in back[::-1]:
        path.append(int(came.reshape(-1)[path[-1]]))
    return float(cost.min()), near.reshape(many, -1)[np.arange(many), path[::-1]]


# The rhythm that was meant.


@dataclass
class Way:
    """One way to count a tune: which metre, in which sixteenth of the bar it begins, how many go
    from each note to the next, and how long a beat is at each one."""

    meter: int
    place: int
    steps: Table
    pace: Table
    chance: float = 1.0

    def said(self, sung: Table) -> Count:
        size = PLACES[self.meter]
        ahead = (-self.place) % size  # sixteenths to the first bar line
        at = np.r_[0, np.cumsum(self.steps)]
        beyond = ahead - at[-1]
        one = float(np.interp(ahead, at, sung[:, 0])) + max(0, beyond) * self.pace[-1] / 4
        return Count(
            self.chance, float(60 / np.median(self.pace)), round(METERS[self.meter][0]), one
        )


def counted(
    begins: Table,
    written: Table,
    inside: Key,
    bpm: float | None = None,
    beats: int | None = None,
    one: float | None = None,
) -> list[Way]:
    """Every way to count it, the likeliest first."""
    ways, signs = countings(begins, written, inside, bpm, beats)
    scores = signs @ known()["bars"]
    if one is not None:
        for i, way in enumerate(ways):
            many = METERS[way.meter][0]
            off = (way.said(np.c_[begins]).one - one) / float(np.median(way.pace))
            scores[i] -= 50 * max(0.0, abs(off - many * round(off / many)) - 0.3)
    chances = np.exp(scores - np.logaddexp.reduce(scores))
    for way, chance in zip(ways, chances, strict=True):
        way.chance = float(chance)
    return sorted(ways, key=lambda way: -way.chance)


def countings(
    begins: Table, written: Table, inside: Key, bpm: float | None = None, beats: int | None = None
) -> tuple[list[Way], Table]:
    """The ways to count it, in each metre as it is and twice or half as fast, and what speaks for
    each: how it looks on paper, and what its rhythm costs."""
    ways, signs = [], []
    for meter, (many, _) in enumerate(METERS):
        if beats is not None and beats != many:
            continue
        cost, steps, pace = rhythm(begins, meter, bpm)
        for times in (1.0,) if bpm else (1.0, 2.0, 0.5):
            if (steps * times % 1).any():
                continue
            some, speed = np.round(steps * times).astype(int), pace / times
            looks = places(some, written, 60 / np.median(speed), inside, meter)
            signs.append(
                np.c_[looks, np.full(len(looks), cost / 10), np.full(len(looks), times != 1)]
            )
            ways += [Way(meter, place, some, speed) for place in range(len(looks))]
    out = np.concatenate(signs)
    out[:, -2] -= out[:, -2].min()
    return ways, out


def rhythm(begins: Table, meter: int, bpm: float | None = None) -> tuple[float, Table, Table]:
    """The sixteenths from each note to the next that explain best when they were sung, at a tempo
    that may drift. What it costs, the steps and the length of a beat at each note."""
    size = PLACES[meter]
    go, first = known()[f"go{meter}"], known()[f"begin{meter}"]
    tempos = TEMPOS if bpm is None else bpm * 2 ** (np.arange(-4, 5) / 24)
    beat = 60 / tempos
    counts = np.arange(1, STEPS + 1)
    wanted = beat[:, None] * counts / 4
    loose = np.hypot(LOOSE, 0.07 * wanted)
    usual = (np.log2(tempos / (bpm or 100)) / 0.45) ** 2 / 2
    cost = first[:, None] + usual
    back = []
    came = (np.arange(size)[:, None] - counts) % size  # (place, steps): the place before
    for gap in np.diff(begins):
        own = ((gap - wanted) / loose) ** 2 / 2 + np.log(loose)
        padded = np.pad(cost, ((0, 0), (1, 1)), constant_values=np.inf)
        ways = np.stack([padded[:, i : i + len(beat)] + 1.2 * abs(i - 1) for i in range(3)])
        shift, moved = ways.argmin(0), ways.min(0)
        whole = moved[came] + own.T + go[came, counts][:, :, None]  # (place, steps, tempo)
        step = whole.argmin(1)
        cost = whole.min(1)
        before = came[np.arange(size)[:, None], step]
        back.append((before, step, shift[before, np.arange(len(beat))] - 1))
    place, tempo = (int(i) for i in np.unravel_index(cost.argmin(), cost.shape))
    steps, paces = [], [tempo]
    for before, step, shift in back[::-1]:
        steps.append(int(counts[step[place, tempo]]))
        place, tempo = int(before[place, tempo]), tempo + int(shift[place, tempo])
        paces.append(tempo)
    return float(cost.min()), np.array(steps[::-1], int), beat[paces[::-1]]


def places(steps: Table, written: Table, bpm: float, inside: Key, meter: int) -> Table:
    """For each sixteenth of the bar where the tune may begin, what speaks for it: which notes fall
    where, how long they are, how they get there, what they are in the key, how well one chord
    carries each bar, and if a bar is like the next."""
    many, at = len(written), np.r_[0, np.cumsum(steps)]
    long = np.log2(np.r_[steps, np.median(steps)])
    more = np.r_[0, np.diff(long)]
    leap, ahead = np.r_[0, np.diff(written)], np.r_[np.diff(written), 0]
    degree = (written - inside.tonic) % 12
    main = (0, 3 if inside.minor else 4, 7)
    what = np.stack([
        np.ones(many), long - long.mean(), np.maximum(more, 0), np.maximum(-more, 0),
        abs(leap) > 2, leap == 0, np.minimum(abs(leap), 7) / 7, *(degree == d for d in main),
        ~np.isin(degree, main), long >= 2, (abs(ahead) < 3) & (ahead != 0), leap > 0,
    ], 1).astype(float) / np.sqrt(many)  # fmt: skip
    size, pace = PLACES[meter], np.log2(bpm / 100)
    ends = np.r_[at[1:], at[-1] + max(1, int(np.median(steps)))]
    held = np.eye(12)[np.repeat(degree, ends - at)]
    there = set(at.tolist())
    again = max(np.mean([a + gap in there for a in at if a + gap <= at[-1]] or [False])
                for gap in (size, 2 * size))  # fmt: skip
    whole = sum(PLACES)
    out = np.zeros((size, whole * what.shape[1] + len(PLACES) * EXTRA))
    for place in range(size):
        table = np.zeros((size, what.shape[1]))
        np.add.at(table, (at + place) % size, what)
        from_ = sum(PLACES[:meter]) * what.shape[1]
        out[place, from_ : from_ + table.size] = table.reshape(-1)
        carried = []
        for bar in (size, size // 2, 2 * size):
            bars = (np.arange(len(held)) + place) // bar
            sums = np.zeros((bars[-1] + 1, 12))
            np.add.at(sums, bars, held)
            carried.append((sums @ _triads(inside.minor).T).max(1).sum() / len(held))
        lines = np.arange(-place % size, len(held), size)
        struck = np.isin(lines, at).mean() if len(lines) else 0
        from_ = whole * what.shape[1] + meter * EXTRA
        out[place, from_ : from_ + EXTRA] = [
            *(1.0, pace, pace**2, 3 * again, *carried, struck, float((at[-1] + place) % size == 0)),
        ]
    return out


@lru_cache(maxsize=2)
def _triads(minor: int) -> Table:
    """The chords of three notes of the key, from its tonic."""
    scale = {0, 2, 3, 5, 7, 8, 10, 11} if minor else {0, 2, 4, 5, 7, 9, 11}
    some = [{(root + step) % 12 for step in kind} for root in range(12)
            for kind in ((0, 4, 7), (0, 3, 7))]  # fmt: skip
    return np.array([[float(i in one) for i in range(12)] for one in some if one <= scale])


# On paper.


def _lengths(sung: Table, way: Way) -> Table:
    """The sixteenths that each note lasts: to the next one, unless there is a rest to be heard."""
    held = np.maximum(1, np.round(4 * (sung[:, 1] - sung[:, 0]) / way.pace)).astype(int)
    steps = np.append(way.steps, 0)
    # The last one goes on to the end of its bar, if it was held.
    size = PLACES[way.meter]
    at = way.place + int(way.steps.sum())
    steps[-1] = size - at % size
    rests = (steps - held >= 3) & (held < 0.7 * steps)
    held = np.where(rests, np.where(held > 1, held - held % 2, 2), steps)
    return np.minimum(held, steps)


def _line(way: Way, held: Table, written: Table, inside: Key) -> tuple[str, int]:
    size, names = PLACES[way.meter], letters(inside)
    at = way.place + np.r_[0, np.cumsum(way.steps)]
    bars = -(-int(at[-1] + held[-1]) // size)
    out: list[str] = []
    now = 0

    def put(until: int, name: str) -> None:
        nonlocal now
        while now < until:
            if now and now % size == 0:
                out.append("|")
            stop = min(until, now - now % size + size)
            tied = "~" if stop < until and name != "-" else ""
            out.append(f"{name}:{(stop - now) / 4:g}".replace(":0.", ":.") + tied)
            now = stop

    for begin, long, pitch in zip(at.tolist(), held.tolist(), written.tolist(), strict=True):
        put(begin, "-")
        name = names[pitch % 12]
        put(begin + long, f"{name}{octave(name, pitch)}")
    put(bars * size, "-")
    return " ".join(out), bars


def carried(line: str, bars: int, beats: int, inside: Key) -> str:
    """The chords that would carry it: one in each bar, or two where one holds little of what is
    sung there and two hold more. Where it comes home, home is there, and before it the chord that
    leads to it, if the tune lets it."""
    notes = Track("tune", None).line(0, line, gate=1).notes
    halves = np.zeros((bars * 2, 12))
    for note in notes:
        for i, half in enumerate(halves):
            begin = i * beats / 2
            long = min(note.start + note.length, begin + beats / 2) - max(note.start, begin)
            half[(note.pitch - inside.tonic) % 12] += max(long, 0)
    triads = _triads(inside.minor).T
    slots: list[tuple[int, Table, str]] = []  # the bar, how long each note of the key, the chord
    for bar, two in enumerate(halves.reshape(-1, 2, 12)):
        whole, parts = (two.sum(0) @ triads).max(), (two @ triads).max(1).sum()
        split = beats == 4 and whole <= 0.65 * two.sum() and parts >= 1.4 * whole
        slots += [(bar, held, "_") for held in (two if split else [two.sum(0)])]
    home, lead = f"{inside.letter}{'m' * inside.minor}", letters(inside)[(inside.tonic + 7) % 12]
    ends = (notes[-1].pitch - inside.tonic) % 12 in (0, 3 if inside.minor else 4, 7)
    for i, (bar, held, _) in enumerate(slots):
        if (i == len(slots) - 1 and ends) or (held[0] and held[0] == held.sum()):
            slots[i] = bar, held, home
            before, sung, said = slots[i - 1]
            leads = sung[[7, 11, 2, 5]].sum() >= (sung @ triads).max() > 0
            if i and said == "_" and leads and not (inside.minor and sung[10]):
                slots[i - 1] = before, sung, f"{lead}7"
    asked = [" ".join(said for at, _, said in slots if at == bar) for bar in range(bars)]
    key = f"{inside.letter} {inside.name}"
    found = progression(" | ".join(asked), key, "folk", line, stay=True, heat=0, beats=beats)
    each = [bar.split() for bar in found.split("|")]
    return " | ".join(" ".join(bar[: len(set(bar))]) for bar in each)
