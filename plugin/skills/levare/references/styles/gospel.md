# Gospel, and the slow soul that comes from it

A ballad in 6/8 or 12/8 at 60 to 72 to the dotted quarter, or a shout at 130 to 150 in cut time that ends faster than it began. Major, warm, full of chords that lead to the next.

```python
from levare.drums import Drums
from levare.engine import Sfz
from levare.score import Song, chord, voiced
from levare.tonewheel import organ

song = Song("Gospel", 66, "Ab major")
at = song.form(
    ("verse", 8),
)
# A bar of 12/8 written in four: each beat has three parts, of 1/3.
CHORDS = [("Ab", "Ab/C"), ("Db", "Ddim7"), ("Ab/Eb", "F7#5"), ("Bbm7", "Eb13"),
          ("Ab", "C7/E"), ("Fm7", "Bb9"), ("Ab/Eb", "Db/Eb"), ("Ab", "Ab")]  # fmt: skip
drums = Drums(song, "vintage", {"kick": "rock"}, late=8)
piano = song.track("piano", Sfz("salamander"))
hammond = song.track("organ", organ("888000000", "third"))
bass = song.track("bass", Sfz("05-darkblack_pluck"), late=6)
drums.play(
    0, 8, step=1 / 3, kick="X....xx.....", snare="...X.....X..", hat="x.xx.xx.xx.x", fill=True
)
near, far = [], []
for bar, pair in enumerate(CHORDS):
    for half, name in enumerate(pair):
        beat, over = song.bar(bar + 1) + 2 * half, name.split("/")
        root = chord(over[-1], 2)[0]
        near, far = voiced(over[0], near, 55, 75), voiced(over[0], far, 60, 79)
        piano.note(beat, [root - 12, root], 1.6, 92)
        for third, how in ((0, 84), (2, 62), (3, 74), (5, 66)):  # the right hand walks in threes
            piano.note(beat + third / 3, near, 0.32, how)
        hammond.note(beat, far, 1.95, 80)
        bass.note(beat, root - 12 if root > 40 else root, 1.5, 100)
        bass.note(beat + 5 / 3, root - 12 if root > 40 else root, 0.3, 72)
```

- **Chords that walk**: between two of the song there is always one that leads. A seventh on the way to the fourth, `Ab7 Db`; a diminished half a step under where it goes, `Db Ddim7 Ab/Eb`; ii V of whatever comes; the IV minor before the last I. The bass climbs or falls by step under them.
- **The end that does not end**: I, IV, I, "amen", and then the last four bars again, a tone or a semitone higher, twice, three times. Each turn adds somebody: claps, tambourine, choir, horns.
- **Who plays**: piano and organ at once, one speaks when the other holds. The organ swells between phrases, `fx.swell`, and turns its speaker fast at the top: [sounds.md](../sounds.md), The electric organ. `Choir - Ooh` behind the verse and `Aah` in the chorus, in three voices close together over the tune.
- **Tune**: pentatonic with the flat third that slides to the third, long notes that arrive late, and a choir that answers each phrase with two chords.
- **Drums** behind the beat by 8 to 15 ms, side stick in the verse, crash where the choir comes in. A shout has claps on two and four and a bass that runs in eighths.
- **Soul** is the same with less church: `Wurlitzer EP200` for the piano, horns in short answers, a guitar that plays two strings at a time in the holes.
- **Mix**: lead 9, piano 6, organ 5, choir 5, bass 7. A room of wood, not a cathedral. `genre="blues"`, -14 to -12.
- **What spoils it**: triads with nothing on them, an organ that never moves its bars, drums on the grid.
