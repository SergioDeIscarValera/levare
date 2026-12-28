"""Reads SFZ files enough to say what an instrument can play: keys, switches and controls."""

import hashlib
import os
import re
from collections.abc import Iterator
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple, TypedDict

from levare.score import NAMES, pitch

HEADER = re.compile(r"<(\w+)>")
DEFINE = re.compile(r"#define\s+(\$\w+)\s+(\S+)")
INCLUDE = re.compile(r'#include\s+"([^"]+)"')
OPCODE = re.compile(r"(\w+)=(.*?)(?=\s+\w+=|\s*<\w+>|$)")
SAMPLE = re.compile(r"\bsample=(.*?)(?=\s+\w+=|\s*<\w+>|$)")
FOLDER = re.compile(r"\bdefault_path=(.*?)(?=\s+\w+=|\s*<\w+>|$)")
SHARE = re.compile(r"\d*\.?\d+")
RELEASE = re.compile(r"\b(?:ampeg_release=\S+|loop_?mode=one_shot\b)")
CC = re.compile(r"\b(?!label_|set_)\w*cc(\d+)=")
STARTS = re.compile(r"\bset_(hd)?cc(\d+)=(\d*\.?\d+)")
# What a library forgot to say of a sample. Without its turn this one plays with the first, and one
# in four of the soft notes of the double bass, from G#3 up, is mute.
LOST = {"pizz_a3_pd.wav": "seq_position=4"}
ALWAYS = {7, 10, 64, 66}  # level, place and pedals, which the sampler answers for every instrument


def _lines(path: Path, root: Path, defines: dict[str, str], depth: int = 0) -> Iterator[str]:
    if depth > 12 or not path.is_file():
        return
    text = re.sub(r"/\*.*?\*/", "", path.read_text(errors="replace"), flags=re.DOTALL)
    for line in text.splitlines():
        line = line.split("//", 1)[0].strip()
        while "#define" in line and (found := DEFINE.search(line)):
            defines[found[1]] = found[2]
            line = line[: found.start()] + line[found.end() :]
        if "$" in line:
            for name in sorted(defines, key=len, reverse=True):
                line = line.replace(name, defines[name])
        if "#include" not in line:
            if line:
                yield line
            continue
        for index, part in enumerate(INCLUDE.split(line)):
            if index % 2:
                yield from _lines(root / part.replace("\\", "/"), root, defines, depth + 1)
            elif part.strip():
                yield part.strip()


def plays(path: Path) -> bool:
    """Whether it finds its first sample. Some files are a part of others, and alone are silent."""
    folder = ""
    for line in _lines(path, path.parent, {}):
        for name, value in OPCODE.findall(line):
            if name == "default_path":
                folder = value.strip()
            elif name == "sample" and value.strip() != "*silence":
                file = path.parent / (folder + value.strip()).replace("\\", "/")
                return value.startswith("*") or file.is_file()  # *sine, that the sampler makes
    return False


def resolved(path: Path) -> list[str]:
    """The lines of an SFZ with what it includes and what it defines in their place."""
    return list(_lines(path, path.parent, {}))


def placed(path: Path) -> list[str]:
    """The same lines, with each sample by its whole path: they can be kept anywhere."""
    folder, out = "", []
    for line in resolved(path):
        if found := FOLDER.search(line):
            folder = found[1].strip()

        def whole(said: re.Match[str], folder: str = folder) -> str:
            name = said[1].strip()
            if name.startswith(("*", "/")):
                return said[0]
            place = (path.parent / (folder + name).replace("\\", "/")).resolve()
            return " ".join(filter(None, [f"sample={place}", LOST.get(place.name)]))

        out.append(SAMPLE.sub(whole, FOLDER.sub("", line)))
    return out


def everywhere(text: str, ours: str) -> str:
    """An SFZ where all of it is under some opcodes, wherever nothing nearer says another thing."""
    text = text.replace("<global>", f"<global>\n{ours}\n")
    first = next(
        (m for m in HEADER.finditer(text) if m[1] in ("global", "master", "group", "region")), None
    )
    if first and first[1] != "global":
        text = f"{text[: first.start()]}<global>\n{ours}\n{text[first.start() :]}"
    return text


def kept(text: str, folder: Path) -> Path:
    """An SFZ that Levare wrote, made once: its name is what it says."""
    made = folder.resolve() / f"{hashlib.sha256(text.encode()).hexdigest()[:24]}.sfz"
    if not made.is_file():
        folder.mkdir(parents=True, exist_ok=True)
        fresh = made.with_suffix(f".{os.getpid()}")
        fresh.write_text(text)
        fresh.replace(made)
    return made


def damped(path: Path, seconds: float, folder: Path) -> Path:
    """The same instrument with a hand on it: a note that is let go is gone in so long, whatever
    its file says, and also where it says that nothing stops it."""
    text = RELEASE.sub("", "\n".join(placed(path)))
    return kept(everywhere(text + "\n", f"ampeg_release={seconds:g}"), folder)


class Section(NamedTuple):
    """A piece of an SFZ: a header, what comes under it, and who plays it: the lowest and the
    highest key, the softest and the strongest hand, and in which turn of how many if it is one of
    several recordings, wherever that was said."""

    header: str
    body: str
    low: int = 0
    high: int = 127
    soft: int = 0
    strong: int = 127
    turn: int = 0
    turns: int = 0


