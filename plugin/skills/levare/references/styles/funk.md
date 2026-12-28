# Funk

95 to 116 BPM, one chord for a long time. A bar has sixteen places, and the art is in who is silent in each. What makes it sound easy is the hole in the third beat; what makes it rich is that every two bars one of the players says something else.

```python
from levare.band import harmony, stop
from levare.drums import Drums
from levare.engine import Sfz
from levare.score import Song

song = Song("Funk", 102, "E minor")
at = song.form(("groove", 8), ("horns", 8))
feel = {"swing": 1.15, "grid": 0.5}
drums = Drums(song, "vintage", {"kick": "rock"}, **feel)
bass = song.track("bass", Sfz("03-babyblue_all"), late=5, **feel)
chank = song.track(
    "chank", Sfz("07-black_twang", release=0.04), **feel
)  # through fx.wah(touch=True)
pick = song.track("pick", Sfz("emily_clean", release=0.05), late=4, **feel)
clav = song.track("clav", Sfz("TX81Z - Clavisynth", release=0.03), **feel)
trumpet, tenor, trombone = (song.track(name, Sfz(long, short=short), late=5, **feel) for name, long, short in (
    ("trumpet", "TrumpetSus", "TrumpetStac"),
    ("tenor", "Tenor Saxophone - Non-Vibrato", "Tenor Saxophone - Staccato"),
    ("trombone", "TromboneSus", "TromboneStac")))  # fmt: skip
# Four bars that go round: said, answered, said again, and the way back.
LOW = [
    "E1:.5! -:.25 E1:.25 G1:.25 -:.25 A1:.25 B1:.25 -:1 D2:.25 E2:.25 -:.5",
    "E1:.5! -:1.75 E2:.25 D2:.25 B1:.25 -:.25 A1:.25 G1:.25 -:.25",
    "E1:.5! -:.25 E1:.25 G1:.25 -:.25 A1:.25 B1:.25 -:1.25 G2:.25 E2:.25 -:.25",
    "E1:.5! -:.5 D2:.25 -:.25 B1:.25 A1:.25 -:.5 G1:.25 G#1:.25 A1:.25 A#1:.25 B1:.25 D2:.25",
]
HAND = ["-..xX.x...x.xxX.", "-.xX..x.......xx", "-..xX.x...x.xxX.", "-.xX..xX......X."]
CLAV = [
    "-:1.25 G3:.25 G#3:.25 -:.25 B3:.25 D4:.25 -:1.5",
    "-:2.75 D4:.25 B3:.25 A3:.25 G3:.25 -:.25",
    "-:1.25 G3:.25 G#3:.25 -:.25 B3:.25 D4:.25 -:1 E4:.25 D4:.25",
    "-:.75 D4:.25 E4:.25 -:2.75",
]
for bar in range(16):
    beat, two = song.bar(bar + 1), bar % 4
    bass.line(beat, LOW[two], 104, gate=0.75)
    chank.strums(
        beat, ["E3 G#3 D4 F#4 B4".split()], HAND[two].replace("X", "u"), step=0.25, velocity=88
    )
    clav.line(beat, CLAV[two], 92, gate=0.6)
    if bar >= 4:  # one string, damped, always the same and always between the others
        pick.line(
            beat,
            "-:.5 E4:.25 -:.25 D4:.25 -:.75 E4:.25 -:.75 B3:.25 -:.25 D4:.25 -:.25",
            74,
            gate=0.5,
        )
drums.play(
    0,
    7,
    kick="X..x..x...x..x..X.x.......x..x..",
    snare="....X..g.g..X..g",
    hat="x.x.x.x.x.x.x.x.",
    style="funk",
)
drums.play(
    song.bar(9),
    7,
    kick="X..x..x...x..x..X.x.......x..x..",
    snare="....X..g.g..X..g",
    hat="x.x.x.x.x.x.x.x.",
    style="funk",
    take=1,
)
for beat in (
    song.bar(8),
    song.bar(16),
):  # everybody strikes the one and shuts up, and the drums bring it back
    stop(song, beat + 0.5, 3.5)
    drums.steps(beat, kick="X.........x.....", snare="..........x.xxXX")
drums.hit("crash", at["horns"], 100)
harmony(
    [trumpet, tenor, (trombone, -12)], at["horns"],
    "-:4 | -:2.5 B4:.25 D5:.25 E5:.5! -:.5 | -:4 | -:1.5 G5:.25! -:.25 E5:.25 D5:.25 E5:1.5"
    "| -:4 | -:2.5 B4:.25 D5:.25 E5:.5! -:.5 | D5:.25 -:.25 E5:.25! -:3.25 | E5:.25! -:3.75",
    "E7 | " * 7 + "E7", velocity=100,
)  # fmt: skip
```

- **The one**: all fall together on it, and nowhere else in the bar. Then the bass says five or six short notes and leaves a whole beat; the next bar answers, and the fourth comes back by semitones.
- **Two guitars, and none plays chords**: one scratches dead strings, with two chords a bar that speak, `wah(touch=True)`, hard to a side; the other, on the other side, says the same three damped notes for ever. The clavinet, low, never coincides with them.
- **Drums**: a human with ghost notes, the hat in eighths: in sixteenths it paints every hole.
- **Horns** answer: a short run at the end of the second bar, and a rest as long. In a chorus, one long note that swells and `fall`s.
- **It gets rich by turns and not by layers**: every eight bars something goes and something else comes. Bass and drums, a guitar that joins, a clavinet alone with the kick, a break, a solo over half the band. Never ten things that go on together.
- **Stops**: every eight bars all hit the one and one goes on alone, a fill, a lick, a slide of the bass. It is the loudest thing in funk.
- **Harmony**: one ninth chord, a bridge a fourth up, and back.
- **Mix**: dry. Bass 8, kick and snare 7, hats 3, guitars 6 and 4, clavinet 5, horns 6; short room, short plate: a tail fills what cost so much to empty. `genre="funk"`, -14.
- **What spoils it**: everybody in sixteenths, a bass that holds, a solo that never ends, pads.
