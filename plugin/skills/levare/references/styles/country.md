# Country, bluegrass, folk with a beat

Two ways: a train at 100 to 125 BPM with drums, or bluegrass at 130 to 160 with none, where the mandolin or the banjo is the snare. Major, three chords, a story in 16 bars.

```python
from levare.drums import Drums
from levare.engine import Sfz
from levare.guitarist import shapes
from levare.score import Song, chord

song = Song("Country", 116, "G major")
at = song.form(
    ("verse", 8),
)
CHORDS = ["G", "G", "C", "G", "G", "Em", "D7", "G"]
drums = Drums(song, "brushes")
guitar = song.track("guitar", Sfz("Shinyguitar/Programs/main.sfz", controls=((100, 115),)))
banjo = song.track("banjo", Sfz("Banjo.sfz"))
bass = song.track("bass", Sfz("d_smolken_rubner_bass_pizz"))
twang = song.track("twang", Sfz("EGuitarFSBS-clean bridge 20260807"))
grips = [keys for _, keys in shapes(" | ".join(CHORDS))]
drums.steps(at["verse"], snare="gogxgogxgogxgogX" * 8, kick="x...x...x...x..." * 8)
guitar.strums(at["verse"], grips, "b.dua.du")  # boom, and then the chord
# The five strings of a banjo in open G: the short one is a G that never leaves.
BANJO = {"G": (50, 55, 59, 62, 67), "C": (52, 55, 60, 64, 67), "D7": (50, 57, 60, 62, 67)}
BANJO["Em"] = (52, 55, 59, 64, 67)
banjo.strums(at["verse"], [BANJO[name] for name in CHORDS], "43214321 | 43125312", velocity=100)
for bar, name in enumerate(CHORDS):
    beat, notes = song.bar(bar + 1), chord(name, 2)
    low = notes[0] if notes[0] < 45 else notes[0] - 12
    fifth = low - 5 if low >= 41 else low + 7
    bass.note(beat, low, 0.9, 100)
    bass.note(beat + 2, fifth, 0.9, 92)
twang.line(
    at["verse"],
    "-:2 D4:.5 E4:.5 G4:1! | B4:1.5 A4:.5 G4:1 -:1 | -:1 E4:.5 G4:.5 A4:.5 G4:.5 E4:1 | D4:2 -:2",
    88,
)
twang.bend((at["verse"] + 4, -2), (at["verse"] + 4.2, 0))
```

- **The bass** plays the root and the fifth on one and three and walks up to the next chord in the last bar of four: G A B | C.
- **The snare** is a train: sixteenths with brushes, all soft, an accent on every "and" or on two and four. In bluegrass nobody hits: the chop of the mandolin, here `Sfz("Strumstick.sfz", release=0.04)`, steel and no body, falls on two and four, or on every "and" at 150.
- **Harmony**: I IV V, a II7 that announces the V, a vi for the sad line. Up a tone for the last chorus.
- **Tune**: the major pentatonic with the third reached from below, `scoop` or a `bend` of two semitones that arrives late. Phrases of two bars, and the fiddle, the banjo or the steel answers in the two that follow. Never two answers at once.
- **Rolls of banjo**: `strums` with digits, a string each, `1` the highest: `43214321` goes forward, `43125312` takes the thumb to the low ones, and `23412341` backward. Eighths at 116, and sixteenths from 130 on, `step=0.25`, or it goes at half speed. No holes, and the left hand changes only what the chord asks. It is the hat of the band: `heard` 4 behind, 8 when it has the solo.
- **A pedal steel** is a clean guitar or `Surge` with `glide`, two notes, one of which bends up a tone while the other holds, through `swell` and a long room.
- **Mix**: dry and near, a small room, lead 9, bass 6, acoustic guitar 5, snare 4. Nothing pumps.
- **Faster at the end**: `song.hurry(start, end, to=1.1)`, a tone up, and everybody stops at once for the banjo alone.
- **What spoils it**: a kick on all four beats, seventh chords of jazz, a rock snare in a ballad.
