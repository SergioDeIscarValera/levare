"""A salsa band. Five strokes in two bars, the clave, are under everything that it plays, and who
does not agree with them is heard to be wrong before anybody knows why. Here each part is written
on its side of the clave, so none can turn round."""

import zlib
from collections.abc import Iterator

from levare.clay import changes
from levare.drums import Drums
from levare.errors import LevareError
from levare.score import Track, chord, parted, pitch

BAR = 4.0
# Eighths of a bar, on the side of three strokes and on the side of two. A digit is a strength.
CLAVE = "9..9..9.", "..9.9..."
SHELL = "9.69.6.6", "6.9.93.6"  # the side of the timbales, under a tune
BELL = ".696.6.6", "6.9.96.6"  # the bell of the timbales, that leaves the one to the other bell
HAND = "9.449.44", "9.4.9.44"  # the bell of the bongo player, that keeps the beat
HAMMER = "94649464", "94649464"  # the bongo, when it is not a bell
OPEN = "......98", "......98"  # the open strokes of the conga
MUTED = "43934310", "43934310"  # its slap on two, and what the left hand fills
LOW = "...86...", "........"
SCRAPE = "9.649.64", "9.649.64"
SHAKE = "96759675", "96759675"
KICK = "...8..7.", "...8...."
ALWAYS = {"conga": OPEN, "conga_mute": MUTED, "conga_low": LOW, "shaker": SHAKE, "kick": KICK}
PARTS = {
    "tune": {"claves": CLAVE, "sidestick": SHELL, "bongo_high": HAMMER},
    "chorus": {"cowbell": BELL, "bell": HAND, "guiro": SCRAPE},
    "solo": {"claves": CLAVE, "sidestick": SHELL},
}
OUT = 118  # the strength of a 9
MONTUNO = ".i.O.i.O", "O.iO.i.O"  # of a piano: the octaves, and what is inside them


def percussion(kit: Drums, beat: float, bars: int, part: str = "tune", side: int = 3) -> None:
    """The hands of a salsa band. Congas, shaker and kick always; over them the clave, the shell of
    the timbales and the bongo for a "tune", the two bells and the guiro for a "chorus" or a mambo,
    and little for a "solo". The `side` of the clave, 3 or 2, is that of the first of these bars:
    count each section in pairs of bars and it is the same all along the song."""
    if part not in PARTS:
        raise LevareError(f"no part is called {part!r}: there are {', '.join(PARTS)}")
    for bar, where, at in _bars(bars, side):
        lean = 0.95 + 0.05 * (bar % 8) / 7  # a hand leans in as eight bars go by
        for name, sides in {**ALWAYS, **PARTS[part]}.items():
            for i, digit in enumerate(sides[where]):
                if digit in ".0":
                    continue
                much = OUT * (int(digit) / 9) ** 0.8 * lean + _loose(name, beat + at + i / 2)
                piece = "bongo_low" if name == "bongo_high" and i == 6 else name
                kit.hit(piece, beat + at + i / 2, min(127, much))


def tumbao(
    bass: Track,
    beat: float,
    chords: str,
    low: str | int = "E1",
    busy: bool = False,
    then: str = "",
    velocity: float = 98,
) -> None:
    """The bass of a salsa: the fifth on the "and" of two and, on four, the root of the chord that
    comes, held over the bar line. Nothing falls on the one but the first note. `then` is the chord
    after the last one, if it is not the first again: the last note is already there. `busy` walks
    into every other bar."""
    said, bars, floor = changes(chords), _long(chords), pitch(low)

    def play(when: float, key: int, length: float, more: float) -> None:
        much = velocity + more + _loose("bass", beat + when) / 2
        bass.note(beat + when, key, length, much)

    play(0, _deep(said[0][1], floor), 1.3, 4)
    for bar in range(bars):
        at, last = bar * BAR, bar + 1 == bars
        now = _over(said, at + 1.5)
        root = _deep((then or said[0][1]) if last else _over(said, at + BAR), floor)
        # An octave up now and then, or it is the same two bars for three minutes.
        play(at + 1.5, _deep(now, floor) + 12 if bar % 4 == 3 else _fifth(now, floor), 1.35, -2)
        if busy and bar % 2 and not last:
            play(at + 3, root, 0.45, 4)
            play(at + 3.5, root + 12, 0.42, -8)
            play(at + 4, root, 1.3, 0)
        else:
            play(at + 3, root, 0.95 if last else 2.3, 5)


