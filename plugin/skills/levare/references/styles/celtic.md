# Celtic, a jig

144 BPM with each beat in three, in the dorian mode. A big frame drum is the boss, a harp gives it air, and one tune goes round while somebody else comes in to dance each time. Slower, 110 to 126, for a session in a pub.

```python
import re

from levare.engine import Sfz
from levare.score import Song

E = 1 / 3  # an eighth: twelve in a bar
song = Song("Jig", 144, "D dorian", beats_per_bar=4)
at = song.form(("harp", 8), ("fiddle", 8), ("all", 8))
T = song.track
drum = T("drum", Sfz("Frame Drum.sfz", tuned=False))
edge = T("small drum", Sfz("Frame Drum.sfz", tuned=False))
drum.bend((0, -2), (0.01, -2))
harp = T("harp", Sfz("Folk Harp.sfz", fingers=3, player=1))
strum = T("strumstick", Sfz("Strumstick.sfz", fingers=3, player=1), late=2)
lead = T("tune harp", Sfz("Folk Harp.sfz", fingers=3, player=2))
fiddle = T("fiddle", Sfz("SViolinVib", short="SViolinSpic"), late=4)
flute = T("flute", Sfz("Solo Flute.sfz"), late=8)
whistle = T("whistle", Sfz("PiccoloSus.sfz"), late=6)
# two bars, a digit is 2.5 dB: one and seven, a run in from the last eighth, chatter between
DRUM = "8.10..8..2.7" + "9.32.18320.7"
RING = {"D": ("A4", "D5", "F5"), "C": ("G4", "C5", "G5")}
WIDE = {
    "D": ["D3", "A3", "D4", "F4", "A4", "D5", "F5"],
    "C": ["C3", "G3", "C4", "G4", "C5", "E5", "G5"],
}
for bar in range(24):
    here, name = bar * 4, "DDDDDDCD"[bar % 8]
    for i in range(12):
        if (digit := DRUM[bar % 2 * 12 + i]) != ".":
            hard = 118 - (9 - int(digit)) * 8.5
            if hard > 80:
                drum.note(here + i * E, 61 if digit == "9" else 62, 0.6, hard)
            edge.note(here + i * E, 65, 0.3, 58 + int(digit) * 6)
    low, high, top = RING[name]
    for i, keys in (
        ((0, [low, high]), (6, top), (8, high)) if bar % 2 else ((0, [low, top]), (6, high))
    ):
        harp.note(here + i * E, keys, 3, 70)
        strum.note(here + i * E, keys, 3, 64)
    if bar % 4 == 0:  # the hand goes over all the strings: the tenth eighth, and the one
        for start, hard in ((here - 3 * E, 104), (here, 98)):
            if start >= 0:
                harp.strums(start, [WIDE[name]], "d", step=2.4, velocity=hard, ms=16)
                strum.strums(start, [WIDE[name][1:]], "d", step=2.4, velocity=hard - 4, ms=16)
TUNE = (
    "A5:3r G5:1 E5:2 D5:4 E5:2 | G5:3c E5:1 D5:2 B4:6m | A4:2 B4:1 D5:3c E5:4 G5:2 | A5:8r -:3 G5:1 |"
    "A5:3c G5:1 E5:2 D5:4 E5:2 | G5:3r A5:1 B5:2 A5:6m | C6:3c B5:1 G5:2 E5:4r G5:2 | D5:8c -:4"
)
TUNE = re.sub(r":(\d)", r":\1/3", TUNE)
lead.line(at["harp"], TUNE, 92)
for start in (at["fiddle"], at["all"]):
    fiddle.line(start, TUNE.replace("r", "m"), 96)
flute.line(at["all"], TUNE, 98)
whistle.line(at["all"], TUNE.replace("c", ""), 94, up=12)
```

- **The strings are the air and not the motor.** Two or three high notes in a bar, let to ring, and one big strum over all of them every four bars, 10 dB over the rest. With a hand on every eighth the same base was sent back as "heavy going".
- **The drum** is the loudest of all, and its weight is at 60 to 110 Hz: `Channel(5, fx=[fx.damp(1.4), fx.bell(54, 8, 0.9), fx.bell(112, 9, 1)])`. Under the turn it fills, for one bar of four.
- **Each round somebody comes in**: harp, fiddle with a cello that holds D and A, the turn in G and D with an accordion, flute, two at once, then harp and flute nearly alone, four bars of drum, all of them, and `up=12` in a whistle over the top.
- **They all say the same tune**, and each one has the ornaments where the other has none: `c`, `r`, `m`. The end of every four bars is empty, for the strum, and an eighth leads in.
- **Mix**: harp and strumstick with a light `compress(-26, 1.7, 12, 200)`, wide, in `Musikvereinsaal` at -7. No high shelf cut under a fiddle: it turns into a saxophone. `genre="folk"`, -16.
- **What spoils it**: chords on each beat, a kit, a bass guitar, a solo.
