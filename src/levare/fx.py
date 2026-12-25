"""Effects: functions of (audio, song), with audio as (2, samples). Any function like that fits."""

from collections.abc import Callable
from functools import lru_cache
from typing import Any

import numpy as np
import soundfile
from scipy import signal

from levare.dynamics import Audio, compressor
from levare.engine import RATE
from levare.score import Song
from levare.sounds import HOME

type Effect = Callable[[Audio, Song], Audio]


def run(audio: Audio, chain: list[Effect], song: Song) -> Audio:
    for effect in chain:
        audio = effect(audio, song).astype(np.float32, copy=False)
    return audio


def db(value: Any) -> Any:
    return 10 ** (value / 20)


def low_cut(hz: float, order: int = 2) -> Effect:
    sos = signal.butter(order, hz, "high", fs=RATE, output="sos")
    return lambda audio, song: signal.sosfilt(sos, audio)


def high_cut(hz: float, order: int = 2) -> Effect:
    sos = signal.butter(order, hz, "low", fs=RATE, output="sos")
    return lambda audio, song: signal.sosfilt(sos, audio)


def _biquad(b: list[float], a: list[float]) -> Effect:
    return lambda audio, song: signal.lfilter(np.divide(b, a[0]), np.divide(a, a[0]), audio)


def bell(hz: float, gain: float, q: float = 1.0) -> Effect:
    """The equaliser of the Audio EQ Cookbook of Robert Bristow-Johnson, as the shelves are."""
    turn, high = 2 * np.pi * hz / RATE, 10 ** (gain / 40)
    wide, cos = np.sin(turn) / (2 * q), np.cos(turn)
    return _biquad(
        [1 + wide * high, -2 * cos, 1 - wide * high], [1 + wide / high, -2 * cos, 1 - wide / high]
    )


def _shelf(hz: float, gain: float, side: int) -> Effect:
    """`side` is 1 for the lows and -1 for the highs."""
    turn, high = 2 * np.pi * hz / RATE, 10 ** (gain / 40)
    cos = side * np.cos(turn)
    slope = np.sqrt(2 * high) * np.sin(turn)
    up, down = high + 1, high - 1
    return _biquad(
        [
            high * (up - down * cos + slope),
            2 * side * high * (down - up * cos),
            high * (up - down * cos - slope),
        ],
        [up + down * cos + slope, -2 * side * (down + up * cos), up + down * cos - slope],
    )


def shelf_low(hz: float, gain: float) -> Effect:
    return _shelf(hz, gain, 1)


def shelf_high(hz: float, gain: float) -> Effect:
    return _shelf(hz, gain, -1)


def compress(
    threshold: float = -18.0, ratio: float = 3.0, attack: float = 10.0, release: float = 120.0
) -> Effect:
    """Threshold is measured from the peak of the part, so it holds whatever its level is."""

    def effect(audio: Audio, song: Song) -> Audio:
        peak = np.percentile(np.abs(audio), 99.9) + 1e-9
        return compressor(audio / peak, RATE, threshold, ratio, attack, release) * peak

    return effect


def saturate(drive: float = 6.0, mix: float = 1.0, bias: float = 0.08) -> Effect:
    """Tape-like: even and odd harmonics, made at twice the rate so that few fold back."""

    def effect(audio: Audio, song: Song) -> Audio:
        peak = np.percentile(np.abs(audio), 99.9) + 1e-9
        up = signal.resample_poly((audio / peak).astype(np.float32), 2, 1, axis=1)
        push = db(drive)
        hot = np.tanh(push * up + bias) - np.tanh(bias)
        wet = signal.resample_poly(hot, 1, 2, axis=1)[:, : audio.shape[1]]
        wet *= np.sqrt(np.mean((audio / peak) ** 2) / (np.mean(wet**2) + 1e-12))
        return peak * ((1 - mix) * audio / peak + mix * wet)

    return effect


