# Eurobeat

150 to 160 BPM, minor. A synth riff of two bars, a bass that never sits on the beat, and a tune anybody could shout. It drives, falls and comes back, three times.

```python
from levare import fx
from levare.drums import Drums
from levare.engine import Sfz, Surge
from levare.mix import Channel, Desk, Duck, Master
from levare.score import Song, chord, pitch, voiced

F = "patches_factory/"
song = Song("High beams", 156, "F# minor")
at = song.form(("riff", 4), ("climb", 8), ("chorus", 4))
T = song.track
drums = Drums(song, "909", {"toms": "eighties"})
bass = T("bass", Surge(F + "Basses/Attacky", set=(("a_amp_eg_release", 0.2),)))
lead = T("lead", Surge(F + "Leads/Moogy Saw", set=(("a_filter_1_cutoff", 0.85),)))
voice = T("voice", Surge(F + "Leads/Classic Lead 1", glide=40))
hit = T("hit", Surge("patches_3rdparty/Jacky Ligon/Plucks/Orch Hit Short"))
piano = T("piano", Sfz("salamander"))
pad = T("pad", Surge(F + "Polysynths/Juno-60 Strings"))
RIFF, CLIMB = "F#m D E F#m".split(), "D E C#m F#m Bm C#m D C#7".split()
CHORUS = "D E F#m F#m".split()
ROOT = {"F": "F#1", "D": "D2", "E": "E2", "C": "C#2", "B": "B1"}
near, wide = [], []
for bar, name in enumerate(RIFF + CLIMB + CHORUS):
    b, low = 4 * bar, pitch(ROOT[name[0]])
    fallen, rolls = 4 <= bar < 8, 10 <= bar < 12
    near, wide = voiced(name, near, 57, 74, most=3), voiced(name, wide, 59, 78)
    if bar >= 4:
        pad.note(b, wide, 3.95, 80)
        for off, long in ((0, 0.5), (0.75, 0.5), (1.5, 0.35), (2.5, 0.35), (3, 0.35), (3.5, 0.4)):
            piano.note(b + off, near, long, 84)
    if fallen:  # nobody strikes, and the bass holds
        bass.note(b, low, 3.8, 92)
        drums.steps(b, hat="o...g...o...g...")
        continue
    drums.steps(b, kick="X...X...X...X...", hat="og.gog.gog.gog.g")
    if not rolls:
        drums.steps(b, clap="....X.......X...", snare="....x.......x...")
        drums.steps(b, hat_open="..x...x...x...x.")
    for q in range(4):  # the kick has the beat, and the bass the three sixteenths after it
        bass.note(b + q + 0.25, low, 0.13, 88)
        bass.note(b + q + 0.5, low + 12, 0.16, 108)
        bass.note(b + q + 0.75, low, 0.13, 94)
    if bar % 4 == 0:
        hit.note(b, chord(name, 4), 0.5, 104)
drums.roll("snare", at["chorus"] - 8, 4, 8, (44, 84))
drums.roll("snare", at["chorus"] - 4, 3, 12, (84, 112))
lead.line(
    0,
    "C#5:.5 C#5:.25 B4:.25 C#5:.5 F#5:1.5! -:.5 E5:.5 | D5:.5 D5:.25 C#5:.25 D5:.5 F#5:1! A4:.5 -:1 |"
    " B4:.5 B4:.25 A4:.25 B4:.5 E5:1.5! -:.5 G#4:.5 | A4:.5 G#4:.5 F#4:2 -:1",
    104,
    gate=0.85,
)
voice.line(
    at["climb"],
    "A4:1.5 D5:1.5 C#5:1 | B4:1.5 E5:1.5 D#5:1 | C#5:1.5 E5:1.5 G#5:1 | F#5:2 C#5:1 -:1 |"
    " D5:.5 C#5:.5 B4:1 F#5:.5 D5:.5 B4:1 | E5:.5 D#5:.5 C#5:1 G#5:.5 E5:.5 C#5:1 |"
    " F#5:.5 F#5:.5 -:.5 F#5:.5 -:.5 F#5:.5 F#5:1 | G#5:.5 G#5:.5 G#5:.5 G#5:.5 G#5:.5 G#5:.5 -:1",
    104,
)
lead.line(
    at["chorus"],
    "A5:1.5! G#5:.5 F#5:1 E5:1 | G#5:1.5! F#5:.5 E5:1 B4:1 | C#5:.5 F#5:1.5 -:.5 C#5:.5 F#5:.5 G#5:.5 |"
    " A5:1.5 G#5:.5 F#5:1 -:1",
    108,
)
DRUM, HALL = {"room": -10}, {"hall": -12, "echo": -15}
desk = Desk(
    {
        "kick": Channel(heard=8, fx=[fx.low_cut(36), fx.bell(130, 2), fx.width(0)]),
        "clap": Channel(heard=8, fx=[fx.low_cut(200), fx.width(1.3)], sends=DRUM),
        "snare": Channel(heard=7, fx=[fx.low_cut(150)], sends=DRUM),
        "hats": Channel(heard=4, pan=0.15, fx=[fx.low_cut(600)]),
        "bass": Channel(heard=6, fx=[fx.low_cut(35), fx.width(0)]),
        "lead": Channel(
            heard=8,
            fx=[fx.shelf_high(3500, 3.5), fx.chorus(0.7, 2.5), fx.double(14, 7)],
            sends=HALL,
        ),
        "voice": Channel(heard=8, fx=[fx.low_cut(220), fx.double(12, 6)], sends=HALL),
        "hit": Channel(heard=5, fx=[fx.low_cut(150), fx.width(1.5)], sends={"hall": -9}),
        "piano": Channel(heard={"": 2, "climb": 4}, pan=-0.2, fx=[fx.low_cut(180)], sends=HALL),
        "pad": Channel(heard={"": 1, "climb": 4}, fx=[fx.low_cut(300), fx.width(1.8)], sends=HALL),
    },
    {
        "room": [fx.space("Nice Drum Room", 5, 400, 15000)],
        "hall": [fx.space("Musikvereinsaal", 30, 350, 13000)],
        "echo": [fx.echo(0.75, 0.3, 6000), fx.low_cut(500)],
    },
    ducks={"bass": Duck("kick", 3, 90), "pad": Duck("kick", 4, 150)},
    arc={"riff": -0.5, "climb": (-5, -1), "chorus": 0},
    master=Master(-12.5, genre="electronic"),
)
```

- **It has to fall to come back.** Verse 3 LU under the chorus, half its drums for four bars. The way up drops 6 with no kick, and returns in layers. After the solo, eleven bars: piano and strings alone, then arpeggios behind a filter that opens, kick, clap, a roll. With one fall of three bars it lacked its shape.
- **Form**: lights 4, riff 8, verse 8, way up 8, chorus 16, riff 4, the same again, guitar solo 16, the fall 11, a bar of fill, chorus with the guitar a third under it, riff. One beat of nothing before each chorus.
- **What spoils it**: a bass on the beat, a riff with no gap, a kick that never leaves.
