"""Music for a film: the tempo that has its cuts fall on the beat, and the film with it on."""

import itertools
import subprocess
import tempfile
from collections import Counter
from collections.abc import Iterable, Iterator, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Any, NamedTuple

import numpy as np
import scipy
import soundfile

from levare import feel, files
from levare.dsp import Audio, middle
from levare.dynamics import limiter
from levare.engine import RATE
from levare.errors import LevareError
from levare.eyes import Cut, cuts, frames, titles
from levare.fx import db
from levare.loudness import loudness
from levare.score import Song
from levare.sheet import INK, SOFT, Sheet

type Table = Any

MOST = 0.03  # how much the tempo may leave its own: people start to notice at more
SPARE = 1.5  # seconds: a shot is looked at again after so long, while there is room
FRAME = 0.02  # seconds that a cut may miss its beat by, twice: nobody sees it
BACK = 8  # cuts in a row that may be let go
KEPT = 60  # ways to count that are followed at once
# What it costs that a cut falls there, when 1 is to let it go.
ONE, HALF, BEAT, OFF = 0.0, 0.3, 0.6, 0.85
PHRASE = 0.1  # what it saves on the first beat of four bars


class Landing(NamedTuple):
    """A tempo, and the beat that each cut falls on. None for those that are let go."""

    bpm: float
    start: float  # the second of the film where beat 0 is, less than a beat
    beats: list[float | None]
    tempo: list[tuple[float, float]]
    cost: float  # from 0, all of them on the one, to 1, none on a beat


def landing(hits: Sequence[Cut], bpm: float, meter: int = 4) -> Landing:
    """The best way to count at about that tempo: which cuts fall on which beats, with the tempo
    bent between them as little as can be. The film begins on beat 0."""
    beats = bpm / 60
    # For each cut: the beats it may be on, by how much it misses, what it costs and from where.
    when = [np.arange(0, 1 / beats, 2 * FRAME)]
    at, paid = [np.zeros(len(when[0]))], [PHRASE * when[0] * beats]
    back: list[Table] = [np.zeros((len(when[0]), 2), int)]
    seconds = [0.0, *(cut.second for cut in hits)]
    weights = np.array([0.0, *(cut.weight for cut in hits)])
    let_go = np.r_[0, np.cumsum(weights)]
    for i in range(1, len(seconds)):
        near = seconds[i] * beats
        # Off the first beat by no more than what the tempo gives, and a beat.
        some = np.arange(
            max(1, np.floor(near * (1 - MOST)) - 1), np.ceil(near * (1 + MOST)) + 1, 0.5
        )
        miss = np.array([-2, -1, 0, 1, 2]) * FRAME
        beat, moment = (grid.ravel() for grid in np.meshgrid(some, seconds[i] + miss))
        best = np.full(len(beat), np.inf)
        came = np.zeros((len(beat), 2), int)
        for j in range(max(0, i - BACK - 1), i):
            if not len(at[j]):
                continue
            with np.errstate(divide="ignore", invalid="ignore"):
                pace = (beat[:, None] - at[j]) / (moment[:, None] - when[j]) / beats - 1
            cost = np.where(np.abs(pace) <= MOST, 0.4 * (pace / MOST) ** 2, np.inf)
            cost = cost + paid[j] + let_go[i] - let_go[j + 1]
            least = np.argmin(np.nan_to_num(cost, nan=np.inf), 1)
            value = cost[np.arange(len(beat)), least]
            better = value < best
            best[better] = value[better]
            came[better] = np.stack([np.full(len(beat), j), least], 1)[better]
        place = np.select(
            [beat % meter == 0, beat % meter * 2 == meter, beat % 1 == 0], [ONE, HALF, BEAT], OFF
        )
        place = place - PHRASE * (beat % (4 * meter) == 0)
        best = best + weights[i] * (place + 0.1 * np.abs(moment - seconds[i]) / FRAME)
        keep = np.argsort(best)[:KEPT]
        keep = keep[np.isfinite(best[keep])]
        at.append(beat[keep])
        when.append(moment[keep])
        paid.append(best[keep])
        back.append(came[keep])
    ends = [
        (float(cost.min() + let_go[-1] - let_go[i + 1]), i, int(cost.argmin()))
        for i, cost in enumerate(paid) if len(cost)
    ]  # fmt: skip
    whole, i, state = min(ends)
    found: list[float | None] = [None] * len(hits)
    marks = []
    while i:
        found[i - 1] = float(at[i][state])
        marks.append((float(at[i][state]), float(when[i][state])))
        i, state = back[i][state]
    marks = [(0.0, float(when[0][state])), *marks[::-1]]
    tempo = [(a, 60 * (b - a) / (then - now)) for (a, now), (b, then) in itertools.pairwise(marks)]
    tempo.append((marks[-1][0], bpm))
    return Landing(bpm, marks[0][1], found, tempo, whole / max(float(let_go[-1]), 1e-9))