def cabinet(name: str = "Direct Cabinet N1") -> Effect:
    """A guitar speaker in its box, by its impulse response."""

    def effect(audio: Audio, song: Song) -> Audio:
        return signal.oaconvolve(audio, impulse(name), axes=1)[:, : audio.shape[1]]

    return effect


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


def tremolo(per_beat: float = 4.0, depth: float = 0.6) -> Effect:
    """The amplifier's: volume in time with the song."""

    def effect(audio: Audio, song: Song) -> Audio:
        turns = np.arange(audio.shape[1]) / RATE * song.bpm / 60 * per_beat
        shape = 0.5 + 0.5 * np.tanh(1.8 * np.cos(2 * np.pi * turns)) / np.tanh(1.8)
        return audio * (1 - depth * (1 - shape))

    return effect


def echo(
    beats: float = 0.75, feedback: float = 0.35, cut: float = 3500.0, ping: bool = True
) -> Effect:
    """Repeats in time, darker each time, from side to side. Wet only: put it on a return."""

    def effect(audio: Audio, song: Song) -> Audio:
        gap = round(beats * 60 / song.bpm * RATE)
        out, heard = np.zeros_like(audio), audio.mean(0) if ping else audio
        sos = signal.butter(1, [180, cut], "band", fs=RATE, output="sos")
        level = 1.0
        for turn in range(1, 12):
            if level < 0.01 or turn * gap >= audio.shape[1]:
                break
            heard = signal.sosfilt(sos, heard)
            piece = heard[..., : audio.shape[1] - turn * gap] * level
            if ping:
                out[turn % 2, turn * gap :] += piece
            else:
                out[:, turn * gap :] += piece
            level *= feedback
        return out

    return effect


def width(amount: float = 1.0, mono_below: float = 0.0) -> Effect:
    def effect(audio: Audio, song: Song) -> Audio:
        mid, side = audio.mean(0), (audio[0] - audio[1]) / 2 * amount
        if mono_below:
            sos = signal.butter(2, mono_below, "high", fs=RATE, output="sos")
            side = signal.sosfilt(sos, side)
        return np.stack([mid + side, mid - side])

    return effect


def _late(wave: Audio, seconds: Audio) -> Audio:
    """The wave through a tape head that moves: each sample as late as `seconds` says."""
    fine = signal.resample_poly(wave.astype(np.float32), 2, 1)
    when = np.arange(len(wave)) - seconds * RATE
    return np.interp(2 * when, np.arange(len(fine)), fine, left=0.0)


def double(ms: float = 17.0, cents: float = 7.0) -> Effect:
    """One part as two players: a late copy on the other side, whose pitch wanders by `cents`."""

    def effect(audio: Audio, song: Song) -> Audio:
        mono, t = audio.mean(0), np.arange(audio.shape[1]) / RATE
        late = np.full(len(t), ms / 1000)
        for hz in (0.31, 0.73):
            turn = 2 * np.pi * hz
            late += (2 ** (cents / 1200) - 1) / 2 / turn * np.sin(turn * t)
        return np.stack([mono, _late(mono, late)])

    return effect


def chorus(hz: float = 0.5, ms: float = 1.5, mix: float = 0.5) -> Effect:
    """A copy that drifts around 7 ms late, each side the other way: width and movement."""

    def effect(audio: Audio, song: Song) -> Audio:
        swing = ms * np.sin(2 * np.pi * hz * np.arange(audio.shape[1]) / RATE)
        wet = [
            _late(side, (7 + swing * way) / 1000) for side, way in zip(audio, (1, -1), strict=True)
        ]
        return (1 - mix) * audio + mix * np.stack(wet)

    return effect


