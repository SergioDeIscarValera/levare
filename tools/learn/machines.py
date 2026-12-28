"""Makes four drum machines out of nothing: sums, and some strokes of the Virtuosity kit, that is in
the public domain, for what the machines of the eighties had recorded too.

    uv run python tools/learn/machines.py VIRTUOSITY_DRUMS OUT

leaves the library in OUT and, beside it, OUT.zip: the same bytes each time. No sample of any
machine was used. How each circuit works comes from what was published of it:

- Service notes of the TR-808, Roland, 1981: its schematic, and a table with the pitch and the time
  of each voice. A time there is what a stroke takes to fall to a tenth, 20 dB.
- Werner, Abel and Smith, "A physically-informed, circuit-bendable, digital model of the Roland
  TR-808 bass drum circuit", DAFx 2014, and "The TR-808 cymbal", ICMC 2014.
- Service notes of the TR-909, Roland, 1984: oscillators that fall for 20 ms, noise in two bands,
  and cymbals in 6 bits that were compressed before and get their shape back from a capacitor.
"""

import sys
import zipfile
import zlib
from collections.abc import Callable
from fractions import Fraction
from functools import cache, partial
from pathlib import Path
from typing import Any, NamedTuple

import numpy as np
import scipy
import soundfile

from levare.loudness import WEIGHTING

type Table = Any
type Voice = Callable[[float, Table], Table]  # how hard, 0 to 1, and chance, to a stroke

RATE = 48_000
OVER = 8  # times faster, for what has corners: a square wave, a transistor that shuts
TENTH = np.log(10)  # a time to fall by 20 dB, in the times of an exponential
HARD = (0.4, 0.7, 1.0)  # each strength: an accent of the 808 is three times its softest trigger
TOP = 127
GONE = -66.0  # dB under the top of a stroke: from here on it is cut
FADE = 0.03  # seconds
METAL = (42, 44, 46, 49, 51, 53, 55)  # keys: it hides its own steps, and in 13 bits it takes less

# ---------------------------------------------------------------- what the circuits are made of


def seconds(long: float, rate: int = RATE) -> Table:
    return np.arange(round(long * rate)) / rate


def falls(t: Table, time: float) -> Table:
    """From one to a tenth in that time."""
    return np.exp(-t * TENTH / time)


def drift(chance: Table, much: float = 0.004) -> float:
    """No part of a machine is as warm as it was one stroke ago."""
    return float(1 + much * np.clip(chance.standard_normal(), -2, 2))


def circuit(wave: Table, above: list[float], below: list[float], rate: int = RATE) -> Table:
    """A filter by what its parts say, as a fraction in s."""
    return scipy.signal.lfilter(*scipy.signal.bilinear(above, below, rate), wave)


def low_pass(wave: Table, hertz: float, rate: int = RATE) -> Table:
    turn = 2 * np.pi * min(hertz, 0.45 * rate)
    return circuit(wave, [1], [1 / turn, 1], rate)


def high_pass(wave: Table, hertz: float, sharp: float = 0, rate: int = RATE) -> Table:
    """Of one condenser, or of two with an amplifier, that may ring where it cuts."""
    turn = 2 * np.pi * hertz
    if not sharp:
        return circuit(wave, [1, 0], [1, turn], rate)
    return circuit(wave, [1, 0, 0], [1, turn / sharp, turn * turn], rate)


def band_pass(wave: Table, hertz: float, sharp: float, rate: int = RATE) -> Table:
    turn = 2 * np.pi * hertz
    return circuit(wave, [turn / sharp, 0], [1, turn / sharp, turn * turn], rate)


def rings(
    hertz: float,
    time: float,
    hard: float,
    long: float = 0,
    jump: tuple[float, float] = (1, 0),
    sigh: float = 0,
) -> Table:
    """A bridged T: a filter so near to sounding by itself that a pulse of 1 ms leaves it ringing.
    `jump` is how much higher it is and until when, while a transistor holds it. With `sigh` it is
    higher while it swings wide, for the current that leaks then through a diode: that is why a
    harder stroke begins higher, and why it comes down as it dies."""
    size = round((long or 3.2 * time) * RATE)
    out, one, two, swing = np.empty(size), 0.0, 0.0, 0.0
    ratio, until = jump[0], round(jump[1] * RATE)
    pulse = round(RATE * min(0.001, 0.25 / (hertz * ratio)))
    # So strong that it swings as wide as it was struck.
    push = hard / (2 * np.sin(np.pi * hertz * ratio * pulse / RATE))
    for at in range(size):
        # Under a volt, of the ten that an accent has, the diode is shut.
        wide = sigh * max(0.0, -swing - 0.06)
        here = hertz * (ratio if at < until else 1) * (1 + wide)
        turn = np.pi * here / RATE  # small enough to be its own tangent
        damp = TENTH / (time * np.pi * here)
        enters = push if at < pulse else 0.0
        if until and until <= at < until + pulse:
            enters = 0.35 * push  # the second pulse, so that it does not lose its breath
        lead = 1 / (1 + turn * (turn + damp))
        band = lead * (one + turn * (enters - two))
        low = two + turn * band
        one, two = 2 * band - one, 2 * low - two
        out[at] = swing = band
    return out


def shuts(wave: Table, envelope: Table) -> Table:
    """The amplifier of one transistor that opens each voice of metal and of noise: it lets half of
    the wave through, and no more than its envelope. Those corners are half of its brightness."""
    return envelope * np.clip(0.35 + 1.4 * wave, 0, 1)


def smooth(t: Table) -> Table:
    """No envelope of metal begins at once: there is a condenser before it."""
    return 1 - falls(t, 0.0015)


