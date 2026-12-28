"""Makes a choir of twenty people who sang alone: the notes that each of them held, at the pitch and
in the vowel that are wanted, together in one room.

The voices are VocalSet (Wilkins, Seetharaman, Wahl and Pardo, 2018, CC BY 4.0,
https://zenodo.org/records/1442513), in files `SINGER__EXERCISE__WAY__NAME.wav`.

uv run python tools/learn/choir.py VOICES OUT
"""

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import numpy as np
import scipy
import soundfile

type Table = Any

HOP, FRAME = 0.01, 0.046  # seconds
LOW, HIGH = 70.0, 1300.0  # Hz that somebody sings
SURE = 0.75  # how alike two turns of a voiced wave are
STEADY = 0.9  # semitones to each side that a held note may wander, vibrato and all
SHORTEST = 0.55  # seconds of a note that is worth taking
RATE = 48000
EDGE = 0.04  # seconds of each end of a note that belong to the one beside it
LAP = 0.14  # that one piece of a voice shares with the next
REACH = 2.6  # semitones that a voice is moved by, at most, while there is one that near
MANY = 8  # people in a section
APART = 10.0  # cents that they are from each other
EVEN = 0.7  # of what the sum comes and goes that is taken away
LATE, WIDE = 0.035, 0.75  # seconds, and how far to the sides they stand
BEFORE, ROUND, SEAM = (
    1.6,
    5.4,
    0.8,
)  # seconds: where the round begins, what it lasts, what it shares
VOWELS = {"a": "Aah", "o": "Oh", "u": "Ooh"}
WHO = {"male": "Men", "female": "Women"}
TOP = {"male": 69, "female": 86}
SECTIONS = {"male": range(40, 68, 3), "female": range(55, 86, 3)}


@dataclass(frozen=True)
class Held:
    """A note that somebody held."""

    path: str
    singer: str
    vowel: str
    soft: bool
    key: float  # where its pitch is on the whole, 60 is C4
    start: float
    end: float
    loud: float  # dB
    shakes: float  # cents of vibrato, from the middle


def pitches(wave: Table, rate: int) -> tuple[Table, Table]:
    """The Hz of each frame, 0 where nobody sings, and how loud it is."""
    hop, size = round(HOP * rate), round(FRAME * rate)
    frames = np.lib.stride_tricks.sliding_window_view(wave, size)[::hop]
    out, loud = [], []
    first, last = int(rate / HIGH), int(rate / LOW)
    for at in range(0, len(frames), 512):
        some = frames[at : at + 512] - frames[at : at + 512].mean(1, keepdims=True)
        spectrum = np.abs(np.fft.rfft(some, 2 * size)) ** 2
        same = np.fft.irfft(spectrum)[:, : last + 2]
        energy = np.cumsum(np.pad(some**2, ((0, 0), (1, 0))), axis=1)
        lags = np.arange(last + 2)
        around = energy[:, size - lags] + energy[:, -1:] - energy[:, lags]
        alike = 2 * same / np.maximum(around, 1e-9)
        inside = alike[:, first : last + 1]
        # The first peak that is nearly as high as the highest: a later one is an octave below.
        peak = (inside >= alike[:, first - 1 : last]) & (inside >= alike[:, first + 1 : last + 2])
        good = peak & (inside > 0.93 * inside.max(1, keepdims=True))
        lag = good.argmax(1) + first
        rows = np.arange(len(some))
        a, b, c = (alike[rows, lag + step] for step in (-1, 0, 1))
        bent = np.clip((a - c) / 2 / np.minimum(a - 2 * b + c, -1e-9), -0.5, 0.5)
        out.append(np.where((b > SURE) & good.any(1), rate / (lag + bent), 0))
        loud.append(10 * np.log10((some**2).mean(1) + 1e-12))
    return np.concatenate(out), np.concatenate(loud)


