# The eighties: synthwave and pop

Pop 104 to 126 BPM, synthwave 80 to 118, the dark kind 120 to 140. The bass is the boss and gallops: low, low, high in each beat. Over it one voice says one bar, and in the next one nobody does.

```python
from levare import fx
from levare.drums import KITS, Drums
from levare.engine import Surge
from levare.mix import Channel, Desk, Master
from levare.score import Song, chord, pitch, voiced

F, L = "patches_factory/", "patches_3rdparty/"
song = Song("The last coin", 112, "C major")
at = song.form(("street", 8), ("sea", 8))
T = song.track
drums = Drums(song, "eighties", {"cymbals": "rock"})
crack = T("crack", Surge(L + "John Valentine/Percussion/Snare Tom 2", tuned=False))
thump = T("thump", Surge(L + "Malfunction/Drums/Kick 1", tuned=False))
low, high = (T(name, Surge(L + "Luna/Basses/Chonky Analog Bass 1")) for name in ("low", "high"))
DRY = (("a_amp_eg_release", 0.35), ("send_fx_1_return", 0.0), ("send_fx_2_return", 0.0))
riff = T("riff", Surge(F + "Plucks/Cuto", set=DRY))
string = T("string", Surge(L + "Jacky Ligon/Pads/String Machine 2"))
lead = T("lead", Surge(F + "Leads/Moogy Saw", glide=70))
pad = T("pad", Surge(F + "Polysynths/Juno-60 Strings"))
back = T("back", KITS["rock"][0])
STREET = [("C", "C2"), ("C", "C2"), ("Bb", "Bb1"), ("F", "F1")] * 2
SEA = [
    ("F", "F1"),
    ("G", "G1"),
    ("Em7", "E1"),
    ("Am", "A1"),
    ("F", "F1"),
    ("G", "G1"),
    ("Bb", "Bb1"),
    ("G", "G1"),
]
near = []
for bar, (name, root) in enumerate(STREET + SEA):
    beat, key = 4 * bar, pitch(root)
    drums.steps(
        beat, kick="X...X...X...X...", hat=("X.X.X.X.X.X.X.X.", "X.X.X.X.X.XxX.XX")[bar % 2]
    )
    for q in range(4):
        thump.note(beat + q, "C2", 0.4, 110)
        low.note(beat + q, key, 0.2, 88)  # it stops, and the other two push
        low.note(beat + q + 0.5, key, 0.17, 108)
        high.note(beat + q + 0.75, key + 12, 0.15, 120)
    for q in (1, 3):
        crack.note(beat + q, "C3", 0.4, 110)
    if bar >= 8:
        near = voiced(name, near, 48, 60)
        pad.note(beat, near, 3.9, 88)
for bar, says in (
    (0, "G4:.75 C5:.75 E5:.5 D5:.5 C5:.25 D5:.75"),
    (2, "F4:.75 Bb4:.75 D5:.5 C5:.5 Bb4:.25 C5:.75"),
):
    riff.line(4 * bar, says, 100)
    riff.line(4 * bar + 16, says, 100)
string.line(16, "G4:7~ C5:1~ | D5:4~ | C5:4", 88)
lead.line(
    at["sea"],
    "-:.5 G5:.5~ C6:1.5 B5:.5~ A5:1 | B5:1.5 A5:.5~ G5:1 D5:1 | -:.5 E5:.5~ B5:1.5 A5:.5~ G5:1 | A5:1.5 G5:.5~ E5:2",
    104,
)
back.note(at["sea"] - 4, KITS["rock"][1]["crash"], 4, 112)
drums.steps(at["sea"] - 1, tom_high="XX..", tom_mid="..X.", tom_low="...X")
drums.hit("crash", at["sea"])
desk = Desk(
    {
        "kick": Channel(-7, fx=[fx.low_cut(45), fx.bell(140, 5)]),
        "thump": Channel(-4, fx=[fx.low_cut(45), fx.bell(88, 6, 1.2)]),
        "crack": Channel(-4, fx=[fx.bell(1300, 3)], sends={"room": -7}),
        "hats": Channel(-3.5, sends={"room": -8}),
        "toms": Channel(-8, sends={"room": 0}),
        "cymbals": Channel(-6, fx=[fx.width(1.4)]),
        "low": Channel(-5, fx=[fx.low_cut(40), fx.bell(165, 5), fx.high_cut(1500, 1), fx.width(0)]),
        "high": Channel(-4, fx=[fx.low_cut(60), fx.bell(480, 6, 0.7), fx.width(0)]),
        "riff": Channel(-4.5, fx=[fx.saturate(5), fx.high_cut(3400, 1)], sends={"room": -5}),
        "string": Channel(-3.5, fx=[fx.low_cut(250), fx.chorus(0.35, 3, 0.6)], sends={"hall": -8}),
        "lead": Channel(
            2, fx=[fx.saturate(9), fx.high_cut(4200, 1), fx.chorus(0.6)], sends={"hall": -12}
        ),
        "pad": Channel(-6, fx=[fx.low_cut(120), fx.chorus(0.5)], sends={"hall": -14}),
        "back": Channel(
            -3, fx=[fx.backwards((at["sea"] - 4, at["sea"])), fx.low_cut(900), fx.width(1.6)]
        ),
    },
    {
        "room": [fx.space("Masonic Lodge", 8, 500, 17000, decay=0.6), fx.width(2)],
        "hall": [fx.space("Musikvereinsaal", 25, 250, 15000)],
    },
    master=Master(-13, genre="electronic"),
)
```

- **The gallop** weighs as much as all the drums: set both by hand, not with `heard`. Its low notes are dark and its octave bright, so they are two channels.
- **Half of the riff is its silence.** A patch with an echo of its own fills it: turn that off.
- **Space**: a room, bright and wide, on snare, hats and riff. The same piece without it lacked "stars, space".
- **Once in a while**: a cymbal backwards into each new part, a tom that falls, a run of bells. "Occasional effects that make it professional".
- **Form**: riff 16, chorus 8, drums alone 4, riff, a night with no drums, chorus twice, the last a tone higher, the riff alone.
- **Synthwave**: slower, minor, i VI III VII. The snare in a big room shut at once, `fx.space("Large Wide Echo Hall", gate=0.25)`, bass in eighths.
- **What spoils it**: everybody at once, jazz chords, a dry snare, stars that sound like a music box.
