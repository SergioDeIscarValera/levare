"""How much each part is heard among the others, and the faders that make it so.

The ear hears by bands, and in each band what is loud covers what is not. The loudness that a part
adds to the rest, over the loudness of all of it, is its share, and a digit says it: 9 is in front,
and two digits less is half as loud.

Turning a part up covers the others, so the faders cannot be found one by one. They come from the
same mathematics that share out power among telephones in one cell: a share only grows with its own
fader, only falls with the others, and does not move when all go together. So each round of asking
every part for what it lacks is an average, no fader can run away, and there is one balance: the one
where every wish is met or missed by the same amount.
"""

from collections import Counter
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from functools import lru_cache
from typing import Any

import numpy as np
import scipy

from levare.aim import CENTRES as THIRDS
from levare.dsp import Audio, spectra
from levare.engine import RATE, pitched
from levare.loudness import WEIGHTING, stirred
from levare.score import Song, Track, ranged

type Table = Any
type Wish = float | dict[str, float]  # a digit, or one for each section and "" for the rest

SIZE = 4096  # samples of each look, half of them new
FILLS = 1.0  # dB that a piece moves less for one part: it holds on where the others shut up
PRESSED = 2.0  # and for what is done to all of it at once
GROWS = 0.3  # loudness against energy: ten decibels more are twice as loud
FRONT = 0.28  # the share of what gets a 9
UP, DOWN = 10.0, 25.0  # decibels that a sound loses, from one band to the next, as it covers them
ROUNDS = 200
NEAR = 0.05  # digits: near enough
LARGEST = 370.0  # dB: an energy that still is a number
TOP, STEP = -4.0, 2.0  # LU of a 9 when it plays alone, and how much less each digit under it is
RISE, FALL = 0.1, 0.75  # seconds: how the loudness of all of it comes to the ear, and leaves it
RIDES = 3.0  # dB that a fader moves by itself from one section to another
OWN = 12.0  # and when it was asked to
LOST = 1  # the digit of what might as well not be there
CROWDED = 1.8  # digits short, all together
AHEAD = 7  # the digit from which a part is in front
LOUDEST = 2.0  # LU: from here on it is not the fader that is wrong
MOST = 6.0  # LU: no fader goes over this, whatever a part would need to get to its digit
JUMP, AROUND, FEW = (
    8.0,
    15.0,
    5,
)  # dB over the loudest of the notes so many seconds around, if so many
APART, FAR = 0.5, 0.5  # of what a part sounds, in the silences of the rest, and what is silence
HERE = 0.08  # of its loudness: from here on a part plays in a section
WRITTEN = 0.2  # of a section, with notes in it: who has more was meant to be heard there


HERTZ = np.fft.rfftfreq(SIZE, 1 / RATE)
EDGES = np.unique(np.searchsorted(HERTZ, (10 ** (np.arange(1, 40) / 21.4) - 1) / 0.00437))
CUTS = EDGES[EDGES > 0]  # where each band of the ear begins, one ERB each
CENTRES = np.sqrt(CUTS[:-1] * CUTS[1:]) * RATE / SIZE  # hertz


def _spreads() -> Table:
    far = np.subtract.outer(np.arange(len(CUTS) - 1), np.arange(len(CUTS) - 1))
    return 10 ** (np.where(far >= 0, -UP * far, DOWN * far) / 10)


SPREADS = _spreads()


@lru_cache
def _weight() -> Table:
    """How much of the energy at each frequency gets through the head and the ear."""
    return np.abs(scipy.signal.sosfreqz(WEIGHTING, HERTZ, fs=RATE)[1]) ** 2


def excites(audio: Audio) -> Table:
    """What a part stirs in each band of the ear, look by look. (bands, looks)"""
    return spread([banded(rows) for rows in spectra(audio, SIZE, around=True)])


def banded(rows: Audio) -> Table:
    """The energy that gets to the ear in each of its bands, from the spectra of some looks."""
    energy = np.abs(rows) ** 2 * _weight()
    return np.add.reduceat(energy, CUTS[:-1], axis=-1)[..., : len(SPREADS)].sum(0)


def spread(looks: list[Table]) -> Table:
    """And what each band stirs in its neighbours."""
    return (SPREADS @ np.concatenate(looks).T).astype(np.float32)


