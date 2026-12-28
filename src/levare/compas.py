"""Flamenco: who claps, who strums and who plays the cajon, all of them on one compas. The genre is
made of it: twelve beats with five accents that are not at the same distance, or four where the
first one is left empty, and whoever does not agree with them is out, however well they play."""

from collections.abc import Iterator, Mapping
from typing import NamedTuple

from levare.clay import changes
from levare.engine import Sfz
from levare.errors import LevareError
from levare.guitarist import shapes
from levare.score import Song, Track, lasts, loose, pitch

# Strings of half beats: a digit is a strength, and in a hand that strums D goes down over all the
# strings, d and u brush some of them down and up, r is a roll of the fingers into the next beat.
type Rows = tuple[str, str]


class Palo(NamedTuple):
    beats: int
    accents: tuple[float, ...]
    full: Rows  # who claps on the beat, and who claps between
    holes: Rows  # the same, who leave room for the guitar
    strums: dict[str, str]
    low: str  # of the cajon: the middle of the board
    slap: str  # and its edge


TWELVE = "7.5.6.9.5.6.8.5.9.6.9...", ".6.6.7.6.6.7.6.7.6.7...."
SOLEA = "5.5.9.5.5.9.5.9.5.9...8.", ".....5.....5...5.5......"
PALOS = {
    # Its bar begins on the 12: 12 1 2 3 4 5 6 7 8 9 10 11.
    "bulerias": Palo(
        12, (0, 3, 6, 8, 10), TWELVE, ("....6.9...6.8.5.9.6.9...", ".....7...7.7...7...7...."),
        {"A": "D.duu.D.dur.D.duD.r.D...", "B": "D...duD.duduDuduD.r.D...",
         "C": "....r.D...r.D...D.r.D...", "D": "D....uD...duD...D..uD...",
         "E": "D........uduD..uD.duD...", "R": "r.r.r.D.r.r.Dur.D.r.D..."},
        "9....6......9.6.........", "......8.........8...9...",
    ),
    # These two are counted from the 1, and the last accent is the 12.
    "solea": Palo(
        12, (2, 5, 7, 9, 11), SOLEA, ("....8.....8...8...8.....", "...5.....5...5.5........"),
        {"A": "D.r.D...r.D.r.D.r.D.....", "B": "D.duD..uduD.duD.r.D..u..",
         "C": "D.....r.D...r.D...r.D...", "R": "r.r.D.r.r.D.r.D.r.D....."},
        "8.....7...8.....6.......", "....8.........8...9.....",
    ),
    "alegrias": Palo(
        12, (2, 5, 7, 9, 11), ("6.5.9.5.6.9.5.8.6.9.5.8.", ".6.6.6.6.6.6.6.6.6.6...."),
        ("....8.....8...8...8.....", ".....6.....6...6.6......"),
        {"A": "D.duD.duduD.duD.r.D.du..", "B": "D.r.D..uduD.duD.duD.....",
         "R": "r.r.D.r.r.D.r.D.r.D....."},
        "9.....6...8.....6.......", "....8.........8...9.....",
    ),
    "siguiriya": Palo(
        12, (0, 2, 4, 7, 10), ("9...9...9.....9.....9...", "...5...5....5.5...5....."),
        ("....8...8.....8.........", "............5.....5....."),
        {"A": "D.r.D.r.D...r.D...r.D...", "B": "D.duD.duD..uduD..uduD...",
         "R": "r.r.D.r.D.r.r.D.r.r.D..."},
        "9.......8...........7...", "....8.........8.........",
    ),
    # The first beat is a hole, or a knock on the wood.
    "tangos": Palo(
        4, (1, 2, 3), ("..8.8.9.", "...6.6.6"), ("....7.8.", ".......6"),
        {"A": "..D.D.Du", "B": "..Dur.D.", "C": ".uDuDuDu", "R": "..r.r.D."},
        "7.....6.", "..8...8.",
    ),
    "rumba": Palo(
        4, (0, 1.5, 3), ("9..8..8.", ".6...6.6"), ("...8..8.", ".......6"),
        {"A": "D.uD.uDu", "B": "D.uDduDu", "C": "D..D..D.", "R": "D.uDr.D."},
        "9..7..6.", "..8...8.",
    ),
    "sevillanas": Palo(
        6, (0, 3), ("9.6.6.8.6.6.", "...6.6...6.6"), ("..6.6...6.6.", ".........6.6"),
        {"A": "D.duduD.dudu", "B": "D.r.D.D.dudu", "R": "D.r.r.D.r.r."},
        "9.....8.....", "..6.6...6.6.",
    ),
}  # fmt: skip
# Por medio and por arriba, with the strings that a flamenco guitar leaves open, `C` over an A too.
GRIPS = {
    "A": "x02220", "A7": "x02323", "Ab9": "x02320", "Bb": "x13330", "C": "x32010", "C7": "x32310",
    "Dm": "x00231", "Gm": "355333", "F": "133211", "Fmaj7": "103210", "E": "022100",
    "E7": "020100", "G": "320003", "Am": "x02210", "D": "xx0232", "Em": "022000", "B7": "x21202",
}  # fmt: skip
OPEN = tuple(pitch(name) for name in ("E2", "A2", "D3", "G3", "B3", "E4"))
FINGER = 0.055  # seconds from a finger of a roll to the next, the little one first
CLAPS = {"palmas": 64, "palmas 2": 84}  # how high each one claps, for CC 41
DULL = 30  # and with the palms hollow
CLAP, KNOCK, SLAP = "C#4", "D4", "C4"
OUT = 116  # the strength of a 9


