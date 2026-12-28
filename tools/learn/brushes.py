"""Makes the kit played with brushes out of Swirly Drums, that Karoryfer Samples gave to the public
domain: https://github.com/sfzinstruments/karoryfer.swirly-drums, release v1.104.

    uv run python tools/learn/brushes.py KIT OUT

The kit has a file for each microphone and some 800 MB. Here the microphones of each stroke are
mixed as the author mixes them, with less of the room, in half of the strengths. It is what a song
asks of a drummer with brushes: strokes, and the wire that goes round on the snare for as long as a
note lasts.
"""

import re
import sys
from pathlib import Path
from typing import Any, NamedTuple

import numpy as np
import scipy
import soundfile

from levare.loudness import WEIGHTING

type Table = Any


class Piece(NamedTuple):
    key: int
    folder: str
    many: int  # strengths, out of all of them
    turns: int  # strokes of each strength
    pan: float  # -1 to 1
    dry: dict[str, float]  # each microphone, by what its file has that others have not
    wet: float
    loud: float  # dB of its strongest stroke to the ear, against the one of the snare


SKIN = {"_top": 0.63, "_btm": 0.79}
PIECES = {
    "Kick": Piece(36, "marching_kick", 9, 4, 0, {"_reso": 0.79, "_beater": 0.55}, 0, 3),
    "Snare": Piece(38, "snare_main", 12, 4, 0, SKIN, 0.2, 0),
    "Edge": Piece(40, "snare_edge", 8, 4, 0, SKIN, 0.2, 0),
    "Hat": Piece(42, "hat_tight", 8, 4, -0.25, {"": 0.79}, 0.1, -6),
    "Hat Pedal": Piece(44, "hat_foot", 5, 4, -0.25, {"": 0.79}, 0.1, -13),
    "Hat Open": Piece(46, "hat_open", 7, 4, -0.25, {"": 0.79}, 0.1, -1),
    "Tom Low": Piece(41, "tom_floor", 6, 3, 0.25, {"": 0.63}, 0.15, -2),
    "Tom Middle": Piece(47, "tom_xmed", 6, 3, 0.05, {"": 0.63}, 0.15, -2),
    "Tom High": Piece(48, "tom_mhi", 6, 3, -0.15, {"": 0.63}, 0.15, -2),
    "Crash": Piece(49, "crash", 6, 3, 0.2, {"": 0.79}, 0.15, -3),
    "Ride": Piece(51, "ride", 8, 4, 0.3, {"": 0.79}, 0.15, -5),
    "Splash": Piece(55, "splash", 5, 3, -0.1, {"": 0.79}, 0.15, -6),
}
STIRS = {  # key, and the recordings of a soft and of a strong hand
    "Stir": (60, "snare_stir/stir_dl1", "snare_stir/stir_dl3"),
    "Stir Fast": (62, "snare_stir/stir_dl2", "snare_stir/stir_dl4"),
    "Flutter": (64, "snare_flutter/flutter", ""),
}
STIRRED = -6.0  # dB of a strong turn, against a strong stroke of the snare
CHOKED = {"Hat Open": "group=1 off_by=2", "Hat": "group=2", "Hat Pedal": "group=2"}
GONE = -66.0  # dB under the top of a stroke: from here on it is cut
FADE = 0.05  # seconds
HEAD = """// A kit played with brushes. Swirly Drums, by Karoryfer Samples, public domain (CC0 1.0),
// put together for Levare.
<control>
default_path=../samples/
<global>
loop_mode=one_shot
"""
LICENCE = """Public domain, CC0 1.0: https://creativecommons.org/publicdomain/zero/1.0/

Swirly Drums, recorded by Karoryfer Samples: https://shop.karoryfer.com/pages/free-swirly-drums
The microphones were mixed and the strokes chosen for Levare, by tools/learn/brushes.py.
"""


def read(path: Path) -> tuple[Table, int]:
    wave, rate = soundfile.read(path, always_2d=True)
    return (wave if wave.shape[1] == 2 else np.repeat(wave, 2, 1)), rate


def mixed(files: dict[Path, float], wet: float, pan: float, root: Path) -> tuple[Table, int]:
    """All the microphones of a stroke, and some of the room."""
    parts, rate = [], 0
    angle = (pan + 1) * np.pi / 4
    sides = np.sqrt(2) * np.array([np.cos(angle), np.sin(angle)])
    for path, gain in files.items():
        wave, rate = read(path)
        parts.append(wave * gain * sides)
        if wet:
            parts.append(read(root / "wet" / path.relative_to(root))[0] * wet)
    out = np.zeros((max(map(len, parts)), 2))
    for part in parts:
        out[: len(part)] += part
    return out, rate


