"""How a mix was left, so that a change in the piece moves only what it changes.

With `heard` and `arc`, where each fader stands comes from what the whole band sounds like, and so
does the master. A cello in place of a horn moved all of them a little: the strings came up, the
introduction with them, and whoever had asked for a cello and nothing else got another mix. A run
leaves its faders beside the piece, and the next one may hold them: what plays as it did stays
where it was, to the sample, and only what is new looks for its place among the rest."""

import itertools
import json
from collections.abc import Mapping, Sequence
from contextlib import suppress
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any

import numpy as np

from levare import files
from levare.again import UntoldError, told
from levare.balance import Balance, Wish
from levare.dsp import Audio
from levare.engine import RATE
from levare.loudness import loudness
from levare.score import Song
from levare.tape import between

if TYPE_CHECKING:
    from levare.mix import Channel, Desk, Master

NOTE = "mix.json"  # beside the piece
SAME = 0.001  # of how loud a bar is, that it may be off and still be the same: -60 dB


@dataclass
class Fader:
    """Where a channel stood."""

    kind: str  # what plays and through what
    loud: float  # LUFS, out of its effects
    wish: Wish | None = None
    level: float = 0.0
    rides: list[float] = field(default_factory=list)  # by section


@dataclass
class Press:
    """What a master came to."""

    kind: str = ""
    tone: list[Any] = field(default_factory=list)
    peak: float = 1.0
    gain: float = 0.0


@dataclass
class Left:
    sections: list[str]
    channels: dict[str, Fader] = field(default_factory=dict)
    returns: dict[str, tuple[str, float]] = field(default_factory=dict)  # what it is, its level
    blows: dict[str, float] = field(default_factory=dict)  # of who pushes others down
    arc: list[tuple[float, float]] = field(default_factory=list)  # as it was asked
    moves: list[tuple[float, float]] = field(default_factory=list)  # as it came to be
    rounds: list[list[float]] = field(default_factory=list)  # what the master took back
    press: Press = field(default_factory=Press)

    def write(self, folder: Path) -> None:
        (folder / NOTE).write_text(json.dumps(asdict(self), indent=1) + "\n")

    def balance(self, new: Balance, wishes: Mapping[str, Wish]) -> Balance:
        """The faders as they were, and who is new, or wants another digit, where it is to stand
        among them: as far over them as it would be with nobody held."""
        stay = [name for name in new.levels if self.stays(name, wishes[name])]
        if not stay:
            return new
        many = len(self.sections) or 1
        before = np.array([self._all(name, many) for name in stay])
        now = np.array([_all(new.levels[name], new.rides[name]) for name in stay])
        moved = np.array([new.rides[name] for name in stay]) != 0
        # A part that rests in a section says nothing there, but where all of them do.
        apart, counts = (before - now), np.where(moved.any(0), moved, True)
        shift = (apart * counts).sum(0) / counts.sum(0)
        levels, rides = dict(new.levels), dict(new.rides)
        for name in new.levels:
            at = np.array(_all(new.levels[name], new.rides[name])) + shift
            if name not in stay:
                levels[name] = float(at.mean())
                rides[name] = (at - levels[name]).tolist()
                continue
            was = self.channels[name]
            levels[name] = was.level
            # Where it rested and now plays, it has no place yet.
            rides[name] = [
                float(there - was.level) if not old and ride else old
                for there, old, ride in zip(at, was.rides, new.rides[name], strict=True)
            ]
        return Balance(levels, rides, new.over, new.front)

    def _all(self, name: str, many: int) -> list[float]:
        was = self.channels[name]
        return _all(was.level, was.rides or [0.0] * many)

    def stays(self, name: str, wish: Wish | None) -> bool:
        return name in self.channels and self.channels[name].wish == wish

    def told(self, song: Song, desk: "Desk") -> str:
        """Who is held and who is not, in a line."""
        kinds = {name: of_channel(song, name, one) for name, one in desk.channels.items()}
        new = [name for name in kinds if name not in self.channels]
        gone = [name for name in self.channels if name not in kinds]
        both = [name for name in kinds if name in self.channels]
        other = [
            name
            for name in both
            if kinds[name] != self.channels[name].kind
            or not self.stays(name, desk.channels[name].heard)
        ]
        some = {"new": new, "gone": gone, "other sound or digit": other}
        said = "; ".join(f"{what}: {', '.join(names)}" for what, names in some.items() if names)
        held = len(kinds) - len(new) - len(other)
        return f"{held} parts stand where they were" + (f"; {said}" if said else "")


def _all(level: float, rides: Sequence[float]) -> list[float]:
    return [level + ride for ride in rides]


def read(folder: Path) -> Left | None:
    """What the last run left there, if it left it."""
    with suppress(OSError, ValueError, KeyError, TypeError):
        said = json.loads((folder / NOTE).read_text())
        said["channels"] = {name: Fader(**one) for name, one in said["channels"].items()}
        for pairs in ("arc", "moves"):
            said[pairs] = [(first, last) for first, last in said[pairs]]
        said["returns"] = {name: (kind, level) for name, (kind, level) in said["returns"].items()}
        said["press"] = Press(**said["press"])
        return Left(**said)
    return None


def _kind(*what: Any) -> str:
    try:
        return told(what).hex()[:16]
    except UntoldError:  # an effect of theirs that nobody can tell by what it is: by its name
        return repr([getattr(one, "__qualname__", type(one).__name__) for one in what])


def of_channel(song: Song, name: str, channel: "Channel") -> str:
    """What plays in a channel and through what, whatever it plays and wherever its fader is."""
    plays = song.tracks[name].instrument if name in song.tracks else None
    return f"{plays!r} {channel.pan:g} {_kind(*channel.fx)}"


def of_chain(chain: Sequence[Any]) -> str:
    return _kind(*chain)


def of_master(how: "Master") -> str:
    return repr((how.lufs, how.ceiling, how.genre, how.match, how.drive, how.like, _kind(*how.fx)))


def changed(song: Song, old: Path, new: Audio) -> str:
    """Which bars of the piece are not as they were in the file that it had, and how much louder
    or quieter they came out."""
    if not old.is_file():
        return ""
    last = max(1, int(np.ceil(song.end / song.beats_per_bar)))
    edges = [song.seconds(song.bar(bar)) for bar in range(1, last + 2)]
    runs: list[list[int]] = []
    for bar, (a, b) in enumerate(itertools.pairwise(edges), 1):
        was, now = files.stretch(old, a, b - a), _part(new, a, b)
        if np.sqrt(np.mean((now - was) ** 2)) <= SAME * np.sqrt(np.mean(was**2)) + 1e-5:
            continue
        if runs and runs[-1][1] == bar - 1:
            runs[-1][1] = bar
        else:
            runs.append([bar, bar])
    if not runs:
        return "All of it sounds as it did"
    said = []
    for first, final in runs:
        a, b = edges[first - 1], edges[final]
        by = loudness(_part(new, a, b)) - loudness(files.stretch(old, a, b - a))
        name = f"{first}" if first == final else f"{first}-{final}"
        said.append(f"{name} ({by:+.1f} LU)" if np.isfinite(by) else name)
    left = last - sum(final - first + 1 for first, final in runs)
    return f"Bars {', '.join(said)} changed, and {left} of {last} are as they were"


def _part(audio: Audio, a: float, b: float) -> Audio:
    """Those seconds of it, and silence where it has ended."""
    out = np.zeros((2, round((b - a) * RATE)), np.float32)
    some = between(audio, round(a * RATE), min(round(a * RATE) + out.shape[1], audio.shape[1]))
    out[:, : some.shape[1]] = some
    return out
