"""Hears a guitar speaker: `levare/data/speaker.npz`, how loud each pitch comes out of it.

EG-IPT is a guitar recorded twice at once, straight from the pickup and before the speaker of a
valve amplifier with its knobs in the middle. That amplifier is clean, 1 dB in for 1 dB out until
the string dies, so what it does is a curve: what the two recordings share, over what went in. The
notes say it up to 4 kHz, and the scratches of a plectrum along the string up to 8, where from one
to the other it changes by 1 or 2 dB. Nobody heard more, so over that it goes on falling.

    https://zenodo.org/records/15205644, by Marco Fiorini, Nicolas Brochec, Joakim Borg and
    Riccardo Pasini, CC BY 4.0

It is a zip of 24 GB. This reads its index and brings some 200 MB of it.

uv run python tools/learn/speaker.py FOLDER
"""

import io
import sys
import time
import urllib.request
import zipfile
from pathlib import Path
from typing import Any

import numpy as np
import soundfile

from levare.fx import SPEAKER

URL = "https://zenodo.org/api/records/15205644/files/EG-IPT.zip/content"
MICS = {"dynamic": "dyn", "ribbon": "rib"}
KINDS = {"ordinario": 6, "scratch": 4, "snap-pizz": 9, "muted": 9}  # one of so many
LOOK, LONGEST = 1 << 15, 4.0  # samples at 96 kHz, and seconds of each note
LOWEST, STEPS, HEARD = 40.0, 208, 8500.0  # Hz, twenty-fourths of an octave, Hz

type Table = Any


class Far(io.RawIOBase):
    """A file that is read where it is, by pieces."""

    def __init__(self, url: str, piece: int = 1 << 22) -> None:
        self.url, self.piece, self.at, self.kept = url, piece, 0, dict[int, bytes]()
        self.size = int(self._ask(0, 0)[1].split("/")[1])

    def _ask(self, first: int, last: int) -> tuple[bytes, str]:
        asked = urllib.request.Request(self.url, headers={"Range": f"bytes={first}-{last}"})  # noqa: S310
        with urllib.request.urlopen(asked, timeout=60) as reply:  # noqa: S310
            return reply.read(), reply.headers["Content-Range"]

    def seekable(self) -> bool:
        return True

    def readable(self) -> bool:
        return True

    def tell(self) -> int:
        return self.at

    def seek(self, to: int, how: int = 0) -> int:
        self.at = (0, self.at, self.size)[how] + to
        return self.at

    def readinto(self, into: Any) -> int:
        which = self.at // self.piece
        if which not in self.kept:
            first = which * self.piece
            self.kept[which] = self._ask(first, min(self.size, first + self.piece) - 1)[0]
            time.sleep(0.4)  # they answer 133 times a minute
            while len(self.kept) > 12:
                self.kept.pop(next(iter(self.kept)))
        some = self.kept[which][self.at % self.piece :][: len(into)]
        into[: len(some)] = some
        self.at += len(some)
        return len(some)


def brought(folder: Path) -> list[tuple[Path, dict[str, Path]]]:
    """Some notes of the pickup at the bridge: straight, and by each microphone."""
    folder.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(io.BufferedReader(Far(URL), 1 << 20)) as far:
        where = {one.filename: one.header_offset for one in far.infolist()}
        notes = [
            name
            for kind, every in KINDS.items()
            for name in sorted(
                name for name in where if name.startswith(f"EG-IPT/HB-bridge/DI/{kind}/HB")
            )[::every]
        ]
        by = {
            name: {mic: name.replace("/DI/", f"/{of}/").replace("_DI.", f"_{of}.")
                   for mic, of in MICS.items()}
            for name in notes
        }  # fmt: skip
        every = {*notes, *(one for its in by.values() for one in its.values())}
        for name in sorted(every & {*where}, key=where.__getitem__):
            if not (here := folder / Path(name).name).exists():
                here.write_bytes(far.read(name))
    return [
        (folder / Path(name).name, {mic: folder / Path(one).name for mic, one in its.items()})
        for name, its in by.items()
        if {*its.values()} <= {*where}
    ]


def looks(path: Path) -> Table:
    """The spectra of a note, a quarter of a look apart."""
    audio, rate = soundfile.read(path, frames=round(LONGEST * 96_000))
    if rate != 96_000 or audio.ndim != 1:
        raise SystemExit(f"{path}: {rate} Hz, {audio.ndim} channels")
    audio = np.pad(audio, (0, max(0, LOOK - len(audio))))
    runs = np.lib.stride_tricks.sliding_window_view(audio, LOOK)[:: LOOK // 4]
    return np.fft.rfft(runs * np.hanning(LOOK), axis=1)


def main(folder: Path) -> None:
    straight, shared = 0.0, dict.fromkeys(MICS, 0.0)
    for note, its in (notes := brought(folder)):
        dry = looks(note)
        straight = straight + (np.abs(dry) ** 2).sum(0)
        for mic, path in its.items():
            wet = looks(path)
            many = min(len(dry), len(wet))
            shared[mic] = shared[mic] + (dry[:many].conj() * wet[:many]).sum(0)
    each = np.fft.rfftfreq(LOOK, 1 / 96_000)
    hz = LOWEST * 2 ** (np.arange(STEPS) / 24)
    near = 12 * np.abs(np.log2(np.maximum(each, 1) / hz[:, None]))
    weigh = np.maximum(0, 1 - np.minimum(near, np.abs(each - hz[:, None]) * LOOK / 96_000))
    out: dict[str, Any] = {"hz": hz.astype(np.float32)}
    for mic, both in shared.items():
        power = weigh @ (np.abs(both) ** 2 / straight) / (weigh @ straight)
        curve = 10 * np.log10(power)
        last = int(np.searchsorted(hz, HEARD))
        curve[last:] = curve[last] - 24 * np.log2(hz[last:] / hz[last])
        out[mic] = (curve - curve.max()).astype(np.float16)
    np.savez_compressed(SPEAKER, **out)
    print(f"{len(notes)} notes, {SPEAKER.stat().st_size} bytes")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
