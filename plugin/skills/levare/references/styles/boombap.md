# Boom bap, of a record that does not exist

84 to 96. One made this way was laid beside an instrumental of 2007 by one of that listener's makers: "incredible, very, very good", and he would keep it among his favourite songs. Two things make it: a record of your own, written, mixed and cut up, and a break that goes round the same.

```python
from levare import fx
from levare.band import loop
from levare.chop import chop
from levare.drums import Drums
from levare.engine import Sfz
from levare.mix import Bus, Channel, Desk, Duck, Master
from levare.score import Song

BPM, FEEL = 88, {"grid": 0.5, "swing": 1.28}
old = Song("old record", BPM, "D minor")
piano = old.track("piano", Sfz("Upright Piano, Knight"), **FEEL)
cello = old.track("cello", Sfz("CelloEnsSusVib"), **FEEL)
violins = old.track("violins", Sfz("ViolinEnsSusVib"), **FEEL)
trumpet = old.track("trumpet", Sfz("Solo Trumpet"), **FEEL)
bone = old.track("bone", Sfz("Solo Trombone"), **FEEL)
DM9, BB, A7 = ["F3", "A3", "C4", "E4"], ["D3", "F3", "A3", "Bb3"], ["C#3", "G3", "Bb3", "E4"]
for beat in (0, 8):  # the bed, and the bed with the tune
    for on, keys, long, hard in (
        (0, DM9, 1, 106), (2.5, DM9, 0.4, 76), (3, DM9, 0.8, 92),
        (4, BB, 1.4, 104), (6, A7, 0.9, 98), (7.5, A7, 0.35, 78),
    ):  # fmt: skip
        piano.strum(beat + on, keys, long, hard, ms=18)
    cello.line(beat, "D3+A3:4 | Bb2+F3:2 A2+E3:2", 80)
violins.line(8, "-:1 A5:1.5! G5:.5 E5:1 | F5:1.5 D5:.5 C#5:1.5 -:.5", 88)
trumpet.line(16, "D5:.6!", 110)  # a shout, for the hand
bone.line(16, "F3+A3:.6!", 110)
old.end = 18
old_desk = Desk(
    {
        "piano": Channel(heard=8, fx=[fx.saturate(8, 0.5)], sends={"hall": -12}),
        "cello": Channel(heard=6, pan=0.2, fx=[fx.low_cut(150)], sends={"hall": -10}),
        "violins": Channel(heard=8, pan=0.2, fx=[fx.low_cut(300)], sends={"hall": -8}),
        "trumpet": Channel(heard=8, pan=-0.2, sends={"hall": -9}),
        "bone": Channel(heard=8, pan=0.2, sends={"hall": -9}),
    },
    {"hall": [fx.space("Scala Milan Opera Hall", 20, 250, 7000)]},
    master=Master(-16, match=0),
)
record = chop(old, old_desk, 0, 8, 16, pitch=4, tune=-20)  # C2 bed, C#2 tune, D2 shout

song = Song("Boom bap", BPM, "D minor")
at = song.form(("verse", 8), ("hook", 4))
rec = song.track("record", record)
hand = song.track("hand", record)
bass = song.track("bass", Sfz("03-babyblue_all", controls=((90, 70),)), late=8, **FEEL)
drums = Drums(song, "vintage", {"kick": "rock"}, **FEEL)
rec.line(0, "C2:8 C2:8 C2:8 C#2:8 | C#2:8 C#2:4 C#2:4")
bass.line(0, "D2:.6! -:1.9 D2:.4 -:.6 A1:.5 | Bb1:.9! -:.6 Bb1:.4 -:.1 A1:.6 -:.9 C#2:.5", 108)
bass.bend((0, -0.2))  # as flat as the record
drums.play(
    0, 2,
    kick="X..x......X.....X.......X.x.....",
    snare="....X..g....X.......X..g....X..g",
    hat="X.x.X.x.X.x.X.x.X.x.X.xxX.x.X.x.",
    ride="-", tom_low="-", style="hiphop", loose=0.5,
)  # fmt: skip
for name, hard in (("kick", 120), ("snare", 121)):  # one strength each, but for the ghosts
    for note in song.tracks[name].notes:
        note.velocity = hard if note.velocity > 60 else note.velocity
drums.layer("kick", "vintage", gain=0.9)
drums.layer("snare", "rock", gain=0.9)
loop(song, 0, 8, 48, but=["record", "hand"])
scratches = [at["hook"] + 7, at["hook"] + 15]
for beat in scratches:
    hand.note(beat, "D2", 0.9, 100)
DIRT = [fx.sampler(4), fx.compress(-13, 2.5, 25, 90), fx.saturate(8, 0.5)]
DUST = [fx.sampler(5), fx.saturate(9, 0.5), fx.high_cut(5500), fx.vinyl(-30)]
desk = Desk(
    {
        "record": Channel(heard=8, fx=[fx.low_cut(130)], bus="loop"),
        "hand": Channel(heard=7, fx=[fx.scratch(*scratches), fx.low_cut(250)]),
        "bass": Channel(heard=8, fx=[fx.saturate(7, 0.4), fx.high_cut(1800), fx.width(0)]),
        "kick": Channel(heard=9, fx=[fx.bell(80, 4, 1), fx.saturate(6, 0.4)], bus="drums"),
        "snare": Channel(heard=8, sends={"room": -14}, bus="drums"),
        "kick_vintage": Channel(heard=5, fx=[fx.width(0)], bus="drums"),
        "snare_rock": Channel(heard=6, sends={"room": -14}, bus="drums"),
        "hats": Channel(heard=5, pan=0.2, fx=[fx.low_cut(500)], bus="drums"),
    },
    {"room": [fx.space("Nice Drum Room", 8, 250, 7000)]},
    {"drums": Bus(DIRT), "loop": Bus(DUST)},
    {"record": (Duck("kick", 2.5, 140), Duck("snare", 3.5, 220)), "bass": Duck("kick", 2.5, 90)},
    master=Master(-13, like="boombap"),
)
```

- **The record** has its own band, hall and form: a bed for the verses, the bed with a tune, another side for the bridge, a shout. Six to eight cuts are a whole beat. Read `inside record` before you touch the song.
- **Form**: the record alone and muffled, 16 bars of bed where the tune looks in every fourth time, 8 with the tune and the hand, the same with the bed cut otherwise, a bridge with no drums, home; the violins leave last.
- **Then cuts, not parts**: `stop` before each hook, one snare into an echo, `brake` before the bridge.
- **What spoils it**: a break that varies, a bright loop, a verse full in its middle, where a voice goes.
