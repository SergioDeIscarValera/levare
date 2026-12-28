# Battle

An orchestra in one long rise. 228 BPM in bars of six, and of four where it opens or marches. The strings are an engine that never stops, the tune is those same notes said very slowly, and the brass waits for the end to say it.

```python
import numpy as np

from levare.engine import Sfz
from levare.score import Song, pitch

song = Song("Battle", 228, "D minor", beats_per_bar=6)
at = song.form(("engine", 8), ("drums", 8), ("brass", 8))
luck = np.random.default_rng(7)
T = song.track
low, high, floor = (T(n, Sfz(n)) for n in ("CelloEnsSpic", "ViolaEnsSpic", "ContrabassSpic"))
wood = T("marimba", Sfz("orchestra/VSCO-2-CE-1.1.0/Marimba.sfz", fingers=3))
drone = T("drone", Sfz("CelloEnsTrem"))
boom = T("boom", Sfz("Bass Drum 2.sfz", tuned=False))
rope = T("rope", Sfz("Snare Drum, Rope", tuned=False))
taiko = T("taiko", Sfz("Tom 2.sfz", tuned=False))
tom = T("tom", Sfz("Tom 1.sfz", tuned=False))
bite = T("low brass", Sfz("TromboneStac"))


def hit(track, beat, key, hard, long=0.5):
    hard = float(np.clip(hard + luck.normal(0, 3), 8, 127))
    track.note(beat, key, long, hard, shift=float(luck.normal(0, 4)))


TURN = ("A3", "Bb3", "A3", "F3", "G3", "E3"), ("A3", "Bb3", "C4", "Bb3", "G3", "A3")
# two bars fall on one, walk away and come back running
WAVE = 10, 6, 2, -2, -5, -9, -12, -12, -8, -6, 6, 11
for i in range(24 * 6 * 2):
    beat, off = i / 2, i % 2
    k = i // 2 % 12
    v = (72 if beat < at["drums"] else 94) + WAVE[k] - 4 * off
    top = pitch(TURN[k // 6][k % 6])
    hit(low, beat, 50 if off else top, v)
    hit(floor, beat, 38, v)
    if beat >= at["drums"]:
        hit(high, beat, 62 if off else top + 12, v - 8)
    if not off:
        hit(wood, beat, [top, top + 12], v - 6)
for bar in range(24):
    drone.note(bar * 6, ["D3", "A3"], 5.95, 58 if bar < 8 else 84)
for pair in range(8):
    here = at["drums"] + pair * 12
    for beat, hard in ((0, 120), (2, 104), (4, 96), (6, 84), (8, 92), (10, 114), (11, 120)):
        hit(taiko, here + beat, 64 if beat in (0, 10) else 62, hard, 1)
        if beat != 11:
            hit(rope, here + beat, 64, hard - 4, 1)
    for i in range(12):
        hit(tom, here + i + 0.5, 62 if i % 2 else 64, 78 + WAVE[i])
    hit(boom, here, 62, 122, 4)
    hit(boom, here + 10, 62, 100, 2)
    for beat, up in ((0, 0), (10, 7), (11, 8)):
        hit(bite, here + beat, [38 + up, 50 + up], 98, 0.6)
TUNE = "A4:4 Bb4:2 | A4:6 | F4:4 G4:2 | E4:6 | A4:4 Bb4:2 | C5:6 | G4:4 Bb4:2 | A4:5 -:1"
UNDER = "F4:4 G4:2 | F4:6 | D4:6 | C4:6 | F4:4 G4:2 | A4:6 | D4:4 G4:2 | F4:5 -:1"
for name, text in (("TrumpetSus.sfz", TUNE), ("FHornSus", UNDER)):
    T(name, Sfz(name, fingers=3, player=1), late=8).line(at["brass"], text, 108)
```

- **The base first, alone**: nearly on one chord. The low strings never rest.
- **The floor moves**, twelve seconds a step: D, F# for the tune in the strings, D with one horn and few drums, A with no bows, then B, C, and D with everybody.
- **The brass is kept.** Until two thirds, horns under the strings and short low notes; then the tune in trumpets, trombones and long violins, twice, the second over the top. 250 to 500 Hz comes up 9 dB there and not before.
- **No tune on the semitone of the engine**: where it says A on one, the tune does not say Bb.
- **`arc`**: engine -11, drums -6, tune -4, horn -6, no bows -9, climb -5 and -3, all -0.5, last 1. Then three blows, a breath, one more, and `fx.swell` takes 26 dB off the bows in five seconds.
- **Mix**: 80 to 160 Hz is of the taiko: a bell of -5 there in basses and boom. Celli with 5 dB at 1100, to hear the bow. `pan` 0.4 to 0.7, `fx.width(1.6, 150)`, `Musikvereinsaal` at -9 for who sings and -14 for who strikes. `genre="rock"`, -16 to -13.
- **What spoils it**: synths in place of players, a chord in each bar, brass from the first minute, drums that hit the same in every bar.
