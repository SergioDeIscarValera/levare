"""What is set on top of a patch changes how it sounds, and a glide gets from a note to the next in
its time. The patch brings settings of its own as it lands, and once it wiped all of these."""

import sys

import numpy as np

from levare.dsp import Audio
from levare.engine import RATE, Surge, render
from levare.score import Song

PATCHES = ("Plucks/Clean", "Basses/Sub 2", "Basses/Bass 1", "Leads/Talky 1 MW")
SETTINGS = (("a_volume", 0.3), ("a_amp_eg_attack", 0.75))
GLIDE = 200  # milliseconds, for a fifth


def shape(audio: Audio) -> Audio:
    """The level of each octave, look by look, in dB."""
    mono = np.asarray(audio).mean(0)
    looks = np.stack([mono[at : at + 4096] for at in range(0, RATE, 4096)]) * np.hanning(4096)
    power = np.abs(np.fft.rfft(looks)) ** 2
    return 10 * np.log10(np.add.reduceat(power, 2 ** np.arange(1, 11), axis=1) + 1e-4)


def pitch(audio: Audio, at: float) -> float:
    begin = round(at * RATE)
    some = np.asarray(audio).mean(0)[begin : begin + 2400] * np.hanning(2400)
    power, hertz = np.abs(np.fft.rfft(some, 1 << 17)), np.fft.rfftfreq(1 << 17, 1 / RATE)
    power[(hertz < 400) | (hertz > 800)] = 0
    return 69 + 12 * np.log2(hertz[power.argmax()] / 440)


def main() -> bool:
    song, good = Song("settings", 60), True
    for name in PATCHES:
        song.track(name, Surge(f"patches_factory/{name}")).note(0, "C4", 1, 100)
        for what, value in SETTINGS:
            kind = Surge(f"patches_factory/{name}", set=((what, value),))
            song.track(f"{name} {what}", kind).note(0, "C4", 1, 100)
    sine = "patches_3rdparty/Cybersoda/Leads/Funky Sine"
    for name, glide in (("steps", 0), ("slides", GLIDE)):
        song.track(name, Surge(sine, glide=glide)).line(0, "C5:1~ G5:1~ C5:1", 100)
    takes = render(song, say=lambda _: None, raw=True)
    for name in PATCHES:
        for what, _ in SETTINGS:
            far = np.abs(shape(takes[name]) - shape(takes[f"{name} {what}"])).mean()
            good &= bool(far > 3)
            print(f"[{'ok  ' if far > 3 else 'FAIL'}] {name}, {what}: {far:.1f} dB away")
    for name, halfway in (("steps", 79.0), ("slides", 75.5)):
        said = pitch(takes[name], 1 + GLIDE / 2000 - 0.025), pitch(takes[name], 1.6)
        fine = abs(said[0] - halfway) < 1 and abs(said[1] - 79) < 0.2
        good &= fine
        print(
            f"[{'ok  ' if fine else 'FAIL'}] {name}: {said[0]:.1f} on the way, {said[1]:.1f} there"
        )
    return good


if __name__ == "__main__":
    sys.exit(not main())
