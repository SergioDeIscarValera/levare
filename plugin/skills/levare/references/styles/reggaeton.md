# Reggaeton

88 to 100 BPM, most of them near 95. Minor. Two and a half to three and a half minutes. One pattern of the drums from the first drop to the end, and all the art is in what comes in and goes out over it. Dembow, the Dominican kind, is the same pattern at 110 to 125 with a voice and hardly anything else.

```python
from levare.drums import Drums
from levare.engine import Sfz, Surge
from levare.score import Song, chord, voiced

song = Song("Dembow", 95, "A minor")
at = song.form(("verse", 8), ("hook", 8))
CHORDS = ["Am", "F", "C", "G"] * 4
drums = Drums(song, "dembow")
for bar in range(16):
    drums.steps(
        bar * 4,
        kick="X...X...X...X...",
        snare_tight="...x.......x....",  # the dembow: three, three, two, twice in a bar,
        snare="......X.......X.",  # and two snares that answer each other
        hat="x.o.x.o.x.o.x.oo" if bar >= 8 else "-",
    )
bass = song.track("bass", Sfz("808 Bass"))
hook = song.track("hook", Surge("patches_factory/Plucks/Clean"))
pad = song.track("pad", Surge("patches_factory/Pads/MKS-70 Warm Pad"))
near = []
for bar, name in enumerate(CHORDS):
    beat, root = bar * 4, chord(name, 1)[0]
    near = voiced(name, near, 57, 74)
    pad.note(beat, near, 4, 64)
    for on, long in ((0, 0.7), (0.75, 0.7), (1.5, 0.45), (2, 0.7), (2.75, 0.7), (3.5, 0.45)):
        if bar >= 8 or on in (0, 1.5, 2.75):  # the verse leaves holes
            bass.note(beat + on, root, long, 108 if on in (0, 2) else 96)
TUNE = "E5:.75 E5:.75 D5:.5 C5:.75 D5:.75 A4:.5 | -:.75 C5:.75 D5:.5 C5:1 -:1 | "
TUNE += "E5:.75 E5:.75 G5:.5 E5:.75 D5:.75 C5:.5 | -:.75 D5:.75 C5:.5 B4:1 -:1"
hook.line(at["hook"], TUNE, 104)
hook.line(at["hook"] + 16, TUNE, 108)
```

- **The dembow**: a kick on every beat, and a snare three and six sixteenths after one and after three. It does not change in the whole song: what changes every eight bars is who says it, the two snares, a rim, a clap or a timbal.
- **Less is the arrangement**: guitar or pluck alone for the first four bars, voice and drums with holes in the bass, then the hook with everything. Every eight bars something goes and something else comes. Two bars before a hook the kick stops, the filter closes and the last beat is empty.
- **The bass** is an 808 or a sine, long, and it walks with the three-three-two or with the kick, never in eighths. One note for each chord. It gives way to the kick, `Duck("kick", 5, 90)`, or both are mud.
- **Harmony**: four chords, i VI III VII or i iv VII III, a bar for each, the whole song. The "perreo", the hard part, has none: drums, a riff of the bass with a flat second and a shout.
- **The hook** is three to five notes in the time of the dembow, and it comes back until nobody can forget it: a pluck, a marimba, a nylon guitar, a flute, a voice cut in pieces with `chop`. The same tune changes instrument from one hook to the next.
- **What says that it is of now**: a guitar in a narrow band, `low_cut(400)` and `high_cut(3500)`, that opens at the drop; a voice an octave up under the lead; a slow half, once, with the kick at half time.
- **Mix**: kick 8, snares 8, hook 8, bass 6, pad 5, hats 5. A digit is what the ear hears, and an ear hears little at 50 Hz: a sub at 8 is 20 dB too much. Dry: one small room, and echo only at the end of a phrase. `genre="hiphop"`, -9 LUFS.
- **What spoils it**: swing, a fill of toms, a ride, a crash every eight bars, chords in the low register, a kick with a long tail under an 808.
