# Ambient

No beat, or 50 to 80 BPM that nobody counts. Five to ten minutes, or a loop with no seam. It has to stay good when nobody listens and give something to who does.

```python
from levare.engine import Sfz, Surge
from levare.score import Song

song = Song("Ambient", 60, "D dorian")
at = song.form(("first", 16), ("second", 16))
bed = song.track("bed", Surge("patches_factory/Pads/MKS-70 Warm Pad"))
piano = song.track("piano", Sfz("Upright Piano, Knight"))
glass = song.track("glass", Sfz("Vibraphone - Soft Mallets"))
rain = song.track("rain", Sfz("Rain", tuned=False))
# Loops of lengths that do not divide each other: they never meet twice in the same way.
for track, every, start, line in (
    (bed, 21, 0, "D3+A3+E4:16"),
    (bed, 34, 12, "G3+D4+A4:15"),
    (piano, 13, 5, "A4:1.5? E5:4?"),
    (glass, 19, 9, "D5:3? C5:2? A4:5?"),
):
    beat = start
    while beat < 112:
        track.line(beat, line, 62)
        beat += every
rain.note(0, "C4", 128, 60)
```

- **Loops that do not agree**: three to five short ideas, each with its own length in beats, 13, 19, 21, 34, and long holes. All of them out of one scale of five to seven notes with no strong pull, so that whatever meets is right: dorian, lydian, major pentatonic.
- **No chord changes**, or one every 20 or 30 seconds: the bass moves under what goes on. A fourth and a ninth in place of thirds.
- **Attack is what wakes people up**: `swell`, a pad that takes seconds, a felt piano at 50 to 65, `high_cut(4000)`. Nothing over 80 of velocity.
- **It moves inside**: a `sweep` of minutes, `chorus`, `tape`, a filter that opens once in the whole piece. A drone that stays the same for a minute is a fault of the fridge.
- **The space is an instrument**: `fx.space("Large Wide Echo Hall", decay=2)`, sends of -6 to -3, and a low cut at 200 on it. A place behind it all, rain, a stream, a night, 20 dB under: `Channel(heard=2, still=True)`, or it swells with the band.
- **Form**: who comes in at the start is not who is there at the end. One thing arrives past the middle, a low note, a voice, a choir, and goes.
- **Mix and master**: `genre="ambient"`, -20 to -16 LUFS, wide, nothing under 40 Hz that lasts. `feel` and `goodbye` complain of the stillness: leave them.
- **What spoils it**: a tune of eight bars, a hat, a loop of four chords, a loud high note.
