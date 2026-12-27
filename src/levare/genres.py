"""What a genre sounds like to a meter."""

# dB per octave of the spectrum by genre, 100 Hz to 4 kHz (Pestana, Ma and Reiss, AES 135). The big
# band is ours, from half a minute of each of 35 records of 1985 to 2018: the slope that leaves the
# fewest bands far from it. The jazz of that paper is a trio, some 12 dB darker at both ends.
SLOPES = {
    "electronic": -4.5, "hiphop": -4.9, "pop": -5.7, "rock": -5.9, "rnb": -6.2,
    "folk": -7.1, "jazz": -7.8, "bigband": -4.0,
    "classical": -5.2, "ambient": -6.2,
}  # fmt: skip

# These two lie on no line: the middle of what each third of an octave has, from 39 Hz to 16 kHz, in
# dB, in the same recordings that say below how near they are. Their slopes are the middle ones too.
CURVES: dict[str, tuple[int, ...]] = {
    "classical": (-7, -5, -2, 1, 6, 7, 10, 11, 12, 13, 13, 12, 11, 7,
                  4, 2, -1, -4, -8, -12, -17, -25, -30, -35, -40, -45, -51),
    "ambient": (0, 3, 6, 10, 12, 12, 13, 14, 14, 14, 14, 10, 9, 6,
                3, 0, -3, -6, -10, -14, -19, -25, -30, -35, -39, -44, -50),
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
}  # fmt: skip
