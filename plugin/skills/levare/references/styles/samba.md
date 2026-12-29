# Samba, bossa and baião

Samba 96 to 104 BPM, felt in two: each beat here is one step of the dance, four sixteenths. Bossa 60 to 72 to the same step, written at 120 to 144. Baião 100 to 116. With the drums of the street it is [another page](carnival.md).

```python
from levare.drums import Drums
from levare.engine import Sfz
from levare.guitarist import shapes
from levare.score import Song, chord

song = Song("Samba", 100, "D major")
at = song.form(
    ("samba", 8),
)
CHORDS = ["D69", "B7b9", "Em9", "A13", "D69", "D7", "Gmaj7", "A13"]
drums = Drums(song, "jazz-full", grid=0.5, swing=1.12)
surdo = song.track("surdo", Sfz("Bass Drum 1", tuned=False))
cavaco = song.track("cavaco", Sfz("Ukulele"), grid=0.5, swing=1.12)
guitar = song.track("guitar", Sfz("SpanishClassicalGuitar", fingers=3), grid=0.5, swing=1.12)
flute = song.track("flute", Sfz("FluteSusVib"), grid=0.5, swing=1.12)
for bar in range(0, 8, 2):
    drums.steps(
        song.bar(bar + 1),
        shaker="xooxxooxxooxxoox xooxxooxxooxxoox",  # the ganza, that never stops
        tambourine="x..xx.x.x..xx.x. x..xx.x.x..xx.xx",
        sidestick="x.x.x.xx.x.x.xx. x.xx.x.x.x.xx.x.",  # the tamborim
        conga="..o...oo..o...xx ..o...oo..o...xx",
        kick="x..xx..xx..xx..x x..xx..xx..xx..x",
    )
grips = [keys for _, keys in shapes(" | ".join(CHORDS))]
for bar, name in enumerate(CHORDS):
    beat, root = song.bar(bar + 1), chord(name, 2)[0]
    for half in (0, 2):
        surdo.note(beat + half, "C4", 0.3, 62)  # the drum that is stopped
        surdo.note(beat + half + 1, "C4", 1, 116)  # and the one that rings, on two
        guitar.note(beat + half, root if half == 0 else root + 7 - 12 * (root > 45), 0.9, 90)
    for step, mark in enumerate("x.xx.x.x.x.xx.x."):
        if mark == "x":
            guitar.note(beat + step / 4, grips[bar][-3:], 0.2, 64)
            cavaco.strum(beat + step / 4, [key + 12 for key in grips[bar][-2:]], 0.18, 80, ms=7)
flute.line(0, "-:.5 A5:.25 B5:.25 A5:.5 F#5:.75 E5:.25 D5:1.5~ | D5:1 -:3 | "
              "-:.5 G5:.25 A5:.25 G5:.5 E5:.75 D5:.25 B4:1.5~ | B4:1 -:3", 88)  # fmt: skip
```

- **The weight is on two.** One is soft and stopped, two is the big surdo that rings: whoever puts the heavy drum on one writes a march. A third surdo fills between them at the end of the phrase.
- **What never stops** is the sixteenth, from the ganza and the pandeiro, strong, weak, weak, strong. It leans, neither even nor in thirds: `grid=0.5, swing=1.1 to 1.2`.
- **The tamborim** says the two bars, `x.x.x.xx.x.x.xx.` and its turn, and the cavaquinho and the right hand of the guitar say the same: who disagrees with it is heard.
- **Harmony** of songs, rich: 6/9, ninths, thirteenths, a diminished between two chords, ii V everywhere, the IV minor.
- **Bossa** is a samba for one guitar: thumb on one and three, fingers on the tamborim, `pick(..., "bossa")`, brushes or a side stick, no surdo, and a tune that is nearly spoken, off the beat. It comes in two: the quiet one, of warm chords, that can do without drums for a whole section, and the one that sways, happy and playful, where a shaker or a stick is there in every bar, the piano answers the bass in the holes, and whole beats stay empty: that one moves twice as much between its soft moments and its loud ones.
- **Baião**: `kick="x..x..x.x..x..x."`, triangle in sixteenths open on the "and", accordion, and a scale with a flat seventh and a sharp fourth at once.
- **Mix**: near and dry, cuíca and whistles far to a side. `genre="latin"`, -13.
- **What spoils it**: a kick on every beat of a disco, a crash, a salsa piano. It is another country.