def _palo(name: str) -> Palo:
    if name not in PALOS:
        raise LevareError(f"no compas is called {name!r}: there are {', '.join(PALOS)}")
    return PALOS[name]


def _strokes(row: str) -> Iterator[tuple[float, float]]:
    """The beats of a row and how strong each of them is."""
    return ((i / 2, OUT * (int(c) / 9) ** 0.8) for i, c in enumerate(row) if c != ".")


def palmas(
    song: Song, beat: float, times: int, palo: str = "bulerias", how: str = "full", gain: float = 0
) -> None:
    """Two people clap, one on the beat and one between, on the tracks "palmas" and "palmas 2", for
    so many `times` round the compas. `how` is "full", "holes", that leaves the accents of the
    guitar alone, "low", with the palms hollow, under who sings or plays a tune, or "hits", the
    accents and nothing else, for a stop. `gain` is added to each strength."""
    said, ways = _palo(palo), ("full", "holes", "low", "hits")
    if how not in ways:
        raise LevareError(f"nobody claps {how!r}: there are {', '.join(ways)}")
    rows = said.full if how in ("full", "low") else said.holes
    if how == "hits":
        rows = ("".join(".9"[i / 2 in said.accents] for i in range(2 * said.beats)),) * 2
    for (name, high), row in zip(CLAPS.items(), rows, strict=True):
        hollow = how == "low"
        name = f"{name} low" if hollow else name
        kind = Sfz("body.sfz", controls=((41, high - (64 - DULL) * hollow),), tuned=False)
        track = song.tracks.get(name) or song.track(name, kind)
        for time in range(times):
            for at, much in _strokes(row):
                when = beat + time * said.beats + at
                hard = much - 14 * hollow + gain + loose(f"{name}{when}", 5)
                track.note(when, CLAP, 0.4, max(1, min(127, hard)), loose(f"{name} ms{when}", 4))


def cajon(
    song: Song, beat: float, times: int, palo: str = "bulerias", how: str = "full", gain: float = 0
) -> None:
    """The box that they sit on, on the track "cajon": the low of the board, its dry edge, and the
    fingers in between, or only the two first ones if `how` is "light"."""
    said = _palo(palo)
    if how not in ("full", "light"):
        raise LevareError(f"a cajon is played full or light, not {how!r}")
    track = song.tracks.get("cajon") or song.track("cajon", Sfz("Cajon.sfz", tuned=False))
    busy = {at for row in (said.low, said.slap) for at, _ in _strokes(row)}
    for time in range(times):
        start = beat + time * said.beats
        for key, row in ((KNOCK, said.low), (SLAP, said.slap)):
            for at, much in _strokes(row):
                hard = much + gain + loose(f"cajon{key}{start + at}", 5)
                track.note(start + at, key, 0.5, max(1, min(127, hard)))
        for i in range(2 * said.beats if how == "full" else 0):
            if i / 2 not in busy and i % 24 < 22:
                hard = 46 + 8 * (i % 2 == 0) + gain + loose(f"finger{start + i / 2}", 6)
                track.note(start + i / 2, SLAP, 0.2, max(1, min(127, hard)))


def grip(chord: str, own: Mapping[str, str] | None = None) -> dict[int, int]:
    """The strings that a chord sounds, from 0, the low E, and the pitch of each."""
    tab = (own or {}).get(chord) or GRIPS.get(chord) or shapes(chord)[0][0]
    return {i: OPEN[i] + int(fret, 36) for i, fret in enumerate(tab) if fret != "x"}


