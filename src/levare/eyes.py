"""What a film shows: where one picture ends and another begins."""

import json
import subprocess
from functools import lru_cache
from pathlib import Path
from typing import Any, NamedTuple

import numpy as np

from levare.errors import LevareError

type Table = Any

DATA = Path(__file__).parent / "data" / "cuts.npz"
WIDE, HIGH = 48, 27  # pixels that a frame is looked at in
FAST = 30.0  # frames in a second: more of them say no more
SPANS = (1, 2, 4, 8, 16)  # frames to each side
NAMES = (  # of the signs of a cut
    *("1", "2", "4", "mix 4", "8", "mix 8", "16", "mix 16", "moved", "colours 1", "colours 4"),
    *("from black", "most around", "usual around", "one"),
)
AROUND = 8
APART = 6  # frames to each side of a cut where there is no other
STILL = 1.5  # levels from one frame to the next, of 255: less is a picture that does not move
FEW = 24  # pixels of the tiny frame: a line of small letters
SEEN = 16  # levels: darker than this is nothing at all
TITLE = 0.8  # what a title weighs, next to a cut


class Cut(NamedTuple):
    second: float
    weight: float  # from 0 to 1: how much changes there
    what: str = "cut"  # or a title, or what somebody asked for


def frames(path: Path) -> tuple[Table, float]:
    """The frames of a film, tiny and in colour, and how many there are in a second."""
    if not path.is_file():
        raise LevareError(f"there is no {path}")
    asked = "stream=avg_frame_rate,r_frame_rate:stream_disposition=attached_pic"
    probe: list[str | Path] = ["ffprobe", "-v", "error", "-select_streams", "V:0"]
    run = subprocess.run(
        [*probe, "-show_entries", asked, "-of", "json", path], stdin=subprocess.DEVNULL,
        check=False, capture_output=True, text=True,
    )  # fmt: skip
    streams = json.loads(run.stdout or "{}").get("streams", [])
    if not streams:
        raise LevareError(f"{path} has no picture in it")
    rate = max(_rate(streams[0]["avg_frame_rate"]) or _rate(streams[0]["r_frame_rate"]), 1.0)
    rate = min(rate, FAST)
    look = f"fps={rate:.6f},scale={WIDE}:{HIGH}:flags=area,format=rgb24"
    command: list[str | Path] = ["ffmpeg", "-v", "error", "-i", path, "-map", "0:V:0"]
    command += ["-vf", look, "-f", "rawvideo", "-"]
    said = subprocess.run(command, stdin=subprocess.DEVNULL, check=False, capture_output=True)
    seen = np.frombuffer(said.stdout, np.uint8)
    size = WIDE * HIGH * 3
    if len(seen) < size * 2:
        why = (said.stderr.decode(errors="replace").strip().splitlines() or ["it is empty"])[-1]
        raise LevareError(f"cannot look at {path}: {why}")
    return seen[: len(seen) // size * size].reshape(-1, size), rate


def _rate(said: str) -> float:
    over, _, under = said.partition("/")
    return float(over) / float(under or 1) if float(under or 1) else 0.0


def signs(seen: Table) -> Table:
    """For each frame, what tells that it begins something else: how far it is from those before
    it, near and far, against how much there is always moving around it, and whether what lies
    between is a mix of both, as when one picture melts into another. (frames, signs)"""
    parts = [_signs(seen, at, min(at + 4096, len(seen))) for at in range(0, len(seen), 4096)]
    moves = np.concatenate([part[0] for part in parts])
    out = np.concatenate([part[1] for part in parts])
    around = np.pad(moves, (AROUND, AROUND))
    windows = np.lib.stride_tricks.sliding_window_view(around, 2 * AROUND + 1)
    beside = np.delete(windows, AROUND, 1)
    more = np.stack([np.log(beside.max(1) + 1), np.log(np.median(beside, 1) + 1)], 1)
    return np.concatenate([out, more, np.ones((len(out), 1))], 1)


def peaks(score: Table) -> Table:
    """The frames that begin something else: more likely than not, and more than those around."""
    wide = np.pad(score, (APART, APART), constant_values=-np.inf)
    top = np.lib.stride_tricks.sliding_window_view(wide, 2 * APART + 1).max(1)
    return np.flatnonzero((score > 0) & (score == top))


def cuts(seen: Table, rate: float) -> list[Cut]:
    """Where one picture ends and another begins, at once or melting, and where something flashes in
    a picture that was quiet. And how much changes there."""
    told = signs(seen)
    sharp, usual = told[:, NAMES.index("1")], told[:, NAMES.index("usual around")]
    begins = peaks(told @ _known()).tolist()
    flash = peaks(np.where((sharp > 2) & (sharp - usual > 2), sharp, -1.0)).tolist()
    begins += [at for at in flash if all(abs(at - other) > APART for other in begins)]
    found = sorted(at for at in begins if APART <= at < len(seen) - APART)
    unlike = [
        max(float(np.exp(sharp[at])), np.abs(seen[at + 3].astype(float) - seen[at - 4]).mean())
        for at in found
    ]
    most = max(unlike, default=1.0)
    return [
        Cut(float(at / rate), round(0.4 + 0.6 * float(much / most), 2))
        for at, much in zip(found, unlike, strict=True)
    ]


def titles(seen: Table, rate: float, known: list[Cut]) -> list[Cut]:
    """What comes in with no cut and stays still, as a title does: when it is half there."""
    light = seen.reshape(len(seen), -1, 3).max(2)
    steps = np.r_[0.0, [_few(seen[i], seen[i - 1]) for i in range(1, len(seen))]]
    edges = np.flatnonzero(np.diff(np.r_[False, steps < STILL, False].astype(int)))
    marks = [round(cut.second * rate) for cut in known]
    out: list[Cut] = []
    for begin, end in edges.reshape(-1, 2).tolist():
        top = np.argsort(light[begin])[-FEW:]
        there = light[begin][top].astype(float)
        # Not further back than what was seen before, and never through a cut.
        first = max([0, begin - round(4 * rate), *(at for at in marks if at <= begin + 2)])
        if end - begin < 0.3 * rate or there.mean() < SEEN or begin - first < 4:
            continue
        gap = np.abs(light[first : begin + 1][:, top] - there).mean(1)
        absent = np.flatnonzero(gap > there.mean() / 2)
        if len(absent):
            second = float((first + absent[-1] + 1) / rate)
            if all(abs(second - other.second) > 0.5 for other in [*known, *out]):
                out.append(Cut(second, TITLE, "title"))
    return out


def _few(now: Table, then: Table) -> float:
    """How much changes where most does, however small that is."""
    gap = np.abs(now.astype(np.int16) - then).reshape(-1, 3).max(1)
    return float(np.partition(gap, -FEW)[-FEW:].mean())


@lru_cache(maxsize=1)
def _known() -> Table:
    with np.load(DATA) as kept:
        return kept["cuts"].astype(float)


def _signs(seen: Table, first: int, last: int) -> tuple[Table, Table]:
    far = max(SPANS)
    index = np.arange(first - far, last + far).clip(0, len(seen) - 1)
    some = seen[index].astype(np.float32)
    here = np.arange(far, far + last - first)
    light = some.reshape(len(some), HIGH, WIDE, 3).mean(3)
    out = []
    moves = np.abs(some[here] - some[here - 1]).mean(1)
    for span in SPANS:
        apart = np.abs(some[here + span - 1] - some[here - span]).mean(1)
        out.append(np.log(apart + 1))
        if span > 2:
            half = (some[here + span - 1] + some[here - span]) / 2
            between = np.abs((some[here] + some[here - 1]) / 2 - half).mean(1)
            out.append(np.log((between + 1) / (apart + 1)))
    # What only moved is still there, a little to one side.
    now, then = light[here], light[here - 1]
    inner = (slice(None), slice(2, -2), slice(2, -2))
    least = np.full(len(here), np.inf, np.float32)
    for down in range(-2, 3):
        for side in range(-2, 3):
            gone = np.roll(then, (down, side), (1, 2))
            least = np.minimum(least, np.abs(now[inner] - gone[inner]).mean((1, 2)))
    out.append(np.log(least + 1))
    # And its colours are the same ones.
    for span in (1, 4):
        a, b = (
            np.sort(some[at].reshape(len(here), -1, 3), 1) for at in (here + span - 1, here - span)
        )
        out.append(np.log(np.abs(a - b).mean((1, 2)) + 1))
    # A picture that comes out of the black begins with the last black frame.
    lit = light.mean((1, 2))
    before, after = lit[here - 1], lit[np.minimum(here + 8, len(lit) - 1)]
    out.append(np.exp(-before / 4) * np.log((after + 1) / (before + 1)).clip(0))
    return moves, np.stack(out, 1)
