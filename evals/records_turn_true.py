"""Presses some bars as a record, as they are and some semitones faster, and plays it back: whether
each note is the one that was written, and whether what plays is late against the file itself.

uv run python evals/records_turn_true.py
"""

import sys

import numpy as np
import soundfile

from levare.audition import fundamental
from levare.chop import chop
from levare.engine import RATE, Sfz, render
from levare.mix import Channel, Desk, Master
from levare.score import Song, pitch

NOTES = ("D3", "F3", "A3", "C4")
CENTS, LATE = 12.0, 0.5  # how far from its note, and how many milliseconds late


def main() -> bool:
    fine = True
    song = Song("turns", 92, "D minor")
    song.end = 8
    horns = song.track("horns", Sfz("FHornSus"))
    for index, name in enumerate(NOTES):
        horns.note(2 * index, name, 1.8, 90)
    desk = Desk({"horns": Channel(-6)}, master=Master(lufs=-16))
    for by in (0, 4, -3):
        record = chop(song, desk, pitch=by)
        beat = Song("beat", 92)
        beat.end = 8
        beat.track("record", record).note(0, "C2", 8, 127)
        heard = next(iter(render(beat, lambda *_: None).values())).mean(0)
        off = []
        for index, name in enumerate(NOTES):
            start = round(beat.seconds(2 * index + 0.5) * RATE)
            hertz = fundamental(heard[start : start + RATE // 2]) or 1.0
            off.append(1200 * np.log2(hertz / 440) - 100 * (pitch(name) - 69))
        wave = soundfile.read(record.path.parent / "record.wav")[0].mean(1)
        slow = np.interp(np.arange(0, len(wave) - 1, 2 ** (-by / 12)), np.arange(len(wave)), wave)
        size = min(len(slow), len(heard))
        both = np.fft.rfft(heard[:size], 2 * size) * np.fft.rfft(slow[:size], 2 * size).conj()
        lag = int(np.fft.irfft(both).argmax())
        late = 1000 * (lag if lag < size else lag - 2 * size) / RATE
        good = max(map(abs, off)) < CENTS and abs(late) < LATE
        fine &= good
        cents = " ".join(f"{some:+.0f}" for some in off)
        mark = "" if good else "  <"
        print(f"{by:+d} semitones: {late:.2f} ms late, notes off by {cents} cents{mark}")
    return fine


if __name__ == "__main__":
    sys.exit(not main())
