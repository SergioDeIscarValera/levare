"""Effects: what pedalboard lacks, as functions of (audio, song). Any pedalboard plugin fits too."""

from functools import lru_cache

import numpy as np
import pedalboard as pb
import soundfile
from scipy import signal

from studio.engine import RATE
from studio.sounds import HOME


def run(audio: np.ndarray, chain: list, song) -> np.ndarray:
    for effect in chain:
        if isinstance(effect, pb.Plugin):
            audio = effect(audio, RATE)
        else:
            audio = effect(audio, song)
        audio = audio.astype(np.float32, copy=False)
    return audio


def db(value) -> float:
    return 10 ** (value / 20)


def low_cut(hz: float, order: int = 2):
    sos = signal.butter(order, hz, "high", fs=RATE, output="sos")
    return lambda audio, song: signal.sosfilt(sos, audio)


def high_cut(hz: float, order: int = 2):
    sos = signal.butter(order, hz, "low", fs=RATE, output="sos")
    return lambda audio, song: signal.sosfilt(sos, audio)


def bell(hz: float, gain: float, q: float = 1.0):
    return pb.PeakFilter(hz, gain, q)


def shelf_low(hz: float, gain: float):
    return pb.LowShelfFilter(hz, gain)


def shelf_high(hz: float, gain: float):
    return pb.HighShelfFilter(hz, gain)


def compress(threshold=-18.0, ratio=3.0, attack=10.0, release=120.0):
    """Threshold is measured from the peak of the part, so it holds whatever its level is."""

    def effect(audio, song):
        peak = np.percentile(np.abs(audio), 99.9) + 1e-9
        squeezed = pb.Compressor(threshold, ratio, attack, release)(
            (audio / peak).astype(np.float32), RATE
        )
        return squeezed * peak

    return effect


def saturate(drive=6.0, mix=1.0, bias=0.08):
    """Tape-like: even and odd harmonics, made at twice the rate so that few fold back."""

    def effect(audio, song):
        peak = np.percentile(np.abs(audio), 99.9) + 1e-9
        up = signal.resample_poly((audio / peak).astype(np.float32), 2, 1, axis=1)
        push = db(drive)
        hot = np.tanh(push * up + bias) - np.tanh(bias)
        wet = signal.resample_poly(hot, 1, 2, axis=1)[:, : audio.shape[1]]
        wet *= np.sqrt(np.mean((audio / peak) ** 2) / (np.mean(wet**2) + 1e-12))
        return peak * ((1 - mix) * audio / peak + mix * wet)

    return effect


def cabinet(name="Direct Cabinet N1"):
    """A guitar speaker in its box, by its impulse response."""

    def effect(audio, song):
        return signal.oaconvolve(audio, impulse(name), axes=1)[:, : audio.shape[1]]

    return effect


def amp(drive=8.0, bright=2.0, cab="Direct Cabinet N1"):
    """A valve guitar amplifier: tight lows in, drive, then a real cabinet."""
    chain = [
        low_cut(90),
        pb.PeakFilter(750, 3, 0.7),
        saturate(drive),
        cabinet(cab),
        pb.PeakFilter(420, -2.0, 0.9),
        pb.PeakFilter(2700, bright, 0.9),
    ]
    return lambda audio, song: run(audio, chain, song)


def tremolo(per_beat=4.0, depth=0.6):
    """The amplifier's: volume in time with the song."""

    def effect(audio, song):
        turns = np.arange(audio.shape[1]) / RATE * song.bpm / 60 * per_beat
        shape = 0.5 + 0.5 * np.tanh(1.8 * np.cos(2 * np.pi * turns)) / np.tanh(1.8)
        return audio * (1 - depth * (1 - shape))

    return effect


def echo(beats=0.75, feedback=0.35, cut=3500.0, ping=True):
    """Repeats in time, darker each time, from side to side. Wet only: put it on a return."""

    def effect(audio, song):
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


def width(amount=1.0, mono_below=0.0):
    def effect(audio, song):
        mid, side = audio.mean(0), (audio[0] - audio[1]) / 2 * amount
        if mono_below:
            sos = signal.butter(2, mono_below, "high", fs=RATE, output="sos")
            side = signal.sosfilt(sos, side)
        return np.stack([mid + side, mid - side])

    return effect


def double(ms=17.0, cents=7.0):
    """One part as two players: a late, detuned copy on the other side."""

    def effect(audio, song):
        mono = audio.mean(0, keepdims=True).astype(np.float32)
        other = pb.PitchShift(cents / 100)(mono, RATE)[0]
        late = round(ms / 1000 * RATE)
        other = np.pad(other, (late, 0))[: mono.shape[1]]
        return np.stack([mono[0], other])

    return effect


def sweep(*points: tuple[float, float], resonance=0.2, kind=pb.LadderFilter.Mode.LPF24):
    """A filter that moves through (beat, Hz) points, a step every 256 samples."""

    def effect(audio, song):
        times = [song.seconds(beat) for beat, _ in points]
        heights = np.log([hz for _, hz in points])
        filter_ = pb.LadderFilter(kind, float(np.exp(heights[0])), resonance)
        out = np.empty_like(audio)
        for at in range(0, audio.shape[1], 256):
            filter_.cutoff_hz = float(np.exp(np.interp(at / RATE, times, heights)))
            piece = np.zeros((2, 256), np.float32)
            chunk = audio[:, at : at + 256]
            piece[:, : chunk.shape[1]] = chunk
            out[:, at : at + 256] = filter_(piece, RATE, reset=False)[:, : chunk.shape[1]]
        return out

    return effect


@lru_cache(maxsize=16)
def impulse(name: str) -> np.ndarray:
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
def spring_impulse(seconds=2.6) -> np.ndarray:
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


def space(name="spring", predelay=20.0, low=200.0, high=9000.0, decay=1.0):
    """A reverb return, wet only. `name` is an impulse of the library, or 'spring'."""

    def effect(audio, song):
        room = spring_impulse() if name == "spring" else impulse(name)
        if decay != 1.0:
            size = max(1, round(room.shape[1] * decay))
            room = room[:, :size] * np.linspace(1, 0, size) ** 1.5
        wet = signal.oaconvolve(audio, room, axes=1)[:, : audio.shape[1]]
        late = round(predelay / 1000 * RATE)
        wet = np.pad(wet, ((0, 0), (late, 0)))[:, : audio.shape[1]]
        return run(wet, [low_cut(low), high_cut(high)], song)

    return effect
