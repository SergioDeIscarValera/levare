# Trance

132 to 140 BPM, psychedelic 140 to 148. Minor. Six to eight minutes for a club, three and a half for a radio. All of it exists for one thing: the breakdown and what comes after.

```python
from levare.engine import Surge
from levare.score import Song, chord, voiced

song = Song("Trance", 138, "A minor")
at = song.form(("break", 8), ("drop", 8))
CHORDS = ["Am", "F", "C", "G", "Am", "F", "Dm", "E"]
kick = song.track("kick", Surge("Percussion/Kick 909ish"))
bass = song.track("bass", Surge("patches_factory/Basses/Sub 2"))
pluck = song.track("pluck", Surge("patches_factory/Plucks/Clean"))
lead = song.track("lead", Surge("patches_3rdparty/Luna/Leads/JP8K Supersaw"))
pad = song.track("pad", Surge("patches_factory/Pads/MKS-70 Warm Pad"))
near = []
for bar in range(16):
    beat, name = bar * 4, CHORDS[bar % 8]
    root = chord(name, 1)[0]
    near = voiced(name, near, 57, 76)
    pad.note(beat, near, 4, 70)
    notes = [*near[-3:], near[-3] + 12]
    for step in range(16):  # three against four: the accents go round
        pluck.note(beat + step / 4, notes[step % 3], 0.2, 100 if step % 3 == 0 else 72)
    if bar >= 8:
        for quarter in range(4):
            kick.note(beat + quarter, "C2", 0.4, 114)
            for off in (0.25, 0.5, 0.75):  # the bass rolls where the kick is not
                bass.note(beat + quarter + off, root, 0.2, 104 if off == 0.5 else 92)
TUNE = "E5:1.5 A5:1.5 G5:1 | F5:1.5 E5:.5 C5:2 | D5:1.5 E5:1.5 G5:1 | B4:3 -:1"
lead.line(at["drop"], TUNE, 104)
lead.line(at["drop"] + 16, TUNE, 108)
```

- **Form** of the long one: 16 bars of kick, 16 with the bass, 16 with the pluck, a break of 16 to 32 with no drums where the tune is told for the first time by a piano or a pad, a build of 8 to 16, the drop with everything, and out the way it came in.
- **The build**: snare in quarters, eighths, sixteenths; `sweep` that opens on the pluck and on noise; the bass is taken out four bars before; and the last beat, or the last bar, is silence but for a tail.
- **The tune** is slow, long notes over a fast floor, eight bars, with its highest note in the sixth or the seventh. What arpeggiates under it is made of its chord.
- **Harmony**: four chords of two bars or of one, i VI III VII and its turns, and the V major only at the end of the break.
- **The gate**: a held chord that opens and closes in sixteenths. Write it as notes of 0.18 beats, `x.xx.xx.x.xx.xxx`, on a pad with a quick attack.
- **Mix**: kick 9, bass 8, lead 7, pluck 6, pad 6, hats 5. `Duck("kick", 6, 140)` on all but the kick. `echo(0.75)` on the lead and on the pluck. `genre="electronic"`, -9 LUFS.
- **What spoils it**: a bass on the beat, a tune with sixteenths, a drop with a new idea in place of the one that the break told.
