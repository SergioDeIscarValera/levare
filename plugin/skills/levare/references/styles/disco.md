# Disco, with synths

108 to 124 BPM. Two chords, a dozen parts, and a synth whose sound moves inside each note: "all those little sounds, very galactic, very laser". The whole of a piece that a person called perfect is [bolt.py](../../examples/bolt.py): read its form. With an orchestra: [disco-strings.md](disco-strings.md).

```python
from levare import fx
from levare.drums import Drums
from levare.engine import Sfz, Surge
from levare.mix import Channel, Desk, Master
from levare.score import Song

song = Song("Disco", 115, "G minor")
at = song.form(("call", 8), ("lead", 8))
F, OPEN = "patches_factory/", (("a_filter_1_cutoff", 0.95), ("a_filter_1_resonance", 0.1))
drums = Drums(song, "vintage", {"kick": "rock"})
bass = song.track("bass", Surge("patches_3rdparty/Slowboat/Basses/Bass Guitar 5"), late=2)
clav = song.track("clav", Sfz("TX81Z - Clavisynth", fingers=3))
brass = song.track("brass", Surge(F + "Brass/JX-10 Double Brass"))
stabs = song.track("stabs", Surge(F + "Brass/Synth Brass 1"))
lead = song.track("lead", Surge(F + "Leads/Moogy Saw", glide=75, set=OPEN))
laser = song.track("laser", Surge(F + "Leads/Sync Lead", glide=10))
KICK = "X...X...X.......X...X.X.X.......X...X...X.........X..X..X...X..."
CLOSED, WIDE = "x...x...x...x.x." * 16, "..x...x...x....." * 16
drums.play(0, 16, style="disco", kick=KICK * 4, snare="....X.......X..." * 16, hat=CLOSED,
           hat_open=WIDE, ride="-", tom_low="-", tom_high="-", loose=0.3)  # fmt: skip
G, C = (["Bb3", "D4", "G4"], ["A3", "C4", "F4"]), (["C4", "E4", "G4"], ["Bb3", "D4", "F4"])
LOOP = ("G", G, "F2 G2"), ("G", G, "Bb1 B1"), ("C", C, "Bb2 C3"), ("C", C, "A1 F1")
for bar in range(16):
    beat, (root, (far, near), run) = 4 * bar, LOOP[bar % 4]
    low, high = (f"{root}{octave + (root == 'C')}" for octave in (1, 2))
    end = " ".join(f"{note}:.25" for note in run.split())
    line = f"{low}:.75 -:.5 {high}:.25! -:.5 {low}:.5 {high}:.5! -:.5 {end}"
    bass.line(beat, line, 100, gate=0.8, accent=12)
    drums.steps(beat, clap="....X.......X...")
    for step in (1, 3, 6, 9, 11):
        clav.note(beat + step / 4, far[1:] if step in (3, 6, 11) else far[0], 0.2, 74 + 2 * step)
    if bar < 8 and bar % 2 == 0:
        brass.note(beat, far, 4.6, 96)
        for after, notes in ((5.5, near), (6.25, far), (7.5, far)):
            stabs.note(beat + after, notes, 0.25, 104)
TUNE = "G4:.12~ D5:2.88 C5:.5~ D5:.5 | -:.5 C5:.5~ D5:.5~ F5:.5~ D5:1 -:1 | C4:.12~ E5:1.38~ D5:.5~ C5:.5~ Bb4:.5 C5:1~ | C5:2.5 -:1.5"
CLIMB, SWELL, SHOTS, FALL = [], [], (31.2, 47, 63), []
for turn in (32, 48):
    lead.line(turn, TUNE, 100)
    for b in (turn, turn + 11):
        CLIMB += [(b + 0.4, 1500), (b + 2.6, 10000), (b + 3, 5000)]
for b in range(0, 32, 8):
    SWELL += [(b, 900), (b + 3.4, 11000), (b + 4.6, 2500)]
for b in SHOTS:
    laser.note(b, "G4", 0.45, 100)
    FALL += [(b - 0.02, 24), (b, 24), (b + 0.45, -24), (b + 0.6, -24)]
laser.bend(*FALL)
ROOM, SKY, HIGH = {"room": -10}, {"sky": -9, "far": -12}, fx.shelf_high(3000, 9)
desk = Desk(
    {
        "kick": Channel(heard=7, fx=[fx.width(0)]),
        "snare": Channel(heard=6, fx=[fx.shelf_high(5000, 6)], sends=ROOM),
        "clap": Channel(heard=7, fx=[fx.shelf_high(5000, 7), fx.double(14, 6)], sends=ROOM),
        "hats": Channel(heard=5, fx=[fx.low_cut(500)], sends=ROOM),
        "cymbals": Channel(heard=2, sends=ROOM),
        "bass": Channel(heard=7, fx=[fx.shelf_low(110, 4), fx.width(0)]),
        "clav": Channel(heard=3, pan=0.5, fx=[fx.low_cut(250), fx.wah(touch=True)], sends=ROOM),
        "brass": Channel(heard=6, fx=[HIGH, fx.sweep(*SWELL), fx.width(1.6)], sends=SKY),
        "stabs": Channel(heard=6, fx=[fx.low_cut(200), fx.width(1.5)], sends={"sky": -11}),
        "lead": Channel(heard=7, fx=[HIGH, fx.sweep(*CLIMB, resonance=0.6)], sends=SKY),
        "laser": Channel(heard=3, pan=-0.4, sends={"far": -5, "sky": -10}),
    },
    {
        "room": [fx.space("Masonic Lodge", 10, 300, 14000, decay=0.6)],
        "sky": [fx.space("Musikvereinsaal", 40, 500, 15000, decay=1.5)],
        "far": [fx.echo(0.75, 0.45, 7000), fx.low_cut(500)],
    },
    master=Master(-14.5, like="disco"),
)
```

- **What moves**: the filter climbs over each held note and shuts at once; the tune slides in from an octave under; brass opens over a bar.
- **Everything at once** was "a little too much": with the lead singing, brass has only its short chords.
- **Drums** in front, `strokes` over 10; the bass leaves the claps alone. Lay the groove beside `--like spacedisco`: bolt.py is 0.73 like that one, and 0.48 like `disco`, which has another beat. The tone is that of `disco`.
- **What spoils it**: a jazz chord each bar, a sax, layers of sampled players, a master over -13.
