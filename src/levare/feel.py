"""What a piece does to whoever listens, bar by bar, as rows of digits: 0 nothing, 9 as much as
music does. Rows of digits because who reads them reads text, and can write one back: a row is what
`laws.Height` and `laws.Tension` take.

- away: how far the harmony is from home, on the spiral of fifths that Elaine Chew drew;
- rough: how much the notes beat against each other in the ear, by Plomp and Levelt, with the
  overtones and in their octave, so that a third is sweet up there and mud down here;
- new: the surprise of the lead, in bits, by what people play and by what this lead has played;
- high: where the lead is in its own range;
- busy: how many times something begins;
- loud: from the master, or from the notes and the levels of the desk when there is none yet;
- tension: all of it together, since that is how it is felt.
"""

from collections import Counter
from collections.abc import Sequence
from functools import lru_cache
from itertools import pairwise
from typing import Any

import numpy as np

from levare import balance, taste
from levare.dsp import Audio
from levare.engine import pitched
from levare.mix import Channel, Desk
from levare.score import Note, Song, spelled
from levare.taste import Key

type Table = Any

DRUMS = ("kick", "snare", "hats", "toms", "cymbals", "perc")
# Krumhansl and Kessler asked people how well each note fits after a scale.
FITS = np.array(
    [
        [6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88],
        [6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17],
    ]
)
RISE = np.sqrt(2 / 15)  # of the spiral with each fifth: it makes thirds and fifths near


def strips(
    song: Song,
    lead: str | Sequence[str] = (),
    master: Audio | None = None,
    desk: Desk | None = None,
) -> dict[str, list[int]]:
    """A digit for each bar, in each way of listening. The lead may go from one track to another:
    where two of them play it is the higher one."""
    size, bars = song.beats_per_bar, max(1, round(song.end / song.beats_per_bar))
    tonal = [
        n for name, t in song.tracks.items() if not _drum(name) and pitched(t) for n in t.sounding
    ]
    every = [n for t in song.tracks.values() for n in t.notes]
    inside = home(song.key, tonal)
    loud = _loud(song, bars, master) if master is not None else _planned(song, desk, bars)
    rows = {
        "away": _away(tonal, inside, size, bars),
        "rough": _rough(tonal, size, bars),
        "busy": _busy(every, size, bars),
        "loud": loud,
    }
    if tune := _tune([n for name in leads(lead) for n in song.tracks[name].sounding]):
        rows["high"] = _high(tune, size, bars)
        rows["new"] = _new(tune, inside, size, bars)
    # What one does alone is felt less than what all do at once.
    parts = np.array([rows[name] for name in rows])
    rows["tension"] = np.clip(parts.mean(0) * 1.3 - 0.5, 0, 9)
    order = ("tension", "away", "rough", "new", "high", "busy", "loud")
    return {name: [round(float(x)) for x in rows[name]] for name in order if name in rows}


def leads(lead: str | Sequence[str]) -> Sequence[str]:
    return ([lead] if lead else []) if isinstance(lead, str) else lead


