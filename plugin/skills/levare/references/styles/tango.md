# Tango

112 to 132 BPM in 4/4, minor, major in the middle part. A song of three parts of 16 bars, A B A C A, or two. Dry, close and dramatic: no drums, nobody swings, and the whole band breathes as one.

```python
from levare.engine import Sfz
from levare.score import Song, chord, voiced

song = Song("Tango", 122, "D minor")
at = song.form(("A", 4), ("B", 4))
piano = song.track("piano", Sfz("salamander"))
bass = song.track("bass", Sfz("d_smolken_rubner_bass_arco"))
squeeze = song.track("bandoneon", Sfz("Button Accordion"))
violin = song.track("violin", Sfz("SViolinVib"))
near = []
for bar, name in enumerate(["Dm", "Gm6", "A7", "Dm", "D7", "Gm", "A7", "Dm"]):
    beat, root = song.bar(bar + 1), chord(name, 2)[0]
    near = voiced(name, near, 59, 76)
    if bar % 4 == 3:  # sincopa: a slide into the one, and the accent before the two
        strokes = ((0, 0.45, 118), (0.5, 0.9, 112), (1.5, 0.4, 84), (2, 0.4, 100), (3, 0.4, 92))
    else:  # marcato: four short beats, one and three heavier
        strokes = ((0, 0.4, 112), (1, 0.35, 84), (2, 0.4, 104), (3, 0.35, 84))
    for when, long, how in strokes:
        piano.note(beat + when, [root, root + 12], long, how)
        bass.note(beat + when, root - 12 if root > 39 else root, long, how)
        squeeze.note(beat + when, near, long, how - 14)
violin.line(
    at["A"],
    "A4:.5 D5:.5 F5:1.5 E5:.5! D5:1~ | Bb4:3 -:1 | A4:.5 C#5:.5 E5:1.5 G5:.5! F5:1~ | D5:3 -:1",
    88,
)
```

- **Three ways to walk**, and a change between them every two to four bars: *marcato*, the four beats short and dry; *sincopa*, short, long and accented, short, on the bar; and 3+3+2, `((0, 1.4), (1.5, 1.4), (3, 0.9))`, for a tango of after 1955. The piano leads and doubles the bass in octaves.
- **Harmony**: i, iv, V7, the diminished before each of them, the relative major in the second part, and a bass that comes down by semitones under a held chord.
- **Tune**: short phrases that begin off the beat, `-:.5`, and fall by step to a long note. The bandoneon plays it short and biting, the violin takes it up an octave and ties it: say the same tune in both ways. A counter-tune of long notes in the low strings under the last A.
- **Time**: `song.hold` on the note before a return, `song.ritard` two bars from the end, and the end itself is two chords, V7 and i, the last one soft or slammed: "chan, chan".
- **Sounds**: violins, bandoneon, piano, bowed and plucked bass; `heard` 9 for who has the tune, 6 piano, 6 bass, 5 the rest. One small room. A scrape behind the bridge, a knock on the wood of the bass, `Door Knock` or a `Guiro` once, do for the drums.
- **What spoils it**: a drum kit, castanets, a tune in even eighths, and legato chords in the bandoneon while it keeps the beat.
