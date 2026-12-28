# Chiptune, music of consoles

An old console has four voices and no more: two square waves, a triangle for the bass and noise for the drums. What makes it sound so is the poverty: one note for each voice, no reverb, chords as fast arpeggios. 120 to 170 BPM; a map or a village, 90 to 110.

```python
from levare.engine import Surge
from levare.score import Song, chord

song = Song("Chiptune", 150, "C major")
at = song.form(
    ("loop", 8),
)
CHORDS = ["C", "G", "Am", "F", "C", "G", "F", "G"]
DRY = (("a_amp_eg_attack", 0.0), ("a_amp_eg_release", 0.1))
one = song.track("one", Surge("patches_3rdparty/Dan Maurer/Synths/Square Wave", set=DRY))
two = song.track("two", Surge("patches_3rdparty/Dan Maurer/Synths/Square Wave", set=DRY))
low = song.track("low", Surge("patches_factory/Basses/Sub 2"))
kick = song.track("kick", Surge("patches_3rdparty/Luna/Drums/NES Kick"))
one.line(
    0,
    "E5:.5 G5:.5 C6:1 B5:.5 G5:.5 E5:1 | D5:.5 G5:.5 B5:1 A5:.5 G5:.5 D5:1 | "
    "C5:.5 E5:.5 A5:1 G5:.5 E5:.5 C5:1 | F5:1.5 E5:.5 D5:1 -:1 | "
    "E5:.5 G5:.5 C6:1 B5:.5 G5:.5 E5:1 | D5:.5 G5:.5 B5:1 D6:1 B5:1 | "
    "C6:1.5 A5:.5 F5:1 A5:1 | G5:.5 G5:.5 A5:.5 B5:.5 D6:1 -:1",
    96, gate=0.8,
)  # fmt: skip
for bar, name in enumerate(CHORDS):
    beat, keys = bar * 4, chord(name, 4)
    for step in range(32):  # a chord that one voice plays: three notes, eight to a beat
        two.note(beat + step / 8, keys[step % 3], 0.12, 62)
    for half in range(8):
        low.note(beat + half / 2, keys[0] - 24 + 12 * (half % 2), 0.35, 100)
    for quarter in range(4):
        kick.note(beat + quarter, "C2", 0.2, 110 if quarter % 2 == 0 else 70)
```

- **Four voices**, and when a sound effect or a second tune comes in, one of them leaves. A second tune is the first one an eighth later and softer: that was their echo.
- **The tune does everything**: it moves without rest, jumps octaves, turns on the last bar and hooks in the first two. Bright major, or a heroic minor with a flat VII and a flat VI. `bend` of a semitone at the start of long notes, vibrato after half a second, `breathe(shakes=True)`.
- **Drums of noise**: `find snare`, `find hat` among the patches, very short; a tom is the triangle that falls an octave in a tenth of a second, `bend`.
- **It goes round**: 16 to 32 bars and `produce(..., loop="loop")`. Its last bar leads to the first.
- **More than eight bits**, sixteen: `sampler(0, bits=8, rate=16000)` on sampled strings, brass and a slap bass, a short `echo`, and now you may use chords.
- **Mix**: dry, nearly mono, one square a little to each side, the bass in the middle. `genre="electronic"`, -14.
- **What spoils it**: a hall, a real hat, a sub, pads, and velocities of a pianist: these machines had sixteen steps of volume.