def held(path: Path) -> list[Held]:
    singer, _, way, name = path.stem.split("__")
    wave, rate = soundfile.read(path, dtype="float32")
    hz, loud = pitches(wave, rate)
    key = np.where(hz > 0, 69 + 12 * np.log2(np.maximum(hz, 1) / 440), np.nan)
    key[loud < loud.max() - 35] = np.nan
    out, at = [], 0
    while at < len(key):
        if np.isnan(key[at]):
            at += 1
            continue
        end = at + 1
        low = high = key[at]
        while end < len(key) and not np.isnan(key[end]):
            low, high = min(low, key[end]), max(high, key[end])
            if high - low > 2 * STEADY:
                break
            end += 1
        # What is between two notes belongs to neither: the note begins where it stays.
        if (end - at) * HOP < SHORTEST:
            at += max(1, (end - at) // 4)
            continue
        some = key[at:end]
        out.append(Held(
            path.name, singer, name[-1], "piano" in way or way == "pp",
            round(float(np.median(some)), 3), round(at * HOP, 2), round(end * HOP, 2),
            round(float(10 * np.log10(np.mean(10 ** (loud[at:end] / 10)))), 1),
            round(float(100 * np.std(some) * 2**0.5)),
        ))  # fmt: skip
        at = end
    return out


def carried(note: Held, voices: Path, key: float) -> Table:
    """What somebody held, at a pitch, as loud from one end to the other."""
    first, last = round((note.start + EDGE) * 44100), round((note.end - EDGE) * 44100)
    wave, rate = soundfile.read(voices / note.path, dtype="float32", start=first, stop=last)
    fine = scipy.signal.resample_poly(np.pad(wave, 256), 4, 1)
    step = 4 * rate / RATE * 2 ** ((key - note.key) / 12)
    when = np.arange(4 * 256, len(fine) - 4 * 256 - 1, step)
    wave = np.interp(when, np.arange(len(fine)), fine)
    wave = scipy.signal.sosfiltfilt(
        scipy.signal.butter(2, 0.6 * hertz(key), "high", fs=RATE, output="sos"), wave
    )
    size = round(0.2 * RATE) | 1
    level = np.sqrt(scipy.ndimage.uniform_filter1d(wave**2, size, mode="nearest")) + 1e-6
    return wave / level**0.5 / np.sqrt(np.mean((wave / level**0.5) ** 2))


def hertz(key: float) -> float:
    return 440 * 2 ** ((key - 69) / 12)


def joined(pieces: list[Table], key: float) -> Table:
    """Some of them, one after another, each where its wave goes on with that of the one before."""
    out, turn = pieces[0], round(RATE / hertz(key))
    for piece in pieces[1:]:
        lap = min(round(LAP * RATE), len(piece) // 3, len(out) // 3)
        end = out[-lap:]
        alike = [end @ piece[at : at + lap] for at in range(2 * turn)]
        piece = piece[int(np.argmax(alike)) :]
        rise = np.linspace(0, 1, lap)
        out = np.concatenate([out[:-lap], end * (1 - rise) + piece[:lap] * rise, piece[lap:]])
    return out


def sings(notes: list[Held], voices: Path, key: float, long: float, luck: Any) -> Table:
    """One of them, for as long as it is asked for: what they held near that pitch, by turns."""
    waves = [carried(note, voices, key) for note in notes]
    some, had, last = [], 0.0, -1
    while had < long + 0.5:
        turn = [i for i in luck.permutation(len(waves)) if i != last or len(waves) == 1]
        for index in turn:
            some.append(waves[index])
            had += len(waves[index]) / RATE - LAP - 0.02
            last = index
    return joined(some, key)[: round(long * RATE)]


def together(notes: list[Held], voices: Path, who: str, vowel: str, soft: bool, key: int) -> Table:
    """A section that sings a note: the nearest to it of those that did, each in a place."""
    luck: Any = np.random.default_rng([key, ord(vowel), soft, len(who)])
    near: dict[str, list[Held]] = {}
    for note in notes:
        if note.singer.startswith(who) and note.vowel == vowel and note.soft == soft:
            near.setdefault(note.singer, []).append(note)

    def far(some: list[Held]) -> float:
        return min(abs(note.key - key) for note in some)

    chosen = sorted(near, key=lambda name: far(near[name]))[:MANY]
    long = BEFORE + ROUND + SEAM
    out: Table = np.zeros((2, round(long * RATE)))
    places = luck.permutation(np.linspace(-WIDE, WIDE, len(chosen)))
    for name, place in zip(chosen, places, strict=True):
        there = sorted(near[name], key=lambda note: abs(note.key - key))
        reach = max(REACH, far(there) + 0.5)
        there = [note for note in there if abs(note.key - key) <= reach][:8]
        wave = sings(there, voices, key + luck.normal(0, APART) / 100, long, luck)
        late, rise = luck.uniform(0, LATE), luck.uniform(0.05, 0.12)
        t = np.arange(len(wave)) / RATE - late
        wave = np.roll(wave, round(late * RATE)) * np.clip(t / rise, 0, 1) ** 1.5
        turn = np.pi / 4 * (1 + place)
        out += wave * np.array([[np.cos(turn)], [np.sin(turn)]])
    # Few harmonics, in tune, come and go against each other: a room evens that, and a dry sum not.
    level = np.sqrt(scipy.ndimage.uniform_filter1d((out**2).sum(0), round(0.3 * RATE)))
    usual = level[RATE:].mean()
    out *= (usual / np.maximum(level, 0.2 * usual)) ** EVEN
    # The end comes back to where the round begins, so that it has no seam.
    first, last, lap = (round(x * RATE) for x in (BEFORE, BEFORE + ROUND, SEAM))
    rise = np.sqrt(np.linspace(0, 1, lap))
    out[:, last - lap : last] = (
        out[:, last - lap : last] * rise[::-1] + out[:, first - lap : first] * rise
    )
    return out[:, :last]


def named(who: str, vowel: str, soft: bool, key: int) -> str:
    return f"{WHO[who]} {VOWELS[vowel]} {'p' if soft else 'f'} {key}.flac"


def mapped(who: str, vowel: str, more: str = "", last: int = 127, first: int = 0) -> str:
    """A section in the words of a sampler: who sings softly gives way to who does not."""
    out, keys = [], SECTIONS[who]
    for soft, way in ((True, "xfout"), (False, "xfin")):
        out.append(f"<group> {way}_lovel=45 {way}_hivel=100 {more}\n")
        for key in keys:
            low = max(first, key - 1 if key != keys[0] else key - 4)
            high = min(last, key + 1 if key != keys[-1] else TOP[who])
            if low <= high:
                out.append(
                    f"<region> sample={named(who, vowel, soft, key)} pitch_keycenter={key}"
                    f" lokey={low} hikey={high}\n"
                )
    return "".join(out)


HEAD = (
    "// Twenty singers of VocalSet (CC BY 4.0), put together by Levare.\n"
    f"<global> loop_mode=loop_continuous loop_start={round(BEFORE * RATE)}"
    f" loop_end={round((BEFORE + ROUND) * RATE) - 1} ampeg_attack=0.02 ampeg_release=0.4\n"
)


def main(voices: Path, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    listed = out / "notes.json"
    if not listed.exists():
        paths = sorted(p for p in voices.glob("*.wav") if "messa" not in p.name)
        with ProcessPoolExecutor() as pool:
            some = [note for some in pool.map(held, paths, chunksize=8) for note in some]
        listed.write_text(json.dumps([asdict(note) for note in some]))
    notes = [Held(**note) for note in json.loads(listed.read_text())]
    asked = [
        (who, vowel, soft, key)
        for who, keys in SECTIONS.items() for vowel in VOWELS for soft in (True, False)
        for key in keys
    ]  # fmt: skip
    with ProcessPoolExecutor(8) as pool:
        sung = pool.map(together, *zip(*((notes, voices, *one) for one in asked), strict=True))
        for (who, vowel, soft, key), wave in zip(asked, sung, strict=True):
            wave *= 0.1 / np.sqrt(np.mean(wave[:, RATE:] ** 2))
            soundfile.write(out / named(who, vowel, soft, key), wave.T, RATE, "PCM_16")
    for vowel, called in VOWELS.items():
        for who, title in WHO.items():
            (out / f"Choir {title} - {called}.sfz").write_text(HEAD + mapped(who, vowel))
        both = mapped("male", vowel, "xfout_lokey=57 xfout_hikey=62", 62)
        both += mapped("female", vowel, "xfin_lokey=57 xfin_hikey=62", first=57)
        (out / f"Choir - {called}.sfz").write_text(HEAD + both)
    print(sum(p.stat().st_size for p in out.glob("*.flac")) >> 20, "MB")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