def stays(loud: Table) -> Table:
    """The loudness that each look is heard against: its own, or what stays in the ear of the ones
    before. Between two strokes of a drum a whisper is alone, and nobody takes it for the lead."""
    rise, fall = (1 - np.exp(-SIZE / 2 / RATE / long) for long in (RISE, FALL))
    left, out = float(loud[0]), []
    for now in loud.tolist():
        left += (rise if now > left else fall) * (now - left)
        out.append(max(now, left))
    return np.array(out)


def shares(parts: Table, gains: Table | None = None) -> tuple[Table, Table]:
    """For each part, the share of the loudness that is its own while it plays, and how much of
    what it would be alone comes through. (parts, bands, looks)"""
    if gains is not None:
        parts = parts * gains[:, None, None].astype(np.float32)
    whole = parts.sum(0) + 1e-20
    alone = (parts**GROWS).sum(1)
    loud = whole**GROWS
    adds = (loud - np.maximum(whole - parts, 0) ** GROWS).sum(1)
    there = alone.sum(1) + 1e-20
    return (alone * adds / stays(loud.sum(0))).sum(1) / there, adds.sum(1) / there


def digits(share: Table) -> Table:
    return 9 + 2 * np.log2(np.maximum(share, 1e-6) / FRONT)


def solved(parts: Table, wishes: Table) -> tuple[Table, float]:
    """The decibels that give each part its digit, more or less all the same amount, and that
    amount. What goes for all of them together is left at none."""
    level, over = np.zeros(len(parts)), 0.0
    most = LARGEST - 10 * np.log10(parts.max((1, 2)) + 1e-20)
    for _ in range(ROUNDS):
        miss = wishes - digits(shares(parts, 10 ** (level / 10))[0])
        over = -float(miss.mean())
        miss += over
        if np.abs(miss).max() < NEAR:
            break
        # Two digits are a factor of two in the share, and the share grows at most as the energy.
        level += miss * (10 * np.log10(2) / 2)
        # Two that never sound at once are alone at any level, and get to no other digit however far
        # they go from each other. Past here their energy is no number any more.
        level = np.minimum(level, most)
    return level - level.mean(), over


def apart(parts: Table, gains: Table) -> Table:
    """Whether each part sounds mostly while the others are silent: a knock on the table where the
    band stops. Its share is all of it however soft it is, so no share can say how loud it goes."""
    parts = parts * gains[:, None, None].astype(np.float32)
    alone = (parts**GROWS).sum(1)
    rest = (np.maximum(parts.sum(0) - parts, 0) ** GROWS).sum(1)
    return (alone * (rest < FAR * alone)).sum(1) > APART * alone.sum(1)


def looks(song: Song, many: int) -> list[slice]:
    """The looks that fall in each section."""
    spans = [[round(at * RATE * 2 / SIZE) for at in span] for span in song.spans()]
    return [slice(min(a, many - 1), max(min(b, many), min(a, many - 1) + 1)) for a, b in spans]


def playing(parts: Table, where: list[slice]) -> Table:
    """How loud each part is alone in each section, against its mean, and nothing where it is not
    there. (parts, sections)"""
    alone = (parts**GROWS).sum(1)
    found = np.stack([alone[:, here].mean(1) for here in where], 1)
    found /= found.max(1, keepdims=True) + 1e-20
    return np.where(found < HERE, 0, found)


def strength(parts: Table, where: list[slice]) -> Table:
    """How loud each part is in each section while it sounds, and not while it waits, against the
    section where it is loudest. (parts, sections)"""
    alone = (parts**GROWS).sum(1)
    found = np.stack([(alone[:, here] ** 2).sum(1) / (alone[:, here].sum(1) + 1e-20)
                      for here in where], 1)  # fmt: skip
    return found / (found.max(1, keepdims=True) + 1e-20)


def sounded(song: Song, parts: Mapping[str, Table]) -> dict[str, list[float | None]]:
    """How loud each part is in each section while it sounds, in dB before its fader, and None
    where it is not there."""
    where, out = looks(song, next(iter(parts.values())).shape[1]), {}
    for name, part in parts.items():
        there, energy = playing(part[None], where)[0] > 0, part.sum(0)
        some = [energy[here] for here in where]
        loud = [one[one >= one.mean() / 10].mean() for one in some]
        out[name] = [
            float(10 * np.log10(one + 1e-20)) if on else None
            for one, on in zip(loud, there, strict=True)
        ]
    return out


