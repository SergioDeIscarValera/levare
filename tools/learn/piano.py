"""The grand piano of the library, `levare-piano.zip`: the Salamander as the Accurate-Salamander
project restored it, key by key, with nothing but its strings. Its noises stay out, and it is kept
in 16 bits: each recording is as loud as the others, and what that adds lies 80 dB under it.

uv run python tools/learn/piano.py AccurateSalamanderGrandPianoV6.3a_48khz24bit_flac.zip OUT
"""

import io
import re
import sys
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import soundfile

FROM = "https://www.ir.isas.jaxa.jp/~cyamauch/AccurateSalamander/"
MAP = "sfz_minimum/Accurate-SalamanderGrandPiano_flat.Recommended.sfz"
NAMED = re.compile(r"sample=\.\.\\48khz24bit\\(\S+\.flac)")
DATE = 2026, 12, 30, 0, 0, 0  # the same files make the same archive
SAID = f"""Salamander Grand Piano, a Yamaha C5 recorded by Alexander Holm, as restored by the
Accurate-Salamander project of Chisato Yamauchi, version 6.3a: {FROM}
Both are under Creative Commons Attribution: http://creativecommons.org/licenses/by/3.0/
Changed by Levare: only the strings, in 16 bits with dither, and the map rewritten for it.
"""


def thinner(whole: bytes, seed: int) -> bytes:
    """The same recording in 16 bits, with the least noise that leaves nothing of the steps."""
    wave, rate = soundfile.read(io.BytesIO(whole), dtype="float64", always_2d=True)
    dice = np.random.default_rng(seed)
    noise = dice.random(wave.shape) - dice.random(wave.shape)
    steps = np.clip(np.rint(wave * 32768 + noise), -32768, 32767).astype(np.int16)
    out = io.BytesIO()
    soundfile.write(out, steps, rate, "PCM_16", format="FLAC", compression_level=1.0)
    return out.getvalue()


def main(source: Path, out: Path) -> None:
    with zipfile.ZipFile(source) as bundle:
        text = bundle.read(MAP).decode()
        names = sorted(set(NAMED.findall(text)))
        found = [bundle.read(f"48khz24bit/{name}") for name in names]
    with ThreadPoolExecutor() as pool:
        made = list(pool.map(thinner, found, range(len(names))))
    text = NAMED.sub(lambda said: f"sample=Samples/{said[1]}", text).replace("\r", "")
    out.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out / "levare-piano.zip", "w") as bundle:
        for name, what in [
            ("Salamander Grand Piano.sfz", text.encode()),
            ("LICENSE.txt", SAID.encode()),
            *((f"Samples/{name}", some) for name, some in zip(names, made, strict=True)),
        ]:
            entry = zipfile.ZipInfo(name, DATE)
            entry.external_attr = 0o644 << 16
            bundle.writestr(entry, what)
    print(
        f"{len(names)} recordings, {sum(map(len, found)) >> 20} MB as {sum(map(len, made)) >> 20}"
    )


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
