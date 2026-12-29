# Disco, and what came out of it

112 to 124 BPM, minor, dorian, or major for a party. The bass is the boss, over the drums, and nothing ever stops. Nu-disco and french house are the same at 118 to 124, with one bar of a record that goes round through a filter.

```python
from levare import fx
from levare.band import harmony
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
violins, violas = (song.track(n + "s", Sfz(n.title() + "EnsSusVib")) for n in ("violin", "viola"))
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
harmony(
    [violins, (violas, -12)], at["strings"],
    "E5:.25 D5:.25 C5:.25 B4:.25 A4:3 | -:.5 G4:.5! A4:1.5 D5:1.5 | C5:.5! E5:3.5 | D5:.5 C5:.5 A4:3",
    " | ".join(CHORDS[:4]), velocity=92,
)  # fmt: skip
ROOM = {"room": -8}
desk = Desk(
    {
        "kick": Channel(-4.5, fx=[fx.width(0), fx.bell(75, 4)]),
        "snare": Channel(-5, fx=[fx.bell(200, -3), fx.shelf_high(5000, 6)], sends=ROOM),
        "clap": Channel(-5, fx=[fx.shelf_high(5000, 8), fx.double(14, 6)], sends=ROOM),
        "hats": Channel(-9, pan=0.1, fx=[fx.shelf_high(7000, 5), fx.low_cut(500)], sends=ROOM),
        "hands percussion": Channel(-11, fx=[fx.width(1.4)], sends=ROOM),
        "bass": Channel(2, fx=[fx.low_cut(35), fx.width(0)]),
        "scratch": Channel(-6, pan=-0.9, fx=[fx.low_cut(200)], sends=ROOM),
        "keys": Channel(-9, pan=0.8, fx=[fx.low_cut(250)], sends=ROOM),
        "violins": Channel(-9, pan=-0.4, sends=ROOM),
        "violas": Channel(-12, pan=0.5, sends=ROOM),
    },
    {"room": [fx.space("Masonic Lodge", 10, 300, 14000, decay=0.5)]},
    master=Master(-12, genre="disco"),
)
```

- **The bass** is what people dance to, 6 dB over all the drums in the one that `levare style disco` measures. It stays on the low root and its notes touch. Octaves are the other way, and with holes between them the lows fall 26 dB where that one falls 9: the disco made so was "simple, less lively, less clean".
- **What never stops**: congas, tambourine, hats and a hand on dead strings, soft, first bar to last. No bar with the kick alone.
- **Drums**: straight, a short kick at 60 to 100 Hz, clap and snare on two and four, the brightest thing there. A person at the drums: `play(..., loose=0.3)`.
- **Guitar and keys** share the sixteenths, one to each side.
- **Strings** in unison and octaves: a run that falls into a long note, stabs with the horns. They answer the tune.
- **Form**: sections of eight bars within 2 LU, and who plays the tune changes in each. At full from bar 1, tune in bar 2; one section leaves the bass and a synth alone.
- **Few at once**: drums, hands, bass, guitar, keys, and one in front. A disco of 28 parts was the simple one.
- **Harmony**: two or four chords that go round, `Cmaj9 | Am9 | Dm9 | G13`; up a tone at the end.
- **French touch**: one bar of the band, `chop`, `loop`, a `sweep` over it, and a kick that pushes it down 6 dB.
- **What spoils it**: a techno kick, chords of three notes, strings that hold pads.