def toned(
    song: Song, parts: Mapping[str, Table], tone: Sequence[Any]
) -> dict[str, list[float | None]]:
    """How much louder each part comes out in each section through the tone of a master, in dB. One
    that takes out the lows takes more from a horn than from a viola that is as loud."""
    if not len(tone):
        return {}
    middle = tone[0] if np.ndim(tone) == 2 else tone
    curve = np.interp(np.log2(CENTRES), np.log2(THIRDS), middle)
    gains = (10 ** (curve / 10)).astype(np.float32)[:, None]
    before, after = sounded(song, parts), sounded(song, {n: p * gains for n, p in parts.items()})
    return {
        name: [None if a is None or b is None else b - a
               for a, b in zip(before[name], after[name], strict=True)]
        for name in parts
    }  # fmt: skip


def heard(song: Song, parts: Mapping[str, Table]) -> dict[str, list[int]]:
    """A digit for each part in each section, and -1 where it does not play."""
    stirred = np.stack(list(parts.values()))
    where = looks(song, stirred.shape[2])
    there = playing(stirred, where) > 0
    found = np.stack([digits(shares(stirred[:, :, here])[0]) for here in where], 1)
    kept = np.where(there, np.clip(np.rint(found), 0, 9), -1).astype(int)
    return {name: row.tolist() for name, row in zip(parts, kept, strict=True)}


@dataclass
class Balance:
    levels: dict[str, float]  # LU, as in a channel
    rides: dict[str, list[float]]  # dB more or less in each section
    over: list[float]  # digits that everybody gets over the wishes in each section, or under
    front: list[list[str]]  # who asks there to be in front


def balanced(song: Song, parts: Mapping[str, Table], wishes: Mapping[str, Wish]) -> Balance:
    """The faders and what they move from section to section.

    Each section has its best balance. The faders stand in the middle of all of them, and go
    towards the one that sounds: `RIDES` dB at most, unless that part has a wish of its own there.
    """
    stirred = np.stack([parts[name] for name in wishes])
    where = looks(song, stirred.shape[2])
    there = playing(stirred, where)
    names = [name for name, _ in song.sections] or [""]
    asked = np.array([[wished(wish, name) for name in names] for wish in wishes.values()])
    alone = np.array([[TOP - STEP * (9 - wish) for wish in row] for row in asked])
    best, over = np.zeros(there.shape), []
    lone = np.zeros(there.shape, bool)
    for i, here in enumerate(where):
        on = there[:, i] > 0
        some = 0.0
        if on.any():
            best[on, i], some = solved(stirred[on][:, :, here], asked[on, i])
            lone[on, i] = apart(stirred[on][:, :, here], 10 ** (alone[on, i] / 10))
        over.append(some)
    # The balance leaves free how loud a section is as a whole. It is as loud as its parts would be
    # if a digit were a level: more of them make more sound, and `scenes` has the last word.
    for _ in range(ROUNDS):
        best += ((alone - best) * there).sum(0) / np.maximum(there.sum(0), 1e-9)
        # What hardly sounds would ask for any level, and the others would go down to let it.
        if not (high := best > MOST).any():
            break
        best[high] = MOST
    best = np.where(lone, np.maximum(best, alone), best)
    # A fader is for where its part is played out: the few soft strokes of a fill, somewhere else,
    # were meant to be soft.
    out = there * strength(stirred, where)
    faders = (best * out).sum(1) / out.sum(1)
    most = np.array([OWN if isinstance(wish, dict) else RIDES for wish in wishes.values()])
    rides = np.where(there > 0, best - faders[:, None], 0)
    rides = np.clip(rides, -most[:, None], most[:, None])
    return Balance(
        dict(zip(wishes, faders.tolist(), strict=True)),
        dict(zip(wishes, rides.tolist(), strict=True)),
        over,
        [
            [who for who, on, wish in zip(wishes, there[:, i], asked[:, i], strict=True)
             if on > 0 and wish >= AHEAD]
            for i in range(len(where))
        ],
    )  # fmt: skip


def wished(wish: Wish, section: str) -> float:
    if not isinstance(wish, dict):
        return wish
    return wish.get(section, wish.get("", 5))


def complaints(song: Song, parts: Mapping[str, Table], how: Balance | None = None) -> list[str]:
    """What is wrong with a balance: who is there and is not heard, and wishes that cannot be."""
    out = [f"nobody hears {name}: {max(row)} at most"
           for name, row in heard(song, parts).items() if max(row) <= LOST]  # fmt: skip
    if how:
        names = [name for name, _ in song.sections] or ["the piece"]
        out += _crowds(names, how)
        out += [
            f"{name} {'does not get' if level > MOST - 0.5 else 'gets'} to its digit with a fader"
            f" at {level:+.0f} LU: it is thin, short or it dies away. More notes, more body, or a"
            " lower digit"
            for name, level in how.levels.items()
            if level > LOUDEST
        ]
    return out


