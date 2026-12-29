"""What a mix is taken towards and measured against: a genre, or a file that somebody likes."""

from dataclasses import dataclass
from functools import lru_cache
from itertools import batched
from pathlib import Path

import numpy as np
import scipy

from levare.dsp import Audio, convolved, halves, spectra
from levare.engine import RATE
from levare.errors import LevareError
from levare.files import ListenError, levels, taped
from levare.genres import CURVES, MOVES, SLOPES, USUAL, Usual, named
from levare.loudness import moves, strikes
from levare.tape import wound

CENTRES = 1000 * 2 ** (np.arange(-14, 13) / 3)  # hertz of each band
BODY = (CENTRES > 100) & (CENTRES < 8000)  # where two curves are laid one on the other
HIGHEST = 12000.0  # hertz: of what is over it nobody misses anything
CLIFF = 14.0  # dB from one band to the next, high up: not the music, the codec of the file
BASS = 120.0  # hertz: under this the sides are never raised
EMPTY = -40.0  # dB under the middle: sides that are nothing, and that nothing is asked of
LONG = 24  # letters of the name of a file, which is said many times
# LUFS: a file is followed between these. Streaming plays everything near -14, and there a master
# at -11.5 had lost 3 dB of its peaks for nothing: "flatter, weaker" than the piece beside it. The
# seven that a person approved beside a published one are at -13 to -16.
QUIET, LOUD, UNSAID = -20.0, -13.0, -14.0


@dataclass(frozen=True)
class Aim:
    name: str
    curve: Audio  # dB by band
    slope: float  # dB by octave
    sides: Audio | None = None  # dB over the middle by band; a genre does not say
    levels: dict[str, float] | None = None  # as `files.levels`, and how much it `moves`
    usual: Usual | None = None  # how near recordings of a genre are to it
    moves: tuple[float, ...] | None = None  # dB that each tenth of them stays under
    others: dict[str, tuple[float, ...]] | None = None  # levels of more pieces of its style


def bands(audio: Audio | list[Audio]) -> tuple[Audio, Audio]:
    """Energy density in dB by third of an octave, 40 Hz to 16 kHz."""
    size = 16384
    power, count = np.zeros(size // 2 + 1), 0
    for channel in audio:
        for some in batched(spectra(channel, size, flat=True), 4):
            rows = np.concatenate([np.abs(few) ** 2 for few in some])
            power += rows.sum(0, dtype=np.float64)
            count += len(rows)
    # The scale of a density: over the energy of the window, and both halves of the spectrum in one.
    power *= 2 / (RATE * size * 3 / 8) / max(1, count)
    freqs = np.arange(size // 2 + 1) * RATE / size
    found = [
        10
        * np.log10(power[(freqs >= c / 2 ** (1 / 6)) & (freqs < c * 2 ** (1 / 6))].mean() + 1e-20)
        for c in CENTRES
    ]
    return CENTRES, np.array(found)


def off(power: Audio, to: Aim, lowest: float = 0.0) -> tuple[Audio, float]:
    """How many dB each band is over what is aimed at, both level in the body, and how far all of
    them are on the whole. Those that hardly anybody hears are left at nothing, and those that lie
    under the `lowest` note, in hertz."""
    gap = power - to.curve
    heard = (CENTRES < HIGHEST) & (lowest <= CENTRES * 2 ** (1 / 6))
    gap = np.where(heard, gap - gap[BODY].mean(), 0.0)
    return gap, float(np.abs(gap[heard]).mean())


def slope(power: Audio) -> float:
    inside = (CENTRES >= 100) & (CENTRES <= 4000)
    return float(np.polyfit(np.log2(CENTRES[inside]), power[inside], 1)[0])


def of_genre(genre: str) -> Aim:
    """Its slope to 4 kHz, steeper above, off below 60 Hz, if it is not known by its curve."""
    genre = named(genre)
    if genre not in SLOPES:
        there = ", ".join(SLOPES)
        raise LevareError(f"no such genre: {genre!r}. There are {there}, or a file in `like`")
    slope = SLOPES[genre]
    octaves = np.log2(CENTRES / 100)
    curve = slope * np.clip(octaves, 0, np.log2(40))
    curve += (slope - 3.5) * np.clip(np.log2(CENTRES / 4000), 0, None)
    curve -= 9 * np.clip(np.log2(60 / CENTRES), 0, None)
    if genre in CURVES:
        curve = np.array(CURVES[genre], float)
    return Aim(genre, curve, slope, usual=USUAL[genre], moves=MOVES[genre])


def spread(audio: Audio) -> tuple[Audio, Audio]:
    """The tone of all of it, and how far the sides are over the middle, in dB by band."""
    both = wound(halves(audio))
    centre, sides = (10 ** (bands([both[i]])[1] / 10) for i in (0, 1))
    return 10 * np.log10(centre + sides), 10 * np.log10(sides / centre)


def there(path: Path | str) -> None:
    """If there is no file nor style to sound like. Asked before anybody plays, for a wrong name."""
    if not Path(path).is_file():
        from levare.pieces import beside

        beside(str(path))


def of_file(path: Path | str) -> Aim:
    """What a file measures, or a published piece of a style, for who says the name of one."""
    path = Path(path)
    if not path.is_file():
        from levare.pieces import beside

        return beside(str(path)).aim
    return _of_file(path, path.stat().st_mtime_ns)


@lru_cache(4)
def _of_file(path: Path, _: int) -> Aim:
    audio = taped(path)
    level = levels(path)
    if level["lufs"] < -60:
        raise ListenError(f"{path} is silent: nothing can sound like it")
    level |= {"moves": moves(audio), "strikes": strikes(audio)}
    curve, sides = spread(audio)
    for i in np.flatnonzero(CENTRES > 9000):
        if curve[i] < curve[i - 1] - CLIFF:
            curve[i] = 2 * curve[i - 1] - curve[i - 2]
    name = path.stem if len(path.stem) <= LONG else path.stem[: LONG - 2].rstrip("- ") + ".."
    return Aim(name, curve, slope(curve), sides, level)


def loudness_of(aim: Aim) -> float:
    """What to master to when nobody says: that of the file, without its excesses."""
    return min(LOUD, max(QUIET, aim.levels["lufs"])) if aim.levels else UNSAID


def smoothed(gap: Audio, many: int) -> Audio:
    """Each band as the mean of so many around it."""
    return np.convolve(np.pad(gap, many // 2, "edge"), np.ones(many) / many, "valid")


def shaped(audio: Audio, gains: Audio) -> Audio:
    """The audio with so many dB more in each band, or in each band of each channel."""
    grid = np.linspace(0, RATE / 2, 2049)
    at, bend = np.log2(np.maximum(grid, 20)), np.log2(CENTRES)
    taps = [
        scipy.signal.firwin2(4097, grid, 10 ** (np.interp(at, bend, row) / 20), fs=RATE)
        for row in np.atleast_2d(gains)
    ]
    return convolved(audio, np.stack(taps), early=2048)
