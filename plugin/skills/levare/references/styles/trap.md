# Trap

Written at 130 to 160 BPM and felt at half of it. Minor, or with the flat second of the phrygian. Two to three minutes, and the loop is two or four bars long. The 808 is the bass, the kick and half of the tune.

```python
from levare.drums import Drums
from levare.engine import Sfz, Surge
from levare.score import Song

song = Song("Trap", 140, "F minor")
at = song.form(("verse", 8), ("hook", 8))
drums = Drums(song, "808")
low = song.track("808", Sfz("808 Bass", glide=80))
bell = song.track("bell", Surge("patches_factory/Plucks/Magic Music Box"))
keys = song.track("keys", Sfz("Upright Piano, Knight"))
LOOP = "C5:1.5 Ab4:1.5 Db5:1 | C5:3 -:1 | Db5:1.5 Bb4:1.5 Gb4:1 | E4:3 -:1"
CHORDS = "F3+Ab3+C4:4 | F3+Ab3+C4:4 | Gb3+Bb3+Db4:4 | E3+G3+C4:4"
# It ends before the clap and comes back off the beat; what is tied slides.
BASS = "F1:1.5 -:1 F1:.75 F1:.75 | -:.5 F1:1.25 -:.25 F1:.5~ F2:.5~ F1:1 | "
BASS += "Gb1:1.5 -:1 Gb1:.75 Gb1:.75 | C2:1.5 -:1 C2:.5~ C3:.5~ C2:.5"
HATS = ["X.o.x.o.X.o.x.oo", "X.o.x.o.X.o.x...", "X.o.x.oox.o.X.o.", "X.o.x.o.X.o....."]
for start in (0, 16, 32, 48):
    keys.line(start, CHORDS, 58)
    bell.line(start, LOOP, 88)
    if start < 32:
        continue
    low.line(start, BASS, 112)
    for bar in range(4):
        beat = start + 4 * bar
        drums.steps(beat, snare="........X.......", clap="........X.......", hat=HATS[bar])
    drums.roll("hat", start + 7, 1, 6, (52, 100))  # one beat in sixes, that grows
    drums.roll("hat", start + 15, 0.5, 3, (96, 74))
    drums.roll("hat", start + 15.5, 0.5, 6, (56, 106))
for note in low.notes:
    drums.hit("kick", note.start, 108) if note.pitch < 40 else None
```

- **The clap** falls on the third beat of each bar as it is written, alone, always there. All the rest moves around it.
- **The 808** plays few notes, long, on the root: one on the beat and two that lean towards the next bar. A hole before the clap makes both of them hit. Once in four bars it slides an octave: `Sfz("808 Bass", glide=80)` and a `~`. The kick is only the click of its attack.
- **The hats** run in eighths or in sixteenths with a loud one in four, and a `roll` breaks them once or twice in four bars, in threes, in sixes, in eights, growing or falling. The same roll in every bar is a sewing machine.
- **The loop** is a bell, a worn piano, a choir, a flute: five notes, a semitone somewhere, much room, and dark, `high_cut(5000)`. It is there from the first second and it goes out in the last bars, alone.
- **Chords** are two notes, or none. Bare fifths through a `saturate` sound as a major chord, because distortion makes the third by itself: write the minor one, or keep them out of it.
- **Arrangement** by taking away: loop alone, loop with 808 and drums, a verse with hats and holes for whoever raps, a hook where a second line doubles the bell an octave up, two bars without a kick before each hook, one beat of nothing.
- **Mix**: 808 at 7 through `saturate`, which is what a telephone hears of it, clap 8, kick 6, hats 5, loop 6, and what is behind at 3. `Duck("kick", 3, 60)` on the 808. `genre="hiphop"`, -9 LUFS.
- **What spoils it**: a bass that walks, a snare on two and four at the written speed, a ride, a chord that changes on every bar, reverb on the 808.