def jumps(song: Song, parts: Mapping[str, Table]) -> list[str]:
    """The one note that jumps out of its part: a recording louder than the ones beside it, or a
    stroke that nobody meant so hard. The fader of the whole section goes down for it."""
    out, tenth = [], round(0.1 * RATE * 2 / SIZE)
    for name, track in song.tracks.items():
        if name not in parts or not pitched(track):
            continue
        loud = scipy.ndimage.uniform_filter1d(parts[name].sum(0).astype(float), 4 * tenth)
        when = np.array(sorted({round(song.seconds(note.start), 1) for note in track.notes}))
        looks = np.rint(when * RATE * 2 / SIZE).astype(int)
        tops = np.array([loud[look : look + 6 * tenth].max(initial=1e-20) for look in looks])
        tops = 10 * np.log10(np.maximum(tops, 1e-20))
        found = dict[int, float]()
        for at, top in zip(when, tops, strict=True):
            near = tops[(abs(when - at) < AROUND) & (abs(when - at) > 0.6)]
            over = float(top - np.quantile(near, 0.9)) if len(near) >= FEW else 0.0
            if over > JUMP:
                bar = int(song.beat(at + 0.05) // song.beats_per_bar) + 1
                found[bar] = max(over, found.get(bar, 0))
        if found:
            many = "a note jumps" if len(found) == 1 else "notes jump"
            most = f"{max(found.values()):.0f} dB over the rest of the part around it"
            out.append(f"{name}, bar {ranged(list(found))}: {many} out, {most}")
    return out


def stands(parts: Mapping[str, Table], who: Collection[str], low: float, high: float) -> float:
    """How far some parts, taken together, stand over all the rest between two frequencies in the
    moments when they strike, in dB: in the middle one of their strokes. NaN if they have few, or
    nobody else is there."""
    band = (low <= CENTRES) & (high >= CENTRES)
    looks = next(iter(parts.values())).shape[1]
    own, rest = np.zeros(looks), np.zeros(looks)
    for name, part in parts.items():
        (own if name in who else rest)[:] += part[band].sum(0)
    inner = own[1:-1]
    struck = (inner > own[:-2]) & (inner >= own[2:]) & (inner > own.max(initial=0) / 8)
    at = np.flatnonzero(struck) + 1
    if len(at) < FEW or not rest.any():
        return float("nan")
    return float(np.median(10 * np.log10(own[at] / (rest[at] + 1e-20))))


def filled(weighs: Mapping[str, Table], lead: Collection[str], much: float) -> str:
    """Why a piece moves no more than so `much`, from what each part carries at each look: who
    sounds through the holes that the rest leave, but for the `lead`, that is there to sing over
    them, and what the buses and the master press."""
    # Two looks together are about the tenth of a second that a meter goes by.
    weighs = {name: own[: len(own) // 2 * 2].reshape(-1, 2).mean(1) for name, own in weighs.items()}
    whole, many = np.sum(list(weighs.values()), axis=0), round(3 * RATE / SIZE)
    moves, out = stirred(whole, many), ""
    more = {name: stirred(np.maximum(whole - own, 0), many) - moves
            for name, own in weighs.items() if name not in lead}  # fmt: skip
    most = max(more, key=lambda name: more[name], default="")
    if more.get(most, 0) > FILLS:
        out += (
            f". The holes are full of {most}: without it the piece would move {more[most]:.1f} dB"
            " more. End its notes sooner, leave it out of some beat of the bar, or a digit less"
        )
    if moves - much > PRESSED:
        out += f". The buses and the master take {moves - much:.1f} dB of it: compress less there"
    return out


def _crowds(names: list[str], how: Balance) -> list[str]:
    """The sections where too many ask to be in front, all in one line, and who asks for it most."""
    full = [i for i, over in enumerate(how.over) if over < -CROWDED]
    if not full:
        return []
    least, most = (round(-far(how.over[i] for i in full)) for far in (max, min))
    asks = Counter(who for i in full for who in how.front[i])
    out = (
        f"in {', '.join(names[i] for i in full)} all are {least}{f' to {most}' * (most > least)}"
        " digits under their wish: too much is in front"
    )
    if any(len(how.front[i]) > 2 for i in full):
        out += (
            f". There is room for two, and {AHEAD} or more is asked for by "
            + ", ".join(
                f"{who}{f' ({n} of them)' * (len(full) > 1)}" for who, n in asks.most_common()
            )
            + ": who doubles a line can ask for 4"
        )
    out += (
        ". A digit less for everybody is the same mix: take somebody out of there, or leave it if"
        " the table `heard` has in front who you meant"
    )
    return [out]


def living(parts: Mapping[str, Table], low: float, high: float, still: bool = False) -> str:
    """Who sounds most between two frequencies: one or two names, or nobody. Or who does it while
    it is `still`, in the half of the looks where least is struck there."""
    half = 2 ** (1 / 6)
    near = np.abs(np.log(CENTRES / np.sqrt(low * high)))
    near = near <= max(near.min(), np.log(half * np.sqrt(high / low)))
    there = {name: stirred[near].sum(0) for name, stirred in parts.items()}
    if still and there:
        whole = np.sum(list(there.values()), axis=0)
        many = round(4 * RATE / SIZE)  # looks, in two seconds: each is half new
        rounds = whole[: max(1, len(whole) // many) * many]
        rounds = rounds.reshape(-1, min(many, len(rounds)))
        quiet = (rounds <= np.median(rounds, axis=1, keepdims=True)).ravel()
        there = {name: own[: len(quiet)][quiet] for name, own in there.items()}
    much = {name: float(own.sum()) for name, own in there.items()}
    every = sum(much.values())
    order = sorted(much, key=lambda name: -much[name])[:2]
    return " and ".join(n for n in order if much[n] > 0.25 * every) or "nobody"


def together(
    song: Song, parts: Mapping[str, Table], groups: Mapping[str, list[str]]
) -> dict[str, list[int]]:
    """The digits of each bus that several parts go through, as if they were a single one: six horns
    in unison are in front of everybody, and each of them reads as one that is behind."""
    out = {}
    for bus, inside in groups.items():
        if len(inside) > 1:
            rest = {name: stirred for name, stirred in parts.items() if name not in inside}
            whole = np.sum([parts[name] for name in inside], axis=0)
            out[f"{bus}, all {len(inside)}"] = heard(song, {**rest, bus: whole})[bus]
    return out


def told(
    song: Song,
    parts: Mapping[str, Table],
    how: Balance | None = None,
    groups: Mapping[str, list[str]] | None = None,
) -> str:
    """A row for each part, the ones in front first, and a digit for each section. The buses come
    after them, each as one part."""
    rows = heard(song, parts)
    names = [name for name, _ in song.sections] or ["all"]
    order = sorted(
        rows, key=lambda name: -sum(rows[name]) / max(1, sum(d >= 0 for d in rows[name]))
    )
    rows |= (all_ := together(song, parts, groups or {}))
    wide = max(len(name) for name in [*rows, "heard"])
    out, lost, little = [f"{'heard':{wide}}  {'  '.join(names)}"], False, False
    for name in [*order, *all_]:
        marks = [str(d) if d >= 0 else "-" for d in rows[name]]
        if name in song.tracks:
            much = _written(song, song.tracks[name])
            marks = [
                "." if m == "-" and w > WRITTEN else m for m, w in zip(marks, much, strict=True)
            ]
            lost |= "." in marks
            little |= any(m == "-" and w > 0 for m, w in zip(marks, much, strict=True))
        cells = [f"{mark:<{len(s)}}" for mark, s in zip(marks, names, strict=True)]
        fader = f"  {how.levels[name]:5.1f} LU" if how and name in how.levels else ""
        out.append(f"{name:{wide}}  {'  '.join(cells)}{fader}".rstrip())
    if little:
        out.append("- : silent there, or it plays too little for a digit")
    if lost:
        out.append(
            ". : written there, and so far under itself elsewhere that its digit does not reach it."
            " On a track of its own it has a fader of its own"
        )
    return "\n".join(out)


def _written(song: Song, track: Track) -> list[float]:
    """How much of each section has a note of that part in it, from 0 to 1."""
    out = []
    spans = sorted((song.seconds(n.start), song.seconds(n.start + n.length)) for n in track.notes)
    for begin, end in song.spans():
        so_far, sum_ = begin, 0.0
        for on, off in spans:
            sum_ += max(0.0, min(off, end) - max(on, so_far))
            so_far = max(so_far, min(off, end))
        out.append(sum_ / max(end - begin, 1e-9))
    return out
