"""What `src/levare/character.py` knows: the half of CLAP that hears, small enough to be brought,
and what the other half made of the words that say what music is like.

    uv run --with torch --with transformers python tools/learn/character.py CLAP SONGS WEIGHTS

CLAP is a folder with https://huggingface.co/laion/larger_clap_music_and_speech, Apache-2.0. SONGS
is a folder with recordings of all kinds, of which a thousand are heard: those of OpenMIC-2018,
https://zenodo.org/records/1432913, twenty thousand pieces of ten seconds out of the Free Music
Archive. WEIGHTS is the file to write, that goes to a release and from there to the manifest.

Alone, how near a recording is to a word says nothing: some words are near to all music. So each is
measured against how near the thousand are, and what is kept of them is that, and nothing of any.
"""

import json
import random
import struct
import sys
from pathlib import Path
from typing import Any

import numpy as np

from levare import character
from levare.aside import aside
from levare.files import taped
from levare.weights import weights

type Table = Any

SAID = """
raw dirty gritty rude aggressive menacing smoky dusty polished clean silky luxurious sensual
romantic nostalgic melancholic tired lonely intimate tender fragile sweet hopeful joyful playful
epic triumphant hypnotic frantic lazy drunk cold warm mysterious sinister cinematic solemn
childlike peaceful dreamy urban rural oriental jazzy elegant chaotic groovy danceable heavy
delicate harsh shrill distorted lo-fi sad happy calm energetic soulful dark bright sparse dense
"""
WORDS = SAID.split()
FORMS = ("This music sounds {}.", "{} music", "a song that is {}")
# What is no word for a character, and somebody asks for all the same.
MORE = {
    "scratched": (
        "a DJ scratching a record",
        "turntablism, record scratching",
        "hip hop with scratches",
    )
}
SONGS, SHORTEST = 1000, 5 * 48_000
STEPS = 101  # of each word, how near the hundredths of the thousand are
OWN = "audio_model.audio_encoder."
SMALL = 4096  # numbers: a table with fewer stays as it is


def pack(clap: Path, target: Path) -> None:
    """The half that hears. Each row of its large tables goes in whole numbers from -127 to 127,
    and how much one of them is: it says the same, to 0.2 of a hundred, in a quarter of the room."""
    kept = {}
    for name, table in weights(clap / "pytorch_model.bin").items():
        if name.endswith(("relative_position_index", "num_batches_tracked")):
            continue
        if name.startswith((OWN, "audio_projection.")):
            kept[name.removeprefix(OWN).removeprefix("audio_projection.")] = table
    head, blocks, at = dict[str, Any](), list[bytes](), 0

    def put(name: str, table: Table, kind: str) -> None:
        nonlocal at
        block = table.tobytes()
        ends = [at, at := at + len(block)]
        head[name] = {"dtype": kind, "shape": list(table.shape), "data_offsets": ends}
        blocks.append(block)

    for name, table in sorted(kept.items()):
        if table.ndim == 2 and table.size > SMALL:
            step = np.abs(table).max(1, keepdims=True) / 127
            put(name, np.round(table / step).astype(np.int8), "I8")
            put(f"{name}.step", step.astype(np.float32), "F32")
        else:
            put(name, table, "F32")
    said = json.dumps(head).encode()
    said += b" " * (-len(said) % 8)
    target.write_bytes(struct.pack("<Q", len(said)) + said + b"".join(blocks))
    print(f"{target}: {len(kept)} tables, {target.stat().st_size >> 20} MB")


def read(clap: Path) -> Table:
    """What the half that reads makes of each word, said in some ways: (words, 512)."""
    import torch
    from transformers import ClapModel, ClapProcessor

    model, reader = ClapModel.from_pretrained(clap).eval(), ClapProcessor.from_pretrained(clap)
    ways = [tuple(form.format(word) for form in FORMS) for word in WORDS] + list(MORE.values())
    out = []
    with torch.no_grad():
        for way in ways:
            asked = reader(text=list(way), return_tensors="pt", padding=True)
            said = model.get_text_features(**asked)
            said = getattr(said, "pooler_output", said).numpy()
            mean = (said / np.linalg.norm(said, axis=1, keepdims=True)).mean(0)
            out.append(mean / np.linalg.norm(mean))
    return np.array(out, np.float32)


def listen(folder: Path) -> Table:
    """(songs, 512): the first ten seconds of a thousand of them."""
    paths = sorted(p for p in folder.rglob("*") if p.suffix in {".ogg", ".mp3", ".flac", ".wav"})
    random.Random(7).shuffle(paths)

    def one(path: str) -> Table | None:
        audio = np.asarray(taped(Path(path))[:, : character.PIECE])
        return character.heard(audio)[0] if audio.shape[1] >= SHORTEST else None

    character._known()
    found = (made for _, made in aside(one, map(str, paths[:SONGS]), 8))
    return np.array([each for each in found if each is not None])


def main(clap: Path, songs: Path, target: Path) -> None:
    pack(clap, target)
    character.FILE = target
    many = listen(songs)  # first: what reads leaves threads, and among threads nobody is born
    table = read(clap)
    near = many @ table.T
    near -= near[:, : len(WORDS)].mean(1, keepdims=True)
    middle = many.mean(0)
    apart = many - middle
    apart /= np.linalg.norm(apart, axis=1, keepdims=True)
    alike = (apart @ apart.T)[np.triu_indices(len(many), 1)]
    np.savez_compressed(
        Path(character.__file__).parent / "data" / "character.npz",
        words=np.array([*WORDS, *MORE]),
        many=len(WORDS),
        table=table.astype(np.float16),
        steps=np.quantile(near, np.linspace(0, 1, STEPS), axis=0).astype(np.float32),
        middle=middle.astype(np.float32),
        alike=np.quantile(alike, np.linspace(0, 1, STEPS)).astype(np.float32),
    )
    print(f"{len(many)} songs, {len(table)} words")


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:4]))
