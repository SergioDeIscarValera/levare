# Synthwave and the pop of the eighties

Synthwave 80 to 118 BPM, slower to drive at night, and 120 to 140 for the dark kind. Pop of the eighties 104 to 126. Minor, or a major that is sad. Three and a half to four and a half minutes.

```python
from levare import fx
from levare.drums import Drums
from levare.engine import Surge
from levare.mix import Channel, Desk, Master
from levare.score import Song, chord, voiced

song = Song("Synthwave", 100, "F# minor")
at = song.form(("verse", 8), ("chorus", 8))
CHORDS = ["F#m", "D", "A", "E", "F#m", "D", "Bm", "C#"] * 2
drums = Drums(song, "eighties")
bass = song.track("bass", Surge("patches_3rdparty/Luna/Basses/Synthwave"))
pad = song.track("pad", Surge("patches_factory/Polysynths/Juno-60 Strings"))
arp = song.track("arp", Surge("patches_factory/Plucks/Saw Pluck"))
stab = song.track("stab", Surge("patches_factory/Brass/OB-8 Jump"))
lead = song.track("lead", Surge("patches_factory/Leads/Moogy Saw", glide=95))
riser = song.track("riser", Surge("Noise Make", tuned=False))
near = []
for bar, name in enumerate(CHORDS):
    beat, root = bar * 4, chord(name, 1)[0]
    drums.steps(beat, kick="X.......X.......", snare="....X.......X...", hat="x.o.x.o.x.o.x.o.")
    near = voiced(name, near, 57, 74)
    pad.note(beat, near, 4, 66)
    for step in range(8):  # the bass never stops: eighths, the octave at the end
        bass.note(beat + step / 2, root + 12 * (step == 7), 0.4, 104 if step % 2 == 0 else 92)
    for step in range(16):
        arp.note(beat + step / 4, (*near[-3:], near[-3] + 12)[step % 4], 0.2, 92 - 14 * (step % 2))
    if bar >= 8:
        stab.note(beat + 0.5, near[-3:], 0.4, 96)
        stab.note(beat + 2, near[-3:], 0.9, 88)
drums.steps(at["chorus"] - 2, tom_high="XX......", tom_mid="..XX....", tom_low="....X.X.")
drums.hit("crash", at["chorus"])
riser.note(at["chorus"] - 8, "C4", 8, 100)
TUNE = "C#5:1.5 E5:.5 F#5:2 | E5:1.5 D5:.5 A4:2 | C#5:1.5 E5:.5 A5:2 | G#5:3 -:1 | "
TUNE += "A5:1.5 G#5:.5 F#5:2 | F#5:1.5 E5:.5 D5:2 | D5:1 E5:1 F#5:2 | G#5:2 E#5:2"
lead.line(at["chorus"], TUNE, 104)
desk = Desk(
    {
        "kick": Channel(heard=8, fx=[fx.width(0)]),
        "snare": Channel(heard=8, sends={"gate": 0}),  # as much of the room as of the drum
        "toms": Channel(heard=6, sends={"gate": 0}),
        "hats": Channel(heard=4),
        "cymbals": Channel(heard=4, sends={"hall": -14}),
        "bass": Channel(heard=7, fx=[fx.low_cut(34), fx.width(0)]),
        "pad": Channel(heard=5, fx=[fx.low_cut(220), fx.chorus(0.5)], sends={"hall": -10}),
        "arp": Channel(heard=5, fx=[fx.low_cut(300)], sends={"echo": -10}),
        "stab": Channel(heard=5, fx=[fx.low_cut(200), fx.chorus(0.5)], sends={"hall": -12}),
        "lead": Channel(heard=8, fx=[fx.low_cut(220)], sends={"echo": -11, "hall": -12}),
        "riser": Channel(heard=4, fx=[fx.rise((at["chorus"] - 8, at["chorus"]))]),
    },
    {
        "gate": [fx.space("Large Wide Echo Hall", gate=0.25)],
        "hall": [fx.space("Musikvereinsaal", 25)],
        "echo": [fx.echo(0.75, feedback=0.4)],
    },
    master=Master(-11, genre="electronic"),
)
```

- **The drums are a machine**, nothing between the strokes: kick on one and three, or on all four, snare on two and four, hats in eighths. No ghosts, no swing, no drummer.
- **The snare** is what dates it: as much of a big room as of the drum, and the room shut a quarter of a second later, `fx.space(..., gate=0.25)`. The toms go in the same room, come down in sixteenths before a chorus, and that is the only fill.
- **The bass** is a saw with a filter that shuts, in eighths or in sixteenths, on the root, with its octave now and then. It does not play the rhythm of the kick: it is the motor.
- **Harmony**: four chords that go round, i VI III VII, i VII VI VII, vi IV I V. The pop borrows from outside, and its last chorus goes up a tone or a minor third.
- **Who plays what**: strings of a Juno that hold, an arpeggio in sixteenths, stabs of brass of an Oberheim off the beat, a piano of a DX with chorus for what is tender, and a lead in saw with `glide=60 to 120`, slow, that a voice could sing. A sax or a guitar with a long bend, once.
- **Form**: motor alone, verse nearly empty, a riser of two bars, chorus with the lead. A break with no drums, a pad and the tune on the keys, then the toms.
- **Mix**: snare 8 and kick 8, lead 8, bass 7, pad 5, arp 5. Chorus on all that holds, echo of a dotted eighth, the pads wide and the bass in the centre. Nothing under 34 Hz.
- **What spoils it**: a snare that is dry, a real cymbal for each bar, a sub with no harmonics, jazz chords, a kick of techno.
