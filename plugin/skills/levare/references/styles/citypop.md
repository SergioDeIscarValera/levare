# City pop

98 to 116 BPM. Jazz chords over a drum machine that dances, an electric piano, a clean guitar that chops, one voice in front. Some is nearer to rock and some softer: both are right.

```python
from levare import fx
from levare.breath import breathe
from levare.drums import Drums
from levare.engine import Sfz, Surge
from levare.mix import Channel, Desk, Master
from levare.score import Song, pitch, voiced

song = Song("Bay lights", 106, "D major")
at = song.form(("chorus", 8))
T = song.track
drums = Drums(song, "eighties")
bass = T("bass", Sfz("05-darkblack_pluck"), late=3)
rhodes = T("rhodes", Sfz("jRhodes3d-st.sfz", fingers=3), late=4)
chop = T("chop", Sfz("emily_clean", release=0.04, fingers=3))
sax = T("sax", Sfz("Tenor Saxophone - Vibrato"), late=6)
brass = T("brass", Surge("patches_factory/Brass/JX-10 Double Brass"))
CHORDS = [("Gmaj7", "G2"), ("F#7", "F#2"), ("Bm9", "B1"), ("D9", "D2")] * 2
near, high, shout = [], [], []
for bar, (name, low) in enumerate(CHORDS):
    b, key = 4 * bar, pitch(low)
    near = voiced(name, near, 54, 73, wide=True, most=4)
    high = voiced(name, high, 62, 78, most=3)
    shout = voiced(name, shout, 62, 76, most=3)
    after = pitch(CHORDS[(bar + 1) % 8][1]) - 1
    if bar % 2 == 0:
        hits = [(0, key, 0.7, 106), (1.5, key + 12, 0.2, 94), (1.75, key + 12, 0.18, 68)]
        hits += [(2.5, key, 0.4, 96), (3, key + 7, 0.35, 88), (3.5, after, 0.4, 90)]
        holds = [(0, 1.2, 68), (1.75, 0.4, 52), (2.5, 1.2, 62)]
    else:
        hits = [(0, key, 0.7, 106), (0.75, key, 0.18, 72), (1.5, key + 7, 0.35, 90)]
        hits += [(2, key + 12, 0.22, 100), (2.75, key + 12, 0.2, 78), (3.5, after, 0.4, 90)]
        holds = [(0, 0.45, 62), (0.75, 1.8, 64), (3.5, 0.45, 56)]
        for off, long in ((3, 0.22), (3.5, 0.4)):
            brass.note(b + off, shout, long, 104)
    for off, note, long, hard in hits:
        bass.note(b + off, note, long, hard)
    for off, long, hard in holds:
        rhodes.note(b + off, near, long, hard)
    chop.strums(b, [high], ("-xD-.xU--xD-xU.-", "-xD-U-x--.D-U-xx")[bar % 2], 0.25, 82, 8)
    drums.steps(b, clap="....x.......x...", tambourine="..o...o...o...o.")
KICK, HAT = "X......x..X.....X..x...x..X..x..", "x.o.x.o.x.o.x.o."
none = dict.fromkeys(("ride", "tom_low", "tom_mid", "tom_high"), "-")
drums.play(0, 8, kick=KICK * 4, snare="....X.......X..." * 8, hat=HAT * 8, loose=0.3, **none)
sax.line(0, "-:.5 A4:.5 D5:.5 F#5:1.5! E5:.5 D5:.5~ | D5:1.5 C#5:.5 A#4:1 -:1", 100)
sax.line(8, "-:.5 A4:.5 B4:.5 F#5:1.5! D5:.5 E5:.5~ | E5:1 C5:.5 D5:.5 A4:1 -:1", 100)
# under a long note of the lead nobody holds the one a semitone below, in any octave
long = [n for n in sax.notes if n.length >= 0.95]
for part in (rhodes, chop, brass):
    part.notes = [
        n
        for n in part.notes
        if not any(
            (s.pitch - n.pitch) % 12 == 1
            and n.start < s.start + s.length
            and s.start < n.start + n.length
            for s in long
        )
    ]
breathe(song, "sax", shakes=True, much=0.8)
desk = Desk(
    {
        "kick": Channel(heard=7, fx=[fx.low_cut(38), fx.shelf_low(90, 2), fx.width(0)]),
        "snare": Channel(heard=6, fx=[fx.shelf_high(6000, 3)], sends={"gate": -6, "room": -12}),
        "clap": Channel(heard=4, sends={"gate": -10}),
        "hats": Channel(heard=3, pan=0.25, sends={"room": -12}),
        "percussion": Channel(heard=2, pan=-0.35, sends={"room": -12}),
        "bass": Channel(heard=7, fx=[fx.low_cut(36), fx.compress(-22, 3, 12, 110), fx.width(0)]),
        "rhodes": Channel(
            heard=5, fx=[fx.low_cut(160), fx.tremolo(1.5, 0.25), fx.chorus(0.5, 2, 0.4)]
        ),
        "chop": Channel(heard=4, pan=-0.6, fx=[fx.low_cut(350), fx.chorus(0.8, 2, 0.5)]),
        "brass": Channel(heard=5, fx=[fx.low_cut(250), fx.width(1.5)], sends={"hall": -14}),
        "sax": Channel(
            heard=8,
            fx=[fx.low_cut(150), fx.width(0.7), fx.shelf_high(4500, 3)],
            sends={"room": -10, "hall": -9},
        ),
    },
    {
        "gate": [fx.space("Large Wide Echo Hall", gate=0.22), fx.low_cut(300)],
        "room": [fx.space("Masonic Lodge", 10, 300, 13000, decay=0.8), fx.width(1.6)],
        "hall": [fx.space("Musikvereinsaal", 35, 300, 11000, decay=1.6)],
    },
    master=Master(-14, genre="pop"),
)
```

- **The chords are the genre**: IV, III7, vi, and a II V that leaves for somewhere else. Ninths and thirteenths, four notes at most.
- **One in front at a time**: a clean guitar in the verses, the sax in the chorus, a synth that slides, `glide=45`, in the solo. Bells of an `FM` piano, `patches_factory/Keys/DX EP`, in the holes.
- **The sax is the tenor.** A dry alto in one channel pinched at 3 kHz and narrowed the chorus.
- **Clean** is air over 4 kHz and width, not fewer parts.
- **The way up**: hats in sixteenths, strings above, the band hits together in the last bar and stops.
- **Form**: lights and electric piano alone, verse, way up, chorus, the same again, solo, eight bars with no beat, the last chorus, a chord that rings.
