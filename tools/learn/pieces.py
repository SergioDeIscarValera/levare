"""Measures the published pieces that a style is laid beside: `levare/data/pieces.npz`.

Each one is of its author, and nothing that sounds is kept: only what `levare check --like` would
measure in the file. LIST says who they are, a row for each: file, name, author, styles, who plays,
and the files of others of its style, of which only two numbers are kept.

uv run python tools/learn/pieces.py LIST.json
"""

import json
import sys
from functools import partial
from pathlib import Path

import numpy as np

from levare import aim, character, pieces
from levare.aside import alone, tasks
from levare.files import lasts, taped
from levare.groove import groove
from levare.hear import Heard, bare, hear
from levare.loudness import moves, strikes
from levare.tape import keep_the_room

FORM = ("loud", "busy", "wide", "drums", "bass", "rest")  # rows of a digit for each bar
SURE = 0.45  # of where the bars begin: a form cut in the wrong place teaches what is not there


def _other(path: Path) -> tuple[str, float, float]:
    audio = taped(path)
    return path.stem, round(moves(audio), 1), round(strikes(audio), 1)


def form(heard: Heard) -> str:
    """Who comes in and who goes away, or nothing if its bars are a guess."""
    if heard.sure < SURE:
        return ""
    return f"of {heard.meter} at {heard.bpm:.0f} bpm, 9 the most\n{heard.strip(*FORM)}"


def main() -> None:
    keep_the_room()
    told, facts, like = [], [], []
    for one in json.loads(Path(sys.argv[1]).read_text()):
        path = Path(one["file"])
        whole = taped(path)
        without = bare(path, whole, say=lambda _: None)
        beat = alone(partial(groove, without, wide=whole))
        near, found = tasks([character.listening(without), beat])
        if found is None:
            raise SystemExit(f"{path} is too short to come back")
        facts.append(pieces.row(aim.of_file(path), found))
        like.append(np.round(near / np.abs(near).max() * 127).astype(np.int8))
        told.append(
            {name: one[name] for name in ("name", "by", "styles", "who", "judged")}
            | {
                "lasts": round(lasts(path), 1),
                "others": [_other(Path(o)) for o in one["others"]],
                "form": form(hear(path, say=lambda _: None)),
            }
        )
        print(f"{one['name']}: {found.bpm:.0f} bpm, {character.most(near)}", flush=True)
    table = np.full((len(facts), max(map(len, facts))), np.nan, np.float32)
    for at, each in enumerate(facts):
        table[at, : len(each)] = each
    np.savez_compressed(
        pieces.DATA, told=json.dumps(told, ensure_ascii=False), facts=table, like=np.array(like)
    )
    print(f"{pieces.DATA}: {pieces.DATA.stat().st_size} bytes")


if __name__ == "__main__":
    main()
