# Tango

112 to 132 BPM in 4/4, minor, major in the middle part. A song of three parts of 16 bars, A B A C A, or two. Dry, close and dramatic: no drums, nobody swings, and the whole band breathes as one.

```python
from levare.breath import breathe
from levare.engine import Sfz
from levare.score import Song
from levare.tango import drag, fraseo, walk

song = Song("Tango", 122, "D minor")
at = song.form(("A", 4), ("B", 4))
squeeze = song.track("bandoneon", Sfz("Bandoneon", fingers=3))
violin = song.track("violin", Sfz("Solo Violin"))
cellos = song.track("cellos", Sfz("CelloEnsSusVib", short="CelloEnsSpic"))
# The piano, the bass and the bandoneon are the drums: a chord, or two, and how that bar walks.
walk(song, at["A"], "Dm y | Gm6 m | Em7b5 A7 m | Dm s", also=[squeeze])
walk(song, at["B"], "D7 3 | Gm y | A7 m | Dm -", gain=4, also=[squeeze])
violin.line(
    at["A"],
    "-:.5 A4:.5! F4:.5 D4:.5 G#4:1.5! A4:.5~ | A4:1.5 -:2.5"
    "| -:.5 Bb4:.5! G4:.5 E4:.5 A4:1.5! Bb4:.5~ | Bb4:1 A4:.5 -:2.5"
    "| -:.5 C5:.5! A4:.5 F#4:.5 Eb5:1.5! D5:.5~ | D5:1.5 Bb4:.5 G4:1.5 -:.5"
    "| -:.5 A4:.5! G4:.5 E4:.5 C#5:1 E5:1 | D5:.5! -:3.5",
    92,
)
drag(cellos, at["B"] + 4, "G2", 3, 96)  # the bow leaves early and climbs into the beat
end = at["B"] + 13  # chan, chan
for name, five, one in (
    ("bandoneon", "C#4 G4", "D4 F4"), ("piano", "A1 A2 E3 G3", "D2 D3 F3 A3"), ("bass", "A1", "D2")
):  # fmt: skip
    song.tracks[name].note(end, five.split(), 0.4, 112).note(end + 1, one.split(), 0.4, 84)
breathe(song, "violin")
fraseo(song, "violin")  # the short ones set out late and hurry, and the long one comes in behind
```

- **How the band walks**, a letter for each bar of `walk`, that changes every two to four: `m` *marcato*, four beats short and dry; `s` *sincopa*, short, long and leaned on, short; `y` *yumba*, the first and the third thrown down and dragged into, and a thud after each; `3`, 3+3+2, for a tango of after 1955; `2` in two, under who sings; `-` nobody, for the hole where somebody answers. It plays "piano", "bass" and "bow", and whoever is in `also`. The first time softer, `gain=-10`, and the bandoneons only the second.
- **The drag**, *arrastre*: `drag(cellos, beat, "E2", 1)` for who can slide, before a yumba, a return and the end.
- **How the tune is said**, *fraseo*: `fraseo(song, "bandoneon")` after `breathe`, `much=2` where it is slow, and the band goes on as a clock.
- **The variation**, before the end: the bandoneon runs in sixteenths over the whole tune, round each note of it by step and by the chord, `m` in the band from very soft to full.
- **Harmony**: i, iv, V7, the diminished before each of them, the relative major in the second part, and a bass that comes down by semitones under a held chord.
- **Tune**: short phrases that begin off the beat, `-:.5`, and fall by step to a long note. The bandoneon plays it short and biting, the violin takes it up an octave and ties it: say the same tune in both ways. A counter-tune of long notes in the low strings under the last A.
- **Time**: `song.hold` on the note before a return, `song.ritard` two bars from the end, and the end itself is two chords, V7 and i, the last one soft or slammed: "chan, chan".
- **Sounds**: violins, bandoneon, piano, bowed and plucked bass; `heard` 9 for who has the tune, 6 piano, 6 bass, 5 the rest. One small room. A scrape behind the bridge, a knock on the wood of the bass, `Door Knock` or a `Guiro` once, do for the drums.
- **It hurts or it smiles**: in minor, with a wrong note on the strong beat that gives way by a semitone, `G#4:1.5! A4:.5~`, it hurts. A middle part in major comes out joyful: slow it down, or stay in minor.
- **What spoils it**: a drum kit, castanets, a tune in even eighths, and legato chords in the bandoneon while it keeps the beat.
