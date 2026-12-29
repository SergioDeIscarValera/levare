"""What a genre sounds like to a meter."""

# dB per octave of the spectrum by genre, 100 Hz to 4 kHz (Pestana, Ma and Reiss, AES 135). The big
# band is ours, from half a minute of each of 35 records of 1985 to 2018: the slope that leaves the
# fewest bands far from it. The jazz of that paper is a trio, some 12 dB darker at both ends.
SLOPES = {
    "electronic": -4.5, "hiphop": -4.9, "pop": -5.7, "rock": -5.9, "rnb": -6.2,
    "folk": -7.1, "jazz": -7.8, "bigband": -4.0,
    "classical": -5.2, "ambient": -6.2,
    "funk": -4.5, "reggae": -4.4, "latin": -4.5, "blues": -5.2, "metal": -4.3, "dnb": -4.5,
}  # fmt: skip

# Whose recordings each of these is among, or who sounds like it: a disco is asked of the funk.
ALSO = {
    "funk": "disco nudisco spacedisco italo boogie afrobeat",
    "electronic": "techno house trance dance dubstep breakbeat chiptune synthwave eighties idm",
    "hiphop": "rap trap drill boombap lofi reggaeton dembow",
    "latin": "salsa mambo son cumbia samba bossa bossanova tango",
    "rnb": "soul motown",
    "folk": "celtic country bluegrass klezmer flamenco tavern americana ukulele",
    "rock": "punk indie surf trailer battle",
    "metal": "thrash djent metalcore",
    "classical": "quartet orchestral baroque",
    "reggae": "dub dancehall ska",
    "blues": "gospel",
    "bigband": "swing",
    "dnb": "jungle",
    "pop": "uplifting synthpop",
}
OF = {name: name for name in SLOPES} | {
    name: genre for genre, names in ALSO.items() for name in names.split()
}


def named(genre: str) -> str:
    """The genre that is measured by that name, however it is written, or the name itself."""
    plain = "".join(letter for letter in genre.lower() if letter.isalnum())
    return OF.get({"rb": "rnb", "drumandbass": "dnb", "drumbass": "dnb"}.get(plain, plain), genre)


# The rest are no lines: each is the middle of what each third of an octave has, from 39 Hz to
# 16 kHz, in dB, in the same recordings that say below how near they are, and so is its slope. Up to
# 125 Hz a funk, a latin, a blues and a metal are what the fullest quarter of them has.
CURVES: dict[str, tuple[int, ...]] = {
    "classical": (-7, -5, -2, 1, 6, 7, 10, 11, 12, 13, 13, 12, 11, 7,
                  4, 2, -1, -4, -8, -12, -17, -25, -30, -35, -40, -45, -51),
    "ambient": (0, 3, 6, 10, 12, 12, 13, 14, 14, 14, 14, 10, 9, 6,
                3, 0, -3, -6, -10, -14, -19, -25, -30, -35, -39, -44, -50),
    "funk": (10, 16, 17, 18, 18, 16, 13, 12, 9, 8, 6, 4, 4, 2,
             0, -1, -3, -5, -7, -9, -11, -14, -16, -19, -23, -26, -34),
    "reggae": (9, 16, 17, 17, 16, 13, 10, 9, 8, 8, 7, 5, 5, 2,
               1, 0, -3, -5, -6, -8, -11, -14, -16, -19, -22, -24, -30),
    "latin": (6, 12, 15, 17, 15, 14, 13, 13, 9, 8, 7, 5, 5, 3,
              0, 0, -2, -5, -7, -9, -12, -15, -17, -20, -24, -30, -37),
    "blues": (3, 8, 11, 13, 15, 13, 15, 14, 11, 10, 8, 7, 6, 4,
              1, -2, -3, -6, -7, -10, -13, -17, -20, -23, -26, -31, -37),
    "metal": (8, 12, 14, 17, 16, 15, 15, 12, 9, 7, 5, 3, 3, 1,
              -1, -2, -3, -5, -6, -7, -9, -12, -16, -19, -22, -28, -35),
    "dnb": (10, 14, 14, 15, 13, 12, 11, 10, 8, 7, 6, 5, 4, 1,
            0, -1, -4, -6, -7, -9, -11, -13, -14, -18, -21, -23, -28),
}  # fmt: skip

