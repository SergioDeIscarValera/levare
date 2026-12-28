# Klezmer

The band of a Jewish wedding of eastern Europe. A dance goes from 100 to 160 BPM in two, a slow hora at 60 to 80 in three, and a doina has no beat at all. Major chords with a minor soul: the scale is what tells it.

```python
from levare.drums import Drums
from levare.engine import Sfz, Surge
from levare.score import Song, chord, voiced

song = Song("Freylekhs", 126, "D minor")
at = song.form(("tune", 8), ("again", 8), ("end", 2))
CHORDS = ["D", "D", "Gm", "D", "Gm", "Cm", "Cm", "D"]
drums = Drums(song, "jazz-full", {"snare": "vintage"})
clarinet = song.track("clarinet", Sfz("ClarinetSus", short="ClarinetStac"))
violin = song.track("violin", Sfz("SViolinVib", short="SViolinSpic", fingers=3))
squeeze = song.track("accordion", Sfz("Button Accordion", fingers=3))
dulcimer = song.track("tsimbl", Surge("Strings/Light Hammered Dulcimer"))
bass = song.track("bass", Sfz("d_smolken_rubner_bass_pizz"))
near = []
for bar, name in enumerate(CHORDS * 2):
    beat, root = 4 * bar, chord(name, 1)[0]
    root += 12 * (root < 28)
    near = voiced(name, near or [66], 59, 73)
    for step in range(4):  # one low, one high: the bass goes on the beat, and the rest off it
        bass.note(beat + step, root if step % 2 == 0 else root + 7, 0.6, 94)
        squeeze.note(beat + step + 0.5, near, 0.22, 76 + 5 * (step % 2))
        dulcimer.note(beat + step + 0.5, near[-2:], 0.3, 70)
    drums.steps(beat, kick="x...x...x...x...", snare="o.oxo.oxo.oxo.x.", splash="..x...x...x...x.")
A = "A4:.5 D5:1!m Eb5:.5 F#5:1!m Eb5:.5~ D5:.5 | Eb5:.5 F#5:.5 D5:1!k -:2 | "
A += "D5:.5 F#5:1!m G5:.5 A5:1!m G5:.5~ F#5:.5 | G5:.5 A5:.5 F#5:1!k -:2 | "
A += "A5:.5 Bb5:1!t A5:.5~ G5:.5 A5:.5~ G5:.5~ F#5:.5 | F#5:.5 G5:1!m F#5:.5~ Eb5:.5 F#5:.5~ Eb5:.5 D5:.5 | "
A += "C5:.5~ D5:.5~ Eb5:.5~ F#5:.5 G5:.5 F#5:.5~ Eb5:.5~ C5:.5 | D5:1! D5:1! -:2"
clarinet.line(at["tune"], A, 98)
clarinet.line(at["again"], A, 104)
violin.line(at["again"], A.replace("m", "g"), 88, up=-12)
for who, octaves in (
    (clarinet, 0),
    (violin, 0),
    (squeeze, -1),
    (bass, -3),
):  # all, on the same three
    who.line(at["end"], "D5:.5! A4:.5! D5:1! -:2", 104, up=12 * octaves)
song.hurry(at["again"], at["end"], 1.25)
```

- **The scale** is freygish, D Eb F# G A Bb C over D: a half step, a step and a half, and home feels like a dominant. Its chords are D, Gm and Cm, and it rests on D major. The other one is a minor with a raised fourth, G A Bb C# D E F. A piece has two or three tunes of eight bars, each twice, and one of them goes to the relative major.
- **The ornaments are the style**, and who plays it straight plays something else. In a `line`: `k` a sob, that breaks the end of a note upwards, `m` a mordent on the strong notes, `t` a trill on the long ones, `g` from below, and slurs of two and three with `~`. Each player puts their own in the same tune at the same time.
- **Below** it is one low, one high: bass or tuba on the beat, chords short and off it. The drum has a big low one, a snare that rolls into the beat and a small cymbal on the "and". In a bulgar all lean on three, three, two.
- **The doina** opens: a chord that is held, `tremolo` of a dulcimer under it, and one clarinet that thinks aloud over it, runs that wait on a note and fall. Then one beat of silence and the dance.
- **It runs away**: `song.hurry(at["dance"], at["end"], 1.5)`, slowly at first. A piece that begins as a lament at 60 and ends at 210 is a wedding.
- **The end** is always the same and everybody waits for it: a run up of the whole band and three hits, five and one.
- **Mix**: tune 9, the one that answers 6, accordion 5, bass 6, drums 4. A small room with people in it. `genre="folk"`, -12.
- **What spoils it**: long vibrato on everything, chords of jazz, a kick of rock, a tune with no ornament, all of them in the same place.
