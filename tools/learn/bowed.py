"""Makes a violin, a viola and a cello that play alone out of the notes that the Electronic Music
Studios of the University of Iowa recorded of each, one by one, on each string and in three
strengths: https://theremin.music.uiowa.edu/MIS.html, "freely available [...] and may be downloaded
and used for any projects, without restrictions".

    OPENBLAS_NUM_THREADS=1 uv run python tools/learn/bowed.py IOWA OUT

IOWA is the folder with their files, `Cello.arco.mf.sulC.C2B2.stereo.aif` and the others.

They were played without vibrato, a few cents off and in a room that gives nothing back. Here each
note is tuned and made to last. Then the finger moves, and each harmonic grows or fades as it goes
over the resonances of the wood, that are measured first in all the notes of the instrument: without
that a vibrato is a record that turns unevenly.
"""

import re
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, replace
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np
import scipy
import soundfile

from levare.loudness import WEIGHTING

type Table = Any

RATE = 44100
STEPS = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
FILE = re.compile(
    r"(\w+)\.(arco|pizz)\.(?:(pp|mf|ff)\.)?sul(\w)\.(?:(pp|mf|ff)\.)?([A-G]b?\d)([A-G]b?\d)?\."
)
LAYERS = {"pp": 54, "mf": 94, "ff": 127}  # the last strength that each one plays
# The strings of each instrument with the lowest key that a hand takes on them: an open one does not
# tremble, so the note is played on the string under it.
STRINGS = {
    "Cello": {"C": 36, "G": 44, "D": 51, "A": 58},
    "Viola": {"C": 48, "G": 56, "D": 63, "A": 70},
    "Violin": {"G": 55, "D": 63, "A": 70, "E": 77},
}
SHAKES = {"Cello": (5.3, 20.0), "Viola": (5.6, 21.0), "Violin": (5.9, 23.0)}  # Hz, and cents
WIDER = {"pp": 0.65, "mf": 0.9, "ff": 1.15}
SURE = 0.6  # how alike two turns of a string are
BEFORE, ROUND, SEAM = 1.1, 3.0, 0.25  # seconds: where the round begins, how long, what it laps
CATCH, FADES = 0.09, 0.16  # seconds that a bow which bounces is on the string, and what is left
LAP = 0.12  # that one piece of the bow shares with the next
SPLIT = 24  # points in each octave of what the wood does
SMOOTH = 2.0  # how much each one goes with those beside it: best on the keys that it did not see
LOWEST, HIGHEST = 55.0, 9000.0  # Hz of it
NOTICE = """Violin, viola and cello of the Musical Instrument Samples, by the Electronic Music
Studios of the University of Iowa: https://theremin.music.uiowa.edu/MIS.html

"Since 1997, these recordings have been freely available on this website and may be downloaded and
used for any projects, without restrictions."

Tuned, evened, looped and given a vibrato for Levare, by tools/learn/bowed.py.
"""


@dataclass(frozen=True)
class Stroke:
    """A note of a file of theirs."""

    path: Path
    start: int
    end: int
    key: int
    strength: str
    string: str
    pressed: float = 0.0  # cents, for the vibrato that somebody gives it


def number(name: str) -> int:
    return STEPS[name[0]] - name.count("b") + 12 * (int(name[-1]) + 1)


def hertz(key: float) -> float:
    return 440 * 2 ** ((key - 69) / 12)


def level(wave: Table, seconds: float, rate: int = RATE) -> Table:
    size = round(seconds * rate) | 1
    power = scipy.ndimage.uniform_filter1d(wave**2, size, mode="nearest")
    return np.sqrt(np.maximum(power, 0)) + 1e-7


