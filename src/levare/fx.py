"""Effects: functions of (audio, song), with audio as (2, samples). Any function like that fits: it
is given an array and may do with it as it likes. The ones that are here work by slices, on a tape
too, and give back what they were given."""

import itertools
import math
import os
from collections.abc import Callable, Iterator, Sequence
from functools import cached_property, lru_cache
from itertools import groupby
from pathlib import Path
from typing import Any

import numpy as np
import scipy
import soundfile

from levare import aim, engine, taste
from levare.again import again
from levare.dsp import (
    HOP,
    QUIET,
    REACH,
    Audio,
    around,
    bent,
    convolved,
    cut,
    drawn,
    each,
    filtered,
    halves,
    middle,
    moving,
    near,
    nearly_peak,
    paired,
    power,
    shelf,
    silence,
    sounding,
    together,
    tops,
    traced,
    turned,
)
from levare.dynamics import compressor, held
from levare.engine import RATE
from levare.errors import LevareError
from levare.score import Points, Song, pitch
from levare.sounds import HOME, AwayError
from levare.tape import BLOCK, Block, flowing, poured, sounds, taped, whole, wound

type Effect = Callable[[Audio, Song], Audio]

SPEAKER = Path(__file__).parent / "data" / "speaker.npz"  # by `tools/learn/speaker.py`


class Filter:
    """An effect that is a filter and nothing else, by its second-order sections. They are worked
    out when something sounds: a score is read many times for each one that it is played."""

    def __init__(self, design: Callable[[], Audio]) -> None:
        self._design = design

    @cached_property
    def sos(self) -> Audio:
        return self._design()

    def __call__(self, audio: Audio, song: Song) -> Audio:
        return filtered(self.sos, audio)


def ours(effect: Effect) -> bool:
    """One of these, that takes audio on a tape and remembers nothing from one part to the next. One
    that somebody wrote gets an array, and may have a noise that has to go on where it was."""
    return getattr(effect, "__module__", "") == __name__


def run(audio: Audio, chain: list[Effect], song: Song) -> Audio:
    for linear, effects in groupby(chain, lambda effect: isinstance(effect, Filter)):
        if linear:
            # Filters in a row are one filter with more sections, for the price of the first.
            audio = filtered(np.concatenate([e.sos for e in effects]), audio)  # type: ignore[attr-defined]
        else:
            for effect in effects:
                if ours(effect):
                    audio = effect(audio, song.seen)
                else:
                    out = again(effect, whole(audio), song.seen)
                    audio = out if isinstance(audio, np.ndarray) else taped(out)
    return audio.astype(np.float32, copy=False) if isinstance(audio, np.ndarray) else audio


def db(value: Any) -> Any:
    return 10 ** (value / 20)


def _butterworth(hz: float, order: int, kept: str) -> Effect:
    if not 0 < hz < RATE / 2:
        raise LevareError(f"a filter cannot cut at {hz:g} Hz: from 0 to {RATE // 2}")
    return Filter(lambda: scipy.signal.butter(order, hz, kept, fs=RATE, output="sos"))


def low_cut(hz: float, order: int = 2) -> Effect:
    """What is under `hz` goes away, 12 dB an octave, or 6 for each `order`."""
    return _butterworth(hz, order, "high")


def high_cut(hz: float, order: int = 2) -> Effect:
    """What is over `hz` goes away, 12 dB an octave, or 6 for each `order`."""
    return _butterworth(hz, order, "low")


def bell(hz: float, gain: float, q: float = 1.0) -> Effect:
    """The equaliser of the Audio EQ Cookbook of Robert Bristow-Johnson, as the shelves are."""
    turn, high = 2 * np.pi * hz / RATE, 10 ** (gain / 40)
    wide, cos = np.sin(turn) / (2 * q), np.cos(turn)
    above = [1 + wide * high, -2 * cos, 1 - wide * high]
    below = [1 + wide / high, -2 * cos, 1 - wide / high]
    return Filter(lambda: np.array([[*above, *below]]) / below[0])


def shelf_low(hz: float, gain: float) -> Effect:
    """All that is under `hz`, `gain` dB up or down."""
    return Filter(lambda: shelf(hz, gain, 1))


def shelf_high(hz: float, gain: float) -> Effect:
    """All that is over `hz`, `gain` dB up or down."""
    return Filter(lambda: shelf(hz, gain, -1))


def toned(like: Path | str, most: float = 24.0, lift: float = 6.0) -> Effect:
    """The tone of a recording, by thirds of an octave: `most` dB less in any of them, and `lift`
    more between 100 Hz and 8 kHz. Out of there nothing is raised, for what is not in a part is
    noise. It is for a part that does what that recording does: a piano alone after a piano alone.
    `Master(match=0)` then, or the master goes there once more."""
    aim.there(like)

    def effect(audio: Audio, song: Song) -> Audio:
        audio = wound(audio)
        gap = aim.smoothed(aim.of_file(like).curve - aim.bands(audio)[1], 3)
        gap -= np.quantile(gap[aim.BODY], 0.9)
        return aim.shaped(audio, np.clip(gap, -most, np.where(aim.BODY, lift, 0)))

    return effect


def compress(
    threshold: float = -18.0, ratio: float = 3.0, attack: float = 10.0, release: float = 120.0
) -> Effect:
    """Threshold is measured from the peak of the part, so it holds whatever its level is."""

    def effect(audio: Audio, song: Song) -> Audio:
        audio = wound(audio)
        peak = 20 * np.log10(nearly_peak(audio) + 1e-9)
        return compressor(audio, RATE, threshold + peak, ratio, attack, release)

    return effect


def saturate(drive: float = 6.0, mix: float = 1.0, bias: float = 0.08) -> Effect:
    """Tape-like: even and odd harmonics, made at twice the rate so that few fold back."""

    def effect(audio: Audio, song: Song) -> Audio:
        audio = wound(audio)
        peak = nearly_peak(audio) + 1e-9
        push, rest = float(db(drive)) / peak, float(np.tanh(bias))
        wet = bent(audio, lambda wave: np.tanh(push * wave + bias) - rest)
        level = mix * peak * np.sqrt(power(audio) / peak**2 / (power(wet) + 1e-12))
        dry, level = np.float32(1 - mix), np.float32(level)
        return together(lambda _, some, hot: dry * some + level * hot, audio, wet)

    return effect