def answers(low: int, high: int) -> str:
    """How a stroke of a layer follows the hand: twice as much is 12 dB, inside a layer and from
    one to the next."""
    return f"amp_velcurve_{low}={(low / high) ** 2:.4f} amp_velcurve_{high}=1 amp_velcurve_127=1"


def loud(wave: Table, rate: int) -> float:
    """Decibels of its first 0.4 s, to the ear."""
    some = scipy.signal.sosfilt(WEIGHTING, wave[: round(0.4 * rate)], axis=0)
    return float(10 * np.log10((some**2).sum(1).mean()))


def ended(wave: Table, rate: int) -> Table:
    """Without what nobody hears after it."""
    loud = np.abs(wave).max(1)
    last = np.flatnonzero(loud > loud.max() * 10 ** (GONE / 20))[-1] + 1
    wave = wave[: min(len(wave), last + round(FADE * rate))]
    many = min(len(wave), round(FADE * rate))
    wave[-many:] *= np.linspace(1, 0, many)[:, None] ** 2
    return wave


def main(kit: Path, out: Path) -> None:
    root = kit / "Samples"
    (out / "samples").mkdir(parents=True, exist_ok=True)
    (out / "Programs").mkdir(exist_ok=True)
    waves, text = dict[str, tuple[Table, int, float]](), [HEAD]
    for name, piece in PIECES.items():
        folder = root / piece.folder
        found = {int(m[1]) for p in folder.glob("*.wav") if (m := re.search(r"_vl(\d+)_", p.name))}
        kept = np.unique(np.linspace(min(found), max(found), piece.many + 1).round()[1:]).astype(
            int
        )
        low = 1
        for at, layer in enumerate(kept, 1):
            high = round(127 * at / len(kept))
            text.append(
                f"<group> key={piece.key} lovel={low} hivel={high} {answers(low, high)}"
                f" seq_length={piece.turns} {CHOKED.get(name, '')}\n"
            )
            low = high + 1
            for turn in range(1, piece.turns + 1):
                files = {
                    path: gain
                    for mark, gain in piece.dry.items()
                    for path in folder.glob(f"*_vl{layer}_rr{turn}{mark}.wav")
                }
                assert len(files) == len(piece.dry), (name, layer, turn)
                called = f"{name}_vl{at}_rr{turn}.flac"
                wave, rate = mixed(files, piece.wet, piece.pan, root)
                # As loud as a stroke like that is in the other kits: the recordings go in steps.
                waves[called] = ended(wave, rate), rate, piece.loud + 40 * np.log10(high / 127)
                text.append(f"<region> seq_position={turn} sample={called}\n")
    for name, (key, soft, hard) in STIRS.items():
        for low, high, stem, label in ((1, 80, soft, "soft"), (81, 127, hard, "hard")):
            if not stem:
                continue
            high = high if hard else 127
            # It goes round for as long as the note, from another place each time.
            text.append(
                f"<group> key={key} lovel={low} hivel={high} {answers(low, high)} seq_length=4"
                " loop_mode=no_loop offset_random=80000 ampeg_attack=0.12 ampeg_release=0.3"
                " group=3 off_by=3 off_mode=normal\n"
            )
            for turn in range(1, 5):
                files = {
                    root / f"{stem}_rr{turn}.wav": 0.79,
                    root / f"{stem}_skin_rr{turn}.wav": 0.63,
                }
                called = f"{name}_{label}_rr{turn}.flac"
                waves[called] = *mixed(files, 0.2, 0, root), STIRRED + 40 * np.log10(high / 127)
                text.append(f"<region> seq_position={turn} sample={called}\n")
    # Each file as loud as it can be, so that 16 bits are enough, and the map gives its place back.
    said, volumes = "".join(text), dict[str, float]()
    for called, (wave, rate, wanted) in waves.items():
        wave = wave * 0.89 / np.abs(wave).max()
        soundfile.write(out / "samples" / called, wave, rate, "PCM_16")
        volumes[called] = wanted - loud(wave, rate)
    for called, volume in volumes.items():
        volume -= max(volumes.values())
        said = said.replace(f" sample={called}\n", f" volume={volume:.2f} sample={called}\n")
    (out / "Programs" / "Brushes.sfz").write_text(said)
    (out / "LICENCE.txt").write_text(LICENCE)


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