@lru_cache(maxsize=6)
def read(path: Path) -> Table:
    wave, rate = soundfile.read(path, dtype="float64", always_2d=True)
    wave = wave.mean(1)
    # The viola with the bow says 44100, and its C of 131 Hz is at 60: it was written at 96000.
    rate = 96000 if path.name.startswith("Viola.arco") else rate
    wave = wave if rate == RATE else scipy.signal.resample_poly(wave, 147, rate // 300)
    return quieted(wave) if path.name.startswith("Viola") else wave


def quieted(wave: Table) -> Table:
    """Without the hiss of the room, that is what is there while nobody plays."""
    size = 2048
    _, _, some = scipy.signal.stft(wave, RATE, nperseg=size)
    power = np.abs(some) ** 2
    loud = power[8:].sum(0)
    there = loud > 1e-14
    hiss = np.median(power[:, there & (loud < np.percentile(loud[there], 25))], axis=1) / np.log(2)
    near = scipy.ndimage.uniform_filter(power, (3, 5))
    left = np.sqrt(np.maximum(1 - 1.3 * hiss[:, None] / (near + 1e-18), 0.02))
    return scipy.signal.istft(some * left, RATE, nperseg=size)[1][: len(wave)]


def over(wave: Table, key: float) -> Table:
    """Without what is under a key: the building, the feet, the air."""
    band = scipy.signal.butter(4, 0.7 * hertz(key), "high", fs=RATE, output="sos")
    return scipy.signal.sosfiltfilt(band, wave)


def spans(loud: Table, quiet: float, gap: int, least: int) -> list[list[int]]:
    """Where it sounds, in hundredths of a second: holes that short are none."""
    edges = np.flatnonzero(np.diff(np.r_[False, loud > quiet, False].astype(int)))
    found: list[list[int]] = []
    for a, b in edges.reshape(-1, 2).tolist():
        if found and a - found[-1][1] < gap:
            found[-1][1] = b
        else:
            found.append([a, b])
    return [[a, b] for a, b in found if b - a > least]


def strokes(path: Path) -> list[Stroke]:
    """The notes of a file. In most there is nothing at all between one and the next. In the others
    there is a room, a chair, a bow that slipped and what was played again: there the notes are the
    ones that follow each other a semitone apart, as the name of the file says."""
    said = FILE.search(path.name)
    assert said, path
    wave = read(path)
    first, last = number(said[6]), number(said[7] or said[6])
    hop, bowed = RATE // 100, said[2] == "arco"
    wave = over(wave, first)
    loud = level(wave, 0.02)[::hop]
    slow = level(wave, 0.12)[::hop]
    hiss = np.percentile(slow[slow > 2e-6], 30)
    kept: dict[int, list[int]] = {}
    for some, quiet, gap in ((loud, 2e-6, 12), (slow, 3.5 * hiss, 25), (slow, 1e-3, 25)):
        found: dict[int, list[int]] = {}
        key = first
        for a, b in spans(some, quiet, gap, 60 if bowed else 20):
            top = a + int(np.argmax(some[a:b]))
            part = wave[max(a, top - 40) * hop : min(b, top + 40) * hop]
            far, now = min((off(part, one), one) for one in (key - 1, key, key + 1, key + 2))
            if far > 70 or not first <= now <= last:
                continue
            if now not in found or b - a > found[now][1] - found[now][0]:
                found[now] = [max(0, a - 6), b]
            key = now + 1
        kept = max(kept, found, key=len)
        if len(kept) == last - first + 1:
            break
    if len(kept) < last - first + 1:
        print(f"{path.name}: {len(kept)} notes of {last - first + 1}")
    return [
        Stroke(path, a * hop, b * hop, key, said[3] or said[5], said[4])
        for key, (a, b) in kept.items()
    ]


def pitches(wave: Table, key: float) -> Table:
    """How many cents each hundredth of a second is from a key, and nothing where nobody knows."""
    hop, size = RATE // 100, round(max(0.04, 5 / hertz(key)) * RATE)
    frames = np.lib.stride_tricks.sliding_window_view(np.pad(wave, size // 2), size)[::hop]
    frames = frames - frames.mean(1, keepdims=True)
    same = np.fft.irfft(np.abs(np.fft.rfft(frames, 2 * size)) ** 2)[:, :size]
    energy = np.cumsum(np.pad(frames**2, ((0, 0), (1, 0))), axis=1)
    turn = RATE / hertz(key)
    lags = np.arange(int(turn * 2 ** (-1.5 / 12)), int(turn * 2 ** (1.5 / 12)) + 2)
    around = energy[:, size - lags] + energy[:, -1:] - energy[:, lags]
    alike = 2 * same[:, lags] / np.maximum(around, 1e-12)
    at = np.clip(alike.argmax(1), 1, len(lags) - 2)
    rows = np.arange(len(frames))
    a, b, c = (alike[rows, at + step] for step in (-1, 0, 1))
    lag = lags[at] + np.clip((a - c) / 2 / np.minimum(a - 2 * b + c, -1e-9), -0.5, 0.5)
    known = (b > SURE) & (b >= a) & (b >= c)  # and not at the edge: there it is another key
    return np.where(known, 1200 * np.log2(turn / lag), np.nan)


def off(wave: Table, key: int) -> float:
    """How many cents it is from that key where it is loud, and a thousand if nobody knows."""
    cents, loud = pitches(wave, key), level(wave, 0.03)[:: RATE // 100]
    many = min(len(cents), len(loud))
    cents = cents[:many][loud[:many] > 0.25 * loud.max()]
    return float(abs(np.nanmedian(cents))) if np.isfinite(cents).mean() > 0.4 else 1000.0


def moved(wave: Table, places: Table) -> Table:
    """The wave as it is at some places between its samples."""
    fine = scipy.signal.resample_poly(np.pad(wave, 64), 4, 1)
    return scipy.ndimage.map_coordinates(fine, [(places + 64) * 4], order=3, mode="nearest")


def tuned(one: Stroke) -> tuple[Table, int, int]:
    """A note at its pitch, as loud all along the bow, and the samples between which the bow goes:
    from where it has caught the string to where it stops."""
    wave = read(one.path)[one.start : one.end]
    wave = over(wave, one.key)
    cents = pitches(wave, one.key)
    loud = level(wave, 0.08)[:: RATE // 100]
    many = min(len(cents), len(loud))
    cents, loud = cents[:many], loud[:many]
    usual = np.median(loud[loud > 0.1 * loud.max()])
    bowed = np.flatnonzero((loud > 0.4 * usual) & np.isfinite(cents))
    first = int(bowed[0])
    # What is after the bow stops is the string that rings: it falls and does not come back.
    rest = loud[first:]
    ends = np.flatnonzero(rest > 0.5 * np.percentile(rest, 70))
    last = first + int(ends[-1]) - 12
    first += 18
    known = np.isfinite(cents)
    middle = float(np.nanmedian(cents[first:last]))
    cents = np.where(known & (np.abs(cents - middle) < 60), cents, np.nan)
    known = np.isfinite(cents)
    cents = np.interp(np.arange(many), np.flatnonzero(known), cents[known])
    cents[:first], cents[last:] = cents[first : first + 20].mean(), cents[last - 20 : last].mean()
    slow = scipy.ndimage.gaussian_filter1d(cents, 9)
    pace = np.interp(np.arange(len(wave)), np.arange(many) * (RATE // 100), 2 ** (slow / 1200))
    clock = np.cumsum(pace) - pace[0]  # where in the tuned note each sample goes
    places = np.interp(np.arange(int(clock[-1])), clock, np.arange(len(wave)))
    wave = moved(wave, places)
    begins, stops = (int(clock[min(i * (RATE // 100), len(clock) - 1)]) for i in (first, last))
    slowly = level(wave, 0.25)
    usual = np.median(slowly[begins:stops])
    slowly[:begins] = slowly[begins]
    slowly[stops:] = slowly[stops]
    return wave * (usual / slowly) ** 0.85, begins, stops


def harmonics(one: Stroke) -> Table:
    """The Hz and the dB of each harmonic of a note."""
    wave, begins, stops = tuned(one)
    wave = wave[begins:stops]
    power = np.abs(np.fft.rfft(wave * np.hanning(len(wave)))) ** 2
    first = hertz(one.key)
    out = []
    for many in range(1, int(HIGHEST / first) + 1):
        middle = many * first * len(wave) / RATE
        side = max(3, round(0.012 * middle))
        some = power[round(middle) - side : round(middle) + side + 1]
        out.append((many * first, 10 * np.log10(some.sum() + 1e-12)))
    return np.array(out)


def grid(hz: Table) -> Table:
    return SPLIT * np.log2(np.maximum(hz, 1) / LOWEST)


def wood(notes: list[Stroke], pool: ProcessPoolExecutor) -> Table:
    """What the wood of an instrument gives to each frequency, in dB. A note is how hard it was
    played, how the string moves, that falls smoothly from harmonic to harmonic, and that."""
    size = int(grid(HIGHEST)) + 2
    rows, answers = [], []
    ways = sorted({(one.string, one.strength) for one in notes})
    wide = len(notes) + 4 * len(ways) + size
    for index, some in enumerate(pool.map(harmonics, notes, chunksize=8)):
        way = len(notes) + 4 * ways.index((notes[index].string, notes[index].strength))
        some = some[some[:, 1] > some[:, 1].max() - 60]
        row = np.zeros((len(some), wide))
        row[:, index] = 1
        many = np.log2(some[:, 0] / some[0, 0])
        for power in range(1, 5):
            row[:, way + power - 1] = many**power
        where = grid(some[:, 0])
        low = where.astype(int)
        lines = np.arange(len(some))
        row[lines, len(notes) + 4 * len(ways) + low] = 1 - (where - low)
        row[lines, len(notes) + 4 * len(ways) + low + 1] = where - low
        rows.append(row)
        answers.append(some[:, 1])
    asked, heard = np.concatenate(rows), np.concatenate(answers)
    smooth = np.zeros((size - 2, wide))
    for i in range(size - 2):
        smooth[i, wide - size + i : wide - size + i + 3] = (1, -2, 1)
    weak = np.diag(np.r_[np.full(wide - size, 0.05), np.full(size, 0.3)])
    whole = np.concatenate([asked, SMOOTH * smooth, weak])
    found = np.linalg.lstsq(whole, np.r_[heard, np.zeros(size - 2 + wide)], rcond=None)[0]
    bare = np.linalg.lstsq(asked[:, : wide - size], heard, rcond=None)[0]
    left = heard - asked @ found
    without = heard - asked[:, : wide - size] @ bare
    print(
        f"  the wood: {without.std():.1f} dB that the string does not tell,"
        f" {left.std():.1f} once it is known, {np.ptp(found[-size:]):.0f} dB from peak to dip"
    )
    return found[-size:]


def joined(pieces: list[Table], turn: float) -> Table:
    """Some of them, one after another, each where its wave goes on with that of the one before."""
    out = pieces[0]
    for piece in pieces[1:]:
        lap = round(LAP * RATE)
        end = out[-lap:]
        alike = [end @ piece[at : at + lap] for at in range(round(2 * turn))]
        piece = piece[int(np.argmax(alike)) :]
        rise = np.linspace(0, 1, lap)
        out = np.concatenate([out[:-lap], end * (1 - rise) + piece[:lap] * rise, piece[lap:]])
    return out


def lasting(one: Stroke, luck: Any) -> tuple[Table, int, int]:
    """A note that goes on for ever: with two rounds, the sample where the second begins, and how
    many each one has."""
    wave, begins, stops = tuned(one)
    usual = np.median(level(wave, 0.1)[begins:stops])
    starts = max(0, int(np.flatnonzero(level(wave, 0.01) > 0.1 * usual)[0]) - round(0.008 * RATE))
    wave, begins, stops = wave[starts:], begins - starts, stops - starts
    turn = RATE / hertz(one.key)
    before, seam = round(BEFORE * RATE), round(SEAM * RATE)
    some, had = [wave[:stops]], stops
    while had < before + (ROUND + 3 * SEAM) * RATE:
        room = stops - begins
        long = min(room, round(luck.uniform(0.7, 1.0) * RATE))
        at = begins + int(luck.integers(0, max(1, room - long)))
        some.append(wave[at : at + long])
        had += long - round(LAP * RATE)
    whole = joined(some, turn)
    # After its end comes where it began, little by little, so that it has no seam.
    end = whole[before : before + seam]
    asked = round(ROUND * RATE)
    alike = [
        end @ whole[before + asked + at : before + asked + at + seam] for at in range(round(turn))
    ]
    many = asked + int(np.argmax(alike))
    rise = np.linspace(0, 1, seam)
    lap = whole[before + many : before + many + seam] * (1 - rise) + end * rise
    twice = np.concatenate([whole[: before + many], lap, whole[before + seam : before + many]])
    return twice, before + many, many


def shaken(
    wave: Table, round_: int, many: int, cents: float, body: Table, luck: Any, hz: float
) -> Table:
    """The finger moves: the pitch goes round its place, and the wood answers to each harmonic."""
    turns = round(many / RATE * hz)
    at = (np.arange(len(wave)) - round_) / many  # 1 is a whole round
    drift = sum(
        luck.uniform(0.1, 0.3) * np.sin(2 * np.pi * (k * at + luck.random())) for k in (1, 2, 3)
    )
    swell = 1 + 0.14 * np.sin(2 * np.pi * (2 * at + luck.random()))
    seconds = np.arange(len(wave)) / RATE
    waits, grows = luck.uniform(0.12, 0.24), luck.uniform(0.35, 0.5)
    rise = np.clip((seconds - waits) / grows, 0, 1)
    rise = rise * rise * (3 - 2 * rise)
    off = cents * rise * swell * np.sin(2 * np.pi * turns * at + drift)
    pace = 2 ** (off / 1200)
    # In a round the finger comes back to where it was, or the wave would not.
    pace[round_ - many :] -= pace[round_ : round_ + many].mean() - 1
    places = np.cumsum(pace) - pace[0]
    out = moved(wave, np.clip(places, 0, len(wave) - 1))
    size = 2048
    hz_, when, some = scipy.signal.stft(out, RATE, nperseg=size, noverlap=size - 512)
    points = np.arange(len(body))
    here = off[np.clip((when * RATE).astype(int), 0, len(off) - 1)]
    place = grid(np.maximum(hz_, LOWEST))[:, None]
    gain = np.interp(place, points, body) - np.interp(place - SPLIT * here / 1200, points, body)
    some *= 10 ** (6 * np.tanh(gain / 6) / 20)
    return scipy.signal.istft(some, RATE, nperseg=size, noverlap=size - 512)[1][: len(out)]


def made(one: Stroke, body: Table, hz: float) -> tuple[Table, int, int]:
    """A sample: the wave, and the first and the last of its round."""
    luck: Any = np.random.default_rng(
        [one.key, len(one.strength), ord(one.string), ord(one.strength[0])]
    )
    wave, round_, many = lasting(one, luck)
    if one.pressed:
        wave = shaken(wave, round_, many, one.pressed, body, luck, hz * luck.uniform(0.94, 1.06))
    # A little after its start all that is around is round too, and there it can turn.
    first = round_ - many + round(0.3 * RATE)
    wave = wave[: first + many]
    heard = scipy.signal.sosfilt(WEIGHTING, wave)[first:]
    wave = wave * 0.08 / np.sqrt((heard**2).mean())
    rise = np.linspace(0, 1, round(0.008 * RATE))
    wave[: len(rise)] *= rise
    return wave, first, first + many - 1


def struck(one: Stroke) -> Table:
    """A bow that bounces: the start of a stroke, and then the string that rings after its end, each
    where its wave goes on with that of the other."""
    wave, begins, stops = tuned(one)
    loud = level(wave, 0.01)
    first = int(np.flatnonzero(loud > 0.06 * np.median(loud[begins:stops]))[0])
    catch = wave[first : first + round(CATCH * RATE)]
    after = level(wave[stops:], 0.03)
    quiet = np.flatnonzero(after < 0.8 * np.median(loud[begins:stops]))
    leaves = int(quiet[0]) if len(quiet) else 0
    ring = wave[stops + leaves :][: round(1.2 * RATE)]
    # High up nothing rings: there the bow goes on, and is let fall as the others do.
    if len(ring) < 0.2 * RATE or level(ring, 0.03)[round(0.06 * RATE)] < 0.1 * after[leaves]:
        ring = wave[begins : begins + round(0.8 * RATE)]
        ring = ring * np.exp(-np.arange(len(ring)) / RATE / 0.06)
    ring = ring * np.sqrt((catch[-1500:] ** 2).mean() / (ring[:1500] ** 2).mean())
    lap = min(round(0.03 * RATE), len(ring) // 3)
    end, turn = catch[-lap:], round(2 * RATE / hertz(one.key))
    ring = ring[int(np.argmax([end @ ring[at : at + lap] for at in range(turn)])) :]
    rise = np.linspace(0, 1, lap)
    wave = np.concatenate([catch[:-lap], end * (1 - rise) + ring[:lap] * rise, ring[lap:]])
    # The wood and the room of a stopped string: half as loud in some hundredths.
    wave *= np.exp(-np.maximum(0, np.arange(len(wave)) - len(catch)) / RATE / FADES)
    heard = scipy.signal.sosfilt(WEIGHTING, wave)[: round(0.2 * RATE)]
    return wave * 0.08 / np.sqrt((heard**2).mean())


def plucked(one: Stroke) -> Table:
    """A string that a finger plucks, at its pitch, from the instant when it goes."""
    wave = over(read(one.path)[one.start : one.end], one.key)
    peak = int(np.argmax(np.abs(wave)))
    rings = wave[peak : peak + round(0.6 * RATE)]
    cents, loud = pitches(rings, one.key), level(rings, 0.02)[:: RATE // 100]
    cents = cents[: len(loud)][loud[: len(cents)] > 0.12 * loud.max()]
    off = float(np.nanmedian(cents)) if np.isfinite(cents).sum() > 3 else 0.0
    begins = np.flatnonzero(np.abs(wave[: peak + 1]) > 0.05 * np.abs(wave[peak]))[0]
    wave = wave[max(0, int(begins) - 32) :]
    wave = moved(wave, np.arange(0, len(wave) - 1, 2 ** (-off / 1200)))
    loud = level(wave, 0.05)
    ends = int(np.flatnonzero(loud > 0.003 * loud.max())[-1])
    wave = wave[: min(ends, 4 * RATE)]
    fall = np.linspace(1, 0, min(len(wave), round(0.08 * RATE)))
    wave[-len(fall) :] *= fall
    heard = scipy.signal.sosfilt(WEIGHTING, wave)[: round(0.3 * RATE)]
    return wave * 0.08 / np.sqrt((heard**2).mean())


def chosen(notes: list[Stroke], who: str) -> list[Stroke]:
    """The string that a hand takes for each key: the highest one, and never open."""
    strings, last = STRINGS[who], max(one.key for one in notes)
    out: list[Stroke] = []
    for key in range(min(one.key for one in notes), last + 1):
        string = [name for name, low in strings.items() if low <= key][-1]
        found = {one.strength: one for one in notes if one.key == key and one.string == string}
        out += found.values()
    return out


def mapped(some: dict[str, dict[int, tuple[str, int, int]]], more: str) -> str:
    """The strengths in the words of a sampler, each key with the nearest that was recorded."""
    out, low = [f"<global> {more}\n"], 1
    for strength, there in some.items():
        if not there:
            continue
        high = LAYERS[strength]
        out.append(f"<group> lovel={low} hivel={high}\n")
        low = high + 1
        keys = sorted(there)
        for i, key in enumerate(keys):
            first = (keys[i - 1] + key) // 2 + 1 if i else key - 1
            last = (key + keys[i + 1]) // 2 if i + 1 < len(keys) else key + 3
            name, begins, ends = there[key]
            turns = f" loop_start={begins} loop_end={ends}" if ends else ""
            out.append(
                f"<region> sample={name} pitch_keycenter={key} lokey={first} hikey={last}{turns}\n"
            )
    return "".join(out)


def bow(ask: tuple[Stroke, Table, float, Path]) -> tuple[int, int]:
    one, body, hz, path = ask
    wave, first, last = made(one, body, hz)
    soundfile.write(path, wave, RATE, "PCM_16")
    return first, last


def strike(ask: tuple[Stroke, Path]) -> None:
    one, path = ask
    soundfile.write(path, (plucked if ".pizz." in one.path.name else struck)(one), RATE, "PCM_16")


def main(folder: Path, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    (out / "LICENCE.txt").write_text(NOTICE)
    with ProcessPoolExecutor(5) as pool:
        for who, (hz, cents) in SHAKES.items():
            files = sorted(p for p in folder.rglob(f"{who}.*.aif") if p.name[0] != ".")
            some = [one for all_ in pool.map(strokes, files) for one in all_]
            arco = [one for one in some if ".arco." in one.path.name]
            pizz = [one for one in some if ".pizz." in one.path.name]
            print(f"{who}: {len(arco)} notes with the bow, {len(pizz)} without")
            if not arco:
                continue
            body = wood(arco, pool)
            for way, wide in (("Vibrato", cents), ("Plain", 0.0)):
                asks, there = [], {}
                for one in chosen(arco, who):
                    # A long string trembles less, and a soft bow goes with a quiet hand.
                    low = min(1.0, 0.55 + (one.key - min(STRINGS[who].values())) / 36)
                    pressed = wide * WIDER[one.strength] * low
                    name = f"{who} {way} {one.strength} {one.key}.flac"
                    asks.append((replace(one, pressed=pressed), body, hz, out / name))
                    there[one.strength, one.key] = name
                rounds = pool.map(bow, asks, chunksize=4)
                said: dict[str, dict[int, tuple[str, int, int]]] = {way: {} for way in LAYERS}
                for (which, name), (first, last) in zip(there.items(), rounds, strict=True):
                    said[which[0]][which[1]] = (name, first, last)
                text = "loop_mode=loop_continuous ampeg_attack=0.003 ampeg_release=0.22"
                (out / f"Solo {who} - {way}.sfz").write_text(
                    mapped(said, f"{text} amp_veltrack=100")
                )
            # A soft bow catches the string too late for a short note, and a soft finger is under
            # the hiss: there it is the next one.
            short, pizz = ([one for one in some if one.strength != "pp"] for some in (arco, pizz))
            for way, notes, fades in (("Spiccato", short, 0.12), ("Pizz", pizz, 0.35)):
                strikes, said = [], {strength: {} for strength in LAYERS}
                for one in chosen(notes, who):
                    name = f"{who} {way} {one.strength} {one.key}.flac"
                    strikes.append((one, out / name))
                    said[one.strength][one.key] = (name, 0, 0)
                [*pool.map(strike, strikes, chunksize=4)]
                text = f"loop_mode=no_loop ampeg_release={fades} amp_veltrack=100"
                (out / f"Solo {who} - {way}.sfz").write_text(mapped(said, text))
    print(sum(p.stat().st_size for p in out.glob("*.flac")) >> 20, "MB")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
