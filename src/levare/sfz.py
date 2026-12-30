"""Reads SFZ files enough to say what an instrument can play: keys, switches and controls."""

import hashlib
import os
import re
import time
from collections.abc import Iterator, Mapping
from functools import lru_cache
from pathlib import Path
from types import MappingProxyType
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
MASKED = re.compile(r"\b(?:note_selfmask|off_mode|off_time)=\S+")
CC = re.compile(r"\b(?!label_|set_)\w*cc(\d+)=")
STARTS = re.compile(r"\bset_(hd)?cc(\d+)=(\d*\.?\d+)")
# What a library forgot to say of a sample. Without its turn this one plays with the first, and one
# in four of the soft notes of the double bass, from G#3 up, is mute.
LOST = {"pizz_a3_pd.wav": "seq_position=4"}
GONE = 0.1  # seconds that a string rings on after somebody strikes it again
OURS = 9000  # the first group that Levare writes, past those of any library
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
    return played(made)


def played(made: Path) -> Path:
    """The same one, and `forget` lets it be. It is said beside it, for takes know a file by its
    date."""
    made.with_suffix(".played").touch()
    return made


def forget(folder: Path, days: float) -> None:
    """Lets go of what Levare wrote for instruments that nobody has played for so many days, and of
    the samples that only they had. It looks once a day."""
    looked, now = folder / ".looked", time.time()
    if not folder.is_dir() or (looked.exists() and now - looked.stat().st_mtime < 86_400):
        return
    looked.touch()
    old, said = [], ""
    for path in folder.glob("*.sfz"):
        mark = path.with_suffix(".played")
        if now - (mark if mark.exists() else path).stat().st_mtime > 86_400 * days:
            old += [path, mark]
        else:
            said += path.read_text()
    alive = set(re.findall(r"\w+(?=\.flac)", said))
    # A sample of today may be of an instrument that is not written yet.
    old += [
        path
        for path in folder.glob("*.flac")
        if path.stem not in alive and now - path.stat().st_mtime > 86_400
    ]
    for path in old:
        path.unlink(missing_ok=True)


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
    said: Mapping[str, str] = MappingProxyType({})  # all that counts for it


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
        turn, turns = (key_of(own.get(f"seq_{name}", "1")) or 1 for name in ("position", "length"))
        first, last = (
            float(own.get(name, "")) if SHARE.fullmatch(own.get(name, "")) else or_
            for name, or_ in (("lorand", 0.0), ("hirand", 1.0))
        )
        if turns == 1 and 0 < last - first < 0.9:
            turns = round(1 / (last - first))
            turn = round(first * turns) + 1
        when = (turn, turns) if turns > 1 else ()
        yield Section(header, body, low, high, soft, strong, *(when or (0, 0)), own)


def _own(said: dict[str, dict[str, str]], order: list[str]) -> dict[str, str]:
    """What holds for a region: the nearest to it, and one key is the lowest and the highest."""
    out: dict[str, str] = {}
    for level in order:
        here = said.get(level, {})
        out |= dict.fromkeys(("lokey", "hikey"), here["key"]) if "key" in here else {}
        out |= here
    return out


def _middle(own: Mapping[str, str], *names: str, or_: int) -> int:
    """What a file says under these names: the middle, where a recording melts into the next."""
    known = [value for name in names if (value := key_of(own.get(name, ""))) is not None]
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


def restruck(path: Path, folder: Path) -> Path:
    """The same instrument with one string for each key. A sampler under the pedal adds a voice for
    each blow, and seven copies of one string cancel each other and beat: here the new blow takes
    the place of the last one, as a hammer does. One that sees to it, but lets a soft blow ring
    over a strong one, is told that too."""
    text = "\n".join(placed(path)) + "\n"
    once = f"note_selfmask=off\noff_mode=time\noff_time={GONE:g}"
    if "note_polyphony" in text:
        return kept(everywhere(MASKED.sub("", text), once), folder)
    every = [*sections(text)]
    layers = _layers(every)
    if layers is None:
        return path
    out = []
    for at, one in enumerate(every):
        out.append(f"<{one.header}>{one.body}" if one.header else one.body)
        if layers.get(at):
            out.append(f"\ngroup={OURS + layers[at]}\n")
    return kept(everywhere("".join(out), f"note_polyphony=1\n{once}"), folder)


def _layers(every: list[Section]) -> dict[int, int] | None:
    """Which of the recordings that one blow plays together each region is, from 0. The new blow has
    to end the same one of the last. None when they are in groups of the library's own."""

    def hands(one: Section) -> tuple[int, int]:
        def said(name: str, or_: int) -> int:
            return _middle(one.said, name, or_=or_)

        return max(said("lovel", 0), said("xfin_lovel", 0)), min(
            said("hivel", 127), said("xfout_hivel", 127)
        )

    out: dict[int, int] = {}
    there: dict[int, list[tuple[int, int, int, int]]] = {}
    for at, one in enumerate(every):
        if one.header != "region" or one.said.get("trigger", "attack") != "attack":
            continue
        soft, strong = hands(one)
        taken = {
            layer
            for key in range(one.low, one.high + 1)
            for layer, low, high, turn in there.get(key, [])
            if low <= strong and soft <= high and (turn == one.turn or not turn or not one.turn)
        }
        out[at] = next(layer for layer in range(len(taken) + 1) if layer not in taken)
        if out[at] and one.said.get("group", "0") != "0":
            return None
        for key in range(one.low, one.high + 1):
            there.setdefault(key, []).append((out[at], soft, strong, one.turn))
    return out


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
        own = _own(levels, order)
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
