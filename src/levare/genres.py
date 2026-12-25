"""What a genre sounds like to a meter."""

# dB per octave of the spectrum by genre, 100 Hz to 4 kHz (Pestana, Ma and Reiss, AES 135).
SLOPES = {
    "electronic": -4.5, "hiphop": -4.9, "pop": -5.7, "rock": -5.9, "rnb": -6.2,
    "folk": -7.1, "jazz": -7.8,
}  # fmt: skip
