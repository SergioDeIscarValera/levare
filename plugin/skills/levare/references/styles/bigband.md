# Big band and swing

For dancing, 140 to 180 BPM; ballads at 70, and flag wavers at 220. Four sections that talk to each other: saxes, trumpets, trombones and rhythm. Forget the 6 to 14 parts: there are twenty, and never all of them at once but in the shout.

```python
from dataclasses import replace

from levare.band import brass, catch, harmony
from levare.breath import swinging
from levare.drums import Drums
from levare.engine import Sfz
from levare.score import Song
from levare.trio import comp, four, walk

BPM = 168
song = Song("Swing", BPM, "Eb major")
at = song.form(("tune", 8), ("shout", 8))
CHORDS = "Eb6 | C7 | Fm7 | Bb7 | Eb7 | Ab7 | Eb6 C7 | Fm7 Bb7"


def section(name, count, *which):
    return [
        song.track(
            f"{name} {i + 1}", replace(which[i % len(which)], player=i), late=4 + 3 * i, swing=1.8
        )
        for i in range(count)
    ]


saxes = section("sax", 3, *(Sfz(f"MTG {name} Sax.sfz") for name in ("Alto", "Tenor", "Baritone")))
trumpets = section("trumpet", 3, Sfz("TrumpetSusVib"), Sfz("TrumpetSus"))
bones = section("trombone", 3, Sfz("TromboneSus", fingers=3))
bass = song.track("bass", Sfz("d_smolken_rubner_bass_pizz"), swing=2)
guitar = song.track("guitar", Sfz("Shinyguitar/Programs/main.sfz", release=0.06))
piano = song.track("piano", Sfz("salamander"), swing=swinging(BPM))
drums = Drums(song, "jazz", swing=2)
RIFF = "-:.5 Bb4:.5 C5:.5 Bb4:.5 Eb5:.5! -:1 Gb4:.5~ | G4:2! -:2 | "
harmony(
    saxes, at["tune"], RIFF * 3 + "Eb5:1.5 C5:.5~ C5:1 -:1 | -:4", CHORDS, 92, slide=[4, 12, 20]
)
harmony(trumpets, at["tune"] + 28, "-:1 Ab4:.5! -:.5 Bb4:.5! -:1.5", "Fm7 Bb7", 96)  # the answer
SHOUT = "Eb5:.5! -:1 G5:.5~ G5:1 -:1 | -:.5 G5:.5! -:.5 Bb5:.5! -:2 | "
brass(trumpets, bones, at["shout"], SHOUT * 3 + "Ab5:4! | G5:4!", CHORDS)
trumpets[0].shake(at["shout"] + 24)
for horn in (*trumpets, *bones):
    horn.fall(at["shout"] + 28)
harmony(saxes, at["shout"], "-:3 Bb4:.5 C5:.5~ | C5:3 -:1 | " * 4, CHORDS, 88)
for start in at.values():
    bass.line(start, walk(CHORDS, "Eb", seed=start), 92)
    four(guitar, start, CHORDS)
    comp(piano, start, CHORDS, "Eb", busy=2, bpm=BPM)
    drums.play(
        start, 8, style="jazz", kick="x...x...x...x...", ride="x...x.xxx...x.xx", tom_low="-"
    )
catch(
    drums, *(at["shout"] + b for b in (0, 1.5, 4.5, 5.5, 8, 9.5, 12.5, 13.5)), crash=[at["shout"]]
)
```

- **The tune is a riff** of two bars, said three times and answered: saxes ask, brass behind mutes answers in the hole, or the other way round. Somebody can sing it after one chorus.
- **Voices**: `harmony` for a section, close together; `brass` for all the brass; everybody in octaves for the last hook. Slide into the long notes from a semitone under, `fall` off the end of the short loud ones, `shake` the top one, and `breathe` each section as if it were one player.
- **Nobody is a copy**: a section on one recording sounds like an accordion. Give each player another instrument, or `fingers=3` and a `player` of its own, a `late` of its own from 3 to 14 ms, and a detune of 4 to 8 cents, `t.bend((0, 0.06))`.
- **Rhythm section**: `walk`, `four`, felt and not heard, `heard` 2, a pianist who hardly plays, hats on 2 and 4, a kick that is feathered. The drummer sets up each hit of the band half a beat before and catches it.
- **Form**: 32 bars, AABA. Intro with the hook, the tune, a solo over riffs behind, a whispered chorus, the shout, a fourth higher and as loud as it goes, eight bars of drums, the tune once more, and three goodbyes.
- **Harmony**: sixths at home and not major sevenths, dominants with ninths, a diminished on the way back.
- **Mix**: `genre="bigband"`, -14. A real room for all of them, saxes a little left, brass right and behind. No compressor that anybody notices.
- **What spoils it**: block chords in the keys, a bass in two under the shout, twelve horns all the time.