def rasgueo(
    guitar: Track,
    beat: float,
    chords: str,
    palo: str = "bulerias",
    how: str = "ABAR",
    capo: int = 0,
    velocity: float = 90,
    own: Mapping[str, str] | None = None,
    bpm: float = 180,
) -> float:
    """The right hand of a flamenco guitar over some chords, a `|` for each time round the compas:
    "Bb:3 C:3 Bb:4 A:2 | Dm:3 C:3 Bb:4 A:2". `how` is the figure of each of them, and goes round:
    A and B are played most, and R is all rolls, for the last one before something. With a `capo` of
    2 the grip of A sounds B. `own` has grips of yours, {"A": "x02223"}. It rolls its fingers at one
    speed whatever the `bpm`, that of the song there. Give the guitar `fingers=3`. It returns the
    beat where it ends."""
    said = _palo(palo)
    if odd := set(how) - set(said.strums):
        raise LevareError(
            f"{palo} has no figure {', '.join(sorted(odd))}: {', '.join(said.strums)}"
        )
    moves = changes(chords, said.beats)
    times = len([bar for bar in chords.split("|") if bar.strip()])
    strokes: list[tuple[float, str, str, bool]] = []
    for time in range(times):
        for i, what in enumerate(said.strums[how[time % len(how)]]):
            at = time * said.beats + i / 2
            if what != ".":
                # A roll is already the chord that it goes to, inside its bar.
                under = min(at + (what == "r"), (time + 1) * said.beats - 0.5)
                name = next(chord for when, chord in reversed(moves) if when <= under + 1e-6)
                strokes.append((at, what, name, i / 2 in said.accents))
    down: dict[int, list[float]] = {}  # when each string is struck
    keys: dict[tuple[float, int], int] = {}
    plays: list[tuple[float, int, float, float]] = []

    def strike(at: float, some: dict[int, int], up: bool, hard: float, ms: float) -> None:
        for turn, string in enumerate(sorted(some, reverse=up)):
            down.setdefault(string, []).append(at)
            lean = -2.5 * turn if up else 2.0 * (turn - 2)
            plays.append((at, string, hard + lean, turn * ms))
            keys[at, string] = some[string] + capo

    for at, what, name, strong in strokes:
        strings = grip(name, own)
        high = dict(sorted(strings.items())[-4:])
        hard = velocity + loose(f"rasgueo{beat + at}", 4)
        if what == "D":
            strike(at, strings, False, hard + (6 if strong else -8), 9)
        elif what == "d":
            strike(at, high, False, hard - 26, 8)
        elif what == "u":
            strike(at, high, True, hard - 30, 7)
        else:
            many = max(3, round(60 / bpm / FINGER))
            for finger in range(many):
                grows = -36 + 22 * finger / (many - 1) + 4 * (finger % 4 == 0)
                strike(at + finger / many, high, finger % 4 == 3, hard + grows, 4)
    end = times * said.beats
    for at, string, hard, late in plays:
        # A string that is struck again leaves what it sounded.
        after = min((when for when in down[string] if when > at + 1e-6), default=end)
        long, hard = max(0.05, min(after - at, 2.5)), max(1, min(127, hard))
        guitar.note(beat + at, keys[at, string], long, hard, late)
    return beat + end


def tremolo(
    guitar: Track, beat: float, tune: str, thumb: str, many: int = 4, velocity: float = 80
) -> float:
    """A tune that never stops sounding on a string that dies away: the thumb plays a note of
    `thumb` on each beat, "A2 E3 C4 E3", round and round, and the other fingers say the note of the
    tune `many` times before the next one: three in a classical piece, four in a flamenco one. The
    `tune` is as in `line`, "E5:3 F5:1". It returns the beat where it ends."""
    low, sung, at = thumb.split(), [], 0.0
    for word in tune.replace("|", " ").split():
        name, _, long = word.partition(":")
        sung.append((at, name))
        at += lasts(long)
    for count in range(round(at)):
        guitar.note(beat + count, low[count % len(low)], 1.6, velocity + 4)
        for finger in range(1, many + 1):
            when = count + finger / (many + 1)
            name = next(what for start, what in reversed(sung) if start <= when + 1e-6)
            if name != "-":
                # The ring finger is the strong one, and it comes first.
                hard = velocity + (0 if finger == 1 else -8) + loose(f"tremolo{beat + when}", 4)
                guitar.note(beat + when, name, 1.2 / (many + 1), hard)
    return beat + at