def sampler(pitch: float = 5.0, bits: int = 12, rate: float = 26_040.0) -> Effect:
    """The first samplers, that few seconds fitted in: 12 bits, 26 kHz, and a record taken in so
    many semitones too fast to save room and played back slow, each sample held until the next. A
    drum gets a rasp on top and a loop goes dark: no filter hides either."""
    pace = rate * 2 ** (-pitch / 12)
    if not (1000 <= pace <= RATE and 2 <= bits <= 24):
        raise LevareError(f"a sampler of {bits} bits at {pace:.0f} Hz: 2 to 24, and 1000 to {RATE}")

    def effect(audio: Audio, song: Song) -> Audio:
        audio = filtered(scipy.signal.butter(4, 0.45 * pace, fs=RATE, output="sos"), audio)
        audio = wound(audio)
        step = max(float(tops(audio, 64).max()), 1e-9) / 2 ** (bits - 1)
        out, size = silence(audio), audio.shape[1]
        for at in range(0, size, BLOCK // 2):
            now = np.arange(at, min(at + BLOCK // 2, size))
            if not near(audio, at - 64, int(now[-1]) + 2):
                continue
            when = np.floor(now * (pace / RATE)) * (RATE / pace)  # the last sample that was taken
            first = int(when[0])
            some = cut(audio, first, int(now[-1]) + 2)
            index = when.astype(np.int64) - first
            part = (when - first - index).astype(np.float32)
            held = some[:, index] * (1 - part) + some[:, index + 1] * part
            out[:, at : at + len(now)] = np.round(held / step) * np.float32(step)
        return out

    return effect


def vinyl(dust: float = -30.0, seed: int = 0) -> Effect:
    """The record that a loop was taken from: pops and a hiss, so many dB under the part, from its
    first sound to its last. It turns 33 times a minute, and every eight turns the dust is the
    same. Once in a piece, on the bus of the loop."""

    def effect(audio: Audio, song: Song) -> Audio:
        return _under(audio, dust, _dust(seed))

    effect.pops = True  # type: ignore[attr-defined]  # each one is a jump in the wave, and is meant
    return effect


def _under(audio: Audio, much: float, laid: Audio, fade: int = 0) -> Audio:
    """A sound that goes round under a part, `much` dB against it, while there is a part."""
    audio = wound(audio)
    heard = list(sounding(audio))
    if not heard:
        return audio
    long = sum(here.stop - here.start for here in heard) / audio.shape[1]
    level = np.float32(db(much) * np.sqrt(power(audio) / long))
    begin, end = heard[0].start, heard[-1].stop
    if fade:  # it goes when the last stroke has, and not when the last echo of nothing has
        tall = tops(audio, RATE // 100).max(0)
        end = min(end, int(np.flatnonzero(tall > tall.max() / 300)[-1]) * (RATE // 100) + fade)
    out = silence(audio)
    for at in range(begin, end, BLOCK // 2):
        to = min(at + BLOCK // 2, end)
        place = np.arange(at - begin, to - begin)
        some = level * laid[:, place % laid.shape[1]]
        if fade:
            some *= np.clip(np.minimum(place, end - begin - place) / fade, 0, 1).astype(np.float32)
        out[:, at:to] = audio[:, at:to] + some
    out[:, end:] = audio[:, end:]
    return out


def air(hiss: float = -35.0, seed: int = 0) -> Effect:
    """The room where people play, and their amplifiers: a breath so many dB under the part, from
    its first sound to its last. Drums that are shut leave holes of nothing, and no room has them.
    Once in a piece, on the bus of the drums. Whoever hears it as a noise has too much."""

    return lambda audio, song: _under(audio, hiss, _breath(seed), 2 * RATE)


@lru_cache(maxsize=1)
def _breath(seed: int) -> Audio:
    """Eleven seconds of it, that end as they begin."""
    size, luck = 11 * RATE, np.random.default_rng(seed)
    sos = scipy.signal.butter(1, (250, 9000), "bandpass", fs=RATE, output="sos")
    long = scipy.signal.sosfilt(sos, luck.standard_normal((2, size + RATE)))
    turn = np.linspace(0, np.pi / 2, RATE)
    out = long[:, :size].copy()
    out[:, :RATE] = out[:, :RATE] * np.sin(turn) + long[:, size:] * np.cos(turn)
    return (out / np.sqrt((out**2).mean())).astype(np.float32)


def damp(times: float = 2.5, most: float = 16.0) -> Effect:
    """A cloth on a drum: each stroke dies so many `times` sooner, and its front stays as it was.
    It makes a hit of a boom: in two published reggaes a stroke falls 20 dB in 22 thousandths of a
    second, and in one that sounded soft beside them, in 122. It shuts `most` dB and no more, for
    behind a drum there is a room."""
    hop = RATE // 1000

    def effect(audio: Audio, song: Song) -> Audio:
        audio = wound(audio)
        level = 20 * np.log10(tops(audio, hop).max(0) + 1e-6)
        under = held(level, 60 / 900) - level  # its last stroke, that is forgotten in a second
        gain = 10 ** (-np.minimum((times - 1) * under, most) / 20)
        ahead = np.pad(gain, 2, "edge")
        gain = np.maximum(gain, ahead[4:])  # it opens before the next one comes
        gain = np.convolve(np.pad(gain, 1, "edge"), (0.25, 0.5, 0.25), "valid")
        return turned(audio, gain, hop)

    return effect


# The hand on a record: for how many beats, and from which second of the sound to which. To and fro,
# to and fro in half the time, and once more to the end.
STROKES = (
    (0.25, 0.0, 0.17), (0.25, 0.17, 0.02), (0.125, 0.0, 0.10), (0.125, 0.10, 0.0),
    (0.25, 0.0, 0.24),
)  # fmt: skip


def scratch(*beats: float, strokes: Sequence[tuple[float, float, float]] = STROKES) -> Effect:
    """A hand on a turntable. What begins to sound at each of those beats goes to and fro under the
    needle, for a beat, and nothing else of the part is heard. Write there a stab or a chop as long
    as the furthest stroke, some 0.3 seconds, in a part of its own. Each of the `strokes` is for how
    many beats, from which second of that sound and to which: (0.25, 0, 0.17) goes, (0.25, 0.17, 0)
    comes back."""
    if not beats or not strokes:
        raise LevareError("a scratch takes the beats where the hand comes down: scratch(4, 12, 20)")
    far = max(max(a, b) for _, a, b in strokes)

    def effect(audio: Audio, song: Song) -> Audio:
        audio = wound(audio)
        out, size = silence(audio), audio.shape[1]
        for beat in song.repeated(beats):
            start, now = round(song.seconds(beat) * RATE), beat
            under = cut(audio, start, start + round(far * RATE) + 2)
            for long, a, b in strokes:
                at, now = round(song.seconds(now) * RATE), now + long
                some = np.arange(min(round(song.seconds(now) * RATE), size) - at)
                if at < 0 or not len(some):
                    continue
                way = (some + 0.5) / len(some)
                # The hand stops where it turns, and the fader closes for a moment.
                place = (a + (b - a) * (1 - np.cos(np.pi * way)) / 2) * RATE
                fader = np.minimum(1, np.minimum(some, len(some) - 1 - some) / (0.004 * RATE))
                index = place.astype(np.int64)
                part = (place - index).astype(np.float32)
                read = under[:, index] * (1 - part) + under[:, index + 1] * part
                out[:, at : at + len(some)] += read * fader.astype(np.float32)
        return out

    return effect


POPS = 700  # in eight turns of a record


@lru_cache(maxsize=2)
def _dust(seed: int) -> Audio:
    """Eight turns of a worn record, as loud as 1: few pops that are heard and many that are not."""
    size = round(8 * 60 / (100 / 3) * RATE)
    luck, out = np.random.default_rng(seed), np.zeros((2, size), np.float32)
    for at, much, hz, lean in zip(
        luck.integers(0, size - 480, POPS),
        np.minimum(luck.lognormal(0, 0.9, POPS), 5) * luck.choice((-1, 1), POPS),
        luck.uniform(900, 5000, POPS),
        luck.uniform(-0.6, 0.6, POPS),
        strict=True,
    ):
        t = np.arange(480) / RATE
        pop = much * np.exp(-t * hz) * np.sin(2 * np.pi * hz * t)
        out[:, at : at + 480] += pop * np.array([[1 - lean], [1 + lean]])
    out /= np.sqrt((out**2).mean())
    sos = scipy.signal.butter(1, (300, 5000), "band", fs=RATE, output="sos")
    hiss = scipy.signal.sosfilt(sos, luck.normal(size=(2, size)))
    out += hiss / np.sqrt((hiss**2).mean())
    return np.asarray(out / np.sqrt((out**2).mean()), np.float32)


def cabinet(name: str = "Direct Cabinet N1") -> Effect:
    """A guitar speaker in its box, by its impulse response."""

    def effect(audio: Audio, song: Song) -> Audio:
        return convolved(audio, impulse(name))

    return effect


@lru_cache(maxsize=8)
def _heard_by(ribbon: float) -> Audio:
    """What a sound that lasts a sample becomes before that speaker: of all the filters with its
    curve the one that keeps nobody waiting, as a cone with a microphone at a hand from it does."""
    with np.load(SPEAKER) as kept:
        hz, *curves = (kept[name].astype(float) for name in ("hz", "dynamic", "ribbon"))
    size = 1 << 14
    each = np.maximum(scipy.fft.rfftfreq(size, 1 / RATE), 1)
    under = 24 * np.minimum(0, np.log2(each / hz[0]))  # a closed box: 24 dB an octave
    out = np.zeros(2048)
    for curve, much in zip(curves, (1, ribbon), strict=True):
        log = (np.interp(np.log2(each), np.log2(hz), curve) + under) * np.log(10) / 20
        turned = scipy.fft.irfft(log, size)
        turned[1 : size // 2] *= 2
        turned[size // 2 + 1 :] = 0
        out += much * scipy.fft.irfft(np.exp(scipy.fft.rfft(turned)), size)[: len(out)]
    out[-256:] *= np.linspace(1, 0, 256)
    return np.stack([out, out]).astype(np.float32) / np.float32(np.sqrt((out**2).sum()))


def speaker(ribbon: float = 0.35) -> Effect:
    """A real guitar speaker, out of a valve amplifier with its knobs in the middle: four of twelve
    inches in a closed box, a dynamic microphone at the cone and so much of a ribbon one behind.
    Full at 100 to 300 Hz, hollow at 800, forward at 3000, and nothing over 6000. A `cabinet` was
    worked out by a program and lets the highs by."""

    def effect(audio: Audio, song: Song) -> Audio:
        return convolved(audio, _heard_by(ribbon))

    return effect


def crunch(gain: float = 24.0, mid: float = 0.0, bright: float = 0.0, tight: float = 140) -> Effect:
    """The amplifier of a rock guitar: two valves, the second on what the first one leaves, and a
    real `speaker`. It takes whole chords. `gain`: 8 only breaks up, 24 is a rhythm, 32 a lead that
    sings. `mid`: 5 is a rock of the seventies, in front, and -4 a modern one, hollow, that leaves
    room. `tight` is where its lows begin to go before the valves: 300 for quick strokes. It wants
    a clean guitar with no amplifier."""
    chain = [
        low_cut(tight, order=1),
        shelf_high(1500, 6),
        saturate(0.6 * gain, bias=0.15),
        low_cut(60, order=1),
        high_cut(9000, order=1),
        saturate(0.4 * gain + 3, bias=-0.3),
        speaker(),
        bell(650, mid + 4, 0.7),
        shelf_high(1800, bright - 3),
    ]
    return lambda audio, song: run(audio, chain, song)


def amp(drive: float = 8.0, bright: float = 2.0, cab: str = "Direct Cabinet N1") -> Effect:
    """A valve guitar amplifier: tight lows in, drive, then a real cabinet."""
    chain = [
        low_cut(90),
        bell(750, 3, 0.7),
        saturate(drive),
        cabinet(cab),
        bell(420, -2.0, 0.9),
        bell(2700, bright, 0.9),
    ]
    return lambda audio, song: run(audio, chain, song)


def high_gain(
    gain: float = 45.0, tight: float = 930.0, bright: float = 0.0, cab: str = "Direct Cabinet N3"
) -> Effect:
    """The amplifier of a metal guitar, with the pedal before it. The pedal evens the strokes and
    takes the lows out, under `tight`, so that they do not blur what the valve does; the speaker
    gives them back, and has its middle scooped out. `gain` goes from 25, that breaks up, to 60. It
    wants a clean guitar with no amplifier, and chords of no more than a root and a fifth."""
    chain = [
        low_cut(80),
        compress(-25, 4, 3, 80),
        low_cut(tight, order=1),
        bell(900, 2, 0.7),
        shelf_high(2700, 7),
        saturate(gain, bias=0.2),
        low_cut(100),
        high_cut(6200),
        cabinet(cab),
        compress(-15, 3, 3, 80),
        bell(130, 8.7, 0.8),
        bell(770, -8.3, 0.8),
        bell(905, -2.3, 0.8),
        bell(3600, bright - 1.7, 0.8),
        high_cut(6200),
    ]
    return lambda audio, song: run(audio, chain, song)


def tremolo(per_beat: float = 4.0, depth: float = 0.6) -> Effect:
    """The amplifier's: volume in time with the song."""

    def effect(audio: Audio, song: Song) -> Audio:
        def shaken(here: slice, some: Audio) -> Audio:
            turns = np.arange(here.start, here.stop) / RATE * song.bpm / 60 * per_beat
            swing = np.cos((2 * np.pi * (turns % 1)).astype(np.float32))
            shape = 0.5 + 0.5 * np.tanh(1.8 * swing) / float(np.tanh(1.8))
            return some * (1 - depth * (1 - shape))

        return each(audio, shaken)

    return effect


def echo(
    beats: float = 0.75, feedback: float = 0.35, cut: float = 3500.0, ping: bool = True
) -> Effect:
    """Repeats in time, darker each time, from side to side. Wet only: put it on a return."""

    def effect(audio: Audio, song: Song) -> Audio:
        gap = round(beats * 60 / song.bpm * RATE)
        audio = wound(audio)
        out, heard = silence(audio), middle(audio) if ping else audio
        sos = scipy.signal.butter(1, [180, cut], "band", fs=RATE, output="sos")
        level = 1.0
        for turn in range(1, 12):
            if level < 0.01 or turn * gap >= audio.shape[1]:
                break
            heard = wound(filtered(sos, heard))
            side = turn % 2 if ping else slice(None)
            for here in sounding(heard):
                late = slice(here.start + turn * gap, min(here.stop + turn * gap, audio.shape[1]))
                if late.stop > late.start:
                    now = slice(here.start, late.stop - turn * gap)
                    out[side, late] += np.float32(level) * heard[..., now]
            level *= feedback
        return out

    return effect


def tape(
    beats: float = 0.75, feedback: float | Points = 0.5, low: float = 250, high: float = 2600,
    dirt: float = 6, wow: float = 0.3, wide: float = 0.6,
) -> Effect:  # fmt: skip
    """The echo of a dub: a loop of tape, that each repeat goes through again, narrower and dirtier.
    `feedback` is how much of it goes back, or a hand on that knob, `((beat, 0.5), (beat, 1.05))`:
    from 1 on it feeds itself and does not stop. The tape is pushed `dirt` dB, its motor is up to
    `wow` hundredths off, and the repeats fall to one side and the other, `wide` of the way. Wet
    only: put it on a return, after a `throw` for a hand that lets one stroke in."""

    def effect(audio: Audio, song: Song) -> Audio:
        audio = wound(audio)
        size, gap = audio.shape[1], (song.seconds(beats) - song.seconds(0)) * RATE
        turning = feedback if isinstance(feedback, Sequence) else [(0, feedback)]
        times, much = zip(*song.timed(turning), strict=True)
        off = wow / 100 * RATE / 7.85  # samples that the head is early or late, for that much speed
        step, keep = min(BLOCK, int(gap - 2 * off) - 2), int(gap + 2 * off) + 3
        if step < 64:
            raise LevareError(f"{beats:g} beats are too few between the heads of a tape")
        sos = scipy.signal.butter(1, [low, high], "band", fs=RATE, output="sos")
        peak, push = float(tops(audio, 64).max(initial=0)) + 1e-9, db(dirt)
        sides = np.sqrt((1 + wide * np.array([[-1, 1], [1, -1]])) / 2)

        def work() -> Iterator[Block]:
            loop, memory = np.zeros((2, keep)), np.zeros((1, 2, 2))
            for start in range(0, size, step):
                here = slice(start, min(start + step, size))
                if not loop.any() and not sounds(audio, (..., here)):
                    yield here, None
                    continue
                now = np.arange(here.start, here.stop)
                turn = 2 * np.pi * now / RATE
                late = gap + off * (0.6 * np.sin(0.55 * turn) + 0.4 * np.sin(2.3 * turn))
                place = keep + now - start - late
                left = place.astype(int)
                heard = loop[:, left] + (loop[:, left + 1] - loop[:, left]) * (place - left)
                heard, memory = scipy.signal.sosfilt(sos, heard, zi=memory)
                # There are two tracks, and each goes back into the other: one has the odd repeats.
                fresh = heard[::-1] * np.interp(now / RATE, times, much)
                fresh[0] += audio[:, here].mean(0) / peak
                loop = np.concatenate([loop, np.tanh(fresh * push) / push], axis=1)[:, -keep:]
                if np.abs(loop).max() < QUIET:
                    loop[:], memory[:] = 0, 0
                yield here, (sides @ heard * peak).astype(np.float32)

        return poured(audio, work())

    return effect


def throw(*windows: tuple[float, float], ease: float = 10) -> Effect:
    """A hand on the send: only what sounds in these (beat, beats) gets through, and it takes `ease`
    milliseconds to open and to shut. On a return, before its echo: one stroke of a bar repeats."""

    def effect(audio: Audio, song: Song) -> Audio:
        hand, spans = ease / 1000, list[list[float]]()
        for beat, long in sorted(windows):
            on, off = song.seconds(beat), song.seconds(beat + long)
            if spans and on - 2 * hand <= spans[-1][1]:
                spans[-1][1] = max(spans[-1][1], off)
            else:
                spans.append([on, off])
        shut = [(0.0, 0.0)] if not spans else [
            one for on, off in spans for one in ((on - hand, 0), (on, 1), (off, 1), (off + hand, 0))
        ]  # fmt: skip
        hand_at = traced(*zip(*shut, strict=True))

        def opened(here: slice, some: Audio) -> Audio:
            return some * hand_at(np.arange(here.start, here.stop) / RATE).astype(np.float32)

        return each(audio, opened)

    return effect


def brake(*stops: tuple[float, float]) -> Effect:
    """A finger on the record: at each (beat, beats) it slows down until it stops, and falls as it
    does. Then it goes on where it would be: on the master, `brake((31, 1))` leaves a hole of a beat
    before what comes at 32."""

    def effect(audio: Audio, song: Song) -> Audio:
        audio = wound(audio)
        spans = [(song.seconds(at) * RATE, song.seconds(at + long) * RATE) for at, long in stops]

        def work() -> Iterator[Block]:
            for here, some in flowing(audio):
                now = np.arange(here.start, here.stop)
                for start, stop in spans:
                    there = np.flatnonzero((now >= start) & (now < stop))
                    if not len(there):
                        continue
                    turn = (now[there] - start) / (stop - start)
                    # Its speed is 1 - turn ** 1.3, and this is how far that has taken it.
                    place = start + (turn - turn**2.3 / 2.3) * (stop - start)
                    left = place.astype(int)
                    wave = cut(audio, left[0], left[-1] + 2)
                    one, two = wave[:, left - left[0]], wave[:, left - left[0] + 1]
                    some = np.zeros((2, len(now)), np.float32) if some is None else some.copy()
                    some[:, there] = (one + (two - one) * (place - left)) * (1 - turn**4)
                yield here, some

        return poured(audio, work())

    return effect


def backwards(*spans: tuple[float, float]) -> Effect:
    """What sounds from the first beat of each span to the second is played from its end to its
    beginning. A cymbal struck at the first one grows out of nothing, and is cut where whatever it
    announces begins."""

    def effect(audio: Audio, song: Song) -> Audio:
        audio = wound(audio)
        ends = [(round(song.seconds(a) * RATE), round(song.seconds(b) * RATE)) for a, b in spans]

        def work() -> Iterator[Block]:
            for here, some in flowing(audio):
                for start, stop in ends:
                    first, last = max(here.start, start), min(here.stop, stop)
                    if first >= last:
                        continue
                    size = here.stop - here.start
                    some = np.zeros((2, size), np.float32) if some is None else some.copy()
                    turned = cut(audio, start + stop - last, start + stop - first)[:, ::-1]
                    some[:, first - here.start : last - here.start] = turned
                yield here, some

        return poured(audio, work())

    return effect


def ring(
    much: float = -10.0, seconds: float = 2.0, strings: Sequence[int | str] | None = None
) -> Effect:
    """The strings that nobody plays: in a harp, or a piano with its pedal down, each note wakes up
    all the ones that share something with it, and samples of one string at a time have none of it.
    They sound `much` dB under the part, and A3 falls 9 dB in `seconds`, the low ones more slowly.
    `strings` are the ones there are: `range(21, 109)` for a piano, `"E2 A2 D3".split()` for what a
    guitar leaves open, and with none said, those of a harp in the key of the song."""

    def effect(audio: Audio, song: Song) -> Audio:
        there = tuple(map(pitch, strings)) if strings is not None else _harp(song.key)
        audio = wound(audio)
        wet = wound(convolved(audio, _strings(there, seconds)))
        dry = power(audio)
        level = db(much) * np.sqrt(dry / (power(wet) + 1e-20))
        return together(lambda _, some, other: some + np.float32(level) * other, audio, wet)

    return effect


def _harp(key: str) -> tuple[int, ...]:
    """Its strings, tuned to a key by the pedals, or all there could be if the song has none."""
    inside = taste.key(key) if key else None
    return tuple(
        note for note in range(24, 104) if not inside or (note - inside.tonic) % 12 in inside.scale
    )


@lru_cache(maxsize=8)
def _strings(there: tuple[int, ...], seconds: float) -> Audio:
    """What all of them do when something strikes the board they are tied to."""
    dice = np.random.default_rng(7)
    t = np.arange(round(min(5 * seconds, LONGEST) * RATE)) / RATE
    out = np.zeros((2, len(t)), np.float32)
    for note in there:
        for partial in (1, 2, 3):
            # A little out of tune, as a string is, and a little sharp in what it has above.
            hertz = 440 * 2 ** ((note - 69 + dice.normal(0, 0.015)) / 12) * partial
            hertz *= 1 + 0.0002 * partial**2
            turns, gains = dice.uniform(0, 2 * np.pi, 2), db(dice.normal(0, 2, 2))
            if hertz > 5000:
                continue
            fall = seconds * (220 / hertz) ** 0.45
            gains *= (300 / max(hertz, 90)) ** 0.7 / partial
            wave = np.exp((2j * np.pi * hertz - 1 / fall) * t)
            for side, turn, gain in zip(out, turns, gains, strict=True):
                side += (gain * np.exp(1j * turn) * wave).imag
    # They wake up, for nobody plucked them, and what is left of them at the end fades.
    out *= (1 - np.exp(-t / 0.03)) * np.minimum(1, 5 * (1 - t / t[-1]))
    return out / np.sqrt((out**2).sum(1).mean())


def agree(below: float = 1200.0) -> Effect:
    """Two microphones far apart brought to one place, under `below` hertz. They hear the same
    string at different times, and whatever adds them, a phone or `width` under 1, takes 6 to 16 dB
    from some keys and nothing from the ones beside them: a piano sounds hollow and broken. Each
    partial of the right one is turned until it goes with the left one, as loud as it was. First in
    the channel of a piano, before `width`."""
    size, hop, around = 4096, 1024, 4
    window = scipy.signal.get_window("hann", size).astype(np.float32)
    hertz = scipy.fft.rfftfreq(size, 1 / RATE)
    much = np.clip(2 - hertz / below, 0, 1).astype(np.float32)

    def turned(audio: Audio, first: int, last: int) -> Audio:
        """The right one from one hop to another."""
        a, b = first - 3 - around, last + around
        some = cut(audio, a * hop, (b - 1) * hop + size)
        rows = np.lib.stride_tricks.sliding_window_view(some, size, -1)[:, ::hop]
        left, right = scipy.fft.rfft(rows * window)
        both = left * right.conj()
        long = np.cumsum(np.pad(both, ((1, 0), (0, 0))), axis=0)
        near = long[2 * around + 1 :] - long[: -2 * around - 1]
        near[:, 1:-1] += near[:, :-2] + near[:, 2:]
        turn = np.exp(1j * np.angle(near) * much).astype(np.complex64)
        runs = scipy.fft.irfft(right[around:-around] * turn, size) * (window / np.float32(1.5))
        out = np.zeros((len(runs) + 3, hop), np.float32)
        for i in range(4):
            out[i : i + len(runs)] += runs[:, i * hop : (i + 1) * hop]
        return out[3:-3].reshape(-1)

    def effect(audio: Audio, song: Song) -> Audio:
        audio = wound(audio)

        def work() -> Iterator[Block]:
            for here, some in flowing(audio, 4 * BLOCK // hop * hop):
                if some is None:
                    yield here, None
                    continue
                first, last = here.start // hop, -(-here.stop // hop)
                right = turned(audio, first, last)[: here.stop - here.start]
                yield here, np.stack([some[0], right])

        return poured(audio, work())

    return effect


def width(amount: float = 1.0, mono_below: float = 0.0) -> Effect:
    """How far apart its two sides are: 0 is one channel, 1 as it was, 2 twice as wide. Under
    `mono_below` hertz it is one channel. What was recorded in one has no sides: `double` it. Under
    1 it adds what two microphones heard, and a piano needs `agree` before it."""

    def effect(audio: Audio, song: Song) -> Audio:
        both = wound(halves(audio))
        mid, side = both[0], each(both[1], lambda _, some: some * amount)
        if mono_below:
            side = filtered(scipy.signal.butter(2, mono_below, "high", fs=RATE, output="sos"), side)
        return halves(paired(mid, side), 1)

    return effect


def _late(wave: Audio, seconds: Callable[[Audio], Audio]) -> Audio:
    """The wave through a tape head that moves: at each second, as late as `seconds` says."""
    out = silence(wave)
    for at in range(0, len(wave), BLOCK // 2):
        now = np.arange(at, min(at + BLOCK // 2, len(wave)))
        when = now - seconds(now / RATE) * RATE
        first = int(np.floor(when.min()))
        count = (int(when.max()) + 2 - first + HOP) // HOP * HOP
        if not near(wave, first - REACH, first + count + REACH):
            continue
        fine = drawn(around(wave, first, first + count), 2).reshape(-1)
        place = 2 * (when - first)
        index = place.astype(np.int64)
        part = (place - index).astype(np.float32)
        late = np.where(when < 0, 0, fine[index] * (1 - part) + fine[index + 1] * part)
        out[now[0] : now[-1] + 1] = late
    return out


def double(ms: float = 17.0, cents: float = 7.0) -> Effect:
    """One part as two players: a late copy on the other side, whose pitch wanders by `cents`."""

    def effect(audio: Audio, song: Song) -> Audio:
        def late(t: Audio) -> Audio:
            turns = [2 * np.pi * hz for hz in (0.31, 0.73)]
            drift = np.sum([np.sin(turn * t) / turn for turn in turns], axis=0)
            return ms / 1000 + (2 ** (cents / 1200) - 1) / 2 * drift

        mono = wound(middle(audio))
        return paired(mono, _late(mono, late))

    return effect


def chorus(hz: float = 0.5, ms: float = 1.5, mix: float = 0.5) -> Effect:
    """A copy that drifts around 7 ms late, each side the other way: width and movement."""

    def effect(audio: Audio, song: Song) -> Audio:
        def late(way: int) -> Callable[[Audio], Audio]:
            return lambda t: (7 + way * ms * np.sin(2 * np.pi * hz * t)) / 1000

        audio = wound(audio)
        wet = paired(_late(audio[0], late(1)), _late(audio[1], late(-1)))
        return together(lambda _, some, other: (1 - mix) * some + mix * other, audio, wet)

    return effect


# The speaker of an electric organ: turns a second, slow and fast, of the horn and of the drum, and
# the seconds that each takes to get two thirds of the way up, and down.
HORN, DRUM = (0.5, 6.6, 0.16, 0.32), (0.45, 6.0, 4.1, 1.4)
ARM, AWAY = 0.19, 0.6  # metres from the axle to the mouth of the horn, and to each microphone
SOUND = 343.0  # metres a second
CROSS, BEAM = 800.0, 3000.0  # Hz where the horn takes over, and from where it is a beam
DRIVER = 6000.0  # Hz that it goes up to
DULL, BRIGHT, NARROW = -8.0, -18.0, 0.7  # dB that its back lacks, under the beam and in it
SCANNED = 6.87  # turns a second of what reads the line of an organ, up and down
LINE = 1.05  # ms that it has


def _turned(lever: Points, size: int, rotor: tuple[float, ...]) -> Callable[[Audio], Audio]:
    """How many turns a rotor has given at each second. It has a weight, and takes its time."""
    *speeds, up, down = rotor
    step = HOP / RATE
    goals = dict(sorted((round(max(0.0, at) / step), speeds[int(fast)]) for at, fast in lever))
    now = goal = goals[min(goals)]
    turns = [0.0]
    for index in range(size // HOP + 2):
        goal = goals.get(index, goal)
        now += (goal - now) * (1 - math.exp(-step / (up if goal > now else down)))
        turns.append(turns[-1] + now * step)
    times = np.arange(len(turns)) * step
    return traced(times, turns)


def leslie(*lever: tuple[float, str]) -> Effect:
    """The speaker of an electric organ: a horn that turns for the highs, a drum for the lows, and
    a microphone at each side. The `lever` is moved at some beats, `(0, "slow"), (32, "fast")`: the
    horn gets there in half a second and the drum in several. A guitar goes through it too."""
    if odd := {what for _, what in lever} - {"slow", "fast"}:
        raise LevareError(f"a leslie goes slow or fast, not {sorted(odd)[0]}")
    low, high = (scipy.signal.butter(2, CROSS / (RATE / 2), kept, output="sos")
                 for kept in ("low", "high"))  # fmt: skip
    beam = scipy.signal.butter(1, BEAM / (RATE / 2), output="sos")
    driver = scipy.signal.butter(2, DRIVER / (RATE / 2), output="sos")

    def effect(audio: Audio, song: Song) -> Audio:
        moved = song.timed([(at, float(what == "fast")) for at, what in lever or [(0, "slow")]])
        wave, size = wound(middle(audio)), audio.shape[1]
        horn, drum = (_turned(moved, size, rotor) for rotor in (HORN, DRUM))
        highs = wound(filtered(np.concatenate([high, high, driver]), wave))
        lows = filtered(np.concatenate([low, low]), wave)

        def side(where: float) -> Audio:
            def away(turns: Audio) -> Audio:
                """From 0, when it looks at the microphone, to 1, when it gives it the back."""
                return 0.5 - 0.5 * np.cos(2 * np.pi * (turns - where))

            def far(t: Audio) -> Audio:
                """Metres from the mouth of the horn to the microphone."""
                return np.sqrt((AWAY - ARM) ** 2 + 4 * ARM * AWAY * away(horn(t)))

            def heard(here: slice, some: Audio, dull: Audio) -> Audio:
                t = np.arange(here.start, here.stop) / RATE
                behind = away(horn(t))
                out = dull * db(DULL * behind) + (some - dull) * db(BRIGHT * behind**NARROW)
                return out.astype(np.float32)

            thrown = _late(highs, lambda t: far(t) / SOUND)
            return together(heard, thrown, filtered(beam, thrown))

        def turned(here: slice, some: Audio) -> Audio:
            """The drum throws the lows down and all around: both sides hear it at once."""
            t = np.arange(here.start, here.stop) / RATE
            return (some * db(-1.5 + 1.5 * np.cos(2 * np.pi * drum(t)))).astype(np.float32)

        deep = wound(together(turned, lows))
        sides = (together(lambda _, a, b: a + b, side(where), deep) for where in (-1 / 6, 1 / 6))
        return paired(*sides)

    return effect


def scanner(setting: str = "C3") -> Effect:
    """The vibrato that an electric organ has inside, from "V1" to "V3" as it is deeper, and with
    the sound of before beside it, a chorus, from "C1" to "C3", which is the one of jazz and of
    gospel. It goes before the amplifier and the `leslie`."""
    if len(setting) != 2 or setting[0] not in "VC" or setting[1] not in "123":
        raise LevareError(f"{setting} is no vibrato of an organ: V1 to V3, or C1 to C3")
    deep = LINE * int(setting[1]) / 3 / 1000

    def effect(audio: Audio, song: Song) -> Audio:
        def late(t: Audio) -> Audio:
            return deep * np.abs(2 * (SCANNED * t % 1) - 1)

        audio = wound(audio)
        wet = paired(_late(audio[0], late), _late(audio[1], late))
        if setting[0] == "V":
            return wet
        return together(lambda _, some, other: (some + other) / 2, audio, wet)

    return effect


def sweep(*points: tuple[float, float], resonance: float = 0.2, high: bool = False) -> Effect:
    """A filter of 24 dB per octave that moves through (beat, Hz) points: a low-pass, or with
    `high` a high-pass. It sings on its own at a resonance of 1."""
    hop = 128
    # The four poles of a transistor ladder, as two pairs.
    grip = (4 * min(resonance, 0.98)) ** 0.25
    poles = [-1 + grip * np.exp(1j * np.pi * turn / 4) for turn in (1, 3)]

    def stages(warped: Audio) -> Audio:
        """The two sections at each of some frequencies."""
        pairs = []
        for pole in poles:
            size, lean = abs(pole) ** 2, -2 * pole.real
            if high:
                size, lean = 1 / size, lean / size
            w2 = warped**2 * size
            top = np.ones_like(w2) if high else w2
            low = 1 + lean * warped + w2
            above = [top / low, (-2 if high else 2) * top / low, top / low]
            below = [np.ones_like(w2), 2 * (w2 - 1) / low, (1 - lean * warped + w2) / low]
            pairs.append(np.stack([*above, *below], axis=1))
        return np.stack(pairs, axis=1)

    def effect(audio: Audio, song: Song) -> Audio:
        way = song.timed([(beat, float(np.log(hz))) for beat, hz in points])
        starts, (times, levels) = np.arange(0, audio.shape[1], hop), zip(*way, strict=True)
        hz = np.exp(np.interp(starts / RATE, times, levels))
        return moving(stages(np.tan(np.pi * np.minimum(hz, 0.45 * RATE) / RATE)), audio, hop)

    return effect


def wah(*foot: tuple[float, float], rock: float = 1, touch: bool = False) -> Effect:
    """A pedal with the voice of a mouth, that a foot moves: `rock` times a beat, heel on it and toe
    between, wacka wacka; or through (beat, 0 to 1) points, from heel to toe; or, with `touch`, no
    foot at all: it opens as hard as each note is struck, for a clavinet or a bass."""
    hop = 128

    def stages(toe: Audio) -> Audio:
        """What Julius Smith measured in a Cry Baby, at each place of the pedal."""
        turn = 2 * np.pi * 450 * 2 ** (2.3 * toe) / RATE
        size = 1 - turn / 2 / 2 ** (3 - 2 * toe)
        much, none = 0.1 * 4**toe, np.zeros_like(toe)
        rows = [much, -much, none, none + 1, -2 * size * np.cos(turn), size**2]
        return np.stack(rows, axis=1)[:, None]

    def effect(audio: Audio, song: Song) -> Audio:
        audio = wound(audio)
        starts = np.arange(0, audio.shape[1], hop)
        if touch:
            level = 20 * np.log10(tops(audio, hop).max(0) + 1e-6)
            level = held(level, 60 * hop / RATE / 0.5)  # it shuts in half a second
            toe = np.clip((level - level.max(initial=-120) + 30) / 24, 0, 1)
            keep = np.exp(-hop / RATE / 0.01)
            toe = scipy.signal.lfilter([1 - keep], [1, -keep], toe)
        elif foot:
            times, toes = zip(*song.timed(foot), strict=True)
            toe = np.interp(starts / RATE, times, toes)
        else:
            grid = np.arange(0, song.end + 16, 0.25)
            beats = np.interp(starts / RATE, [song.seconds(beat) for beat in grid], grid)
            toe = 0.5 - 0.5 * np.cos(2 * np.pi * rock * beats)
        return moving(stages(np.clip(toe, 0, 1)), audio, hop)

    return effect


def swell(*points: tuple[float, float], bright: float = 0.15) -> Effect:
    """A hairpin through (beat, dB) points, on what is already sounding: a held note grows. The
    highs grow by `bright` more than the rest, as they do when somebody bows harder: 0.1 in the
    strings and 0.3 in the brass of the orchestra that Levare downloads. All that is before the
    first point is as loud as it, and what is after the last one as that: a part that also plays
    elsewhere begins and ends at 0 dB, `(23.9, 0), (24, -9), (32, 0)`."""
    split = scipy.signal.butter(1, 1500 / (RATE / 2), output="sos")

    def effect(audio: Audio, song: Song) -> Audio:
        hairpin = traced(*zip(*song.timed(points), strict=True))

        def grown(here: slice, some: Audio, low: Audio) -> Audio:
            level = hairpin(np.arange(here.start, here.stop) / RATE)
            return low * db(level) + (some - low) * db(level * (1 + bright))

        audio = wound(audio)
        return together(grown, audio, filtered(split, audio))

    return effect


def rise(*spans: tuple[float, float], low: float = 250, high: float = 9000) -> Effect:
    """What is held climbs from a beat to another, from `low` to `high` Hz and out of nothing, and
    is gone there. On `Surge("Noise Make")` it is the riser of a dance floor, and on a chord it is
    a band that comes nearer."""
    opens = [point for a, b in spans for point in ((a, low), (b, high), (b + 0.01, low))]
    shut = -90.0  # dB
    grows = [
        point
        for a, b in spans
        for point in ((a - 0.01, shut), (a, -30.0), (b - 0.02, 0.0), (b, shut))
    ]
    # In the order of their beats, and at the same one as they are here: it is shut and it opens.
    opens, grows = (sorted(some, key=lambda point: point[0]) for some in (opens, grows))
    chain = [sweep(*opens, resonance=0.35), swell(*grows, bright=0)]

    def effect(audio: Audio, song: Song) -> Audio:
        return run(audio, chain, song)

    return effect


@lru_cache(maxsize=16)
def impulse(name: str) -> Audio:
    """An impulse response of the library by part of its name, at the rate of the studio."""
    folders = [HOME / "impulses-echothief", HOME / "impulses-voxengo"]
    found = [p for f in folders for p in f.rglob("*.wav") if name.lower() in p.stem.lower()]
    found = [p for p in found if not p.name.startswith("._")]
    if not found and (gone := [folder.name for folder in folders if not folder.exists()]):
        raise AwayError(gone, repr(name))
    if len(found) != 1:
        raise ValueError(f"{name!r} names {len(found)} spaces: {[p.stem for p in found[:15]]}")
    audio, rate = soundfile.read(found[0], dtype="float32", always_2d=True)
    audio = audio.T[:2] if audio.shape[1] > 1 else np.repeat(audio.T, 2, axis=0)
    audio = scipy.signal.resample_poly(audio, RATE, rate, axis=1) if rate != RATE else audio
    audio = audio[:, np.argmax(np.abs(audio).max(0) > 0.02 * np.abs(audio).max()) :]
    return audio / np.sqrt((audio**2).sum(1).mean())


EARLY = 0.08  # seconds: the walls that are told apart, and that say what place it is
LONGEST = 15.0  # seconds that a space may last
SHUTS = 0.05  # seconds that the door of a gated one takes


@lru_cache(maxsize=4)
def _longer(name: str, by: float) -> Audio:
    """A space whose tail takes so many times as long to die. What the walls say at first stays as
    it was recorded. The tail is noise with the colour of its own, where each band falls at its own
    pace, as in any room, and slower: it has no end where the recording had one."""
    room = spring_impulse() if name == "spring" else impulse(name)
    size, hop = 2048, 512
    turns = np.hanning(size + 1)[:-1]
    bins = np.fft.rfftfreq(size, 1 / RATE)
    edges = np.searchsorted(bins, [0, *(88 * 2 ** (np.arange(16) / 2)), RATE])
    frames = np.pad(room, ((0, 0), (size // 2, size)))
    runs = np.lib.stride_tricks.sliding_window_view(frames, size, axis=1)[:, ::hop]
    heard = np.fft.rfft(runs * turns, axis=2)
    power = (np.abs(heard) ** 2).mean(0)
    at = np.arange(len(power)) * hop / RATE
    begin = int(np.searchsorted(at, EARLY))
    level, fall, alike = np.zeros(len(bins)), np.ones(len(bins)), np.zeros(len(bins))
    for low, high in itertools.pairwise(edges):
        if high <= low:
            continue
        band = power[:, low:high].mean(1) + 1e-20
        left = 10 * np.log10(np.cumsum(band[::-1])[::-1] / band.sum())
        # From where it is a tail to where the recording has nothing but its own noise.
        there = np.flatnonzero((np.arange(len(at)) >= begin) & (left > left[begin] - 20))
        slope = -np.polyfit(at[there], left[there], 1)[0] if len(there) > 2 else 60 / EARLY
        fall[low:high] = max(slope, 60 / LONGEST) / by  # dB in a second
        level[low:high] = np.sqrt(band[begin : begin + 8].mean())
        # As wide as it was: how much the two sides of the tail say the same.
        left_, right = heard[:, begin : there[-1] + 1 if len(there) else begin + 8, low:high]
        both = np.sqrt((np.abs(left_) ** 2).sum() * (np.abs(right) ** 2).sum()) + 1e-20
        alike[low:high] = np.clip((left_ * right.conj()).sum().real / both, 0, 1)
    long = min(LONGEST, 60 / fall[(bins > 100) & (bins < 10_000)].min())
    count = int(long * RATE / hop) + 1
    when = np.arange(count)[:, None] * hop / RATE
    shape = level * 10 ** (-fall * np.maximum(0, when - EARLY) / 20)
    luck = np.random.default_rng(1)
    tail = np.zeros((2, count * hop + size), np.float32)
    one, other = (luck.normal(size=(count, len(bins), 2)) @ [1, 1j] for _ in range(2))
    for side, noise in zip(tail, (one, alike * one + np.sqrt(1 - alike**2) * other), strict=True):
        waves = np.fft.irfft(noise * shape / np.sqrt(2), size, axis=1) * turns
        for i, wave in enumerate(waves):
            side[i * hop : i * hop + size] += wave
    tail = tail[:, size // 2 :] / np.sqrt(1.5)  # as loud as one window, where three meet
    out = np.zeros((2, max(tail.shape[1], room.shape[1])), np.float32)
    # One gives way to the other while the walls blur, with the same power all the way.
    a, b = round(EARLY / 2 * RATE), round(2 * EARLY * RATE)
    turn = np.clip((np.arange(out.shape[1]) - a) / (b - a), 0, 1) * np.pi / 2
    out[:, : room.shape[1]] = room * np.cos(turn[: room.shape[1]])
    out[:, : tail.shape[1]] += tail * np.sin(turn[: tail.shape[1]])
    return out / np.sqrt((out**2).sum(1).mean())


@lru_cache(maxsize=4)
def spring_impulse(seconds: float = 2.6) -> Audio:
    """A spring tank, made once and kept beside the takes: it takes longer than to play with it."""
    kept = engine.CACHE.parent / "held" / f"spring-1-{round(seconds * RATE)}.npy"
    if kept.is_file():
        return np.asarray(np.load(kept))
    made = _coiled(seconds)
    kept.parent.mkdir(parents=True, exist_ok=True)
    fresh = kept.with_suffix(f".{os.getpid()}.npy")
    np.save(fresh, made)
    fresh.replace(kept)
    return made


def _coiled(seconds: float) -> Audio:
    """A coil carries high notes slower than low ones, so each trip along it comes back more smeared
    into a chirp: a chain of all-pass filters, once more for each trip."""
    size, turn = round(seconds * RATE), 0.62
    span = scipy.fft.next_fast_len(6 * size, real=True)
    both = np.zeros((2, span // 2 + 1), np.complex128)
    # Each frequency by itself: a chain of filters is a power, and all the trips a geometric sum.
    for at in range(0, both.shape[1], BLOCK):
        around = 2 * np.pi * np.arange(at, min(at + BLOCK, both.shape[1])) / span
        late = np.exp(-5j * around)
        coil = ((turn + late) / (1 + turn * late)) ** 24
        for i, back in enumerate((0.0331, 0.0419, 0.0353, 0.0402)):
            trip = -0.8 * coil * np.exp(-1j * around * round(back * RATE))
            both[i // 2, at : at + BLOCK] += trip * (1 - trip**28) / (1 - trip)
    out = scipy.fft.irfft(both, span)[:, :size]
    # Above its limit the coil carries nothing.
    sos = scipy.signal.butter(6, [110, 4600], "band", fs=RATE, output="sos")
    out = scipy.signal.sosfilt(sos, out)
    return (out / np.sqrt((out**2).sum(1).mean())).astype(np.float32)


def space(
    name: str = "spring",
    predelay: float = 20.0,
    low: float = 200.0,
    high: float = 9000.0,
    decay: float = 1.0,
    gate: float = 0.0,
) -> Effect:
    """A reverb return, wet only. `name` is an impulse of the library, or 'spring'. With `decay` it
    dies away in so many times as long: 0.5 is a drier room, and 3 makes a cathedral of a hall. With
    `gate` somebody shuts the door so many seconds after each stroke: 0.25 of a large hall is the
    snare of the eighties."""

    def effect(audio: Audio, song: Song) -> Audio:
        room = spring_impulse() if name == "spring" else impulse(name)
        if decay > 1:
            room = _longer(name, decay)
        elif decay < 1:
            size = max(1, round(room.shape[1] * decay))
            room = room[:, :size] * np.linspace(1, 0, size) ** 1.5
        audio = wound(audio) if gate else audio
        wet = convolved(audio, room, early=-round(predelay / 1000 * RATE))
        wet = run(wet, [low_cut(low), high_cut(high)], song)
        return _shut(wet, audio, predelay / 1000 + gate) if gate else wet

    return effect


def _shut(wet: Audio, dry: Audio, after: float) -> Audio:
    """A door that opens with each stroke of what goes into a room, and closes so long after it."""
    hop = RATE // 200
    level = tops(dry, hop).max(0)
    # A stroke is louder than all that came in the twenty milliseconds before it.
    before = np.max([np.r_[np.zeros(late), level[: len(level) - late]] for late in (1, 2, 3, 4)], 0)
    strokes = (level > 2 * before) & (level > 0.05 * level.max(initial=0))
    times = np.arange(len(level)) * hop / RATE
    since = times - np.maximum.accumulate(np.where(strokes, times, -np.inf))
    door = traced(times, np.clip(1 + (after - since) / SHUTS, 0, 1))

    def closed(here: slice, some: Audio) -> Audio:
        return some * door(np.arange(here.start, here.stop) / RATE)

    return together(closed, wet)
