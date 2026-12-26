"""What a genre sounds like to a meter."""

# dB per octave of the spectrum by genre, 100 Hz to 4 kHz (Pestana, Ma and Reiss, AES 135). The big
# band is ours, from half a minute of each of 35 records of 1985 to 2018: the slope that leaves the
# fewest bands far from it. The jazz of that paper is a trio, some 12 dB darker at both ends.
SLOPES = {
    "electronic": -4.5, "hiphop": -4.9, "pop": -5.7, "rock": -5.9, "rnb": -6.2,
    "folk": -7.1, "jazz": -7.8, "bigband": -4.0,
}  # fmt: skip