def landings(
    hits: Sequence[Cut], low: float = 70, high: float = 160, meter: int = 4
) -> list[Landing]:
    """The tempos that serve the film, the best before. None is near another."""
    paces = np.geomspace(low, high, max(1, round(np.log(high / low) / 0.01) + 1))
    ways = sorted((landing(hits, float(bpm), meter) for bpm in paces), key=lambda way: way.cost)
    out: list[Landing] = []
    for way in ways:
        if all(abs(np.log(way.bpm / other.bpm)) > 0.05 for other in out):
            out.append(way)
    return out


# To write for.


@dataclass
class Film:
    """What a film asks of its music. `beats` has the beat of each cut and title that falls on one,
    by its number: those that were found keep theirs, whichever are left out, and those that were
    added go after them. `beat` says the one of any second."""

    path: Path
    seconds: float
    rate: float
    meter: int
    cuts: dict[int, Cut]
    ways: list[Landing]
    rows: dict[str, Table]  # for each frame, how much moves, how light it is
    sound: Audio | None  # its own
    own: bool = True  # whether that one stays, over the music

    @property
    def way(self) -> Landing:
        return self.ways[0]

    @property
    def beats(self) -> dict[int, float]:
        return {n: beat for n, beat in self._landed() if beat is not None}

    def _landed(self) -> Iterator[tuple[int, float | None]]:
        return zip(self.cuts, self.way.beats, strict=True)

    def song(self, title: str, key: str = "") -> Song:
        """An empty song with the tempo of the film, that ends when it does."""
        song = Song(title, self.way.tempo[0][1], key, self.meter, tempo=self.way.tempo[1:])
        song.end = song.beat(self.seconds - self.way.start)
        return song

    def beat(self, second: float) -> float:
        """The beat that sounds at a second of the film, whole or not."""
        return self.song("").beat(second - self.way.start)

    def _place(self, second: float, beat: float | None) -> tuple[int, str]:
        """The bar, from 1, and the beat of it, with ~ when it is on none."""
        at = round(self.beat(second), 2) if beat is None else beat
        return int(at // self.meter) + 1, f"{'~' * (beat is None)}{at % self.meter + 1:.4g}"

    def __str__(self) -> str:
        way, song = self.way, self.song("")
        size, own = self.meter, "It has sound of its own." if self.sound is not None else "Silent."
        most = max(abs(pace / way.bpm - 1) for _, pace in way.tempo)
        late = f" Beat 0 is at {way.start:.2f} s." if way.start else ""
        out = [
            f"{self.path.name}, {clock(self.seconds)}, {self.rate:g} frames a second, "
            f"{_counted(self.cuts.values())}. {own}",
            f"{way.bpm:.1f} bpm, {size}/4, {song.end / size:.1f} bars, and the tempo bends "
            f"{most:.1%} at most.{late}",
            "",
            "  n  second   bar  beat   much  what",
        ]
        for number, beat in self._landed():
            cut = self.cuts[number]
            bar, place = self._place(cut.second, beat)
            much = round(cut.weight * 9)
            out.append(f"{number:3}  {cut.second:6.2f}  {bar:4}  {place:5}  {much:4}  {cut.what}")
        bars = max(1, round(song.end / size))
        rows = {name: _digits(self._by_bar(row, song, bars)) for name, row in self.rows.items()}
        if self.sound is not None:
            level = np.sqrt((middle(self.sound) ** 2)[: self.sound.shape[1] // 480 * 480]
                            .reshape(-1, 480).mean(1))  # fmt: skip
            rows["sound"] = _digits(self._by_bar(level, song, bars))
        out += ["", feel.told(song, rows)]
        for other in self.ways[1:4]:
            on = [beat for beat in other.beats if beat is not None and beat % 1 == 0]
            ones = len([beat for beat in on if beat % size == 0])
            out.append(f"or {other.bpm:.0f} bpm: {len(on)} on a beat, {ones} on the one")
        return "\n".join(out)

    def _by_bar(self, row: Table, song: Song, bars: int) -> Table:
        """The mean of each bar of something that is known all along the film."""
        edges = [self.way.start + song.seconds(bar * self.meter) for bar in range(bars + 1)]
        at = (np.array(edges) / self.seconds * len(row)).round().astype(int).clip(0, len(row) - 1)
        return np.array([row[a : max(b, a + 1)].mean() for a, b in itertools.pairwise(at)])


def _counted(some: Iterable[Cut]) -> str:
    many = Counter(cut.what for cut in some)
    names = {"cut": ("cut", "cuts"), "title": ("title", "titles"), "yours": ("of yours",) * 2}
    said = [f"{n} {names[what][n != 1]}" for what in names if (n := many[what])]
    return " and ".join([", ".join(said[:-1]), said[-1]] if said[1:] else said) or "no cuts"


def clock(seconds: float) -> str:
    return f"{int(seconds // 60)}:{seconds % 60:04.1f}"


def _digits(row: Table) -> list[int]:
    """From 0 to 9, where 9 is as much as it gets here."""
    return np.round(9 * np.sqrt(row / max(float(row.max()), 1e-9))).astype(int).tolist()


def spot(
    path: Path | str,
    bpm: float | tuple[float, float] = (70, 160),
    meter: int = 4,
    more: Sequence[float] = (),
    without: Sequence[int] = (),
    own: bool = True,
) -> Film:
    """Looks at a film and finds the tempo for it, near `bpm` or between two of them. `more` are
    seconds where something happens that it does not find, and `without` the numbers of what does
    not matter."""
    path = Path(path)
    seen, rate = frames(path)
    seconds = len(seen) / rate
    changes = cuts(seen, rate)
    changes += titles(seen, rate, changes)
    found = dict(enumerate(sorted(changes, key=lambda cut: cut.second), 1))
    if strange := [number for number in without if number not in found]:
        raise LevareError(f"there is no number {strange[0]}: {path} has {len(found)}")
    if odd := [at for at in more if not 0 < at < seconds]:
        raise LevareError(f"{path} lasts {seconds:.1f} s: there is no second {odd[0]:g}")
    added = {len(found) + n: Cut(at, 1.0, "yours") for n, at in enumerate(more, 1)}
    found = {n: cut for n, cut in found.items() if n not in without
             and all(abs(cut.second - at) > 0.1 for at in more)} | added  # fmt: skip
    found = dict(sorted(found.items(), key=lambda said: said[1].second))
    low, high = bpm if isinstance(bpm, tuple) else (bpm * 0.96, bpm * 1.04)
    if not 30 <= low <= high <= 300:
        raise LevareError(f"no music goes from {low:g} to {high:g} beats in a minute")
    moves = np.abs(np.diff(seen.astype(np.int16), axis=0)).mean(1)
    # A cut is no movement.
    calm = np.minimum(moves, scipy.ndimage.median_filter(moves, 5))
    rows = {"moves": np.r_[calm[:1], calm], "light": seen.mean(1)}
    return Film(
        path,
        seconds,
        rate,
        meter,
        found,
        landings(list(found.values()), low, high, meter),
        rows,
        _sound(path),
        own,
    )


def _sound(path: Path) -> Audio | None:
    """What it sounds like, if anything is heard in it."""
    try:
        audio = files.load(path)
    except files.ListenError:
        return None
    return audio if audio.size and np.abs(audio).max() > 0.003 else None


def nearest(film: Film, song: Song) -> dict[int, float]:
    """How many seconds there are from each cut to where something of the score begins."""
    begins = np.array([
        film.way.start + song.seconds(track.swung(note.start)) + (track.late + note.shift) / 1000
        for track in song.tracks.values() for note in track.notes
    ])  # fmt: skip
    return {n: float(np.abs(begins - cut.second).min(initial=99)) for n, cut in film.cuts.items()}


def dressed(film: Film, music: Audio, out: Path, lufs: float = -14, ceiling: float = -1) -> Path:
    """The film with the music on it, and its own sound over both, if it has any and it stays."""
    size = round(film.seconds * RATE)
    whole = np.zeros((2, size), np.float32)
    first = round(film.way.start * RATE)
    some = music[:, : size - first]
    whole[:, first : first + some.shape[1]] = some
    # What still sounds when the picture goes, goes with it.
    last = min(size, round(0.6 * RATE))
    whole[:, -last:] *= np.linspace(1, 0, last, dtype=np.float32) ** 1.5
    if film.own and film.sound is not None:
        voice = np.zeros_like(whole)
        voice[:, : min(size, film.sound.shape[1])] = film.sound[:, :size]
        voice *= db(-16 - loudness(voice)) if np.isfinite(loudness(voice)) else 1
        whole *= db(-16 - loudness(whole)) if np.isfinite(loudness(whole)) else 1
        whole = whole * _under(voice) + voice
        whole = limiter(whole * db(lufs - loudness(whole)), RATE, ceiling - 0.1)
    with tempfile.TemporaryDirectory() as folder:
        plain = Path(folder) / "sound.wav"
        command: list[str | Path] = ["ffmpeg", "-v", "error", "-y", "-i", film.path, "-i", plain]
        command += ["-map", "0:V:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac"]
        command += ["-b:a", "256k", "-movflags", "+faststart"]
        for place in (out.with_suffix(".mp4"), out.with_suffix(".mkv")):
            for _ in range(5):
                soundfile.write(plain, whole.T, RATE, subtype="PCM_24")
                run = subprocess.run(
                    [*command, place],
                    stdin=subprocess.DEVNULL,
                    check=False,
                    capture_output=True,
                    text=True,
                )
                if run.returncode or files.levels(place)["peak"] <= ceiling:
                    break
                # The codec throws up a peak here and there: only those moments are turned down.
                whole = limiter(whole, RATE, ceiling - 0.3, 20, 80, files.load(place))
            if not run.returncode:
                return place
            place.unlink(missing_ok=True)
    raise LevareError(f"cannot put sound to {film.path}: {run.stderr.strip().splitlines()[-1]}")


def _under(voice: Audio, much: float = 9) -> Audio:
    """The music leaves room for what the film says, and comes back when it is quiet."""
    hop = RATE // 100
    level = np.sqrt((middle(voice)[: voice.shape[1] // hop * hop].reshape(-1, hop) ** 2).mean(1))
    loud = (level > db(-38)).astype(float)
    # It is gone a moment before, and slow to come back.
    loud = scipy.ndimage.maximum_filter1d(loud, 41)
    gain = -much * scipy.ndimage.gaussian_filter1d(loud, 12)
    at = np.arange(voice.shape[1]) / hop
    return np.asarray(db(np.interp(at, np.arange(len(gain)) + 0.5, gain)), np.float32)


def sheet(film: Film, out: Path, most: int = 40) -> Path:
    """What the film shows after each cut, with its number, its second and its bar, and as many
    looks in between as there is room for."""
    beats = film.beats
    begins = [(cut.second, cut.weight, number) for number, cut in film.cuts.items()]
    begins = sorted(begins, key=lambda shot: -shot[1])[: most - 1]
    shown = [(0.0, 1.0, 0), *sorted(begins)]
    ends = [second for second, _, _ in shown[1:]] + [film.seconds]
    # The longest shots are looked at more times than the others.
    looks = [1] * len(shown)
    spans = [end - second for (second, _, _), end in zip(shown, ends, strict=True)]
    while sum(looks) < most:
        longest = max(range(len(shown)), key=lambda i: spans[i] / looks[i])
        if spans[longest] / looks[longest] < SPARE:
            break
        looks[longest] += 1
    shots = []
    for (second, _, number), many, span in zip(shown, looks, spans, strict=True):
        for look in range(many):
            at = second + span * look / many
            bar, beat = film._place(at, None if look else beats.get(number))
            said = f"{clock(at)}   bar {bar} beat {beat}"
            # Not from its very start, where it may still be coming in.
            shots.append(
                (at, said, SOFT)
                if look
                else (at + min(0.5, span / many / 2), f"{number or ''}   {said}".strip(), INK)
            )
    wide, high, gap = 320, 220, 12
    with ThreadPoolExecutor(6) as pool:
        stills = pool.map(lambda shot: _still(film.path, shot[0], wide, high), shots)
        across = min(4, len(shots))
        page = Sheet(across * (wide + gap) + gap, -(-len(shots) // across) * (high + 34) + gap)
        for index, ((_, said, colour), still) in enumerate(zip(shots, stills, strict=True)):
            row, column = divmod(index, across)
            top, left = gap + row * (high + 34), gap + column * (wide + gap)
            if still is not None:
                page.ink[top : top + high, left : left + wide] = still
            page.text(left, top + high + 12, said, colour)
    page.save(out)
    return out


def _still(path: Path, at: float, wide: int, high: int) -> Table | None:
    fit = f"scale={wide}:{high}:force_original_aspect_ratio=decrease"
    fit += f",pad={wide}:{high}:(ow-iw)/2:(oh-ih)/2:white,format=rgb24"
    command: list[str | Path] = ["ffmpeg", "-v", "error", "-ss", f"{at:.3f}", "-i", path]
    command += ["-map", "0:V:0", "-frames:v", "1", "-vf", fit, "-f", "rawvideo", "-"]
    seen = np.frombuffer(
        subprocess.run(command, stdin=subprocess.DEVNULL, check=False, capture_output=True).stdout,
        np.uint8,
    )
    return seen.reshape(high, wide, 3) if len(seen) == wide * high * 3 else None