def montuno(
    piano: Track,
    beat: float,
    chords: str,
    side: int = 3,
    near: str | int = "F#4",
    full: bool = False,
    then: str = "",
    velocity: float = 90,
) -> None:
    """The piano of a salsa: a note in three octaves and, between them, two of the chord inside, in
    a figure of two bars that agrees with the `side` of the clave. Its last eighth is already the
    chord that comes, `then` after the last one. `near` is around where the middle octave is; `full`
    has the chord inside the octaves too, for the top of the song."""
    said, home, bars = changes(chords), pitch(near), _long(chords)
    middle = home
    for bar, where, at in _bars(bars, side):
        for i, what in enumerate(MONTUNO[where]):
            if what == ".":
                continue
            when = at + i / 2
            early = when + 0.5 * (i == 7)
            name = _over(said, early) if early < bars * BAR else then or said[0][1]
            first, second, inner = _forms(name)
            # The octaves move inside each pair of bars, or it is a chord and not a figure.
            step = second if bar % 2 and 2 < i < 7 else first
            keys = [k for k in range(home - 7, home + 8) if k % 12 == step % 12]
            middle = min(keys, key=lambda k: (abs(k - middle), abs(k - home)))
            inside = sorted(middle + (each - middle) % 12 for each in inner)
            much = velocity + _loose("piano", beat + when)
            if what == "O":
                octaves = [middle - 12, middle, middle + 12, *(inside if full else [])]
                piano.note(beat + when, octaves, 0.42, much + (8 if i in (3, 7) else 2))
            else:
                piano.note(beat + when, [inside[0] - 12, *inside], 0.4, much - 12)


def _bars(bars: int, side: int) -> Iterator[tuple[int, int, float]]:
    """Each bar, which side of the clave it is, and its first beat."""
    if side not in (2, 3):
        raise LevareError(f"a clave begins on its side of 3 or on its side of 2, not of {side}")
    for bar in range(bars):
        yield bar, (bar + (side == 2)) % 2, bar * BAR


def _loose(who: str, beat: float) -> int:
    """No two strokes of a hand are the same. In strength: a steady beat is heard as the better."""
    return zlib.crc32(f"{who}{beat}".encode()) % 11 - 5


def _long(chords: str) -> int:
    return sum(bool(bar.strip()) for bar in chords.split("|"))


def _over(said: list[tuple[float, str]], beat: float) -> str:
    return next(name for at, name in reversed(said) if at <= beat + 0.01)


def _deep(name: str, floor: int) -> int:
    """The bass of a chord, in the lowest octave there is."""
    return floor + (chord(name)[0] - floor) % 12


def _fifth(name: str, floor: int) -> int:
    root = pitch(f"{parted(name)[0]}3")
    fifth = next((n for n in chord(name.partition("/")[0]) if n - root in (6, 7, 8)), root + 7)
    return floor + (fifth - floor) % 12


def _forms(name: str) -> tuple[int, int, tuple[int, int]]:
    """Of a chord, the note of the octaves, the one that they go to, and the two inside."""
    root = pitch(f"{parted(name)[0]}3")
    has = {(note - root) % 12 for note in chord(name.partition("/")[0])}

    def one(steps: tuple[int, ...], if_not: int) -> int:
        return root + next((step for step in steps if step in has), if_not)

    third, fifth = one((4, 3, 5, 2), 4), one((7, 6, 8), 7)
    seventh = one((10, 11, 9), 0)
    if seventh == root:
        return root, fifth, (third, fifth)
    if {4, 10} <= has:  # a dominant: what makes it want to move goes inside
        return fifth, root, (third, seventh)
    return root, seventh, (third, fifth)
