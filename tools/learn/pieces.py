"""Measures the published pieces that a style is laid beside: `levare/data/pieces.npz`.

Each one is of its author, and nothing that sounds is kept: only what `levare check --like` would
measure in the file. LIST says who they are, a row for each: file, name, author, styles, who plays,
and the files of others of its style, of which only two numbers are kept.

uv run python tools/learn/pieces.py LIST.json [--new]

A piece takes a minute. With `--new`, one that was measured before keeps its numbers, and only what
LIST says of it changes: not after a change in how anything is measured.
"""

import json
import sys
from functools import partial
from pathlib import Path
from typing import Any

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


def known() -> dict[str, tuple[Any, Any, Any]]:
    """What is there of each piece, by its name: what is told, its facts and its character."""
    with np.load(pieces.DATA) as kept:
        told, facts, like = json.loads(str(kept["told"])), kept["facts"], kept["like"]
    # The rows are as long as the longest one, and the rest of each is no number.
    full = [row[: len(row) - int(np.isnan(row[::-1]).cumprod().sum())] for row in facts]
    return {one["name"]: (one, *rest) for one, *rest in zip(told, full, like, strict=True)}


def main() -> None:
    keep_the_room()
    told, facts, like = [], [], []
    before = known() if "--new" in sys.argv else {}
    for one in json.loads(Path(sys.argv[1]).read_text()):
        path = Path(one["file"])
        said = {name: one[name] for name in ("name", "by", "styles", "who", "judged")}
        if one["name"] in before:
            was, row, near = before[one["name"]]
            if [name for name, *_ in was["others"]] != [Path(o).stem for o in one["others"]]:
                was["others"] = [_other(Path(o)) for o in one["others"]]
            told.append(was | said)
            facts.append(row)
            like.append(near)
            continue
        whole = taped(path)
        without = bare(path, whole, say=lambda _: None)
        beat = alone(partial(groove, without, wide=whole))
        near, found = tasks([character.listening(without), beat])
        if found is None:
            raise SystemExit(f"{path} is too short to come back")
        facts.append(pieces.row(aim.of_file(path), found))
        like.append(np.round(near / np.abs(near).max() * 127).astype(np.int8))
        told.append(
            said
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
