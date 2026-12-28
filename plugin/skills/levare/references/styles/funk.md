# Funk

95 to 116 BPM, one chord for a long time. A bar has sixteen places, and the art is in who is silent in each: the hole in the third beat makes it easy, and somebody who says another thing every two bars makes it rich.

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
chank = song.track("chank", Sfz("07-black_twang", release=0.04, fingers=3), **feel)
dead = song.track("dead", Sfz("07-black_twang", controls=((70, 127),)), **feel)  # damped
pick = song.track("pick", Sfz("emily_clean", release=0.05), late=4, **feel)
clav = song.track("clav", Sfz("TX81Z - Clavisynth", release=0.03), **feel)
trumpet, tenor, trombone = (song.track(name, Sfz(long, short=short), late=5, **feel) for name, long, short in (
    ("trumpet", "TrumpetSus", "TrumpetStac"),
    ("tenor", "Tenor Saxophone - Non-Vibrato", "Tenor Saxophone - Staccato"),
    ("trombone", "Solo Trombone", "TromboneStac")))  # fmt: skip
# Four bars that go round: said, answered, said again, and the way back.
LOW = [
    "E1:.5! -:.25 E1:.25 G1:.25 -:.25 A1:.25 B1:.25 -:1 D2:.25 E2:.25 -:.5",
    "E1:.5! -:1.75 E2:.25 D2:.25 B1:.25 -:.25 A1:.25 G1:.25 -:.25",
    "E1:.5! -:.25 E1:.25 G1:.25 -:.25 A1:.25 B1:.25 -:1.25 G2:.25 E2:.25 -:.25",
    "E1:.5! -:.5 D2:.25 -:.25 B1:.25 A1:.25 -:.5 G1:.25 G#1:.25 A1:.25 A#1:.25 B1:.25 D2:.25",
]
PICK = "-:.5 E4:.25 -:.25 D4:.25 -:.75 E4:.25 -:.75 B3:.25 -:.25 D4:.25 -:.25"
CHORD = ["-...u.........u.", "-..u............", "-...u.........u.", "-..u...u......u."]
DEAD = ["-..x..x...x.xx..", "-.x...x.......xx", "-..x..x...x.xx..", "-.x...x........."]
CLAV = [
    "-:1.25 G3:.25 G#3:.25 -:.25 B3:.25 D4:.25 -:1.5",
    "-:2.75 D4:.25 B3:.25 A3:.25 G3:.25 -:.25",
    "-:1.25 G3:.25 G#3:.25 -:.25 B3:.25 D4:.25 -:1 E4:.25 D4:.25",
    "-:.75 D4:.25 E4:.25 -:2.75",
]
for bar in range(16):
    beat, two = song.bar(bar + 1), bar % 4
    bass.line(beat, LOW[two], 104, gate=0.75)
    chank.strums(beat, ["D4 F#4 G#4 B4".split()], CHORD[two], step=0.25, velocity=88)
    dead.strums(beat, ["B2 E3 A3 D4".split()], DEAD[two], step=0.25, velocity=88)
    clav.line(beat, CLAV[two], 92, gate=0.6)
    if bar >= 4:  # one string, always the same and always between the others
        pick.line(beat, PICK, 74, gate=0.5)
KICK, SNARE = "X..x..x...x..x..X.x.......x..x..", "....X..g.g..X..g"
for take, start in enumerate(at.values()):
    drums.play(start, 7, kick=KICK, snare=SNARE, hat="x.x.x.x.x.x.x.x.", style="funk", take=take)
    # Everybody strikes the one and shuts up, and the drums bring it back.
    stop(song, start + 28.5, 3.5)
    drums.steps(start + 28, kick="X.........x.....", snare="..........x.xxXX")
drums.hit("crash", at["horns"], 100)
harmony(
    [trumpet, tenor, (trombone, -12)], at["horns"],
    "-:4 | -:2.5 B4:.25 D5:.25 E5:.5! -:.5 | -:4 | -:1.5 G5:.25! -:.25 E5:.25 D5:.25 E5:1.5"
    "| -:4 | -:2.5 B4:.25 D5:.25 E5:.5! -:.5 | D5:.25 -:.25 E5:.25! -:3.25 | E5:.25! -:3.75",
    "E7 | " * 7 + "E7", velocity=100,
)  # fmt: skip
```

- **The one**: all fall together on it, and nowhere else. Then the bass says five or six short notes and leaves a whole beat; the next bar answers, and the fourth comes back by semitones.
- **Two guitars, and none plays chords**: one scratches dead strings, with two chords a bar that speak, of four notes. Both its tracks through `[fx.wah(touch=True), fx.amp(3, 0, "Direct Cabinet N3")]`, hard to a side: with no amplifier it is heard as a synth. The other, opposite, says the same three notes for ever. The clavinet, low, never coincides with either.
- **Drums**: a human with ghost notes, the hat in eighths: in sixteenths it paints every hole.
- **Horns** answer: a short run at the end of the second bar, and a rest as long. In a chorus, one long note that swells and `fall`s.
- **Rich by turns, not by layers**: every eight bars something goes and something else comes: a guitar joins, a clavinet alone with the kick, a break, a solo over half the band.
- **Stops**: every eight bars all hit the one and one goes on alone: a fill, a lick, a slide of the bass.
- **Harmony**: one ninth chord, a bridge a fourth up, and back.
- **Mix**: dry. Bass 8, kick and snare 7, hats 3, guitars 6 and 4, clavinet 5, horns 6; `fx.bell(850, 9, 0.6)` on this bass; short room, short plate: a tail fills what cost so much to empty. `genre="funk"`, -14.
- **What spoils it**: everybody in sixteenths, a bass that holds, a solo that never ends, pads.
