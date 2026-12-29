# Uplifting music for a video

What a company, a product or a trip asks for: 100 to 125 BPM, major, two or three minutes that begin with one instrument and end with all of them. It goes under a voice: it cannot have a tune that competes, and it needs three places where an editor can cut.

```python
from levare.drums import Drums
from levare.engine import Sfz, Surge
from levare.score import Song, chord, voiced

song = Song("Uplifting", 116, "D major")
at = song.form(("alone", 4), ("together", 8))
CHORDS = ["D", "A/C#", "Bm7", "G"] * 3
piano = song.track("piano", Sfz("salamander"))
muted = song.track("muted guitar", Sfz("08-black_staccato"))
strings = song.track("strings", Sfz("ViolinEnsSusVib"))
bass = song.track("bass", Sfz("03-babyblue_all"))
pad = song.track("pad", Surge("patches_factory/Pads/MKS-70 Warm Pad"))
bells = song.track("bells", Sfz("Struck Idiophones/Glockenspiel"))
drums = Drums(song, "vintage", {"kick": "rock"})
near = []
for bar, name in enumerate(CHORDS):
    beat, (top, *under) = song.bar(bar + 1), name.split("/")
    root = chord((under or [top.rstrip("7m")])[0], 2)[0]
    near = voiced(top, near, 60, 76)
    for step in (0, 0.75, 1.5, 2.5, 3.25):  # the same rhythm to the end: it is what they remember
        piano.note(beat + step, [*near, 81], 0.7, 82 if step == 0 else 68)
    for step in range(8):
        muted.note(
            beat + step / 2, (74, 81, 76, 81)[step % 4] - 12, 0.25, 74 if step % 2 == 0 else 58
        )
    if bar >= 4:
        bass.note(beat, root - 12, 3.4, 92)
        bass.note(beat + 3.5, root - 12, 0.4, 76)
        pad.note(beat, near, 4, 64)
        drums.steps(
            beat, kick="X..x..X...x.....", snare="....X.......X...", shaker="xoxoxoxoxoxoxoxo"
        )
    if bar >= 8:
        strings.line(beat, ("F#5:4~ | ", "E5:4 | ", "D5:3 E5:1~ | ", "G5:3 F#5:1 | ")[bar % 4], 80)
        bells.line(beat, "D6:.5? A5:.5? -:3", 60)
```

- **It climbs by adding**, eight bars at a time: one instrument, a pulse, bass and kick, clap and strings, a break with nearly nothing at two thirds, and the last chorus with an octave more on top. The harmony stays from first to last: I V/vii vi IV, or IV I V vi.
- **The idea is a rhythm** more than a tune: four or five notes of a piano, a muted guitar or a marimba, that repeat with one note that never changes on top.
- **Room for a voice**: between 300 Hz and 3 kHz nothing over a 5 while the verse goes; the bells, over it; the bass, under.
- **To be cut**: sections of eight bars that begin and end clean, and an ending that rings, `ending`. Offer the versions of 60, 30 and 15 seconds: [mixing.md](../mixing.md), `cues`, or `song.form` with fewer bars.
- **Real things** lift it over the thousand others: claps of three people, `body.sfz`, well behind, stomps, one player who is a little late.
- **With a ukulele** it is another music, soft, dark and with no claps: its [page](ukulele.md) goes before this one.
- **Mix**: `genre="pop"`, -14, bright and wide, kick 7, piano 7, strings 5.
- **What spoils it**: a synthetic clap on every beat, a glockenspiel all along, four bars of the same with nothing added.
