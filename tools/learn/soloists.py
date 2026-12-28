"""Makes players who play alone, and a bandoneon, out of TinySOL: 2913 notes that fourteen people
played one by one at Ircam, every semitone in three strengths, https://zenodo.org/records/3685367,
CC BY 4.0, by Carmine-Emanuele Cella, Daniele Ghisi, Vincent Lostanlen, Fabien Lévy, Joshua Fineberg
and Yan Maresz.

    OPENBLAS_NUM_THREADS=1 uv run python tools/learn/soloists.py TINYSOL OUT

They come as they were played, with the vibrato that each of them has, and last some six seconds.
Here each note is put at its pitch, begins when it speaks and goes round for ever, from a moment to
another where its wave, its vibrato with it, is the same.

In the accordion each note is one reed, with nothing that beats against it. A button of a bandoneon
opens two, an octave apart and in tune: here a key is a reed and another one, of another take,
twelve semitones over it.
"""

import re
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import scipy
import soundfile
from bowed import RATE, level, moved, over, pitches

from levare.loudness import WEIGHTING

type Table = Any

STEPS = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
FILE = re.compile(r"(\w+)-ord-([A-G])(#?)(\d)-(pp|p|mf|ff)-(\w+)-(\w+)\.wav$")
LAYERS = {"pp": 50, "mf": 96, "ff": 127}  # the last strength that each one plays
WHO = {
    "Fl": "Flute", "Ob": "Oboe", "ClBb": "Clarinet", "Bn": "Bassoon", "ASax": "Alto Sax",
    "TpC": "Trumpet", "Hn": "Horn", "Tbn": "Trombone", "BTb": "Tuba", "Vn": "Violin",
    "Va": "Viola", "Vc": "Cello", "Cb": "Double Bass", "Acc": "Accordion",
}  # fmt: skip
# The lowest key that a hand takes on each string, the first of them from the lowest string: an open
# one does not tremble, so the note is played on the string under it.
STRINGS = {
    "Vn": {4: 55, 3: 63, 2: 70, 1: 77},
    "Va": {4: 48, 3: 56, 2: 63, 1: 70},
    "Vc": {4: 36, 3: 44, 2: 51, 1: 58},
    "Cb": {4: 28, 3: 34, 2: 39, 1: 44},
}
REEDS = 2  # takes of each note of the accordion: a key never opens the same reed twice
CAUGHT = 0.15  # of its level: before that it is air, that a short note has no time for
FROM, LONG, SEAM = (0.9, 1.9), (1.6, 3.0), 0.1  # seconds: where a round may begin, last, and melt
ALIKE = 0.8  # how much both ends of a round are, of 1
OPENS = {"Bandoneon": ((0, 0.0), (12, -2.0)), "Concert Accordion": ((0, 0.0),)}  # reeds of a key
KEYS = {"Bandoneon": (36, 95), "Concert Accordion": (28, 105)}
FADES = {"Vn": 0.2, "Va": 0.22, "Vc": 0.25, "Cb": 0.3, "Acc": 0.09}  # and 0.14 who blows
NOTICE = """Thirteen players and a bandoneon, made by tools/learn/soloists.py of Levare out of
TinySOL, https://zenodo.org/records/3685367, by Carmine-Emanuele Cella, Daniele Ghisi, Vincent
Lostanlen, Fabien Lévy, Joshua Fineberg and Yan Maresz: a part of Studio On Line, recorded at Ircam.

Creative Commons Attribution 4.0 International: https://creativecommons.org/licenses/by/4.0/

What was changed: tuned, evened, cut and looped, and two reeds put together in each key of the
bandoneon.
"""


@dataclass(frozen=True)
class Tone:
    path: Path
    who: str
    key: int
    strength: str
    take: int = 0


def tones(folder: Path) -> list[Tone]:
    """The notes that are taken: of a string, the one where a hand plays each key, and of the
    accordion the longest ones."""
    found: dict[tuple[str, int, str], list[tuple[Path, str]]] = {}
    for path in sorted(folder.rglob("*.wav")):
        if said := FILE.search(path.name):
            key = STEPS[said[2]] + len(said[3]) + 12 * (int(said[4]) + 1)
            strength = said[5] if said[5] in LAYERS else "pp"
            found.setdefault((said[1], key, strength), []).append((path, said[6]))
    out = []
    for (who, key, strength), some in sorted(found.items()):
        if who == "Acc":
            some.sort(key=lambda one: -one[0].stat().st_size)
        elif who in STRINGS:
            hands = [string for string, low in STRINGS[who].items() if low <= key]
            some.sort(key=lambda one: abs(int(one[1][0]) - hands[-1]))
        many = REEDS if who == "Acc" else 1
        out += [Tone(path, who, key, strength, i) for i, (path, _) in enumerate(some[:many])]
    return out


def around(wave: Table, last: int) -> tuple[int, int, float]:
    """Where a round begins, how many samples it has, and how alike both ends are."""
    seam = round(SEAM * RATE)
    first = [
        min(round(at * RATE), int(share * last)) for at, share in zip(FROM, (0.2, 0.4), strict=True)
    ]
    best = (0, 0, -1.0)
    power = np.cumsum(np.r_[0, wave**2])
    for begin in range(first[0], first[1] + 1, round(0.02 * RATE)):
        least, most = begin + round(LONG[0] * RATE), begin + round(LONG[1] * RATE)
        least = min(least, begin + int(0.6 * (last - seam - begin)))
        most = min(most, last - seam)
        if most <= least:
            continue
        end = wave[begin : begin + seam]
        there = wave[least : most + seam]
        alike = scipy.signal.fftconvolve(there, end[::-1], "valid")
        energy = power[least + seam : least + seam + len(alike)] - power[least : least + len(alike)]
        alike = alike / np.sqrt(energy * (end**2).sum() + 1e-18)
        at = int(np.argmax(alike))
        if alike[at] > best[2]:
            best = (begin, least + at - begin, float(alike[at]))
    return best


