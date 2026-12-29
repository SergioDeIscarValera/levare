# Disco with strings

With an orchestra. With synths: [disco.md](disco.md). 112 to 124 BPM, minor, dorian, or major for a party. Bass and drums are in front of everybody, and nothing ever stops. French house: 118 to 124.

```python
from levare import fx
from levare.drums import Drums
from levare.engine import Sfz, Surge
from levare.mix import Channel, Desk, Master
from levare.score import Song, chord

song = Song("Disco", 115, "A minor")
at = song.form(("groove", 8), ("strings", 8))
CHORDS = ["Am7", "Dsus4", "Am7", "Am7"] * 4
drums = Drums(song, "vintage", {"kick": "rock"})
hands = Drums(song, "jazz-full", prefix="hands ")
bass = song.track("bass", Surge("patches_3rdparty/Slowboat/Basses/Bass Guitar 5"), late=2)
scratch = song.track("scratch", Sfz("emily_clean"))
keys = song.track("keys", Sfz("TX81Z - Clavisynth", fingers=3))
violins = song.track("violins", Sfz("ViolinEnsSusVib"))
machine = song.track("machine", Surge("patches_factory/Polysynths/Juno-60 Strings"))
ROOTS = ["A1 A1 A1 A1", "A1 A1 D2 D2", "A1 A1 A1 A1"]
TURN = "A1:.45 -:.05 A1:.5! A1:.25 -:.25 A1:.25! E2:.25 G1:.45 -:.05 G1:.5! E2:.25 G2:.25! G1:.25 G#1:.25"
for bar, name in enumerate(CHORDS):
    beat, odd = 4 * bar, bar % 2
    drums.steps(
        beat,
        kick="X...X...X...X...",
        snare=("....X..g....X.g.", "....X..g.g..X...")[odd],
        clap="....X.......X...",
        hat="..g..xx..xx...xo",
        hat_open="....x...x...X...",
    )
    hands.steps(
        beat,
        conga=("..x...xx..x...x.", "..x...x...x.xxx.")[odd],
        conga_low=("x..g..g.x..g..x.", "x..g..g.x..g....")[odd],
        conga_mute=".g..g..g.g..g..g",
        tambourine="..o...o...o...o.",
    )
    line = TURN
    if bar % 4 < 3:  # a short one on the beat, and the "and" hard and held until the next
        line = " ".join(f"{root}:.45 -:.05 {root}:.5!" for root in ROOTS[bar % 4].split())
    bass.line(beat, line, 92, gate=1.0, accent=14)
    low, high = [k + 12 for k in chord(name, 3)[1:4]], chord(name, 4)[:3]
    for step, mark in enumerate("ggxgxxxgxgxgxxgg"):  # chords that speak, the rest is the hand
        long, how = (0.2, 96) if mark == "x" else (0.15, 64)
        scratch.strum(beat + step / 4, low, long, how, ms=8, up=step % 2 > 0)
    for step, how in ((0, 70), (2, 96), (5, 92), (7, 84), (10, 98), (13, 88), (15, 76)):
        keys.note(beat + step / 4, high, 0.25, how)
TUNE = "E5:.25 D5:.25 C5:.25 B4:.25 A4:3 | -:.5 G4:.5! A4:1.5 D5:1.5 | C5:.5! E5:3.5 | D5:.5 C5:.5 A4:3"
for part, up, how in ((violins, 0, 98), (machine, 0, 82), (machine, 12, 94)):
    part.line(at["strings"], TUNE, how, up=up)
ROOM, SKY = {"room": -9}, {"sky": -8, "far": -13}
desk = Desk(
    {
        "kick": Channel(heard=8, fx=[fx.width(0), fx.bell(75, 4)]),
        "snare": Channel(heard=7, fx=[fx.bell(200, -3), fx.shelf_high(5000, 8)], sends=ROOM),
        "clap": Channel(heard=8, fx=[fx.shelf_high(5000, 9), fx.double(14, 6)], sends=ROOM),
        "hats": Channel(heard=6, pan=0.1, fx=[fx.shelf_high(7000, 5), fx.low_cut(500)], sends=ROOM),
        "hands percussion": Channel(heard=4, fx=[fx.low_cut(170), fx.width(1.4)], sends=ROOM),
        "bass": Channel(heard=8, fx=[fx.low_cut(35), fx.shelf_low(110, 4), fx.width(0)]),
        "scratch": Channel(heard=6, pan=-0.6, fx=[fx.low_cut(220)], sends=ROOM),
        "keys": Channel(heard=6, pan=0.5, fx=[fx.low_cut(250), fx.wah(touch=True)], sends=ROOM),
        "violins": Channel(heard=6, pan=-0.3, fx=[fx.low_cut(250), fx.width(1.3)], sends=SKY),
        "machine": Channel(
            heard=6,
            fx=[fx.low_cut(400), fx.shelf_high(5000, 5), fx.chorus(0.6, 2.2), fx.width(1.8)],
            sends=SKY,
        ),
    },
    {
        "room": [fx.space("Masonic Lodge", 10, 300, 14000, decay=0.6)],
        "sky": [fx.space("Musikvereinsaal", 40, 500, 15000, decay=1.5), fx.shelf_high(4000, 5)],
        "far": [fx.echo(0.75, 0.45, 7000), fx.low_cut(600)],
    },
    master=Master(-14.5, like="disco"),
)
```

- **In front**: drums 9 in the table `heard`, bass 7, strings 7, horns 6, keys 4. With strings as loud as the drums a disco was "flatter, weaker" than the published one, which had "the claps". The same notes with these levels were approved.
- **The bass** stays on the low root and its notes touch. Octaves with holes were "less lively"; [with synths](disco.md) they were right.
- **What never stops**: congas, tambourine, hats and a hand on dead strings, soft, first bar to last.
- **Drums**: straight, a short kick at 60 to 100 Hz, bright claps on two and four.
- **Strings** are a machine behind violins: the tune, and again an octave above, with chorus, a long bright hall and an echo. Violins alone lacked "something galactic". Runs that fall into a long note; they answer who sings.
- **Form**: sections of eight bars within 2 LU, and who plays the tune changes in each. At full from bar 1; one section leaves the bass and the keys alone, another has no drums.
- **Few at once**: drums, hands, bass, guitar, keys, and one in front.
- **Harmony**: two or four chords that go round, `Cmaj9 | Am9 | Dm9 | G13`.
- **French touch**: `chop` one bar of the band, `loop` it, a `sweep` over it, and a kick that pushes it down 6 dB.
- **What spoils it**: a techno kick, chords of three notes, strings that hold pads, a master over -13.