def told(song: Song, rows: dict[str, list[int]]) -> str:
    """The rows with the sections over them, four bars to a word."""
    marks = {round(beat / song.beats_per_bar): name for name, beat in song.sections} or {0: ""}
    starts = sorted(marks)
    bars = len(next(iter(rows.values())))
    out = []
    head, sizes = [], []
    for start, end in zip(starts, [*starts[1:], bars], strict=True):
        words = -(-(end - start) // 4)
        room = max(end - start + words - 1, 1)
        said = f"{marks[start]} {start + 1}"
        sizes.append((start, end, max(room, len(said))))
        head.append(f"{said:<{sizes[-1][2]}}")
    out.append(f"{'':8}" + "  ".join(head))
    for name, digits in rows.items():
        parts = []
        for start, end, room in sizes:
            marks_ = ["-" if digit < 0 else str(digit) for digit in digits]
            fours = ["".join(marks_[a : min(a + 4, end)]) for a in range(start, end, 4)]
            parts.append(f"{' '.join(fours):<{room}}")
        out.append(f"{name:8}" + "  ".join(parts))
    return "\n".join(line.rstrip() for line in out)


def home(said: str, notes: list[Note]) -> Key:
    """The key as the song says it, or as it sounds."""
    try:
        return taste.key(said)
    except ValueError:
        if not notes:
            return taste.key("C major")
        heard = np.zeros(12)
        for note in notes:
            heard[note.pitch % 12] += note.length
        fit = [
            (np.corrcoef(heard, np.roll(FITS[minor], tonic))[0, 1], tonic, minor)
            for tonic in range(12)
            for minor in range(2)
        ]
        _, tonic, minor = max(fit)
        return taste.key(f"{spelled(tonic, minor)} {('major', 'minor')[minor]}")


def _drum(name: str) -> bool:
    return any(word in name for word in DRUMS)


def _digit(value: Any, low: float, high: float) -> Table:
    return np.clip((np.asarray(value, float) - low) / (high - low) * 9, 0, 9)


def _slices(notes: list[Note], size: float, bars: int) -> list[list[tuple[Note, float]]]:
    """The notes that sound in each bar and for how many beats of it."""
    out: list[list[tuple[Note, float]]] = [[] for _ in range(bars)]
    for note in notes:
        end = note.start + note.length
        for bar in range(max(0, int(note.start // size)), min(bars, int(np.ceil(end / size)))):
            long = min(end, (bar + 1) * size) - max(note.start, bar * size)
            if long > 0.01:
                out[bar].append((note, long))
    return out


# Away from home.


def _point(fifths: Any) -> Table:
    """A note on the spiral: a quarter of a turn and a little higher with each fifth."""
    fifths = np.asarray(fifths, float)
    turn = fifths * np.pi / 2
    return np.stack([np.sin(turn), np.cos(turn), fifths * RISE], -1)


@lru_cache(maxsize=32)
def _spiral(inside: Key) -> tuple[Table, Table]:
    """Where the twelve notes are for who is in this key, and where its home is."""
    # The tonic is 0. The fifths nearest to it, a few more to the bright side: a sharp fourth and
    # not a flat fifth, but a flat second and not a sharp first.
    fifths = np.array([(step * 7 + 5) % 12 - 5 for step in range(12)])
    points = np.roll(_point(fifths), inside.tonic, axis=0)

    def chord(root: int, minor: bool) -> Table:
        third = -3 if minor else 4
        weights = np.array([0.536, 0.274, 0.19])
        return weights @ _point(np.array([root, root + 1, root + third]))

    minor = bool(inside.minor)
    center = np.array([0.536, 0.274, 0.19]) @ np.stack(
        [chord(0, minor), chord(1, False), chord(-1, minor)]
    )
    return points, center


def _away(notes: list[Note], inside: Key, size: float, bars: int) -> Table:
    points, center = _spiral(inside)
    out = np.zeros(bars)
    for bar, heard in enumerate(_slices(notes, size, bars)):
        if heard:
            weights = np.array([long for _, long in heard])
            far = np.linalg.norm(points[[note.pitch % 12 for note, _ in heard]] - center, axis=1)
            out[bar] = weights @ far / weights.sum()
    return _digit(out, 0.95, 2.2)


# Rough to the ear.


@lru_cache(maxsize=1)
def _beating() -> Table:
    """How much each of 128 keys rubs against each other, with six overtones for each."""
    keys = np.arange(128)
    partials = np.arange(1, 7)
    hertz = 440 * 2 ** ((keys - 69) / 12)[:, None] * partials
    height = 0.88 ** (partials - 1) / partials**0.5
    out = np.zeros((128, 128))
    for i in range(6):
        for j in range(6):
            a, b = hertz[:, i][:, None], hertz[:, j][None]
            near = 0.24 / (0.0207 * np.minimum(a, b) + 18.96)
            gap = near * abs(a - b)
            out += np.minimum(height[i], height[j]) * (np.exp(-3.51 * gap) - np.exp(-5.75 * gap))
    return out


def _rough(notes: list[Note], size: float, bars: int) -> Table:
    beating, out = _beating(), np.zeros(bars)
    for bar, heard in enumerate(_slices(notes, size, bars)):
        weight = np.zeros(128)
        # Four looks at each bar are enough to know what sounds with what.
        rubs = []
        for look in np.arange(0.05, size, size / 4):
            weight[:] = 0
            at = bar * size + look
            for note, _ in heard:
                if note.start <= at < note.start + note.length:
                    weight[note.pitch] = max(weight[note.pitch], note.velocity / 100)
            if (weight > 0).sum() > 1:
                own = np.diag(beating) * weight**2
                rubs.append((weight @ beating @ weight - own.sum()) / (weight**2).sum() / 2)
        out[bar] = np.mean(rubs) if rubs else 0
    return _digit(out, 0, 0.9)


# The lead.


def _tune(notes: list[Note]) -> list[Note]:
    """One note at a time, the highest."""
    out: list[Note] = []
    for note in sorted(notes, key=lambda n: (n.start, -n.pitch)):
        if not out or note.start > out[-1].start + 0.02:
            out.append(note)
    return out


def _high(tune: list[Note], size: float, bars: int) -> Table:
    pitches = [n.pitch for n in tune]
    low, high = min(pitches), max(max(pitches), min(pitches) + 7)
    return _by_bar(tune, [9 * (p - low) / (high - low) for p in pitches], size, bars)


def _new(tune: list[Note], inside: Key, size: float, bars: int) -> Table:
    """Bits by what people play, less what this same lead has taught already."""
    model = taste.weights("pop")
    heard: Counter[tuple[int, ...]] = Counter()
    bits = []
    moves = [0, *(b.pitch - a.pitch for a, b in pairwise(tune))]
    for i, note in enumerate(tune):
        window = np.arange(-18, 19)
        score = model["degree"][inside.minor, (note.pitch + window - inside.tonic) % 12]
        if i:
            step = np.clip(note.pitch + window - tune[i - 1].pitch, -13, 13) + 13
            score = score + model["interval"][step]
        usual = np.exp(score[18]) / np.exp(score).sum()
        known, twice = tuple(moves[max(0, i - 3) : i]), tuple(moves[max(0, i - 3) : i + 1])
        seen = heard[known]
        taught = heard[twice] / seen if seen else 0
        trust = seen / (seen + 1)
        bits.append(-np.log2((1 - trust) * usual + trust * taught + 1e-6))
        heard[known] += 1
        heard[twice] += 1
    return _digit(_by_bar(tune, bits, size, bars), 0, 7)


def _by_bar(tune: list[Note], values: list[float], size: float, bars: int) -> Table:
    out: list[list[float]] = [[] for _ in range(bars)]
    for note, value in zip(tune, values, strict=True):
        bar = int(note.start // size)
        if 0 <= bar < bars:
            out[bar].append(float(value))
    return np.array([np.mean(row) if row else 0.0 for row in out])


# How much, and how loud.


def _busy(notes: list[Note], size: float, bars: int) -> Table:
    out = np.zeros(bars)
    for bar in range(bars):
        moments = {round(n.start * 8) for n in notes if bar * size <= n.start < (bar + 1) * size}
        played = sum(bar * size <= n.start < (bar + 1) * size for n in notes)
        out[bar] = (len(moments) + played**0.5) / size
    return _digit(out, 0, 9)


def _planned(song: Song, desk: Desk | None, bars: int) -> Table:
    """How loud each bar should come out: each part at its level while it plays, louder where it is
    struck harder or has more notes, and under the dynamic of its section."""
    size = song.beats_per_bar
    parts = [np.full(bars, 1e-9)]
    for name, track in song.tracks.items():
        part = np.array(
            [
                sum((n.velocity / 127) ** 3 * min(long, 1) for n, long in heard)
                for heard in _slices(track.notes, size, bars)
            ]
        )
        if part.any():
            level = _level(desk.channels[name]) if desk else -10
            parts.append(10 ** (level / 10) * part / part[part > 0].mean())
    planned = 10 * np.log10(np.sum(parts, axis=0))
    if desk and song.sections:
        ends = [start for _, start in song.sections[1:]] + [song.end]
        for (name, start), end in zip(song.sections, ends, strict=True):
            a, b = round(start / size), round(end / size)
            scene = desk.arc.get(name, desk.scenes.get(name, 0.0))
            planned[a:b] += np.linspace(*scene, b - a) if isinstance(scene, tuple) else scene
            if desk.arc and b > a:
                planned[a:b] -= 10 * np.log10(np.mean(10 ** (planned[a:b] / 10)))
    return _digit(planned, planned.max() - 24, planned.max())


def _level(channel: Channel) -> float:
    """Where a fader will be, more or less, when it is a digit that asks for it."""
    wish = channel.heard
    if wish is None:
        return channel.level
    digit = max(wish.values(), default=9) if isinstance(wish, dict) else wish
    return balance.TOP - balance.STEP * (9 - digit)


def _loud(song: Song, bars: int, master: Audio) -> Table:
    """The loudness of each bar under the loudest one: 9 is the top and 0 is 24 dB below."""
    from levare.engine import RATE
    from levare.loudness import loudness

    edges = [round(song.seconds(bar * song.beats_per_bar) * RATE) for bar in range(bars + 1)]
    level = np.array([loudness(master[:, a:b]) if b > a else -70.0 for a, b in pairwise(edges)])
    return _digit(level, level.max() - 24, level.max())
