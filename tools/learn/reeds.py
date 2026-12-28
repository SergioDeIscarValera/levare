"""Makes a bandoneon and a concert accordion out of the notes of an accordion in TinySOL, recorded
one by one at Ircam in three strengths: https://zenodo.org/records/3685367, CC BY 4.0, by
Carmine-Emanuele Cella, Daniele Ghisi, Vincent Lostanlen, Fabien Levy, Joshua Fineberg and Yan
Maresz.

    OPENBLAS_NUM_THREADS=1 uv run python tools/learn/reeds.py TINYSOL/Keyboards/Accordion OUT

Each of them is one reed alone, with nothing that beats against it. A button of a bandoneon opens
two, an octave apart and in tune: here every key is a reed, and another one, of another take, twelve
semitones over it.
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
from bowed import RATE, hertz, level, moved, over, pitches

from levare.loudness import WEIGHTING

type Table = Any

STEPS = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
FILE = re.compile(r"Acc-ord-([A-G])(#?)(\d)-(pp|mf|ff)-(N|alt\d)-")
LAYERS = {"pp": 50, "mf": 96, "ff": 127}  # the last strength that each one plays
TAKES = 2  # of each note and strength: the reeds of one key are never the same one twice
BEFORE, ROUND, SEAM = 0.9, 2.2, 0.2  # seconds: where the round begins, how long, what it laps
CAUGHT = 0.15  # of its level: before that it is air, that a short note has no time for
SOUNDS = {  # the reeds that a key opens, in semitones from it, and how loud each is
    "Bandoneon": ((0, 0.0), (12, -2.0)),
    "Concert Accordion": ((0, 0.0),),
}
KEYS = {"Bandoneon": (36, 95), "Concert Accordion": (28, 105)}
NOTICE = """A bandoneon and a concert accordion, made by tools/learn/reeds.py of Levare out of the
accordion of TinySOL, https://zenodo.org/records/3685367, by Carmine-Emanuele Cella, Daniele Ghisi,
Vincent Lostanlen, Fabien Levy, Joshua Fineberg and Yan Maresz: a part of Studio On Line, recorded
at Ircam.

Creative Commons Attribution 4.0 International: https://creativecommons.org/licenses/by/4.0/

What was changed: tuned, evened, cut, looped, and put two reeds to a key of the bandoneon.
"""


@dataclass(frozen=True)
class Reed:
    path: Path
    key: int
    strength: str
    take: int = 0


def reeds(folder: Path) -> list[Reed]:
    """The notes, with the longest takes of each first."""
    found: dict[tuple[int, str], list[Path]] = {}
    for path in sorted(folder.rglob("*.wav")):
        if said := FILE.search(path.name):
            key = STEPS[said[1]] + len(said[2]) + 12 * (int(said[3]) + 1)
            found.setdefault((key, said[4]), []).append(path)
    return [
        Reed(path, key, strength, take)
        for (key, strength), paths in sorted(found.items())
        for take, path in enumerate(sorted(paths, key=lambda p: -p.stat().st_size)[:TAKES])
    ]


def made(one: Reed) -> tuple[Table, int, int]:
    """A reed at its pitch and as loud all along the bellows, that goes round for ever."""
    wave, rate = soundfile.read(one.path)
    assert rate == RATE
    wave = over(wave, one.key)
    loud = level(wave, 0.03)
    usual = np.median(loud[loud > 0.2 * loud.max()])
    first = int(np.flatnonzero(loud > 0.35 * usual)[0])
    last = int(np.flatnonzero(loud > 0.6 * usual)[-1])
    cents = pitches(wave[first:last], one.key)
    cents = cents[np.isfinite(cents)]
    away = float(np.median(cents)) if len(cents) > 20 else 0.0
    wave = moved(wave, np.arange(0, len(wave) - 1, 2 ** (-away / 1200)))
    first, last = (round(at * 2 ** (away / 1200)) for at in (first, last))
    # The bellows push more and less: only what is slow is evened, and the start is left as it was.
    slow = level(wave, 0.4)
    settled = min(first + round(0.35 * RATE), (first + last) // 2)
    slow[:settled], slow[last:] = slow[settled], slow[last - 1]
    wave = wave * (slow[settled:last].mean() / slow) ** 0.8
    begins = max(0, int(np.flatnonzero(level(wave, 0.006) > CAUGHT * usual)[0]) - 90)
    wave, last = wave[begins:], last - begins - round(0.12 * RATE)
    seam = round(SEAM * RATE)
    before = round(min(BEFORE, 0.3 * last / RATE) * RATE)
    long = min(round(ROUND * RATE), last - before - seam - round(2 * RATE / hertz(one.key)) - 2)
    if long < 0.4 * RATE:
        raise ValueError(f"{one.path.name} is too short: {last / RATE:.1f} s")
    # Where its wave goes on as it was at the start of the round.
    end = wave[before : before + seam]
    many = range(long, long + round(2 * RATE / hertz(one.key)))
    alike = [end @ wave[before + n : before + n + seam] for n in many]
    turn = many[int(np.argmax(alike))]
    rise = np.linspace(0, 1, seam)
    lap = wave[before + turn : before + turn + seam] * (1 - rise) + end * rise
    wave = np.concatenate([wave[: before + turn], lap])
    heard = scipy.signal.sosfilt(WEIGHTING, wave)[before:]
    wave = wave * 0.05 / np.sqrt((heard**2).mean())
    rise = np.linspace(0, 1, 88)
    wave[:88] *= rise
    return wave, before + seam, before + turn + seam - 1


def write(ask: tuple[Reed, Path]) -> tuple[int, int] | str:
    one, path = ask
    try:
        wave, first, last = made(one)
    except (ValueError, IndexError) as error:
        return str(error)
    soundfile.write(path, wave, RATE, "PCM_16")
    return first, last


def mapped(name: str, there: dict[tuple[int, str, int], tuple[str, int, int]]) -> str:
    """The words of a sampler: for each strength and each reed, the nearest that was recorded."""
    out = [
        "<global> loop_mode=loop_continuous ampeg_attack=0.002 ampeg_release=0.09"
        " amp_veltrack=100\n"
    ]
    low = 1
    for strength, high in LAYERS.items():
        for turn, (away, louder) in enumerate(SOUNDS[name]):
            out.append(f"<group> lovel={low} hivel={high} volume={louder:g}\n")
            for key in range(KEYS[name][0], KEYS[name][1] + 1):
                asked, take = key + away, turn % TAKES
                near = min(
                    (one for one in there if one[1] == strength),
                    key=lambda one: (abs(one[0] - asked), one[2] != take),
                )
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
    some = reeds(folder)
    names = [f"Reed {one.strength} {one.key} {one.take + 1}.flac" for one in some]
    there: dict[tuple[int, str, int], tuple[str, int, int]] = {}
    with ProcessPoolExecutor(5) as pool:
        asks = [(one, out / name) for one, name in zip(some, names, strict=True)]
        for one, name, said in zip(some, names, pool.map(write, asks, chunksize=8), strict=True):
            if isinstance(said, str):
                print(said)
            else:
                there[one.key, one.strength, one.take] = (name, *said)
    used = set()
    for name in SOUNDS:
        text = mapped(name, there)
        used |= set(re.findall(r"sample=(.+?) key=", text))
        (out / f"{name}.sfz").write_text(text)
    for path in out.glob("*.flac"):
        if path.name not in used:
            path.unlink()
    print(len(used), "reeds,", sum(p.stat().st_size for p in out.glob("*.flac")) >> 20, "MB")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
