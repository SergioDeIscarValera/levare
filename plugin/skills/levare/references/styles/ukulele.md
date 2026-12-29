# Ukulele, light and happy

96 to 112, major, one soft hand, and small things around it. One with claps on two and four, two hands that strummed everything and a bright master lost beside a published one: "strident, very loud claps". It got better where the claps went and wood and bongos came in. Made of that from its first bar it was "perfect, from beginning to end": [window_down.py](../../examples/window_down.py).

```python
from levare import fx
from levare.engine import Sfz
from levare.mix import Channel, Desk, Master
from levare.score import Song, pitch

song = Song("Ukulele", 104, "G major")
at = song.form(
    ("tune", 8),
)
CHORDS = ["G", "Bm7", "C", "D", "Em7", "C", "D", "G"]
# G C E A, with the G high
GRIP = {
    "G": "G4 D4 G4 B4", "Bm7": "A4 D4 F#4 B4", "C": "G4 C4 E4 C5", "D": "A4 D4 F#4 A4",
    "Em7": "G4 D4 E4 B4", "Am7": "G4 C4 E4 A4", "F": "A4 C4 F4 A4",
}  # fmt: skip
ROOT = {"G": "G1", "Bm7": "B1", "C": "C2", "D": "D2", "Em7": "E2", "Am7": "A1", "F": "F1"}
TIME = {"swing": 1.25, "grid": 0.5}
uke = song.track("uke", Sfz("Ukulele", fingers=3), **TIME)
bass = song.track("bass", Sfz("03-babyblue_all"), **TIME, late=3)
marimba = song.track("marimba", Sfz("Struck Idiophones/Marimba.sfz", fingers=3), **TIME)
flute = song.track("flute", Sfz("Solo Flute"), **TIME, late=8)
bongos = song.track("bongos", Sfz("Bongos.sfz", tuned=False), **TIME)
conga = song.track("conga", Sfz("Struck Membranophones/Conga.sfz", tuned=False), **TIME)
shaker = song.track("shaker", Sfz("Shaker, Small", tuned=False), **TIME, late=4)
# Sixteenths. O the high bongo, S the same shut, L the low one, C the conga
SKINS = (
    {"O": "...89.......9.8.", "S": ".....787.....7..", "L": "9.......8..8....", "C": "9..8....9..8..8."},
    {"O": "....9.8.....9.8.", "S": "...7.7.7.......8", "L": "9.........88....", "C": "9..8....9..8..8."},
)  # fmt: skip
KEYS = {"O": 60, "S": 61, "L": 63, "C": 64}
for bar, name in enumerate(CHORDS):
    beat, grip, root = at["tune"] + bar * 4, GRIP[name].split(), pitch(ROOT[name])
    for half in (0, 2):  # a touch that stops on 1 and 3, a stroke that falls away on 2 and 4
        uke.strum(beat + half, grip[:3], 0.3, 58, ms=14)
        uke.strum(beat + half + 1, grip, 0.48, 82, ms=26)
        uke.strum(beat + half + 1.5, grip[1:], 0.24, 70, ms=12)
        uke.strum(beat + half + 1.75, grip[1:], 0.22, 65, ms=12, up=True)
    for when, up, long, hard in ((0, 0, 1.2, 84), (1.75, 0, 0.25, 66), (2, 7, 1, 78)):
        bass.note(beat + when, root + (up if root < 34 else -5 * (up > 0)), long, hard)
    for who, digits in SKINS[bar % 2].items():
        for i, digit in enumerate(digits):
            if digit != ".":
                (conga if who == "C" else bongos).note(
                    beat + i / 4, KEYS[who], 0.25, 8.5 * int(digit)
                )
    for i in range(16):
        if i % 4 != 1:
            shaker.note(beat + i / 4, 65 if i % 4 else 64, 0.2, 57 if i % 4 == 2 else 43)
marimba.line(at["tune"], "G4:1 B4:.5 D5:1.5 -:1 | F#5:.5 E5:.5 D5:1 -:2", 86)
flute.line(at["tune"], "D4:3.5 -:.5 | F#4:3.5 -:.5", 62)
SKIN = [fx.low_cut(45), fx.shelf_low(110, 4), fx.bell(260, -4, 0.8), fx.high_cut(3000)]
desk = Desk(
    {
        "uke": Channel(
            heard=8, pan=-0.25, fx=[fx.low_cut(200), fx.high_cut(10000)], sends={"room": -9}
        ),
        "bass": Channel(
            heard=7, fx=[fx.shelf_low(80, 5), fx.bell(240, -5, 0.8), fx.high_cut(2500)]
        ),
        "marimba": Channel(heard=6, pan=0.2, sends={"room": -10}),
        "flute": Channel(
            heard=5, fx=[fx.bell(1700, -5, 0.7), fx.high_cut(6000)], sends={"room": -5}
        ),
        "bongos": Channel(heard=6, pan=0.35, fx=[fx.high_cut(9000)], sends={"room": -10}),
        "conga": Channel(heard=6, fx=SKIN),
        "shaker": Channel(heard=5, pan=-0.5, sends={"room": -12}),
    },
    {"room": [fx.space("French 18th Century Salon", 10, 220, 9000)]},
    master=Master(-16, genre="ukulele", match=0.3),
)
```

- **The hand is the snare**: nearly nothing on 1 and 3, and on 2 and 4 a stroke that falls away in sixteenths. Nobody has to clap. If `strokes` warns, here it is no fault.
- **Around it**, soft, yours to choose: bongos or a cajon, wood with the tune, a low flute, an accordion that answers. Another piece, with clarinet, harmonica and pizzicato bass, was preferred to a published one.
- **Form**: the hand and the bongos from the first bar, a chorus for the flute, eight bars with no bass, eight that bend, and home one by one.
- **What spoils it**: claps, a tambourine, a high whistle over the chorus, a shelf of highs on the strings. From 2.5 to 10 kHz the piece that lost had 5 to 10 dB more than the published one. `Master(like="ukulele")` is brighter than this.
