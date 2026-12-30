"""The score as it came out, in the words that it is written with. What `mould`, `accompany`, a
drummer or `breathe` left in each part is here to be read, and to be written back with a change."""

from collections.abc import Sequence
from functools import lru_cache
from itertools import chain, groupby, pairwise
from operator import itemgetter
from pathlib import Path
from typing import Any

import numpy as np

from levare import hear
from levare.clay import letters, name
from levare.drums import kit
from levare.engine import pitched
from levare.errors import LevareError
from levare.feel import home
from levare.lattice import Lattice
from levare.score import Note, Song
from levare.taste import Key
from levare.tones import HIGH, LOW, folded

type Table = Any

DATA = Path(__file__).parent / "data" / "reading.npz"
OTHER = {"": "m", "m": "", "7": "m7", "m7": "7"}  # the same chord with the other third
THIRD = 0.1  # of its beats: how long a third has to sound to be believed
STYLES = ("pop", "jazz")  # the changes that a song may have
MOST = 8  # bars of a section that nobody counted
FINE = 24  # parts of a beat: any third and quarter, and their halves, fall on one
MARKS = ((102, "X"), (80, "x"), (50, "o"), (0, "g"))  # as `Drums.steps` reads them


def place(song: Song, said: Sequence[str], most: int = MOST) -> tuple[int, int]:
    """'9', '9 16', the name of a section or of some that follow each other, as the first bar and
    the last."""
    size = song.beats_per_bar
    whole = max(1, int(np.ceil(song.end / size)))
    if all(word.isdigit() for word in said):
        first = int(said[0]) if said else 1
        last = int(said[1]) if len(said) > 1 else first + 3
    else:
        wanted, names = " ".join(said), [section for section, _ in song.sections]
        asked = [wanted] if wanted in names else list(said)
        if not {*asked} <= {*names}:
            there = f"there are {', '.join(names)}" if names else "the song has none"
            raise LevareError(f"no section called {wanted}: {there}")
        starts = [start for _, start in song.sections] + [song.end]
        index, final = (some(map(names.index, asked)) for some in (min, max))
        first = int(starts[index] // size) + 1
        last = min(first + most - 1, int(np.ceil(starts[final + 1] / size)))
    if not 1 <= first <= whole or last < first:
        raise LevareError(f"the song has {whole} bars: ask for some of them, first and last")
    return first, min(last, whole)


def page(song: Song, first: int, last: int, parts: Sequence[str] = ()) -> str:
    """Those bars, counted from 1, both in: the chords that sound and each part as `Track.line`
    or `Drums.steps` take it, with a digit for how hard each note is played. A piece of a kit is
    a part of it."""
    kits = {part: kit(track) for part, track in song.tracks.items()}
    pieces = {names[note.pitch]: part for part, names in kits.items()
              for note in song.tracks[part].notes if note.pitch in names}  # fmt: skip
    if odd := [part for part in parts if part not in song.tracks and part not in pieces]:
        there = ", ".join(dict.fromkeys([*song.tracks, *pieces]))
        raise LevareError(f"no part called {', '.join(odd)}: there are {there}")
    whole = {part for part in parts if part in song.tracks}
    asked = whole | {pieces[part] for part in parts if part in pieces}
    size = song.beats_per_bar
    begin, end = (first - 1) * size, last * size
    tracks = {n: t for n, t in song.tracks.items() if not parts or n in asked}
    tonal = [track.notes for track in song.tracks.values()
             if pitched(track)]  # fmt: skip
    inside = home(song.key, [note for notes in tonal for note in notes])
    section = next((n for n, start in reversed(song.sections) if start <= begin + 0.01), "")
    out = [f"bars {first} to {last}{f', {section}' if section else ''}, "
           f"{inside.letter} {inside.name}, {song.pace(begin):.0f} bpm"]  # fmt: skip
    here = {
        part: sorted(
            (n for n in track.notes if begin - 0.06 <= n.start < end - 0.06),
            key=lambda n: (n.start, n.pitch),
        )
        for part, track in tracks.items()
    }
    struck = [n for part, some in here.items() if kits[part] for n in some]
    rows = [("sounds", " | ".join(_sounding(song, tonal, inside)[first - 1 : last]))]
    for part, track in tracks.items():
        if some := here[part]:
            if kits[part]:
                written = {name for name, _ in rows}
                # What `Drums.layer` puts under a drum goes by the name of its part.
                rows += [
                    (part if piece in written else piece, row)
                    for piece, row in steps(
                        some, begin, end, size, kits[part], _parts(struck, begin)
                    )
                    if not parts or part in whole or piece in parts
                ]
                continue
            line, hard = words(some, begin, end, size, inside)
            off = float(np.mean([note.start - _near(note.start) for note in some]))
            late = track.late + float(np.mean([note.shift for note in some]))
            late += off * 60000 / song.pace(begin)
            told = [f"{late:+.0f} ms"] if abs(late) >= 3 else []
            told += [f"swing {track.swing:g}"] if track.swing != 1 else []
            rows += [(part, line), ("", "  ".join([hard, ", ".join(told)]))]
    if silent := [part for part in tracks if not here[part]]:
        rows.append(("silent", ", ".join(silent)))
    room = max(len(name) for name, _ in rows) + 2
    return "\n".join([*out, *(f"{name:{room}}{row}".rstrip() for name, row in rows)])


def _sounding(song: Song, tonal: list[list[Note]], inside: Key) -> list[str]:
    """The chords of each bar, or a rest where nothing sounds."""
    size = song.beats_per_bar
    bars = max(1, int(np.ceil(song.end / size)))
    names = harmony(tonal, bars * size, size, inside)
    out = []
    for at in range(0, bars * size, size):
        heard = (n.start < at + size - 0.06 and n.start + n.length > at + 0.06
                 for notes in tonal for n in notes)  # fmt: skip
        out.append(hear.shared(names[at : at + size]) if any(heard) else "-")
    return out


def words(notes: list[Note], begin: float, end: float, size: float, inside: Key) -> tuple[str, str]:
    """The line as text, and how hard each note is, 0 to 9, bar by bar."""
    groups: list[list[Note]] = []
    for note in notes:
        if groups and _near(note.start) == _near(groups[-1][0].start):
            groups[-1].append(note)
        else:
            groups.append([note])
    out: list[str] = []
    hard: list[str] = []
    now = float(begin)

    def bars(until: float) -> None:
        while (len([w for w in out if w == "|"]) + 1) * size + begin <= until + 0.01 < end:
            out.append("|")
            hard.append("|")

    def rest(until: float) -> None:
        nonlocal now
        while until > now + 0.01:
            line = begin + (int((now - begin + 0.01) // size) + 1) * size
            stop = min(until, line)
            out.append(_word("-", stop - now))
            now = stop
            bars(now)

    starts = [_near(group[0].start) for group in groups] + [end]
    after = [{n.pitch for n in group} for group in groups[1:]] + [set()]
    for group, (at, then), coming in zip(groups, pairwise(starts), after, strict=True):
        rest(at)
        long = max(note.length for note in group)
        gap = then - at
        how = "!" * any(n.mark > 0 for n in group) + "?" * all(n.mark < 0 for n in group)
        # Written as tied to a note of the same pitch, the two would be one.
        how += "~" * bool(long > gap and then < end and coming.isdisjoint(n.pitch for n in group))
        # What fills most of the way to the next note was written to fill it, unless it leaves room
        # to breathe.
        lasts = gap if long > (0.9 if gap - long > 0.45 else 0.72) * gap else _long(long)
        chord = "+".join(name(pitch, inside) for pitch in dict.fromkeys(n.pitch for n in group))
        out.append(_word(chord, min(lasts, max(gap, 1 / FINE)), how))
        hard.append(f"{round(max(n.velocity for n in group) / 127 * 9)}")
        now = at + min(lasts, gap)
        bars(now)
    rest(end)
    return " ".join(out), "".join(hard).replace("|", " | ")


def steps(
    notes: list[Note], begin: float, end: float, size: float, names: dict[int, str], parts: int
) -> list[tuple[str, str]]:
    """A row for each piece of a kit, with so many steps to a beat."""
    rows: dict[str, list[str]] = {}
    many = round((end - begin) * parts)
    for note in notes:
        piece = names.get(note.pitch, f"key {note.pitch}")
        row = rows.setdefault(piece, ["."] * many)
        mark = next(m for low, m in MARKS if note.velocity >= low)
        index = min(max(0, round((note.start - begin) * parts)), many - 1)
        row[index] = min(row[index], mark, key="Xxog.".index)
    bar = round(size * parts)
    return [
        (piece, " | ".join("".join(row[i : i + bar]) for i in range(0, many, bar)))
        for piece, row in rows.items()
    ]


def _parts(notes: list[Note], begin: float) -> int:
    """How many steps to a beat a drummer thinks in: four, or three."""
    at = np.array([note.start - begin for note in notes])
    off = [np.abs(at * parts - np.round(at * parts)).mean() for parts in (4, 3)]
    return 3 if off[1] < off[0] else 4


# The chords.


def harmony(parts: Sequence[list[Note]], beats: int, meter: int, inside: Key) -> list[str]:
    """The chord that is heard in each beat, whoever plays it: broken, over a bass that walks, or
    without its root. As the changes of a song or those of jazz, whichever explain it better."""
    key = inside.tonic, int(inside.minor)
    found = path(signs(parts, beats, meter), places(beats, meter), key, _known())
    found = thirds(found, parts)
    return [letters(inside)[hear.CHOICES[i][0]] + hear.CHOICES[i][1] for i in found]


def thirds(found: list[int], parts: Sequence[list[Note]]) -> list[int]:
    """The same chords, minor or major as the only third that sounds in all of each says. A hand of
    roots and fifths leaves it to the tune."""
    sounds = np.zeros((len(found), 12))
    for note in chain.from_iterable(parts):
        for beat in range(max(0, int(note.start + 0.06)), len(found)):
            if (long := min(note.start + note.length, beat + 1) - max(note.start, beat)) < 0.06:
                break
            sounds[beat, note.pitch % 12] += long
    out, at = list[int](), 0
    for index, run in groupby(found):
        long = len(list(run))
        root, kind = hear.CHOICES[index]
        minor, major = (sounds[at : at + long, (root + third) % 12].sum() for third in (3, 4))
        here, other = (minor, major) if kind in ("m", "m7") else (major, minor)
        if kind in OTHER and other > THIRD * long and here < 0.1 * other:
            index = hear.CHOICES.index((root, OTHER[kind]))
        out += [index] * long
        at += long
    return out


def signs(parts: Sequence[list[Note]], beats: int, meter: int) -> Table:
    """For each beat and each root, counted from it: what the band plays, what a tune sings over
    it, and what lies under a bar where it begins. (beats, roots, signs)"""
    rolls, low = np.zeros((2, beats, HIGH - LOW + 1)), np.full(beats, 999)
    # What is under all the others is their bass, though it goes note by note and is not low.
    deep = min((np.mean([n.pitch for n in notes]) for notes in parts if notes), default=0)
    many = sum(map(bool, parts)) > 1
    for notes in parts:
        under_all = many and bool(notes) and np.mean([n.pitch for n in notes]) == deep
        tune = int(_sings(notes) and not under_all)
        for note in notes:
            high = min(max(note.pitch, LOW), HIGH)
            for beat in range(max(0, int(note.start + 0.06)), beats):
                long = min(note.start + note.length, beat + 1) - max(note.start, beat)
                if long < 0.06:
                    break
                rolls[tune, beat, high - LOW] += long * note.velocity / 127
                if note.start < beat + 0.3 and not tune:
                    low[beat] = min(low[beat], note.pitch)
    under = np.zeros((beats, 12, 12))
    for beat in range(0, beats, meter):
        if low[beat] < 999:
            under[beat, range(12), (low[beat] - np.arange(12)) % 12] = 1
    sung = np.stack([np.roll(folded(rolls[1]), -root, 1) for root in range(12)], 1)
    return np.concatenate([hear.chords(rolls[0]), sung, under], 2)


def _sings(notes: list[Note]) -> bool:
    """Whether a part is a line of its own over the rest: one note at a time, and not low."""
    notes = sorted(notes, key=lambda note: note.start)
    both = sum(a.start + a.length > b.start + 0.2 for a, b in pairwise(notes))
    high = sum(note.pitch for note in notes) > 57 * len(notes)
    return bool(notes) and both < 0.1 * len(notes) and high


def places(beats: int, meter: int) -> Table:
    return np.array([hear.turned(beat % meter, meter) for beat in range(beats)])


def costs(tonic: int, minor: int, style: str) -> Table:
    """The bits of each chord after each other one, in that key."""
    return np.where(np.eye(len(hear.CHOICES), dtype=bool), 0, hear.usual(tonic, minor, style))


def path(signs: Table, places: Table, key: tuple[int, int], weights: Table) -> list[int]:
    """The chords that explain the most, as few as they can be. The last four weights say what it
    costs to change: at a bar line, in the middle of a bar, elsewhere, and for each bit."""
    alone = (signs @ weights[:-4].reshape(len(hear.HEARD), -1).T).reshape(len(signs), -1)
    ways = []
    for style in STYLES:
        bits = costs(*key, style)
        pairs = [(weights[i - 4] + weights[-1] * bits) * ~np.eye(len(bits), dtype=bool)
                 for i in range(3)]  # fmt: skip
        ways.append(Lattice(list(-alone), [None, *(pairs[i] for i in places[1:])]).best())
    return min(ways, key=itemgetter(1))[0]


@lru_cache(maxsize=1)
def _known() -> Table:
    with np.load(DATA) as kept:
        return kept["reading"].astype(float)


def _near(beat: float) -> float:
    """Where it was written, if anybody wrote it. Where a hand put it, the nearest quarter or third
    of a beat."""
    for parts in (FINE, 32):
        if abs(beat * parts - round(beat * parts)) < 1e-3:
            return round(beat * parts) / parts
    return min((round(beat * parts) / parts for parts in (4, 3)), key=lambda at: abs(at - beat))


def _long(beats: float) -> float:
    """How long somebody would write what sounds for so long."""
    if beats > 1.1:
        whole = round(beats / 0.95 * 4) / 4  # `line` lets go of a note a little before
        return whole if abs(whole * 0.95 - beats) < 0.01 else round(beats * 4) / 4
    return min((1 / 8, 1 / 4, 1 / 3, 1 / 2, 2 / 3, 3 / 4, 1), key=lambda long: abs(long - beats))


def _word(what: str, beats: float, how: str = "") -> str:
    said = f"{beats:.3f}".rstrip("0").rstrip(".").removeprefix("0")
    return what if said + how == "1" else f"{what}:{said}{how}"
