# Reggae and dub

70 to 80 BPM, written so that the guitar falls on every "and" and the drop on two and four. It is a hit in the middle of nothing, over a hand that never stops, and few people: drums, bass, guitar, piano, organ. Two chords a tone apart that go round, G and F for the beach, minor for roots; the other part opens on the fourth, C, Am, C, D.

```python
from levare.drums import Drums
from levare.engine import Sfz
from levare.score import Song
from levare.tonewheel import organ as wheels

song = Song("Reggae", 78, "G major")
at = song.form(("riddim", 4), ("tune", 8))
feel = {"swing": 1.15, "grid": 0.5}
drums = Drums(song, "vintage", {"kick": "rock", "snare": "rock"}, late=1, **feel)
shaker = song.track("shaker", Sfz("Shaker, Small", tuned=False), late=2, **feel)
bass = song.track("bass", Sfz("04-babyblue_warm", fingers=3), late=8, **feel)
skank = song.track("skank", Sfz("07-black_twang", release=0.04, fingers=3), late=2, **feel)
piano = song.track("piano", Sfz("Upright Piano, Knight", release=0.05, fingers=3), late=2, **feel)
lead = song.track("lead", Sfz("04-green_twang", release=0.12, fingers=3), late=6, **feel)
bubble = song.track("bubble", wheels("868000000"), late=3, **feel)
GRIP = {"G": ["D4", "G4", "B4"], "F": ["C4", "F4", "A4"]}
LOW = {"G": ["G3", "B3", "D4"], "F": ["F3", "A3", "C4"]}
RIDDIM = {
    "G": "G1:1 -:.5 B1:.5 D2:.5 -:.5 E2:.5 D2:.5",
    "F": "-:1 F1:.5 A1:.5 C2:1 -:.5 D2:.25 F#1:.25",
}
HAND = (98, 98, 100, 84, 98, 88, 98, 100)
SHAKE = "E4 E4 F4 F4 F#4 G4 F#4 G4".split()  # soft ones shaken down, accents up
EARLY = {"E4": 42, "F4": 12, "F#4": 40, "G4": 24}  # each is at its top so many ms after it begins
for bar in range(12):
    beat, name = song.bar(bar + 1), "GF"[bar % 2]
    bass.line(beat, RIDDIM[name], 100 + 5 * (bar % 2), gate=0.8)
    for k, strong in enumerate((84, 96, 80, 91)):
        skank.strum(beat + k + 0.5, GRIP[name], 0.17, strong, ms=6, up=True)
        piano.note(beat + k + 0.5, LOW[name], 0.12, strong - 10)
        if bar >= 4:  # the left hand shuffles round the chop of the right one
            bubble.note(beat + k + 0.25, LOW[name][0], 0.13).note(
                beat + k + 0.75, LOW[name][0], 0.13
            )
            bubble.note(beat + k + 0.5, LOW[name][1:], 0.16)
    for k in range(16):
        key, hard = SHAKE[k % 8], HAND[k % 8] - (bar * 5 + k * 7) % 11
        shaker.note(beat + k / 4, key, 0.2, hard, shift=-EARLY[key])
    drums.steps(beat, snare=("......g.......g.", "..........g.....", "......g..g......")[bar % 3])
    for k in (1, 3):  # the drop: three things at once, and nothing on one
        for piece, strong in (("kick", 116), ("snare", 110), ("sidestick", 106)):
            drums.hit(piece, beat + k, strong - 4 * (k == 3))
drums.play(
    0,
    12,
    kick="-",
    snare="-",
    sidestick="-",
    tom_low="-",
    tom_mid="-",
    tom_high="-",
    crash="-",
    style="reggae",
)
drums.hit("crash", at["tune"], 92)
lead.line(at["tune"], "-:4 | -:2.5 B4:.5 D5:.5 E5:.5 | D5:1! B4:.5 A4:.5 G4:1 -:1 | -:4", 96)
# Each of these happens once, every second bar, and is of somebody else.
drums.steps(at["tune"] + 14.75, timbale_high="X..x", timbale_low="..x.")
piano.line(at["tune"] + 16.5, "G4+B4+D5:.25! -:.25 G4+B4+D5:.25", 94)
drums.steps(at["tune"] + 28, snare="......x.X..xX...", tom_low="..............xX")
```

- **The drop** is dry and in front: `fx.damp(2.5)` on kick and snare, and the drums 2 to 4 dB over guitar and keys. *Rockers* adds a soft kick on one and three.
- **No silence**: the shaker behind from the first bar to the last, and `fx.air()` on the bus of the drums. Shut drums with nothing under them sound broken.
- **Things that happen once**: a fill of one beat, two chords into `tape(1 / 3, 0.6)` through `throw`, a stab of the organ, a rim that flies off. Without them it is flat.
- **Fresh and not heavy**: bass, kick and snare with 6 to 9 dB less near 330 Hz, chords from 380 up, guitar at 0.8 to a side and piano at the other.
- **Who sings**: a clean guitar with a spring, two bars of six notes and two of rest. In the other part the organ holds. Horns, one short phrase, and only for roots: three of them weigh. Never a harmonica: it whistles.
- **Dub**: the calm in the middle. Chop and snare go, the kick keeps the drop, and one thing at a time flies into `tape(0.75, 0.6)`.
- **Mix**: `genre="reggae"`, -14.
