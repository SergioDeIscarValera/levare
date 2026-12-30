# Piano alone

The neoclassical one, that flows: felt, 60 to 80 BPM, nearly always in three, minor and warm. Counted in a dozen published pieces (R). "Atmospheric" is also the name of a dark, still one, with holes and no wheel: this page is not of that.

```python
import random

from levare import fx
from levare.breath import breathe
from levare.engine import Sfz
from levare.mix import Channel, Desk, Master
from levare.score import Song

song = Song("Piano alone", 73, "Bb minor", beats_per_bar=3)
song.form(("tune", 8))
CHORDS = "Bbm Gb Db Ab Bbm Gb Ebm Ab".split()
LEFT = {
    "Bbm": "Bb2 F3 Bb3",
    "Gb": "Gb2 Db3 Bb3",
    "Db": "Db2 Ab2 Ab3",
    "Ab": "Ab2 Eb3 Ab3",
    "Ebm": "Eb2 Bb2 Gb3",
}
WHEEL = {
    "Bbm": "F4 Bb4 Db5",
    "Gb": "F4 Bb4 Db5",
    "Ebm": "F4 Bb4 Db5",
    "Db": "F4 Ab4 Db5",
    "Ab": "Eb4 Ab4 C5",
}
PIANO = Sfz("salamander", controls=((21, 0), (22, 0)))  # no hammer nor pedal coming up
left, tune, wheel = (song.track(name, PIANO) for name in ("left", "tune", "wheel"))
tune.line(
    0, "F5:3 | Db5:2 Eb5:1 | Ab5:2 F5:1 | Eb5:3 | F5:2 Eb5:1 | Db5:3 | Bb4:1 Db5:1 F5:1 | Eb5:3", 66
)
dice = random.Random(1)
for bar, name in enumerate(CHORDS):
    beat, (low, mid, top) = 3 * bar, LEFT[name].split()
    grows = 1.2 - 0.1 * abs(bar % 4 - 2) * 2  # to the third bar of each four
    left.note(beat, low, 2.9, round(42 * grows))
    for step, key in ((1, mid), (2, mid)):
        left.note(beat + step, key, 0.95, round(36 * grows))
        left.note(beat + step, top, 0.95, round(38 * grows), shift=12)
    sung = [(n.start, n.pitch) for n in tune.notes]
    for i, key in enumerate("210121012101"):  # no sixteenth is left empty
        if beat + i / 4 not in [on for on, _ in sung]:
            wheel.note(
                beat + i / 4,
                WHEEL[name].split()[int(key)],
                0.6,
                round((36 + 4 * (i % 4 == 0)) * grows),
                shift=(0, 7, 2, -5)[i % 4] + dice.gauss(0, 6),
            )
for track in (left, tune, wheel):
    track.pedal(*range(0, 25, 3))
breathe(song, "tune", much=0.8)
song.sway(0, 24, every=12, much=0.09)
song.hands("piano", "left", "tune", "wheel")
FELT = [
    fx.agree(),
    fx.low_cut(45),
    fx.shelf_low(130, -4),
    fx.bell(210, 4, 0.9),
    fx.bell(1250, -5, 0.6),
    fx.high_cut(850),
]
desk = Desk(
    {"piano": Channel(heard=8, fx=FELT, sends={"room": -13, "hall": -17})},
    {
        "room": [fx.space("French 18th Century Salon", 8, 200, 5000)],
        "hall": [fx.space("Musikvereinsaal", 30, 250, 4500)],
    },
    master=Master(-16, genre="classical"),
)
```

- **The wheel never stops.** Two to four keys of the chord in sixteenths, softly, 10 to 14 notes in a bar where a line of eighths with rests has 6. One hole in each bar, and it is heard as cut.
- **The tune is slow and on top of it**: one or two notes a bar, of the chord, its ninth or its seventh. What passes by a semitone rings on under the pedal beside its neighbour and sounds wrong.
- **The hand stays and the bass moves.** Seven of each ten keys of a bar are in the next one: choose chords that share two notes, and let each last one bar or two.
- **The left hand** says low, middle, middle in quarters or eighths, always under the keys of the right one. In a chorus it rocks in eighths.
- **Nobody is a clock**: tempo moves 5 to 9% along a phrase, the notes of a chord come 10 to 20 ms apart, and the tune a little after its bass.
- **One piano is one track**, by `song.hands` once the tune has breathed. Two of them beat.
- **The tone of felt**: strong from 160 to 630 Hz, 13 dB less at 800 and 36 at 2 kHz. `fx.agree()` comes first: two microphones over the strings take from each other what `width` or a phone adds.
- **Mix**: a small room and a little of a hall, -16 to -12 LUFS, 4 to 7 dB from its quiet moments to its loud ones.
- **Form**: the wheel alone, the tune, the tune with more, a higher part, the first tune softly, the higher part in octaves, and an end that slows down and opens its last chord.
- `tone` and `bands` are measured on concert halls and complain of the felt: leave them.