def sweep(*points: tuple[float, float], resonance: float = 0.2, high: bool = False) -> Effect:
    """A filter of 24 dB per octave that moves through (beat, Hz) points: a low-pass, or with
    `high` a high-pass. It sings on its own at a resonance of 1."""
    hop = 128

    def effect(audio: Audio, song: Song) -> Audio:
        times = [song.seconds(beat) for beat, _ in points]
        starts = np.arange(0, audio.shape[1], hop)
        hz = np.exp(np.interp(starts / RATE, times, np.log([hz for _, hz in points])))
        warped = np.tan(np.pi * np.minimum(hz, 0.45 * RATE) / RATE)
        # The four poles of a transistor ladder, as two pairs.
        grip = (4 * min(resonance, 0.98)) ** 0.25
        poles = [-1 + grip * np.exp(1j * np.pi * turn / 4) for turn in (1, 3)]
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
        stages = np.stack(pairs, axis=1)
        out, memory = np.empty_like(audio), np.zeros((2, 2, 2))
        for at, stage in zip(starts, stages, strict=True):
            piece = audio[:, at : at + hop]
            out[:, at : at + hop], memory = signal.sosfilt(stage, piece, zi=memory)
        return out

    return effect


@lru_cache(maxsize=16)
def impulse(name: str) -> Audio:
    """An impulse response of the library by part of its name, at the rate of the studio."""
    folders = [HOME / "impulses-echothief", HOME / "impulses-voxengo"]
    found = [p for f in folders for p in f.rglob("*.wav") if name.lower() in p.stem.lower()]
    found = [p for p in found if not p.name.startswith("._")]
    if len(found) != 1:
        raise ValueError(f"{name!r} names {len(found)} spaces: {[p.stem for p in found[:15]]}")
    audio, rate = soundfile.read(found[0], dtype="float32", always_2d=True)
    audio = audio.T[:2] if audio.shape[1] > 1 else np.repeat(audio.T, 2, axis=0)
    audio = signal.resample_poly(audio, RATE, rate, axis=1) if rate != RATE else audio
    audio = audio[:, np.argmax(np.abs(audio).max(0) > 0.02 * np.abs(audio).max()) :]
    return audio / np.sqrt((audio**2).sum(1).mean())


@lru_cache(maxsize=4)
def spring_impulse(seconds: float = 2.6) -> Audio:
    """A spring tank. A coil carries high notes slower than low ones, so each trip along it
    comes back more smeared into a chirp: a chain of all-pass filters, once more for each trip."""
    size, stretch, turn = round(seconds * RATE), 5, 0.62
    top = [turn] + [0.0] * (stretch - 1) + [1.0]
    out = np.zeros((2, size))
    for side, trips in enumerate(((0.0331, 0.0419), (0.0353, 0.0402))):
        for trip in trips:
            wave = np.zeros(size)
            wave[0] = 1.0
            for _ in range(28):
                for _ in range(24):
                    wave = signal.lfilter(top, top[::-1], wave)
                wave = np.pad(wave, (round(trip * RATE), 0))[:size] * -0.80
                out[side] += wave
    # Above its limit the coil carries nothing.
    sos = signal.butter(6, [110, 4600], "band", fs=RATE, output="sos")
    out = signal.sosfilt(sos, out)
    return (out / np.sqrt((out**2).sum(1).mean())).astype(np.float32)


def space(
    name: str = "spring",
    predelay: float = 20.0,
    low: float = 200.0,
    high: float = 9000.0,
    decay: float = 1.0,
) -> Effect:
    """A reverb return, wet only. `name` is an impulse of the library, or 'spring'."""

    def effect(audio: Audio, song: Song) -> Audio:
        room = spring_impulse() if name == "spring" else impulse(name)
        if decay != 1.0:
            size = max(1, round(room.shape[1] * decay))
            room = room[:, :size] * np.linspace(1, 0, size) ** 1.5
        wet = signal.oaconvolve(audio, room, axes=1)[:, : audio.shape[1]]
        late = round(predelay / 1000 * RATE)
        wet = np.pad(wet, ((0, 0), (late, 0)))[:, : audio.shape[1]]
        return run(wet, [low_cut(low), high_cut(high)], song)

    return effect
