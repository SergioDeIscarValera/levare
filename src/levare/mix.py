"""The desk: levels in LU, sends, buses, ducking and a master that lands on its loudness."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field

import numpy as np
import pyloudnorm
from scipy import signal

from levare.dynamics import Audio, compressor, limiter
from levare.engine import RATE
from levare.fx import Effect, db, low_cut, run
from levare.score import Song

REFERENCE = -20.0  # LUFS a channel at level 0 plays at, before the master
# dB per octave of the spectrum by genre, 100 Hz to 4 kHz (Pestana, Ma and Reiss, AES 135).
SLOPES = {
    "electronic": -4.5, "hiphop": -4.9, "pop": -5.7, "rock": -5.9, "rnb": -6.2,
    "folk": -7.1, "jazz": -7.8,
}  # fmt: skip


@dataclass
class Channel:
    level: float = -9.0  # LU against the reference: how loud it is while it plays
    pan: float = 0.0  # -1 left, 1 right
    fx: list[Effect] = field(default_factory=list)
    sends: dict[str, float] = field(default_factory=dict)  # return: dB
    bus: str = ""
    ride: list[tuple[float, float]] = field(default_factory=list)  # (beat, dB) automation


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
    lufs: float = -12.0
    ceiling: float = -1.0
    genre: str = "pop"
    match: float = 0.5  # how much of the way to the spectrum of the genre, at most 3 dB
    drive: float = 1.5
    fx: list[Effect] = field(default_factory=list)
    fade: tuple[float, float] | None = None  # beats


@dataclass
class Desk:
    channels: dict[str, Channel]
    returns: dict[str, list[Effect]] = field(default_factory=dict)
    buses: dict[str, Bus] = field(default_factory=dict)
    ducks: dict[str, Duck] = field(default_factory=dict)
    # dB of the whole band by section, one value or (from, to): how the piece breathes.
    scenes: dict[str, float | tuple[float, float]] = field(default_factory=dict)
    master: Master = field(default_factory=Master)


def loudness(audio: Audio) -> float:
    """LUFS of what sounds: the gate leaves the silences out."""
    if audio.shape[1] < RATE:
        return -np.inf
    with np.errstate(divide="ignore"):
        return float(pyloudnorm.Meter(RATE).integrated_loudness(audio.T))


def _panned(audio: Audio, pan: float) -> Audio:
    if not pan:
        return audio
    # A balance would lose one side of a stereo part: the far side folds into the near one.
    angle = abs(pan) * np.pi / 2
    near, far = (1, 0) if pan > 0 else (0, 1)
    out = np.empty_like(audio)
    out[near] = audio[near] + audio[far] * np.sin(angle) * 0.7
    out[far] = audio[far] * np.cos(angle)
    return out


def _curve(points: list[tuple[float, float]], song: Song, size: int) -> Audio:
    times = [song.seconds(beat) for beat, _ in points]
    return db(np.interp(np.arange(size) / RATE, times, [level for _, level in points]))


def _scenes(desk: Desk, song: Song, size: int) -> Audio:
    ends = [start for _, start in song.sections[1:]] + [song.end]
    points = []
    for (name, start), end in zip(song.sections, ends, strict=True):
        level = desk.scenes.get(name, 0.0)
        first, last = level if isinstance(level, tuple) else (level, level)
        points += [(start - 0.05 if start else 0, first), (end - 0.1, last)]
    return _curve(points, song, size)


def _ducking(key: Audio, duck: Duck) -> Audio:
    level = np.abs(key).max(0)
    hop = 64
    peaks = level[: len(level) // hop * hop].reshape(-1, hop).max(1)
    peaks = np.minimum(1, peaks / (np.percentile(peaks[peaks > 1e-4], 90) + 1e-9))
    fall = np.exp(-hop / RATE / (duck.release / 1000))
    held = np.empty_like(peaks)
    now = 0.0
    for index, peak in enumerate(peaks):
        now = max(peak, now * fall)
        held[index] = now
    smooth = np.interp(np.arange(len(level)), np.arange(len(held)) * hop, held)
    return db(-duck.depth * smooth)


def bands(audio: Audio) -> tuple[Audio, Audio]:
    """Energy density in dB by third of an octave, 40 Hz to 16 kHz."""
    freqs, power = signal.welch(audio, RATE, nperseg=16384, axis=1)
    power = power.mean(0)
    centres = 1000 * 2 ** (np.arange(-14, 13) / 3)
    found = [
        10
        * np.log10(power[(freqs >= c / 2 ** (1 / 6)) & (freqs < c * 2 ** (1 / 6))].mean() + 1e-20)
        for c in centres
    ]
    return centres, np.array(found)


def target(centres: Audio, genre: str) -> Audio:
    """The curve of the genre in density: its slope to 4 kHz, steeper above, off below 60 Hz."""
    slope = SLOPES[genre]
    octaves = np.log2(centres / 100)
    curve = slope * np.clip(octaves, 0, np.log2(40))
    curve += (slope - 3.5) * np.clip(np.log2(centres / 4000), 0, None)
    return curve - 9 * np.clip(np.log2(60 / centres), 0, None)


def _matched(audio: Audio, genre: str, amount: float) -> Audio:
    centres, now = bands(audio)
    gap = target(centres, genre) - now
    middle = (centres > 100) & (centres < 8000)
    gap = np.convolve(np.pad(gap - gap[middle].mean(), 2, "edge"), np.ones(5) / 5, "valid")
    gap = np.clip(gap * amount, -3, 3)
    grid = np.linspace(0, RATE / 2, 2049)
    gains = np.interp(np.log2(np.maximum(grid, 20)), np.log2(centres), gap)
    taps = signal.firwin2(4097, grid, db(gains), fs=RATE)
    return signal.oaconvolve(audio, taps[None], axes=1)[:, 2048 : 2048 + audio.shape[1]]


def master(audio: Audio, how: Master, song: Song) -> Audio:
    audio = run(audio, [low_cut(28, 1), *how.fx], song)
    if how.match:
        audio = _matched(audio, how.genre, how.match)
    if how.fade:
        start, end = (round(song.seconds(b) * RATE) for b in how.fade)
        shape = np.interp(np.arange(audio.shape[1]), [start, end], [1, 0])
        audio = audio * shape**1.7
    peak = np.abs(audio).max() + 1e-9
    glued = compressor(audio / peak, RATE, -11, 1.4, 30, 200)
    if how.drive:
        # Only the tips bend: a wave at half its height passes almost straight.
        push = db(how.drive)
        glued = np.tanh(glued * push) / push
    gain = how.lufs - loudness(glued)
    for _ in range(12):
        out = limiter(_rounded(glued * db(gain), db(how.ceiling)), RATE, how.ceiling - 0.1)
        miss = how.lufs - loudness(out)
        if abs(miss) < 0.1 or gain > 30:
            break
        # What the limiter takes back has to be asked for again, and then some.
        gain += miss * 1.3
    return out


def _rounded(audio: Audio, ceiling: float, knee: float = 0.65) -> Audio:
    """Bends the tips over the knee, so that one drum does not make the limiter duck the band."""
    high = signal.resample_poly(audio.astype(np.float32), 2, 1, axis=1) / ceiling
    size = np.abs(high)
    bent = knee + (1 - knee) * np.tanh((size - knee) / (1 - knee))
    high = np.where(size > knee, np.sign(high) * bent, high)
    return signal.resample_poly(high, 1, 2, axis=1)[:, : audio.shape[1]] * ceiling


@dataclass
class Mixed:
    master: Audio
    stems: dict[str, Audio]  # as they sit in the mix, effects in and master out
    returns: dict[str, Audio]


def mixdown(song: Song, desk: Desk, takes: dict[str, Audio]) -> Mixed:
    if set(desk.channels) != set(takes):
        raise ValueError(f"tracks and channels differ: {set(desk.channels) ^ set(takes)}")
    size = next(iter(takes.values())).shape[1]
    if unknown := set(desk.scenes) - {name for name, _ in song.sections}:
        raise ValueError(f"no such sections: {unknown}")
    scene = _scenes(desk, song, size) if desk.scenes else 1.0

    def strip(name: str) -> Audio:
        channel = desk.channels[name]
        audio = _panned(run(takes[name], channel.fx, song), channel.pan)
        heard = loudness(audio)
        if not np.isfinite(heard):
            raise ValueError(f"channel {name} came out of its effects silent")
        audio = audio * db(REFERENCE + channel.level - heard) * scene
        if channel.ride:
            audio = audio * _curve(channel.ride, song, size)
        # In single precision: with twenty parts, the double of this is two gigabytes.
        return audio.astype(np.float32)

    with ThreadPoolExecutor(6) as pool:
        ready = dict(zip(desk.channels, pool.map(strip, desk.channels), strict=True))
    for name, duck in desk.ducks.items():
        ready[name] = ready[name] * _ducking(ready[duck.by], duck).astype(np.float32)
    total = np.zeros((2, size))

    def wet(name: str) -> Audio:
        sent = np.zeros((2, size))
        for channel, audio in ready.items():
            if name in desk.channels[channel].sends:
                sent += audio * db(desk.channels[channel].sends[name])
        out = run(sent, desk.returns[name], song)
        # A return is as loud as what was sent to it, so that a send reads in dB for any space.
        heard = loudness(out)
        return out * np.float32(db(loudness(sent) - heard)) if np.isfinite(heard) else out

    with ThreadPoolExecutor(3) as pool:
        returns = dict(zip(desk.returns, pool.map(wet, desk.returns), strict=True))
    total = total + sum(returns.values())
    for bus in {c.bus for c in desk.channels.values()}:
        parts = (ready[n] for n, c in desk.channels.items() if c.bus == bus)
        group = sum(parts, start=np.zeros((2, size), np.float32))
        if bus:
            group = run(group, desk.buses[bus].fx, song) * db(desk.buses[bus].gain)
        total += group
    done = master(total, desk.master, song)
    end = _last_sound(done)
    trimmed = ({n: a[:, :end] for n, a in parts.items()} for parts in (ready, returns))
    return Mixed(done[:, :end], *trimmed)


def _last_sound(audio: Audio, floor: float = -66.0, rest: float = 0.4) -> int:
    """Where to cut: `rest` seconds after the last sample over `floor` dBFS."""
    loud = np.flatnonzero(np.abs(audio).max(0) > db(floor))
    return min(audio.shape[1], int(loud[-1]) + round(rest * RATE)) if len(loud) else audio.shape[1]