type Usual = tuple[tuple[float, float], tuple[float, ...]]
# No recording is on that slope, so each genre was asked how near its own are, in ten seconds of up
# to 400 of them, of OpenMIC: `tools/learn/tone.py`. The slopes that eight of ten have, and the dB
# off it, on the whole, that each tenth of them stays under.
USUAL: dict[str, Usual] = {
    "electronic": ((-8.3, -2.3), (1.5, 2.8, 3.5, 4.1, 4.8, 5.7, 7.0, 8.5, 10.5, 13.6, 22.8)),  # 400
    "hiphop": ((-7.2, -2.1), (1.6, 2.5, 3.0, 3.4, 3.7, 4.2, 4.9, 5.9, 7.4, 10.8, 21.4)),  # 366
    "pop": ((-7.4, -2.8), (2.1, 2.9, 3.6, 4.3, 4.9, 5.6, 6.7, 7.9, 10.0, 12.0, 19.8)),  # 400
    "rock": ((-7.0, -2.5), (1.9, 3.2, 3.6, 4.2, 4.7, 5.4, 6.0, 7.0, 8.1, 10.7, 19.8)),  # 400
    "rnb": ((-6.9, -2.4), (2.0, 3.2, 3.7, 4.0, 4.6, 5.1, 5.8, 6.5, 7.4, 9.1, 21.2)),  # 201
    "folk": ((-7.4, -2.3), (2.3, 4.5, 5.5, 6.3, 7.2, 7.8, 8.8, 9.7, 11.1, 13.2, 21.6)),  # 400
    "jazz": ((-7.7, -2.6), (2.1, 5.2, 5.9, 6.7, 7.2, 7.8, 8.6, 9.6, 11.1, 12.9, 26.1)),  # 400
    "bigband": ((-5.4, -2.9), (2.0, 2.6, 2.7, 2.9, 3.3, 3.5, 3.8, 4.3, 4.9, 6.2, 12.1)),  # 62
    "classical": ((-9.2, -2.0), (1.8, 3.6, 4.1, 4.6, 5.0, 5.6, 6.4, 7.0, 8.2, 9.9, 22.2)),  # 400
    "ambient": ((-11.1, -2.4), (2.7, 4.5, 5.3, 6.0, 6.8, 7.5, 8.3, 9.2, 10.2, 12.7, 30.0)),  # 400
    "funk": ((-6.8, -2.2), (1.3, 2.6, 3.1, 3.4, 3.8, 4.4, 4.9, 5.6, 6.5, 8.2, 30.5)),  # 182
    "reggae": ((-6.5, -1.6), (1.4, 2.4, 2.8, 3.4, 3.8, 4.3, 4.9, 5.4, 7.0, 11.0, 20.9)),  # 98
    "latin": ((-6.6, -2.0), (1.3, 2.7, 3.2, 3.8, 4.3, 4.7, 5.4, 6.3, 7.0, 9.1, 20.8)),  # 138
    "blues": ((-7.7, -2.8), (2.0, 3.3, 3.8, 4.3, 4.7, 5.2, 5.9, 7.0, 7.9, 9.3, 16.5)),  # 238
    "metal": ((-6.8, -2.1), (1.4, 2.6, 3.0, 3.5, 3.9, 4.6, 5.2, 6.4, 7.7, 10.3, 22.5)),  # 202
    "dnb": ((-6.5, -2.7), (2.0, 2.9, 3.1, 3.7, 4.1, 4.6, 4.9, 5.6, 6.7, 9.6, 14.0)),  # 77
}  # fmt: skip

# And how much they move within three seconds, in dB, of the same recordings: a reggae leaves room
# between its strokes, and a metal is a wall.
MOVES: dict[str, tuple[float, ...]] = {
    "electronic": (0.7, 2.7, 3.6, 4.4, 5.1, 6.0, 6.7, 8.1, 9.6, 13.6, 57.9),
    "hiphop": (0.7, 2.9, 3.8, 4.7, 5.8, 7.0, 8.2, 9.7, 11.1, 14.7, 34.9),
    "pop": (0.7, 2.6, 3.2, 4.0, 5.0, 6.0, 7.0, 8.1, 10.0, 13.4, 84.6),
    "rock": (0.3, 2.1, 2.8, 3.4, 4.0, 4.7, 5.4, 6.3, 8.2, 11.8, 36.9),
    "rnb": (1.3, 3.1, 4.1, 4.9, 5.7, 6.5, 7.2, 8.3, 10.2, 12.3, 30.1),
    "folk": (0.9, 3.4, 4.4, 5.0, 5.9, 6.7, 7.5, 8.4, 9.6, 13.2, 50.8),
    "jazz": (1.7, 3.6, 4.5, 5.3, 6.0, 6.9, 7.8, 9.0, 10.8, 14.2, 35.2),
    "bigband": (3.6, 4.7, 5.3, 5.7, 6.2, 6.8, 7.5, 8.0, 8.9, 12.3, 17.8),
    "classical": (0.9, 2.9, 3.7, 5.0, 6.0, 6.8, 7.8, 9.2, 11.5, 15.5, 40.6),
    "ambient": (0.6, 2.0, 2.6, 3.4, 3.9, 4.8, 5.8, 6.7, 8.5, 11.0, 33.3),
    "funk": (1.3, 3.1, 4.3, 4.9, 5.7, 6.4, 7.2, 8.3, 10.8, 13.4, 30.1),
    "reggae": (1.6, 3.4, 4.4, 5.9, 6.5, 7.1, 7.9, 9.1, 10.3, 12.7, 37.7),
    "latin": (1.2, 3.8, 4.6, 5.5, 6.2, 6.8, 8.3, 9.6, 11.2, 13.6, 26.9),
    "blues": (1.2, 3.3, 4.5, 5.2, 5.8, 6.4, 7.4, 8.7, 10.7, 14.6, 36.7),
    "metal": (0.6, 1.6, 2.3, 2.8, 3.4, 4.2, 5.2, 6.4, 8.2, 11.6, 31.5),
    "dnb": (1.2, 2.5, 3.1, 3.3, 4.1, 4.8, 5.5, 6.6, 8.6, 13.9, 46.7),
}