def sections(text: str) -> Iterator[Section]:
    order = ["global", "master", "group", "region"]
    said: dict[str, dict[str, str]] = {}
    marks = [*HEADER.finditer(text)]
    if before := text[: marks[0].start()] if marks else text:
        yield Section("", before)
    for mark, after in zip(marks, [*(m.start() for m in marks[1:]), len(text)], strict=True):
        header, body = mark[1], text[mark.end() : after]
        if header not in order:
            yield Section(header, body)
            continue
        for level in order[order.index(header) :]:
            said[level] = {}
        said[header] = {name: value.strip() for line in body.splitlines()
                        for name, value in OPCODE.findall(line)}  # fmt: skip
        own = _own(said, order)
        low, high = _middle(own, "lokey", or_=0), _middle(own, "hikey", or_=127)
        soft = max(_middle(own, "lovel", or_=0), _middle(own, "xfin_lovel", "xfin_hivel", or_=0))
        strong = min(
            _middle(own, "hivel", or_=127), _middle(own, "xfout_lovel", "xfout_hivel", or_=127)
        )
        turn, turns = (_key(own.get(f"seq_{name}", "1")) or 1 for name in ("position", "length"))
        first, last = (
            float(own.get(name, "")) if SHARE.fullmatch(own.get(name, "")) else or_
            for name, or_ in (("lorand", 0.0), ("hirand", 1.0))
        )
        if turns == 1 and 0 < last - first < 0.9:
            turns = round(1 / (last - first))
            turn = round(first * turns) + 1
        when = (turn, turns) if turns > 1 else ()
        yield Section(header, body, low, high, soft, strong, *when)


def _own(said: dict[str, dict[str, str]], order: list[str]) -> dict[str, str]:
    """What holds for a region: the nearest to it, and one key is the lowest and the highest."""
    out: dict[str, str] = {}
    for level in order:
        here = said.get(level, {})
        out |= dict.fromkeys(("lokey", "hikey"), here["key"]) if "key" in here else {}
        out |= here
    return out


def _middle(own: dict[str, str], *names: str, or_: int) -> int:
    """What a file says under these names: the middle, where a recording melts into the next."""
    known = [value for name in names if (value := _key(own.get(name, ""))) is not None]
    return sum(known) // len(known) if known else or_


def in_turns(text: str) -> str:
    """An SFZ that takes turns between its recordings wherever it drew lots: each comes when it is
    known, and none twice in a row."""
    out = []
    for one in sections(text):
        out.append(f"<{one.header}>{one.body}" if one.header else one.body)
        if one.header == "region" and one.turns and "rand=" in text:
            out.append(f"\nlorand=0 hirand=1 seq_length={one.turns} seq_position={one.turn}\n")
    return "".join(out)


class Facts(TypedDict):
    keys: set[int]
    switches: dict[int, str]  # the label of each keyswitch
    controls: dict[int, str]  # the label of each CC
    starts: dict[int, int]  # where a CC is when nobody moves it, 0 unless it is here
    answers: set[int]  # the CCs that change something
    regions: int


def _key(value: str) -> int | None:
    try:
        return int(value)
    except ValueError:
        try:
            return pitch(value.strip())
        except ValueError:
            return None


@lru_cache(maxsize=64)
def inspect(path: Path) -> Facts:
    levels: dict[str, dict[str, str]] = {}
    order = ["global", "master", "group", "region"]
    keys: set[int] = set()
    switches: dict[int, str] = {}
    controls: dict[int, str] = {}
    starts: dict[int, int] = {}
    answers = set(ALWAYS)
    regions = 0
    here = "global"

    def close() -> None:
        nonlocal regions
        if here != "region":
            return
        own = _own(levels, order)
        if own.get("sample") in (None, "*silence") or own.get("trigger", "attack") == "release":
            return
        regions += 1
        low = _key(own.get("lokey", "0"))
        high = _key(own.get("hikey", "127"))
        if low is not None and high is not None and low >= 0:
            keys.update(range(low, high + 1))
        if (last := _key(own.get("sw_last", ""))) is not None:
            switches.setdefault(last, own.get("sw_label", ""))

    for line in _lines(path, path.parent, {}):
        at = 0
        if "cc" in line:
            answers.update(map(int, CC.findall(line)))
            for fine, cc, value in STARTS.findall(line):
                starts[int(cc)] = round(float(value) * (127 if fine else 1))
        for part in [*(HEADER.finditer(line) if "<" in line else ()), None]:
            chunk = line[at : part.start() if part else len(line)]
            for name, value in OPCODE.findall(chunk):
                levels.setdefault(here, {})[name] = value.strip()
                if name.startswith("label_cc") and name[8:].isdecimal():
                    controls[int(name[8:])] = value.strip()
            if part:
                close()
                here = part[1]
                for level in order[order.index(here) :] if here in order else [here]:
                    levels[level] = {}
                at = part.end()
    close()
    return Facts(
        keys=keys,
        switches=switches,
        controls=controls,
        starts=starts,
        answers=answers,
        regions=regions,
    )


def ranges(keys: set[int]) -> str:
    """'E1-G5 (28-79)', a run at a time."""
    runs: list[list[int]] = []
    ordered = sorted(keys)
    for key in ordered:
        if runs and key == runs[-1][1] + 1:
            runs[-1][1] = key
        else:
            runs.append([key, key])
    return ", ".join(
        f"{NAMES[a % 12]}{a // 12 - 1}-{NAMES[b % 12]}{b // 12 - 1} ({a}-{b})" for a, b in runs
    )
