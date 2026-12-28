# Disco, and what came out of it

112 to 124 BPM, minor or dorian. Real players at the time of a machine: the drums of a person, a bass that jumps octaves, guitars that scratch, and strings that throw themselves from the top. Nu-disco and french house are the same at 118 to 124, with one bar of a record that goes round through a filter.

```python
from levare.band import harmony
from levare.drums import Drums
from levare.engine import Sfz
from levare.score import Song, chord

song = Song("Disco", 118, "E minor")
at = song.form(("groove", 4), ("strings", 4))
CHORDS = ["Em9", "A13", "Dmaj9", "Cmaj7"] * 2
drums = Drums(song, "vintage", {"kick": "rock"})
bass = song.track("bass", Sfz("03-babyblue_all"), late=4)
scratch = song.track("scratch", Sfz("emily_clean"))
violins, violas, low = (
    song.track(name, Sfz(which))
    for name, which in (
        ("violins", "ViolinEnsSusVib"), ("violas", "ViolaEnsSusVib"), ("cellos", "CelloEnsSusVib")
    )
)  # fmt: skip
drums.play(0, 8, kick="X...X...X...X...", snare="....X.......X...", hat_open="..x...x...x...x.")
for bar, name in enumerate(CHORDS):
    beat, root = song.bar(bar + 1), chord(name, 1)[0]
    root += 12 if root < 28 else 0
    for step, up, how in ((0, 0, 108), (2, 12, 84), (4, 0, 100), (6, 12, 88), (7, 12, 70),
                          (8, 0, 104), (10, 12, 84), (12, 0, 96), (14, 12, 92), (15, 10, 74)):  # fmt: skip
        bass.note(beat + step / 4, root + up, 0.22, how)
    top = [key + 12 for key in chord(name, 3)[1:4]]
    for step, mark in enumerate("x.gx.gx.g.x.gxg."):  # two chords that speak, the rest is the hand
        if mark != ".":
            scratch.strum(
                beat + step / 4, top, 0.12, 88 if mark == "x" else 40, ms=8, up=step % 2 > 0
            )
harmony(
    [violins, (violas, -12), low], at["strings"],
    "B5:.25 A5:.25 G5:.25 F#5:.25 E5:3 | -:.5 G5:.5! F#5:1.5 E5:1.5 | F#5:4 | E5:3 -:1",
    " | ".join(CHORDS[:4]), velocity=92,
)  # fmt: skip
```

- **The bass** is the tune that people dance to: root and octave in eighths or sixteenths, a run of the scale into the next chord, holes on the fourth beat now and then. `heard` 8.
- **Drums**: four on the floor with a soft kick, open hat on every "and", clap over the snare, a tambourine in the chorus, congas behind. A break with drums, bass and hands alone, at two thirds.
- **Strings** in unison and octaves, not in chords: runs of sixteenths that fall into a long note, and stabs with the horns. They answer the tune, and are quiet when it speaks.
- **Guitars**: one scratches sixteenths through `wah()` or dry, hard to one side; another, on the other, plays a line of single muted notes. An electric piano with `tremolo` in the middle.
- **Harmony**: two or four chords with sevenths and ninths that go round, ii V in minor; up a semitone or a tone at the end.
- **French touch**: write one bar of the band, `chop` it, `loop` it, and the piece is the `sweep` of a filter over it, with a kick that pushes it down 6 dB.
- **Mix**: warm, `genre="funk"`, -12 to -10. Strings through a plate, the rest dry.
- **What spoils it**: a techno kick, a snare of rock, chords of three notes, strings that hold pads.
