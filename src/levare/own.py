"""A piece that was made here is taken apart by its stems, and nobody has to guess them.

To hear a recording, a network takes it apart first: a minute of the whole processor. Whoever
writes a piece hears it again and again, and its parts lie on the disk already, a file for each. So
a render leaves beside them a note that says which recordings they are, and which of them are drums
and which a bass.

What is heard is the master and not the mix before it. All that was done to it falls on every part
at once, so what the sum of the stems became in each frequency of each moment is what each of them
became: that is what the network was taught to answer. A file that is not as the render left it is
anybody's, and goes to the network.
"""

import hashlib
import json
import re
from collections.abc import Iterable, Iterator, Mapping
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import numpy as np
import scipy
import soundfile

from levare import midi
from levare.aside import HANDS
from levare.drums import KITS
from levare.dsp import Audio, cut
from levare.engine import RECORDS, Sfz
from levare.mix import Desk
from levare.score import Song, Track
from levare.tape import BLOCK, Block, Flow, Window, flowing, wound

type Table = np.ndarray[Any, np.dtype[Any]]

NOTE = "whose.json"  # beside the stems
SIZE = 2048  # samples that are looked at together, each time half over the last
MANY = 16  # of those looks that go at once: more do not stay close to the processor
NEAR = 5  # frequencies side by side that the master treats alike
READ = 4 * BLOCK
STRUCK = r"kick|snare|clap|hats?|toms?|cymbals?|timpani"
KIT = rf"{STRUCK}|drums?|percussion"  # a steel drum has a tune: of a sampler, only its kits say it
BASSES = r"(?:contra|double)?bass(?:es|line)?|sub|808|upright"
DEEP = 48  # C3: who plays most notes over it is no bass, whatever its name


def _says(name: str, words: str) -> bool:
    return bool(re.search(rf"(?<![a-z0-9])(?:{words})(?![a-z])", name.lower()))


def _group(track: Track, part: str) -> str:
    """Where the network would put it: the drums, the bass or the rest."""
    kind: Any = track.instrument
    if _record(track):
        return "rest"
    kit = (
        not kind.tuned or _says(Path(kind.name).name, STRUCK)
        if isinstance(kind, Sfz)
        else _says(kind.name, KIT)
    )
    if kit or track.piece or _says(part, KIT):
        return "drums"
    low = np.median([note.pitch for note in track.notes]) + kind.transpose <= DEEP
    return "bass" if low and _says(f"{part} {kind.name}", BASSES) else "rest"


def _record(track: Track) -> Path | None:
    """The folder of the record that it plays, if it is one that was made here."""
    kind = track.instrument
    return kind.path.parent if isinstance(kind, Sfz) and kind.pressed else None


def _mixed(track: Track) -> bool:
    """Whether it is a record with drums of its own, that no stem has apart."""
    folder = _record(track)
    if not folder:
        return False
    plays = set(json.loads((folder / RECORDS).read_text()))
    return bool(plays & {sound.name.partition("/")[0] for sound, _ in KITS.values()})


def _mark(path: Path) -> str:
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def sign(
    stems: Path, song: Song, desk: Desk, loud: Mapping[str, float], files: Iterable[Path]
) -> None:
    """Leaves the note: the files that these stems make, and what each stem is. A return is of
    whoever sends the most to it, for how `loud` each part is."""
    note = stems / NOTE
    note.unlink(missing_ok=True)
    if any(_mixed(track) for track in song.tracks.values()):
        return
    whose = {part: _group(song.tracks[part], part) for part in desk.channels}
    for name in desk.returns:
        sent = dict.fromkeys(("rest", "drums", "bass"), 0.0)
        for part, channel in desk.channels.items():
            if name in channel.sends:
                sent[whose[part]] += loud[part] * 10 ** (channel.sends[name] / 10)
        whose[f"return-{name}"] = max(sent, key=lambda group: sent[group])
    said = {"files": [_mark(path) for path in files], "whose": whose}
    note.write_text(json.dumps(said, indent=1) + "\n")


def _whose(path: Path) -> dict[Path, str] | None:
    """The stems of a piece and whose each one is, if it was made here and they are beside it."""
    stems = path.parent / "stems"
    try:
        said = json.loads((stems / NOTE).read_text())
        if _mark(path) not in said["files"]:
            return None
        return {stems / f"{part}.flac": group for part, group in said["whose"].items()}
    except (OSError, ValueError, KeyError):
        return None


def score(path: Path) -> Song | None:
    """The score of a piece that was made here, or of one of its stems, if it is beside it."""
    folder = path.resolve().parent
    if folder.name == "stems" and (folder / NOTE).is_file():
        parts = json.loads((folder / NOTE).read_text())["whose"]
        return midi.beside(path) if path.stem in parts else None
    return midi.beside(path) if _whose(path) else None


def apart(path: Path, audio: Audio) -> Audio | None:
    """Its drums, its bass, the rest and a voice that nobody has, as `apart.apart` gives them, if
    its stems are beside it."""
    if not (whose := _whose(path)):
        return None
    if not all(file.is_file() for file in whose):
        return None
    return wound(Flow((4, audio.shape[1]), _shared(audio, whose)))


def _together(audio: Audio, whose: Mapping[Path, str]) -> Iterator[Block]:
    """The master, the drums, the bass and all the others, each as one channel."""
    rows = {"drums": 1, "bass": 2, "rest": 3}
    files = [(soundfile.SoundFile(file), rows[group]) for file, group in whose.items()]
    with ThreadPoolExecutor(HANDS) as hands:
        for here, some in flowing(audio, READ):
            out = np.zeros((4, here.stop - here.start), np.float32)
            if some is not None:
                out[0] = some.mean(0)
            read = hands.map(lambda one: (one[1], one[0].read(READ, "float32").mean(1)), files)
            for row, wave in read:
                out[row, : len(wave)] += wave
            yield here, out
    for file, _ in files:
        file.close()


def _alike(looks: Table) -> Table:
    """The mean of each frequency and of those beside it."""
    return scipy.ndimage.uniform_filter1d(looks, NEAR, axis=-1, mode="nearest")


def _shared(audio: Audio, whose: Mapping[Path, str]) -> Iterator[Block]:
    size, half = audio.shape[1], SIZE // 2
    seen: Any = Window(Flow((4, size), _together(audio, whose)))
    window = np.sin(np.pi * (np.arange(SIZE, dtype=np.float32) + 0.5) / SIZE)
    count, over = -(-size // half) + 1, np.zeros((3, half), np.float32)
    for first in range(0, count, MANY):
        many = min(MANY, count - first)
        begin = (first - 1) * half
        some = cut(seen, begin, begin + (many + 1) * half)
        runs = np.lib.stride_tricks.sliding_window_view(some, SIZE, axis=1)[:, ::half] * window
        master, *stems = scipy.fft.rfft(runs, overwrite_x=True)
        mix = np.sum(stems, axis=0)
        became = _alike(master * mix.conj()) / (_alike(mix.real**2 + mix.imag**2) + 1e-9)
        waves = scipy.fft.irfft(np.stack(stems) * became, SIZE, overwrite_x=True) * window
        made = waves[:, :, :half]
        made[:, 0] += over
        made[:, 1:] += waves[:, :-1, half:]
        over = waves[:, -1, half:].copy()
        parts = np.zeros((4, many * half), np.float32)
        parts[:3] = made.reshape(3, -1)
        here = slice(max(0, begin), min(size, begin + many * half))
        yield here, parts[:, here.start - begin : here.stop - begin]