def made(one: Tone) -> tuple[Table, int, int, float]:
    """A note at its pitch, from when it speaks, that goes round for ever."""
    wave, rate = soundfile.read(one.path)
    assert rate == RATE
    wave = over(wave, one.key)
    loud = level(wave, 0.03)
    usual = np.median(loud[loud > 0.2 * loud.max()])
    there = np.flatnonzero(loud > 0.5 * usual)
    first, last = int(there[0]), int(there[-1])
    cents = pitches(wave[first:last], one.key)
    cents = cents[np.isfinite(cents)]
    away = float(np.median(cents)) if len(cents) > 20 else 0.0
    wave = moved(wave, np.arange(0, len(wave) - 1, 2 ** (-away / 1200)))
    first, last = (round(at * 2 ** (away / 1200)) for at in (first, last))
    # A breath gives way: what is slow is evened, and the start is left as it was.
    slow = level(wave, 0.5)
    settled = min(first + round(0.5 * RATE), (first + last) // 2)
    slow[:settled], slow[last:] = slow[settled], slow[last - 1]
    wave = wave * (np.median(slow[settled:last]) / slow) ** 0.8
    begins = max(0, int(np.flatnonzero(level(wave, 0.006) > CAUGHT * usual)[0]) - 130)
    wave, last = wave[begins:], last - begins - round(0.1 * RATE)
    begin, many, alike = around(wave, last)
    seam = round(SEAM * RATE)
    rise = np.linspace(0, 1, seam)
    end, next_ = wave[begin : begin + seam], wave[begin + many : begin + many + seam]
    # What is alike is added as it is, and what is not by its power.
    weight = np.sqrt(rise**2 + (1 - rise) ** 2 + 2 * max(alike, 0) * rise * (1 - rise))
    lap = (next_ * (1 - rise) + end * rise) / weight
    wave = np.concatenate([wave[: begin + many], lap])
    heard = scipy.signal.sosfilt(WEIGHTING, wave)[begin:]
    wave = wave * 0.05 / np.sqrt((heard**2).mean())
    wave[:130] *= np.linspace(0, 1, 130)
    return wave, begin + seam, begin + many + seam - 1, alike


def write(ask: tuple[Tone, Path]) -> tuple[int, int, float]:
    one, path = ask
    wave, first, last, alike = made(one)
    soundfile.write(path, wave, RATE, "PCM_16")
    return first, last, alike


type There = dict[tuple[int, str, int], tuple[str, int, int]]


def mapped(there: There, opens: Any, keys: tuple[int, int], fades: float) -> str:
    """The words of a sampler: for each strength and each reed, the nearest that was recorded."""
    out = [
        f"<global> loop_mode=loop_continuous ampeg_attack=0.002 ampeg_release={fades}"
        " amp_veltrack=100\n"
    ]
    low = 1
    for strength, high in LAYERS.items():
        some = [one for one in there if one[1] == strength]
        for turn, (away, louder) in enumerate(opens):
            out.append(f"<group> lovel={low} hivel={high} volume={louder:g}\n")
            for key in range(keys[0], keys[1] + 1):
                asked = key + away
                near = min(some, key=lambda one: (abs(one[0] - asked), one[2] != turn))
                file, begins, ends = there[near]
                out.append(
                    f"<region> sample={file} key={key} pitch_keycenter={key + near[0] - asked}"
                    f" loop_start={begins} loop_end={ends}\n"
                )
        low = high + 1
    return "".join(out)


def main(folder: Path, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    (out / "LICENCE.txt").write_text(NOTICE)
    some = tones(folder)
    names = [f"{WHO[t.who]} {t.strength} {t.key}{'b' * t.take}.flac" for t in some]
    there: dict[str, There] = {who: {} for who in WHO}
    alike: dict[str, list[float]] = {who: [] for who in WHO}
    with ProcessPoolExecutor(5) as pool:
        asks = [(one, out / name) for one, name in zip(some, names, strict=True)]
        for one, name, said in zip(some, names, pool.map(write, asks, chunksize=8), strict=True):
            alike[one.who].append(said[2])
            if said[2] > ALIKE:  # the one beside it stands in for a note that has no round
                there[one.who][one.key, one.strength, one.take] = (name, said[0], said[1])
    for who, notes in there.items():
        worst = np.percentile(alike[who], (50, 10, 0))
        print(f"{WHO[who]}: {len(notes)} notes of {len(alike[who])}, ends alike {worst.round(2)}")
        if who == "Acc":
            for name, opens in OPENS.items():
                text = mapped(notes, opens, KEYS[name], FADES[who])
                (out / f"{name}.sfz").write_text(text)
        else:
            keys = [key for key, *_ in notes]
            text = mapped(notes, ((0, 0.0),), (min(keys), max(keys)), FADES.get(who, 0.14))
            (out / f"Solo {WHO[who]}.sfz").write_text(text)
    used = {
        name for path in out.glob("*.sfz")
        for name in re.findall(r"sample=(.+?) key=", path.read_text())
    }  # fmt: skip
    for path in out.glob("*.flac"):
        if path.name not in used:
            path.unlink()
    print(len(used), "notes,", sum(p.stat().st_size for p in out.glob("*.flac")) >> 20, "MB")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