def slower(wave: Table) -> Table:
    return scipy.signal.resample_poly(wave, 1, OVER)


SQUARES = (205.3, 304.4, 369.6, 522.7, 540.0, 800.0)  # Hz, and the last two are trimmed by hand
DUTY = 0.48


def metal(long: float, chance: Table, which: tuple[float, ...] = SQUARES) -> list[Table]:
    """The six oscillators, that nobody stops: each stroke finds them at another place."""
    t = seconds(long, RATE * OVER)
    turns = [(hz * drift(chance, 0.002) * t + chance.random()) % 1 for hz in which]
    return [np.where(turn < DUTY, 1.0, -1.0) for turn in turns]


def bit(wave: Table, bits: int, rate: int, soft: float = 0, dark: float = 14_000) -> Table:
    """Through the memory of a machine: so many bits, so many samples in a second, each held until
    the next. With `soft`, the steps are finer where it is quiet, as in a telephone."""
    top = np.abs(wave).max() + 1e-12
    ratio = Fraction(rate, RATE).limit_denominator(100)
    less = scipy.signal.resample_poly(wave / top, ratio.numerator, ratio.denominator)
    if soft:
        less = np.sign(less) * np.log1p(soft * np.abs(less)) / np.log1p(soft)
    steps = 2 ** (bits - 1)
    less = np.clip(np.floor(less * steps) + 0.5, -steps, steps) / steps
    if soft:
        less = np.sign(less) * np.expm1(np.abs(less) * np.log1p(soft)) / soft
    fast = RATE * OVER
    held = less[np.minimum(np.arange(len(wave) * OVER) * rate // fast, len(less) - 1)]
    turn = 2 * np.pi * dark
    return top * slower(circuit(held, [1], [1 / turn**2, 1.4 / turn, 1], fast))


def outline(wave: Table, time: float = 0.01) -> Table:
    """How strong it is from moment to moment."""
    power = scipy.ndimage.uniform_filter1d(wave**2, round(time * RATE), mode="nearest")
    return np.sqrt(np.maximum(power, 0)) + 1e-9


def white(long: float, chance: Table) -> Table:
    return chance.standard_normal(round(long * RATE)) / 3


# ---------------------------------------------------------------- the 808


def kick_808(hard: float, chance: Table) -> Table:
    """49 Hz, a G, with its decay at the longest. For the first 5.5 ms it is more than an octave
    higher, less than a turn of it, and that is its punch."""
    own = rings(49.0 * drift(chance, 0.002), 0.8 * drift(chance), hard, 2.2, (2.6, 0.0055), 0.4)
    click = np.zeros(len(own))
    click[: RATE // 1000] = hard
    # The tone control: a harder stroke has more of the pulse in it.
    click = low_pass(click, 1200 + 4000 * hard**2)
    return low_pass(own, 900 + 2600 * hard**2) + 0.35 * hard * click


def snare_808(hard: float, chance: Table) -> Table:
    """The two resonators as they were changed in the later machines, 173 and 336 Hz, and noise
    over 2,750, that a harder stroke opens for longer."""
    low = rings(173.3 * drift(chance), 0.069, hard, 0.45, sigh=0.15)
    high = rings(336.0 * drift(chance), 0.03, hard, 0.45, sigh=0.1)
    t = seconds(0.45)
    envelope = hard * falls(t, (0.085 + 0.05 * hard) * drift(chance, 0.02)) * (1 - falls(t, 0.001))
    snappy = high_pass(shuts(white(0.45, chance), envelope), 2750, 0.73)
    return low + 0.6 * high + (0.75 + 0.5 * hard) * high_pass(snappy, 590)


CLAPS = (0.0, 0.0105, 0.021, 0.030)  # seconds: three teeth of a saw, and the one that stays


def clap_808(hard: float, chance: Table, hertz: float = 1250, room: float = 0.9) -> Table:
    """Noise around 1,250 Hz, that comes three times and stays the fourth, and under it more of the
    same, that lasts: a room for the price of a transistor."""
    t, long = seconds(0.6), 0.6
    hands = np.zeros(len(t))
    for turn, start in enumerate(CLAPS):
        since = t - start * drift(chance, 0.01)
        tooth = falls(since, 0.05 if turn == 3 else 0.013)
        hands = np.where(since >= 0, tooth, hands)
    noise = band_pass(white(long, chance), hertz * drift(chance), 1.85) * 3
    # Harder, and the amplifier gives corners to it.
    first = np.tanh((0.6 + 1.6 * hard) * noise * hands) + 0.12 * hard * high_pass(noise, 3000)
    last = room * noise * falls(t, 0.11 * drift(chance, 0.02)) * (t > CLAPS[-1])
    return hard * high_pass(first * np.maximum(hands, 0.02 * falls(t, 0.1)) + last, 420)


def rim_808(hard: float, chance: Table) -> Table:
    """Two resonators, 455 and 1,667 Hz, that a transistor shuts in 10 ms."""
    both = [rings(hz * drift(chance), 0.02, hard, 0.12) for hz in (455, 1667)]
    t = seconds(0.12)
    open_ = falls(t, 0.011 * drift(chance, 0.02))
    wave = np.clip((0.7 + 2.5 * hard) * (0.7 * both[0] + both[1]), -0.5 * hard, hard)
    return high_pass(wave * open_, 590, 2.0)


def clave_808(hard: float, chance: Table) -> Table:
    own = rings(2500 * drift(chance), 0.03, hard, 0.15)
    return high_pass(np.tanh((0.5 + hard) * own), 700)


def cowbell_808(hard: float, chance: Table) -> Table:
    """Two of the six squares, 540 and 800 Hz, through the filter of its schematic. It falls fast
    and then slowly: a small condenser that empties into a large one."""
    long = 0.6
    t = seconds(long, RATE * OVER)
    fast, slow = 0.021 * drift(chance, 0.02), (0.12 + 0.04 * hard) * drift(chance, 0.02)
    open_ = hard * (0.68 * falls(t, fast) + 0.32 * falls(t, slow))
    both = metal(long, chance, SQUARES[4:])
    wave = slower(sum(shuts(one, open_) for one in both))
    # Its parts: 10k and 2.2n in, 2.2k to the ground, 3.3n and 10n around, and 470k.
    into, coupled, ground, back, on, bridge = 10e3, 2.2e-9, 2.2e3, 3.3e-9, 10e-9, 470e3
    load = 1 / ground
    enters = [coupled * on * bridge, 0]
    below = np.polyadd(
        np.polymul([back * on * bridge, back + on, load], [coupled * into, 1]), [2 * coupled, 0]
    )
    return circuit(wave, enters, list(below))


def maracas_808(hard: float, chance: Table) -> Table:
    t = seconds(0.12)
    open_ = hard * np.minimum(1, t / 0.012) ** 1.5 * falls(np.maximum(0, t - 0.012), 0.03)
    noise = white(0.12, chance) * open_
    return low_pass(high_pass(noise, 6500 + 1500 * hard, 1.6), 9000 + 9000 * hard)


def hat_808(hard: float, chance: Table, time: float, hertz: float, coupled: float) -> Table:
    """The six squares, what they have around 7,100 Hz, one transistor, and a filter that rings
    where it cuts."""
    long = min(1.6, 3.0 * time + 0.05)
    fast = RATE * OVER
    t = seconds(long, fast)
    cluster = band_pass(sum(metal(long, chance)) / 6, 7100, 6.1, fast)
    # Harder, and it takes longer to reach the volt where the transistor shuts.
    lasts = 1.35 * time * (0.75 + 0.25 * hard)
    open_ = hard * smooth(t) * np.maximum(0, 1.06 * falls(t, lasts) - 0.06)
    wave = high_pass(shuts(6 * cluster, open_), hertz * drift(chance, 0.002), 2.5, fast)
    return low_pass(slower(high_pass(wave, coupled, rate=fast)), 9000 + 13_000 * hard)


def cymbal_808(hard: float, chance: Table, time: float, tone: float) -> Table:
    """Three bands of the six squares, 3,440 Hz and two of 7,100, each with its time."""
    long = min(3.6, 2.6 * time)
    fast = RATE * OVER
    t = seconds(long, fast)
    six = sum(metal(long, chance)) / 6
    low, high = band_pass(six, 3440, 6.1, fast), band_pass(six, 7100, 6.1, fast)
    slow = hard * drift(chance, 0.01) * smooth(t) * falls(t, time)
    body = high_pass(shuts(6 * low, slow), 2498, 0.97, fast)
    air = high_pass(shuts(6 * high, slow), 8842, 1.0, fast)
    stroke = hard * smooth(t) * (0.6 * falls(t, 0.16) + 0.4 * falls(t, 0.7 * time))
    edge = high_pass(high_pass(shuts(6 * high, stroke), 10_500, 2.2, fast), 7100, rate=fast)
    mixed = (1 - tone) * 0.55 * body + 0.8 * air + (0.15 + 0.4 * hard) * tone * 2 * edge
    return slower(mixed)


def tom_808(hard: float, chance: Table, hertz: float, time: float, noise: float) -> Table:
    """A tom is higher while it is loud, for two diodes that take a part out of its resonator, and
    has pink noise under it that lasts longer. A conga is the same with less of a condenser and
    without the noise."""
    own = rings(hertz * drift(chance), time * drift(chance, 0.02), hard, 3 * time + 0.1, sigh=0.2)
    t = seconds(len(own) / RATE)
    under = low_pass(low_pass(white(len(own) / RATE, chance), 400), 400) * falls(t, 0.2) * hard
    return low_pass(own, 1200 + 5000 * hard**2) + noise * hard * under


# ---------------------------------------------------------------- the 909


def falling(hertz: Table, chance: Table, shape: float) -> Table:
    """An oscillator that a stroke starts from the same place: a triangle, that diodes make round,
    the more the harder they are driven."""
    turn = np.cumsum(hertz) / RATE * drift(chance, 0.002)
    triangle = 2 / np.pi * np.arcsin(np.sin(2 * np.pi * turn))
    return np.tanh(shape * triangle) / np.tanh(shape)


def kick_909(hard: float, chance: Table) -> Table:
    """From 240 Hz to 49 in a tenth of a second, held for a moment and gone in a third. In front of
    it, a pulse and a breath of noise: the attack."""
    t = seconds(0.75)
    hertz = 49 + (120 + 110 * hard) * falls(t, 0.03) + 42 * falls(t, 0.11 * drift(chance, 0.02))
    open_ = falls(np.maximum(0, t - 0.045), 0.3 * drift(chance)) * np.minimum(1, t / 0.0006)
    body = falling(hertz, chance, 1.2 + 0.8 * hard) * open_
    noise = low_pass(white(0.75, chance), 2500 + 5500 * hard) * falls(t, 0.012)
    pulse = low_pass(np.where(t < 0.0006, 1.0, 0.0), 3000 + 6000 * hard)
    click = high_pass(1.6 * noise + pulse, 700)
    return hard * np.tanh((1.1 + 0.7 * hard) * body + (0.3 + 1.3 * hard) * click)


def snare_909(hard: float, chance: Table) -> Table:
    """Two oscillators that fall for 20 ms, and noise in two bands: the low one goes with them, and
    the high one, that the accent opens, stays."""
    t = seconds(0.55)
    bend = 1 + (0.5 + 0.6 * hard) * falls(t, 0.018)
    low = falling(183 * bend, chance, 1.3) * falls(t, 0.12 * drift(chance, 0.02))
    high = falling(331 * bend, chance, 1.3) * falls(t, 0.075 * drift(chance, 0.02))
    noise = white(0.55, chance)
    dark = low_pass(low_pass(noise, 4200), 7000) * falls(t, 0.13)
    bright = high_pass(noise, 2900, 0.8) * falls(t, (0.17 + 0.1 * hard) * drift(chance, 0.02))
    wires = 0.9 * dark + (0.35 + 0.65 * hard) * low_pass(bright, 8000 + 9000 * hard)
    return hard * np.tanh(1.3 * (0.75 * low + 0.45 * high + 1.1 * wires))


def clap_909(hard: float, chance: Table) -> Table:
    """The clap of the 808 with less of its room and more over it."""
    own = clap_808(hard, chance, 1450, 0.6)
    return own + (0.2 + 0.35 * hard) * high_pass(own, 3500)


def rim_909(hard: float, chance: Table) -> Table:
    """Three resonators at once, driven until they are nearly square."""
    parts = ((220, 0.03, 0.5), (500, 0.03, 1.0), (1000, 0.022, 0.8))
    wave = sum(much * rings(hz * drift(chance), time, 1, 0.12) for hz, time, much in parts)
    return hard * high_pass(np.tanh((1.5 + 3.5 * hard) * wave) * falls(seconds(0.12), 0.05), 450)


def tom_909(hard: float, chance: Table, hertz: float, time: float) -> Table:
    """Three oscillators that fall together, the upper ones for less, and a puff of noise."""
    t = seconds(3 * time)
    bend = 1 + (0.35 + 0.35 * hard) * falls(t, 0.07)
    parts = ((1.0, 1.0, 1.0), (1.5, 0.3, 0.6), (1.98, 0.16, 0.4))
    wave = sum(
        much * falling(hertz * ratio * bend, chance, 1.3) * falls(t, time * last * drift(chance))
        for ratio, much, last in parts
    )
    puff = low_pass(high_pass(white(3 * time, chance), 300), 1500 + 4500 * hard) * falls(t, 0.05)
    return hard * np.tanh(1.1 * wave + (0.15 + 0.35 * hard) * puff)


# ---------------------------------------------------------------- what was recorded

KIT = Path()  # the Virtuosity kit, that `main` is told


@cache
def recorded(name: str, turn: int) -> Table:
    """A stroke of the kit, from where it begins, as one channel. A name says `{rr}` where its
    files say which stroke it is, and joins its microphones with a +."""
    parts = []
    for one in name.split("+"):
        path = KIT / "Samples" / one.format(rr=turn)
        wave, rate = soundfile.read(path, always_2d=True)
        ratio = Fraction(RATE, rate)
        parts.append(
            scipy.signal.resample_poly(wave.mean(1), ratio.numerator, ratio.denominator)
            if rate != RATE
            else wave.mean(1)
        )
    size = max(map(len, parts))
    own = sum(np.pad(part, (0, size - len(part))) for part in parts)
    own = high_pass(own, 30)
    loud = np.abs(own)
    begin = int(np.argmax(loud > 0.08 * loud.max()))
    own = own[max(0, begin - 48) :]
    own[:48] *= np.linspace(0, 1, 48)
    return own / np.abs(own).max()


def thin(wave: Table, floor: float) -> Table:
    """What a machine left of a cymbal: nothing of the drums around it, and more of its top."""
    return high_pass(wave, floor, 0.7) + 2.5 * high_pass(wave, 7000, 0.7)


def machine_909(
    hard: float,
    chance: Table,
    name: str,
    turn: int,
    time: float,
    floor: float,
    still: float = 0.0,
) -> Table:
    """A cymbal in 6 bits at 30 kHz. It was made even before it went in, so that it used all of
    them, and what gives it its shape back is the capacitor of its decay. With `still` it keeps so
    much of the shape that it had."""
    own = thin(recorded(name, turn), floor)[: round(min(3.2, 2.7 * time + 0.05) * RATE)]
    shape = outline(own)
    even = bit(np.clip(own / shape / 3.2, -1, 1), 6, round(30_000 * drift(chance)), dark=15_000)
    t = seconds(len(own) / RATE)
    back = falls(t, time * (0.8 + 0.2 * hard) * drift(chance, 0.01))
    back = back * (shape / shape.max()) ** still
    return hard * low_pass(even * back, 7000 + 15_000 * hard)


def machine_80s(
    hard: float,
    chance: Table,
    name: str,
    turn: int,
    time: float,
    pitch: float = 1.0,
    push: float = 1.0,
    floor: float = 0,
) -> Table:
    """A stroke that somebody recorded, squeezed, cut short and put in 8 bits, finer where it is
    quiet, at 28 kHz. `pitch` is the screw behind the machine. A stronger stroke opens it."""
    own = thin(recorded(name, turn), floor) if floor else recorded(name, turn)
    if pitch != 1:
        places = np.arange(0, len(own) - 1, pitch)
        own = np.interp(places, np.arange(len(own)), own)
    own = own[: round(min(3.2, 1.7 * time + 0.05) * RATE)]
    # Squeezed: what follows the stroke comes up to it.
    own = own / (outline(own) / outline(own).max() + 0.15) ** (0.35 * push)
    own = own * falls(np.maximum(0, seconds(len(own) / RATE) - 0.3 * time), 0.7 * time)
    return hard * low_pass(
        bit(own, 8, round(28_000 * drift(chance)), soft=255), 5000 + 15_000 * hard**1.5
    )


def kick_80s(hard: float, chance: Table, turn: int) -> Table:
    """The recorded stroke gives the beater, and under it there is a skin of 58 Hz, a B flat, dead
    in a quarter of a second: everybody put a pillow inside."""
    stroke = machine_80s(1, chance, "kickmic/kick/kickmic_kick_snoff_vl4_rr{rr}.flac", turn, 0.16)
    t = seconds(0.4)
    hertz = 58.27 + 55 * falls(t, 0.03)
    skin = falling(hertz, chance, 0.6) * falls(np.maximum(0, t - 0.03), 0.17)
    skin *= np.minimum(1, t / 0.001)
    beater = band_pass(np.pad(stroke, (0, len(t)))[: len(t)], 2300, 0.6)
    wave = skin + (0.2 + 0.7 * hard) * beater / np.abs(beater).max()
    return hard * low_pass(bit(np.tanh(1.3 * wave), 8, 28_000, soft=255), 4000 + 11_000 * hard)


def snare_80s(hard: float, chance: Table, turn: int, rim: bool = False) -> Table:
    """Dry: the room is of who mixes, `fx.space(..., gate=0.25)`."""
    of = "rimshot" if rim else "center"
    number = (12, 11, 10)[turn - 1] if rim else (36, 35, 34)[turn - 1]
    name = f"snaremic/snare/snaremic_snare_{of}_vl{number}.flac"
    own = machine_80s(1, chance, name, 1, 0.26 if rim else 0.24, 0.9, 1.5)
    t = seconds(len(own) / RATE)
    wires = bit(high_pass(white(len(own) / RATE, chance), 2200, 0.7), 8, 28_000, soft=255)
    wave = own + (0.4 + 0.6 * hard) * wires * falls(t, 0.16)
    return hard * low_pass(np.tanh(1.2 * wave), 5000 + 13_000 * hard**1.5)


def clap_80s(hard: float, chance: Table) -> Table:
    """Five people in a small room, in 8 bits."""
    t, out = seconds(0.35), np.zeros(round(0.35 * RATE))
    for start in (0, 0.007, 0.012, 0.019, 0.026):
        since = t - start * drift(chance, 0.05)
        hand = band_pass(white(0.35, chance), 1500 * drift(chance, 0.12), 1.1)
        out += np.where(since >= 0, hand * falls(since, 0.014), 0)
    out += 0.35 * band_pass(white(0.35, chance), 1300, 0.7) * falls(t, 0.14) * (t > 0.02)
    out = out / np.abs(out).max()
    return hard * low_pass(bit(high_pass(out, 500), 8, 28_000, soft=255), 5000 + 11_000 * hard)


def tom_80s(hard: float, chance: Table, hertz: float) -> Table:
    """The hexagonal pad: an oscillator that falls more than an octave and takes its time, a click,
    and noise that shuts with it. The harder it is struck, the higher it begins."""
    t = seconds(0.95)
    hertz_ = hertz * (1 + (0.6 + 0.9 * hard) * falls(t, 0.3 * drift(chance, 0.01)))
    body = falling(hertz_, chance, 1.5) * falls(t, 0.55 * drift(chance, 0.01))
    noise = low_pass(white(0.95, chance), 900 + 3000 * hard) * falls(t, 0.13)
    click = band_pass(np.where(t < 0.001, 1.0, 0.0), 2200, 0.8)
    return hard * np.tanh(1.1 * body + 0.8 * noise + (0.6 + 1.4 * hard) * click)


# ---------------------------------------------------------------- the dembow


def kick_dembow(hard: float, chance: Table) -> Table:
    """It falls from 210 Hz to 50 in 50 ms and is gone in a fifth of a second: the sub does the
    rest."""
    t = seconds(0.34)
    hertz = 50 + (110 + 70 * hard) * falls(t, 0.035) + 24 * falls(t, 0.12)
    body = falling(hertz, chance, 0.8) * np.exp(-((t / (0.125 * drift(chance))) ** 1.8))
    click = band_pass(white(0.34, chance), 3300, 0.8) * falls(t, 0.008)
    return hard * np.tanh((1.4 + 0.8 * hard) * body + (0.25 + 0.6 * hard) * click)


def snare_dembow(hard: float, chance: Table, hertz: float, body: float, wires: float) -> Table:
    """The tight one, dry and high, and the fat one, a third longer and a fifth lower. The pair is
    what moves the hip."""
    t = seconds(0.36)
    bend = 1 + 0.7 * falls(t, 0.016)
    shell = falling(hertz * bend, chance, 0.9) + 0.55 * falling(1.62 * hertz * bend, chance, 0.9)
    noise = white(0.36, chance)
    rattle = high_pass(low_pass(noise, 7000 + 6000 * hard), 1500, 0.7)
    crack = band_pass(noise, 3800, 0.9) * falls(t, 0.009)
    wave = 0.6 * shell * falls(t, body * drift(chance, 0.02))
    wave += (0.7 + 0.7 * hard) * rattle * falls(t, wires * drift(chance, 0.02))
    return hard * high_pass(bit(np.tanh(1.5 * (wave + 1.6 * hard * crack)), 12, 32_000), 110)


def rim_dembow(hard: float, chance: Table) -> Table:
    wave = rings(560 * drift(chance), 0.022, 1, 0.12) + rings(1720 * drift(chance), 0.03, 1, 0.12)
    return hard * high_pass(np.tanh((1 + 2 * hard) * wave), 350)


def shaker_dembow(hard: float, chance: Table) -> Table:
    """Seeds: they begin to move, and then they all fall on the wall at once."""
    t = seconds(0.16)
    throw = 0.25 * t / 0.01 * (t < 0.01)
    fall = np.where(t >= 0.01, falls(np.maximum(0, t - 0.01), 0.055), 0)
    seeds = white(0.16, chance) * np.repeat(chance.random(len(t) // 24) ** 2 * 3, 24)
    return hard * low_pass(band_pass(seeds * (throw + fall), 7200, 0.8), 6000 + 12_000 * hard)


# ---------------------------------------------------------------- a bass


def bass_808(hard: float, hertz: float, long: float) -> Table:
    """The kick of the 808 as an instrument: it is on its note 40 ms after the stroke, and stays
    there. A harder one is driven, and its overtones say the note where a small speaker has no
    bottom."""
    t = seconds(long)
    fall = hertz + min(160, 1.7 * hertz + 40) * falls(t, 0.022)
    turn = 2 * np.pi * np.cumsum(fall) / RATE
    open_ = np.minimum(1, t / 0.0015) * falls(np.maximum(0, t - 0.05), 0.62 * long)
    drive = 0.35 + 2.2 * hard**2
    wave = np.tanh(drive * np.sin(turn) * open_ + 0.12 * hard * open_) / np.tanh(drive)
    click = high_pass(low_pass(np.where(t < 0.001, 1.0, 0.0), 1500 + 5000 * hard), 300)
    return high_pass(low_pass(wave, 1200 + 6000 * hard) + 0.7 * hard * click, 14)


# ---------------------------------------------------------------- the machines


class Piece(NamedTuple):
    key: int
    voice: Voice
    loud: float  # dB of its strongest stroke to the ear, against the one of the kick
    turns: int = 3
    more: str = ""  # what its regions say besides


OPEN, SHUT = "group=1 off_by=2 off_mode=normal", "group=2"
SAMPLED = {  # of the percussion of the kit: its files, how long, and how loud
    "Tambourine": (54, "tambourine/Tamb1_Shake_rr{rr}_Close.wav", 0.16, -13),
    "Cowbell": (56, "cowbell/Cowbell1_Normal_v3_rr{rr}_Close.wav", 0.22, -8),
    "Bongo High": (60, "bongoh/BongoH_Hit1_v3_rr{rr}_Close.wav", 0.2, -7),
    "Bongo Low": (61, "bongol/BongoL_Hit1_v3_rr{rr}_Close.wav", 0.28, -6),
    "Conga Mute": (62, "conga/Conga_17_HitHM1_71_127_rr{rr}_Close.wav", 0.14, -9),
    "Conga": (63, "conga/Conga_22_HitN_101_127_rr{rr}_Close.wav", 0.35, -6),
    "Conga Low": (64, "tumba/Tumba_24_HitN_101_127_rr{rr}_Close.wav", 0.4, -5),
    "Cabasa": (69, "cabasa/Cabasa1_Rub_v2_rr{rr}_Close.wav", 0.12, -14),
    "Guiro": (73, "guiro/Guiro_Med_rr{rr}_Close.wav", 0.4, -12),
    "Claves": (75, "claves/Claves1_Hit_v3_rr{rr}_Close.wav", 0.1, -11),
    "Triangle": (81, "triangle/Triangle1_Hit_v2_rr{rr}_Close.wav", 0.9, -14),
    "Shaker": (82, "shaker/LShaker_Shake1D_rr{rr}_Close.wav", 0.12, -14),
}


def by_turn(voice: Callable[..., Table], **said: Any) -> Voice:
    """A voice with a recording for each of its turns."""

    def plays(hard: float, chance: Table) -> Table:
        return voice(hard, chance, turn=chance.turn, **said)

    return plays


def hats(kind: Callable[..., Table], shut: float, open_: float, floor: float) -> dict[str, Piece]:
    """Those that were recorded: closed, by the pedal and open."""
    closed, half = (f"oh/hh/oh_hh_{how}_vl4_rr{{rr}}.flac" for how in ("closed", "half"))
    voice = partial(by_turn, kind, floor=floor)
    return {
        "Hat": Piece(42, voice(name=closed, time=shut), -14, 3, SHUT),
        "Hat Pedal": Piece(44, voice(name=closed, time=0.7 * shut), -17, 3, SHUT),
        "Hat Open": Piece(46, voice(name=half, time=open_), -9, 3, OPEN),
    }


CYMBALS = {  # files, and dB
    "Crash": (49, "oh/crash/oh_crash_crash_vl3_rr{rr}.flac", 1.5, -6),
    "Ride": (51, "oh/ride/oh_ride_ride_vl3_rr{rr}.flac", 1.1, -11),
    "Bell": (53, "oh/ride/oh_ride_bell_vl3_rr{rr}.flac", 1.0, -10),
    "Splash": (55, "oh/hh/oh_hh_splash_rr{rr}.flac", 0.5, -9),
}


def cymbals(kind: Callable[..., Table], **said: Any) -> dict[str, Piece]:
    return {
        name: Piece(key, by_turn(kind, name=file, time=time, floor=400, **said), loud, 2)
        for name, (key, file, time, loud) in CYMBALS.items()
    }


MACHINES: dict[str, dict[str, Piece]] = {
    "808": {
        "Kick": Piece(36, kick_808, 0),
        "Rim": Piece(37, rim_808, -10),
        "Snare": Piece(38, snare_808, -2),
        "Clap": Piece(39, clap_808, -3, 4),
        "Tom Low": Piece(41, partial(tom_808, hertz=90, time=0.2, noise=0.5), -3),
        "Hat": Piece(
            42, partial(hat_808, time=0.05, hertz=11_750, coupled=10_260), -14, 4, SHUT
        ),
        "Hat Pedal": Piece(
            44, partial(hat_808, time=0.035, hertz=11_750, coupled=10_260), -17, 4, SHUT
        ),
        "Hat Open": Piece(46, partial(hat_808, time=0.45, hertz=7830, coupled=8680), -9, 4, OPEN),
        "Tom Middle": Piece(47, partial(tom_808, hertz=135, time=0.13, noise=0.35), -3),
        "Tom High": Piece(48, partial(tom_808, hertz=185, time=0.1, noise=0.25), -3),
        "Crash": Piece(49, partial(cymbal_808, time=1.2, tone=0.5), -6, 2),
        "Ride": Piece(51, partial(cymbal_808, time=0.6, tone=0.75), -11, 2),
        "Splash": Piece(55, partial(cymbal_808, time=0.35, tone=0.6), -9, 2),
        "Cowbell": Piece(56, cowbell_808, -8),
        "Conga High": Piece(62, partial(tom_808, hertz=400, time=0.08, noise=0), -8),
        "Conga Middle": Piece(63, partial(tom_808, hertz=280, time=0.1, noise=0), -7),
        "Conga Low": Piece(64, partial(tom_808, hertz=185, time=0.18, noise=0), -6),
        "Claves": Piece(75, clave_808, -12),
        "Maracas": Piece(82, maracas_808, -15, 4),
    },
    "909": {
        "Kick": Piece(36, kick_909, 0),
        "Rim": Piece(37, rim_909, -9),
        "Snare": Piece(38, snare_909, -2, 4),
        "Clap": Piece(39, clap_909, -3, 4),
        "Tom Low": Piece(41, partial(tom_909, hertz=82, time=0.34), -3),
        "Tom Middle": Piece(47, partial(tom_909, hertz=123, time=0.28), -3),
        "Tom High": Piece(48, partial(tom_909, hertz=165, time=0.23), -3),
        **hats(machine_909, 0.075, 0.5, 3000),
        **cymbals(machine_909, still=0.35),
    },
    "Eighties": {
        "Kick": Piece(36, by_turn(kick_80s), 0),
        "Rim": Piece(
            37,
            by_turn(machine_80s, name="snaremic/snare/snaremic_snare_crossstick_vl1{rr}.flac",
                    time=0.12),
            -9,
        ),
        "Snare": Piece(38, by_turn(snare_80s), -1),
        "Rimshot": Piece(40, by_turn(snare_80s, rim=True), -1),
        "Clap": Piece(39, clap_80s, -3),
        "Tom Low": Piece(41, partial(tom_80s, hertz=65), -2),
        "Tom Middle": Piece(47, partial(tom_80s, hertz=98), -2),
        "Tom High": Piece(48, partial(tom_80s, hertz=147), -2),
        **hats(machine_80s, 0.08, 0.42, 1500),
        **cymbals(machine_80s),
        **{
            name: Piece(key, by_turn(machine_80s, name=f"perc/close/{file}", time=time), loud, 2)
            for name, (key, file, time, loud) in SAMPLED.items()
        },
        "Timbale High": Piece(
            65, by_turn(machine_80s, name="perc/oh/timbales/timb13_vl4_rr{rr}.wav", time=0.3), -6
        ),
        "Timbale Low": Piece(
            66, by_turn(machine_80s, name="perc/oh/timbales/timb14_vl4_rr{rr}.wav", time=0.36), -6
        ),
    },
    "Dembow": {
        "Kick": Piece(36, kick_dembow, 0),
        "Rim": Piece(37, rim_dembow, -8),
        "Snare": Piece(38, partial(snare_dembow, hertz=225, body=0.1, wires=0.17), -1),
        "Snare Tight": Piece(40, partial(snare_dembow, hertz=350, body=0.055, wires=0.1), -3),
        "Shaker": Piece(82, shaker_dembow, -14, 4),
    },
}  # fmt: skip
# What a machine never had it takes from another one: the same file, that is there already.
LENT = {
    "808": {"Bell": "Eighties", "Timbale High": "Eighties", "Timbale Low": "Eighties"}
    | dict.fromkeys(("Tambourine", "Bongo High", "Bongo Low", "Cabasa", "Guiro", "Triangle"),
                    "Eighties"),
    "909": dict.fromkeys((*SAMPLED, "Timbale High", "Timbale Low"), "Eighties"),
    "Dembow": dict.fromkeys((*SAMPLED, "Timbale High", "Timbale Low"), "Eighties")
    | dict.fromkeys((*CYMBALS, "Hat", "Hat Pedal", "Hat Open", "Tom Low", "Tom Middle", "Tom High",
                     "Clap"), "909"),
}  # fmt: skip
BASS = [*range(24, 73, 4)]  # the keys of the 808 that plays the tune, C1 to C5
HEAD = """// {name}, made for Levare from sums, by tools/learn/machines.py. Public domain (CC0 1.0).
<control>
default_path=../samples/
<global>
"""
LICENCE = """Public domain, CC0 1.0: https://creativecommons.org/publicdomain/zero/1.0/

Four drum machines made for Levare, by tools/learn/machines.py, from what is published of how their
circuits work. No recording of any machine is here. The cymbals of the 909 and the sampled strokes
of the eighties come from the Virtuosity Drums of Versilian Studios and Karoryfer Samples, CC0 1.0:
https://github.com/sfzinstruments/virtuosity_drums

They are not made nor endorsed by who made the machines that they remember.
"""


def loud(wave: Table) -> float:
    """Decibels of its first 0.4 s, to the ear."""
    some = scipy.signal.sosfilt(WEIGHTING, np.pad(wave, (0, RATE))[: round(0.4 * RATE)])
    return float(10 * np.log10((some**2).mean()))


def ended(wave: Table) -> Table:
    """Without what nobody hears after it, and without anything that is not a sound under it."""
    wave = scipy.signal.sosfilt(scipy.signal.butter(1, 8, "highpass", fs=RATE, output="sos"), wave)
    strong = np.abs(wave)
    last = np.flatnonzero(strong > strong.max() * 10 ** (GONE / 20))[-1] + 1
    wave = wave[: last + round(FADE * RATE)]
    wave[:8] *= np.arange(8) / 8
    many = min(len(wave), round(FADE * RATE))
    wave[-many:] *= np.linspace(1, 0, many) ** 2
    return wave


def answers(low: int, high: int) -> str:
    """How a stroke of a layer follows the hand: twice as much is 12 dB."""
    return f"amp_velcurve_{low}={(low / high) ** 2:.4f} amp_velcurve_{high}=1 amp_velcurve_127=1"


class Chance:
    """What is left to chance in a stroke, the same each time that this is run."""

    def __init__(self, name: str, turn: int) -> None:
        self.turn = turn
        self.dice = np.random.default_rng(zlib.crc32(f"{name} {turn}".encode()))

    def __getattr__(self, name: str) -> Any:
        return getattr(self.dice, name)


def pressed(machine: str, name: str, piece: Piece, out: Path) -> str:
    """The files of a piece, and what the map says of them."""
    text, low = [], 1
    for layer, hard in enumerate(HARD, 1):
        top = round(TOP * layer / len(HARD))
        text.append(
            f"<group> key={piece.key} lovel={low} hivel={top} {answers(low, top)}"
            f" seq_length={piece.turns} {piece.more}\n"
        )
        for turn in range(1, piece.turns + 1):
            # The same turn of another strength is the same moment of the machine.
            wave = ended(piece.voice(hard, Chance(f"{machine} {name}", turn)))
            wave = wave * 0.89 / np.abs(wave).max()
            if piece.key in METAL:
                wave = np.round(wave * 4096) / 4096
            file = f"{machine} {name}_vl{layer}_rr{turn}.flac"
            soundfile.write(out / "samples" / file, wave, RATE, "PCM_16")
            volume = piece.loud + 40 * np.log10(top / TOP) - loud(wave)
            text.append(f"<region> seq_position={turn} volume={volume:.2f} sample={file}\n")
        low = top + 1
    return "".join(text)


def bass(out: Path) -> str:
    """The map of the kick in tune: each file is for its four keys, and the ends for an octave."""
    text = ["loop_mode=no_loop ampeg_release=0.07 off_mode=normal\n"]
    for key in BASS:
        first = key - (12 if key == BASS[0] else 2)
        last = key + (12 if key == BASS[-1] else 1)
        low = 1
        for layer, hard in enumerate(HARD, 1):
            top = round(TOP * layer / len(HARD))
            hertz = 440 * 2 ** ((key - 69) / 12)
            wave = ended(bass_808(hard, hertz, 5.0 if key < 48 else 3.5))
            wave = wave * 0.89 / np.abs(wave).max()
            file = f"808 Bass_{key}_vl{layer}.flac"
            soundfile.write(out / "samples" / file, wave, RATE, "PCM_16")
            volume = 40 * np.log10(top / TOP) - loud(wave)
            text.append(
                f"<region> lokey={first} hikey={last} pitch_keycenter={key} lovel={low}"
                f" hivel={top} {answers(low, top)} volume={volume:.2f} sample={file}\n"
            )
            low = top + 1
    return "".join(text)


def quieter(text: str) -> str:
    """The same map with nothing over 0 dB."""
    said = [float(part.split()[0]) for part in text.split(" volume=")[1:]]
    first, *rest = text.split(" volume=")
    for value, part in zip(said, rest, strict=True):
        first += f" volume={value - max(said):.2f} {part.split(maxsplit=1)[1]}"
    return first


def zipped(out: Path) -> None:
    with zipfile.ZipFile(out.with_suffix(".zip"), "w", zipfile.ZIP_DEFLATED) as bundle:
        for path in sorted(path for path in out.rglob("*") if path.is_file()):
            entry = zipfile.ZipInfo(str(path.relative_to(out)), (2026, 1, 1, 0, 0, 0))
            entry.compress_type = zipfile.ZIP_DEFLATED
            entry.external_attr = 0o644 << 16
            bundle.writestr(entry, path.read_bytes())


def main(kit: Path, out: Path) -> None:
    global KIT
    KIT = kit
    (out / "samples").mkdir(parents=True, exist_ok=True)
    (out / "Programs").mkdir(exist_ok=True)
    maps = {
        machine: {name: pressed(machine, name, piece, out) for name, piece in pieces.items()}
        for machine, pieces in MACHINES.items()
    }
    for machine, own in maps.items():
        lent = {name: maps[whose][name] for name, whose in LENT.get(machine, {}).items()
                if name not in own}  # fmt: skip
        text = HEAD.format(name=machine) + "loop_mode=one_shot\n"
        text = quieter(text + "".join((own | lent).values()))
        (out / "Programs" / f"{machine}.sfz").write_text(text)
    (out / "Programs" / "808 Bass.sfz").write_text(
        quieter(HEAD.format(name="The kick of the 808 as a bass") + bass(out))
    )
    (out / "LICENCE.txt").write_text(LICENCE)
    zipped(out)


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
