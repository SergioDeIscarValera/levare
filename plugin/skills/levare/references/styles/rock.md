# Rock

90 to 170 BPM. Drums, a bass and two guitars, and the riff is the tune: most bars have no other.

```python
from levare import fx
from levare.breath import breathe
from levare.drums import Drums
from levare.engine import Sfz
from levare.guitarist import shapes
from levare.mix import Bus, Channel, Desk, Duck, Master
from levare.score import Song, pitch

song = Song("Low sun", 124, "E minor")
at = song.form(("riff", 4), ("chorus", 4), ("end", 2))
drums = Drums(song, "rock", {"snare": "vintage"})
bass = song.track("bass", Sfz("05-darkblack_pluck"), late=2)
left = song.track("left", Sfz("04-green_twang", fingers=6), late=3)
right = song.track("right", Sfz("emily_clean", fingers=6), late=5)
lead = song.track("lead", Sfz("Heavy Single L"), late=6)

# beat, root, beats it rings: the snare falls in the holes
RIFF = [(0, "E", 0.45), (0.5, "E", 0.45), (1.5, "G", 0.9), (2.5, "A", 0.45), (3.5, "E", 0.4)]
TURN = [(0, "E", 0.45), (0.5, "E", 0.45), (1.5, "G", 0.9), (2.5, "Bb", 0.45), (3, "A", 0.9)]
for bar in range(4):
    for off, root, long in TURN if bar % 2 else RIFF:
        beat, low = at["riff"] + 4 * bar + off, pitch(root + "2")
        low += 12 * (low < 40) - 12 * (low >= 52)
        for track in (left, right) if bar > 1 else (left,):  # the other side is the news
            track.strum(beat, [low, low + 7, low + 12], long, 108, ms=5)
        bass.note(beat, low - 12 if low >= 40 else low, long, 106)

CHORDS = "Em | G | D | A"
for track, how in ((left, "D.dud.du"), (right, "D...D.du")):
    track.strums(at["chorus"], [keys for _, keys in shapes(CHORDS)], how, velocity=104, ms=9)
for bar, root in enumerate(("E1", "G1", "D2", "A1")):
    for eighth in range(8):
        bass.note(at["chorus"] + 4 * bar + eighth / 2, root, 0.45, 104 if eighth % 4 == 0 else 92)
lead.line(at["chorus"] + 8, "-:.5 F#3:.5 A3:1 D4:1.5 C#4:.5 | E4:3! -:1", 104)
lead.scoop(at["chorus"] + 12, by=-2, over=0.3)
breathe(song, "lead", shakes=0.9)

drums.play(0, 4, kick="x.x...x...x...x." * 4, snare="....X.......X..." * 4, style="rock")
drums.play(16, 4, kick="x.....x.x.x....." * 4, snare="....X.......X..." * 4,
           ride="X.x.X.x.X.x.X.x." * 4, hat="-", style="rock", fill=True)  # fmt: skip
drums.hit("crash", at["chorus"], 116)
for what in ("kick", "crash"):
    drums.hit(what, at["end"], 118)
for track in (left, right):
    track.strum(at["end"], ["E2", "B2", "E3"], 8, 118)
bass.note(at["end"], "E1", 8, 112)

desk = Desk(
    {
        "kick": Channel(
            heard=8, fx=[fx.shelf_low(70, 3), fx.bell(350, -4), fx.shelf_high(3000, 5)]
        ),
        "snare": Channel(
            heard=9, fx=[fx.bell(200, 2), fx.shelf_high(5000, 3)], sends={"room": -10}
        ),
        "cymbals": Channel(heard=4, sends={"room": -14}),
        "hats": Channel(heard=4, pan=0.25),
        "toms": Channel(heard=7, sends={"room": -10}),
        "bass": Channel(
            heard=7, fx=[fx.compress(-20, 3, 12, 120), fx.saturate(5, 0.4), fx.width(0)]
        ),
        "left": Channel(
            heard=5, pan=-0.85, fx=[fx.crunch(22, mid=2), fx.low_cut(90)], bus="guitars"
        ),
        "right": Channel(
            heard=5, pan=0.85, fx=[fx.crunch(26, mid=1, bright=1), fx.low_cut(90)], bus="guitars"
        ),
        "lead": Channel(heard=7, fx=[fx.crunch(28, mid=4, bright=-3)], sends={"room": -9}),
    },
    {"room": [fx.space("Nice Drum Room", 8, 200, 9000)]},
    ducks={
        "left": Duck("snare", 3, 110),
        "right": Duck("snare", 3, 110),
        "bass": Duck("kick", 2, 90),
    },
    buses={"drums": Bus([fx.compress(-9, 2, 30, 90)]), "guitars": Bus()},
    master=Master(-13, genre="rock"),
)
```

## What it is made of

- **The riff** has two bars, few notes, and holes where the snare falls. It leans on an open string, hardly changing.
- **Hard or merry.** Fifths with no third over E, G, A and D are hard. I V vi IV in whole major chords, thirds in parallel and a tune over E5 are a pop song.
- **Who comes in** is the form: one guitar, then the other side.
- **Two guitars** are two instruments, amplifiers and hands, hard to each side. Each at 5, their row in the table says 7.
- **A lead** is a visitor, around the fourth octave: it bends into its long notes and shakes them, and is no louder than the guitars.
- **The drums** are at 8 or 9, a digit less under a lead: `strokes` from 7 up.

## The amplifier

`fx.crunch(gain, mid, bright, tight)`. `gain`: 8 to 14 for a rock and roll, 20 to 28 a rhythm, 28 to 32 a lead. `mid`: 3 to 6 is the seventies, 0 to -4 is modern. Whole chords blur over 26. `heavy.guitars` play muted by the palm too: `g.channels(heard=7, gain=24, amp=fx.crunch)`.

## What spoils it

- **The guitars behind**: one lost to another with them at 3 and the lead at 7.
- `fx.high_gain`, of metal, turned down, or `fx.amp`, whose speaker lets the highs by.
