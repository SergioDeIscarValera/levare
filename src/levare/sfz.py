"""Reads SFZ files enough to say what an instrument can play: keys, switches and controls."""

import hashlib
import os
import re
from collections.abc import Iterator
from functools import lru_cache
from pathlib import Path
from typing import TypedDict

from levare.score import NAMES, pitch

HEADER = re.compile(r"<(\w+)>")
DEFINE = re.compile(r"#define\s+(\$\w+)\s+(\S+)")
INCLUDE = re.compile(r'#include\s+"([^"]+)"')
OPCODE = re.compile(r"(\w+)=(.*?)(?=\s+\w+=|\s*<\w+>|$)")
SAMPLE = re.compile(r"\bsample=(.*?)(?=\s+\w+=|\s*<\w+>|$)")
FOLDER = re.compile(r"\bdefault_path=(.*?)(?=\s+\w+=|\s*<\w+>|$)")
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


def sections(text: str) -> Iterator[tuple[str, str, int, int]]:
    """An SFZ in pieces: each header, what comes under it, and for a region the lowest and the
    highest key that play it, wherever that was said."""
    for header, body, _, low, high in owned(text):
        yield header, body, low, high


def owned(text: str) -> Iterator[tuple[str, str, dict[str, str], int, int]]:
    """The same pieces, and all that counts for each one, wherever that was said."""
    order = ["global", "master", "group", "region"]
    said: dict[str, dict[str, str]] = {}
    marks = [*HEADER.finditer(text)]
    if before := text[: marks[0].start()] if marks else text:
        yield "", before, {}, 0, 127
    for mark, after in zip(marks, [*(m.start() for m in marks[1:]), len(text)], strict=True):
        header, body = mark[1], text[mark.end() : after]
        if header not in order:
            yield header, body, {}, 0, 127
            continue
        for level in order[order.index(header) :]:
            said[level] = {}
        said[header] = {name: value.strip() for line in body.splitlines()
                        for name, value in OPCODE.findall(line)}  # fmt: skip
        own = {name: value for level in order for name, value in said.get(level, {}).items()}
        low, high = (key_of(own.get(name, own.get("key", or_)))
                     for name, or_ in (("lokey", "0"), ("hikey", "127")))  # fmt: skip
        yield header, body, own, 0 if low is None else low, 127 if high is None else high


MANY = 40  # names that somebody can read


class Facts(TypedDict):
    keys: set[int]
    switches: dict[int, str]  # the label of each keyswitch
    switched: int | None  # the one that is down until another is struck
    under: dict[int, set[int]]  # the keys that sound only with one of them
    always: set[int]  # and those that do with any
    controls: dict[int, str]  # the label of each CC
    starts: dict[int, int]  # where a CC is when nobody moves it, 0 unless it is here
    answers: set[int]  # the CCs that change something
    regions: int
    pieces: dict[int, str]  # what each key plays, where the files say that it is another thing


def key_of(value: str) -> int | None:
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
    under: dict[int, set[int]] = {}
    always: set[int] = set()
    first: int | None = None
    controls: dict[int, str] = {}
    starts: dict[int, int] = {}
    answers = set(ALWAYS)
    regions = 0
    named: dict[int, set[str]] = {}  # the files of the keys that have some of their own
    here = "global"

    def close() -> None:
        nonlocal regions, first
        if here != "region":
            return
        own: dict[str, str] = {}
        for level in order:
            own |= levels.get(level, {})
        if own.get("sample") in (None, "*silence") or own.get("trigger", "attack") == "release":
            return
        regions += 1
        low = key_of(own.get("lokey", own.get("key", "0")))
        high = key_of(own.get("hikey", own.get("key", "127")))
        last = key_of(own.get("sw_last", ""))
        first = key_of(own.get("sw_default", "")) if first is None else first
        if low is not None and high is not None and low >= 0:
            keys.update(range(low, high + 1))
            (always if last is None else under.setdefault(last, set())).update(range(low, high + 1))
            if low == high and not own["sample"].startswith("*"):
                named.setdefault(low, set()).add(re.split(r"[/\\]", own["sample"])[-1])
        if last is not None:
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
        switched=first,
        under=under,
        always=always,
        controls=controls,
        starts=starts,
        answers=answers,
        regions=regions,
        pieces=_pieces(named) if len(named) == len(keys) and not switches else {},
    )


def sounding(path: Path, switch: int | None = None) -> set[int]:
    """The keys that sound with a keyswitch down, or with the one that the file begins with."""
    said = inspect(path)
    held = said["switched"] if switch is None else switch
    return said["always"] | (said["under"].get(held, set()) if held is not None else set())


# What a file name says of the strength, of the turn, of the note or of the microphone.
TAKE = re.compile(
    r"\d+|(rr|v|vl|vel|r|m|k)\d+|(p{1,4}|m[pf]|f{1,4})\d*|[a-g][#sb]?-?\d|mid|main|close|far|room|"
    r"left|right|soft|hard|loud|quiet|wav|flac|ogg",
    re.IGNORECASE,
)


def _pieces(files: dict[int, set[str]]) -> dict[int, str]:
    """What tells the files of a key from those of the others, if they are not one instrument at
    many pitches: a tom has its rim in one key and its rolls in another."""
    words = {
        key: [w for w in dict.fromkeys(re.split(r"[\s_.\-]+", " ".join(sorted(some))))
              if w and not TAKE.fullmatch(w)]
        for key, some in files.items()
    }  # fmt: skip
    common = set.intersection(*map(set, words.values())) if words else set()
    said = {key: " ".join(w for w in some if w not in common) for key, some in words.items()}
    if all(set(some.split()) <= {"L", "R"} for some in said.values()):  # whose hand, not what
        return {}
    if any(len(some.strip("- ")) < 2 for some in said.values()):  # a letter is no name
        return {}
    return said if 1 < len(set(said.values())) <= MANY else {}


def ranges(keys: set[int]) -> str:
    """'E1-G5 (28-79)', a run at a time."""
    runs: list[list[int]] = []
    ordered = sorted(keys)
    for key in ordered:
        if runs and key == runs[-1][1] + 1:
            runs[-1][1] = key
        else:
            runs.append([key, key])

    def said(a: int, b: int) -> str:
        first, last = (f"{NAMES[key % 12]}{key // 12 - 1}" for key in (a, b))
        return f"{first} ({a})" if a == b else f"{first}-{last} ({a}-{b})"

    return ", ".join(said(*run) for run in runs)
