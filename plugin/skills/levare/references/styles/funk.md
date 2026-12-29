# Funk

95 to 116 BPM. The bass is the boss, and the third beat is empty: that hole is what moves the head. This is the electric kind.

```python
from levare import fx
from levare.drums import Drums
from levare.engine import Sfz, Surge
from levare.mix import Channel, Desk, Master
from levare.score import Song
from levare.tonewheel import organ

L = "patches_3rdparty/"
song = Song("Funk", 101, "C major")
at = song.form(("street", 8), ("stairs", 4))
feel = {"swing": 1.3, "grid": 0.5}
T = song.track
own = {
    "kick": (Surge(L + "Databroth/FX/Kick"), "G1"),
    "snare": (Surge(L + "Emu/Drums/T9 Snare"), "C3"),
    "hat": (Surge(L + "Cybersoda/Drums/Old Hat"), "C4"),
    "hat_open": (Surge(L + "Psiome Send Sound/Percussion/Hat Electro"), "C2"),
}
drums = Drums(song, "909", own, **feel)
for bar in range(12):
    end = 7 if bar == 11 else 16  # and there everybody stops
    kick, snare = (
        ("X.........X.....", "....X.......X...")
        if bar % 2 == 0
        else ("X.X.......X.....", "....X.......X.x.")
    )
    drums.steps(
        4 * bar,
        kick=kick[:end],
        snare=snare[:end],
        hat="oog.g.g.oog.g.g."[:end],
        hat_open=".......x.......X"[:end],
    )
drums.layer("snare", (Surge(L + "Giana Brotherz/Drums/Clap"), "C2"), name="slap")
bass = T("bass", Sfz("04-babyblue_warm"), late=6, **feel)
LOW = [
    "C2:.25! -:.5 Eb2:.2 -:.05 C2:.34 -:2.16 G1:.25 Bb1:.25!",
    "C2:.34! -:.16 C2:.34 -:.16 F2:.4 -:.1 Eb2:.25~ C2:.25 -:1.5 Bb1:.34 -:.16",
] * 4 + [
    "Ab1:.7! -:.05 Ab2:.2 -:.05 Ab1:.34 -:.16 C2:.34 -:.16 Db2:.2 -:.05 D2:.2 -:.05 Eb2:.34 -:.16 Ab1:.34 -:.16 Gb1:.2 -:.05 A1:.2 -:.05",
    "Bb1:.7! -:.05 Bb2:.2 -:.05 Bb1:.34 -:.16 D2:.34 -:.16 Eb2:.2 -:.05 E2:.2 -:.05 F2:.34 -:.16 Bb1:.34 -:.16 Ab1:.2 -:.05 B1:.2 -:.05",
    "C2:.7! -:.05 C3:.2 -:.05 C2:.34 -:.66 G1:.34 -:.16 Bb1:.34 -:.16 C2:.2 -:.8",
    "G1:.34! -:.16 G2:.2 -:.3 G1:.34 -:.16 G2:.2",
]
C, UP = "G3 C4 E4", ["Gb3 C4 Eb4", "Ab3 D4 F4", "Bb3 E4 G4", "B3 F4 G4"]
hands = [
    T(name, Sfz(guitar, release=0.03, fingers=3), late=late, **feel)
    for name, guitar, late in (("left", "emily_clean", 4), ("right", "07-black_twang", 14))
]
stab = T("stab", organ("868000000", "third"), **feel)
for bar, line in enumerate(LOW):
    beat = 4 * bar
    bass.line(beat, line, 104)
    for hand in hands:
        if bar >= 8:  # dead strings that never stop, and a chord before the two and the four
            text = "-.xx..Dx-.xx..Dx"[: 8 if bar == 11 else 16]
            hand.strums(beat, [UP[bar - 8].split()], text, 0.25, 96, 7)
        elif bar % 2:
            hand.strums(beat, [C.split()], "D.xD-", 0.25, 92, 9)
            hand.strums(beat + 1.75, [["F3", "Bb3", "D4"]], "D-.U-", 0.25, 92, 9)
            hand.strums(beat + 3, [["A3", "C4", "F4"]], "DU.-", 0.25, 92, 9)
        else:
            hand.strums(beat, [C.split()], "D.xD-..D-.U-DU.-", 0.25, 92, 9)
    for step in (0, 3, 6, 8, 11, 14) if bar >= 8 else ():
        if bar < 11 or step < 7:
            stab.note(beat + step / 4, UP[bar - 8].split(), 0.2)
lead = T("lead", Surge("patches_factory/Leads/Talky 1 MW", glide=40), late=6, **feel)
lead.line(
    at["stairs"],
    "-:2 C5:.5 Db5:.25 Eb5:.25~ Db5:.5 C5:.5~ | D5:1.5~ Bb4:.5 -:.5 G4:.25 Ab4:.25 Bb4:.5 D5:.5~ | E5:2~ D5:.25~ C5:.25~ Bb4:.5",
    100,
)
AMP = [fx.amp(3, 3, "Direct Cabinet N3"), fx.low_cut(170), fx.bell(640, -5), fx.high_cut(5000, 2)]
SHUT = [fx.width(0), fx.damp(2, 30)]
desk = Desk(
    {
        "kick": Channel(1.5, fx=[fx.bell(44, 5)]),
        "snare": Channel(-1, fx=SHUT, sends={"room": -16}),
        "slap": Channel(-7, fx=SHUT, sends={"room": -10}),
        "hat": Channel(-15, fx=[fx.double(9, 4)], sends={"room": -8}),
        "hat_open": Channel(-12, fx=[fx.double(11, 5)]),
        "bass": Channel(5, fx=[fx.shelf_low(85, 3), fx.high_cut(360, 2), fx.width(0)]),
        "left": Channel(-12, pan=-1, fx=AMP, sends={"room": -3}),
        "right": Channel(-12, pan=1, fx=AMP, sends={"room": -3}),
        "stab": Channel(-14, fx=[fx.low_cut(250), fx.leslie((0, "fast"))], sends={"room": -8}),
        "lead": Channel(-3, fx=[fx.low_cut(250), fx.chorus(0.6, 2)], sends={"room": -6}),
    },
    {"room": [fx.space("Masonic Lodge", 4, 400, 17000, decay=0.7), fx.width(2), fx.air(-16)]},
    master=Master(-15, genre="funk"),
)
```

- **Weight**: the bass 17 dB over the guitars, dark, in notes of a fifth of a second. The snare is gone in a tenth.
- **Street and stairs**: in one the hole, in the other strings that never stop, 3+3+2 of the organ, and a tune that begins in the third beat. In its eighth bar all stop.
- **Form**: guitars alone 4, street, stairs, street with a held organ, stairs, drums nearly alone 8, street with a clavinet that falls in the hole, 8 quiet bars, stairs twice. To end, a hit, and the tune alone in the hole.
- **A band**: `Drums(song, "vintage")` with `play(style="funk")` and ghost notes, E9 for long, horns that answer with a short run, a clavinet through `fx.wah(touch=True)`, a guitar that says three notes for ever.
- **What spoils it**: everybody in sixteenths, a bass that holds, pads in the street.
