"""One Thread: a tune that is its own shadow, two bars later. Winds, then a night club, then all."""

import sys

from levare import fx
from levare.clay import changes, mould, moved
from levare.drums import Drums
from levare.engine import Sfz
from levare.harmony import progression, voices
from levare.laws import Canon, Height, Leaps, OnChord, Peak, Repeats
from levare.mix import Bus, Channel, Desk, Duck, Master
from levare.score import Song, chord, pitch, voiced
from levare.session import produce

song = Song("One Thread", 92, "D minor", tempo=[(0, 84), (32, 92), (216, 84), (220, 72), (222, 60)])
at = song.form(
    ("thread", 8), ("shadow", 8), ("club", 18), ("lift", 4), ("all", 16), ("coda", 4),
)  # fmt: skip
BAR = 4

# The tune. Its rhythm and its chords are written, and the notes are what the laws leave: over
# each chord it has to agree with what it sang two bars before.
CHORDS = "Dm | Bb | F | Gm | Bb | Dm | Gm A7 | Dm"
TUNE = mould(
    "A4:1.5 _:.5 _ _ | _:3 _:.5 _:.5 | _:1.5 _:.5 _ _ | _:2 _ _ | _:1.5 _:.5 _ _ | _:3 _:.5 _:.5 |"
    "_ _ _ _ | D4:4",
    CHORDS, "D minor", low="A3", high="F5", heat=0.7, seed=2,
    laws=[Canon(8), Leaps(9), Repeats(2), Peak(), OnChord(1), Height("45675421")],
)  # fmt: skip
# The same tune in the light of F, with the chords that a night club would find for it.
CLUB = progression(
    "_ _ | _ _ | _ _ | _ _ | _ _ | _ _ | Gm7 C7 | Fmaj7",
    "F",
    "jazz",
    melody=TUNE,
    seed=1,
    heat=0.75,
)
WALK = mould(
    "1 _ _ _ | " * 7 + "1 _ 5 _", CLUB, "F", "jazz", low="E1", high="A2", heat=0.6, seed=3,
    laws=[Leaps(9), Repeats(1), OnChord(1, 3)],
)  # fmt: skip
SOLO = mould(
    "-:.5 _:.5 _:.5 _:.5 _:1 -:1 | -:.5 _:.5 _:.5 _:.5 _:.5 _:.5 _:1 | _:1.5 _:.5 -:1 _:.5 _:.5 |"
    "_:.5 _:.5 _:.5 _:.5 _:2 | -:.5 _:.5 _:.5 _:.5 _:.5 _:.5 _:.5 _:.5 | _:1.5 _:.5 _:1 -:1 |"
    "_:.5 _:.5 _:.5 _:.5 _:.5 _:.5 _:.5 _:.5 | _:3 -:1",
    CLUB, "F", "jazz", low="F4", high="D6", heat=0.6, seed=5,
    laws=[Leaps(9), Repeats(2), Peak(5), OnChord(1), Height("34567865")],
)  # fmt: skip
CHOIR = voices(CHORDS, ("D2 D3", "A2 F4", "D3 A4", "A3 D5"), key="D minor")

piano = song.track("piano", Sfz("salamander"))
oboe = song.track("oboe", Sfz("OboeSusVib"), late=6)
bassoon = song.track("bassoon", Sfz("BassoonSus"), late=10)
harp = song.track("harp", Sfz("VSCO-2-CE-1.1.0/Harp.sfz"))
sax = song.track("sax", Sfz("Weresax/Programs/Sax.sfz"), late=14, swing=1.7)
rhodes = song.track("rhodes", Sfz("jRhodes3d-st.sfz"), late=8, swing=1.7)
upright = song.track("upright", Sfz("d_smolken_rubner_bass_pizz"), late=4)
bass = song.track("bass", Sfz("05-darkblack_pluck"), late=2)
violins = song.track("violins", Sfz("ViolinEnsSusVib"))
horn = song.track("horn", Sfz("FHornSus"), late=6)
low = song.track("low strings", Sfz("CelloEnsSusVib"))
inner = song.track("inner strings", Sfz("ViolaEnsSusVib"))
timpani = song.track("timpani", Sfz("Timpani.sfz"))
drums = Drums(song, "jazz-full", {"kick": "rock", "snare": "vintage"}, late=4)


def phrase(track, start, line, velocity, swell=10, gate=1.0):
    """A line that leans on its high notes, as whoever blows has to."""
    before = len(track.notes)
    track.line(start, line, velocity, gate)
    new = track.notes[before:]
    top, bottom = max(n.pitch for n in new), min(n.pitch for n in new)
    for note in new:
        note.velocity += round(swell * ((note.pitch - bottom) / (top - bottom) - 0.5))


def ripple(track, start, chords, velocity, low_="D3", high="A4", step=0.5):
    """Broken chords, up and back."""
    near = []
    for beat, name in changes(chords):
        near = voiced(name, near, pitch(low_), pitch(high))
        way = [*near, near[0] + 12, *near[:0:-1]]
        long = (
            next((b for b, _ in changes(chords) if b > beat), len(chords.split("|")) * BAR) - beat
        )
        for i in range(round(long / step)):
            track.note(
                start + beat + i * step, way[i % len(way)], step * 2.2, velocity - 9 * (i % 2)
            )


def roots(track, start, chords, velocity, octave=2):
    for beat, name in changes(chords):
        long = (
            next((b for b, _ in changes(chords) if b > beat), len(chords.split("|")) * BAR) - beat
        )
        track.note(
            start + beat,
            chord(name, octave)[0] if "/" not in name else chord(name)[0],
            long * 0.98,
            velocity,
        )


# Thread: the piano alone says it.
s = at["thread"]
phrase(piano, s, TUNE, 78, 14, gate=1.02)
for beat, name in changes(CHORDS):
    piano.note(s + beat, chord(name, 2)[0], 1.9 if beat in (24, 26) else 3.8, 54)
    if beat not in (24, 26):
        piano.strum(s + beat + 1.5, voiced(name, [57], 50, 66), 2.4, 44, ms=22)

# Shadow: the oboe leads and the bassoon is the same line, two bars late and an octave down.
s = at["shadow"]
phrase(oboe, s, TUNE, 84)
phrase(bassoon, s, moved(TUNE, "D minor", -7, later=8), 80)
ripple(harp, s, CHORDS, 62)
roots(piano, s, CHORDS, 50)

# Club: who says it now is a sax, and the chords have moved under it.
s = at["club"]
for half in (0, 32):
    upright.line(s + half, WALK, 92)
    near = []
    for i, (beat, name) in enumerate(changes(CLUB)):
        near = voiced(name, near, 53, 72)
        for when, long, how in ((0, 1.4, 0),) if i % 3 else ((0, 0.4, 6), (1.5, 0.45, -8)):
            rhodes.note(s + half + beat + when, near, long, 62 + how)
    for bar in range(8):
        here = s + half + bar * BAR
        drums.steps(here, ride="x...X..xx...X..x", hat_pedal="....x.......x...")
        drums.steps(here, sidestick="....x..........." if bar % 4 < 3 else "....x.....x..x..")
        drums.steps(here, kick="o.........g....." if bar % 2 else "o...............")
phrase(sax, s, TUNE, 80, 16)
phrase(rhodes, s + 32, SOLO, 84, 14, gate=0.9)
phrase(sax, s + 32 + 16, "-:2 F4:.5 G4:.5 A4:1 | C5:3 -:1", 70)
rhodes.strum(s + 64, voiced("Fmaj9", [60], 53, 76), 7, 60, ms=60)
upright.note(s + 64, "F1", 6, 88)
drums.hit("splash", s + 64, 60)

# Lift: the bass finds the fifth and stays there.
s = at["lift"]
for i in range(32):
    piano.note(s + i * 0.5, ("A4", "D4", "E4", "D4")[i % 4], 0.6, 46 + i + 6 * (i % 4 == 0))
    if i % 2 == 0:
        bass.note(s + i * 0.5, "A1", 0.9, 66 + i)
low.line(s, "A2:8 | A2:8", 70)
inner.line(s, "E3+A3:4 | F3+A3:4 | G3+C#4:4 | A3+C#4:4", 74)
drums.steps(s + 8, step=0.5, kick="x.x.x.x.x.x.xxxx")
drums.steps(s + 12, snare="g.g.o.o.o.x.xxXX")
timpani.note(s + 14, "A2", 2, 80)

# All: the violins lead, the horn is the shadow, and the choir moves as little as it can.
s = at["all"]
for half in (0, 32):
    phrase(violins, s + half, moved(TUNE, "D minor", 7 if half else 0), 92 + half // 8)
    phrase(horn, s + half, moved(TUNE, "D minor", -7 if not half else 0, later=8), 92)
    for voice, (track, velocity) in zip(
        CHOIR, ((low, 84), (low, 74), (inner, 74), (inner, 74)), strict=True
    ):
        track.line(s + half, voice, velocity, gate=1.0)
    ripple(piano, s + half, CHORDS, 78, "D4", "A5", 0.25)
    ripple(harp, s + half, CHORDS, 70)
    for beat, name in changes(CHORDS):
        root = 26 + (chord(name)[0] - 26) % 12
        long = 2 if beat in (24, 26) else 4
        for i in range(long * 2):
            bass.note(
                s + half + beat + i * 0.5, root + (12 if i % 4 == 3 else 0), 0.42, 98 - 8 * (i % 2)
            )
        timpani.note(s + half + beat, root + 12, 1.5, 76)
    for bar in range(8):
        here = s + half + bar * BAR
        if bar == 7:
            drums.steps(
                here, kick="X...x...x.x.x.x.", snare="....X..g..xxxxXX", hat="x.x.x.x........."
            )
            continue
        drums.steps(here, kick="X.....x.X.x....." if bar % 2 else "X.......X.x.....")
        drums.steps(here, snare="....X..g.g..X..g")
        drums.steps(here, **({"ride": "X.x.X.x.X.x.X.x."} if half else {"hat": "XoxoXoxoXoxoXoxo"}))
    drums.hit("crash", s + half, 112)

# Coda: the shadow ends alone, since it began later.
s = at["coda"]
drums.hit("crash", s, 104)
timpani.note(s, "D2", 4, 96)
bass.note(s, "D2", 7, 92)
low.line(s, "D2+A2:8", 78)
inner.line(s, "F3+A3:8", 70)
phrase(bassoon, s + 8, "D4:1 C4:1 D4:1 E4:1 | D4:4", 74)
piano.strum(s + 8, ["D2", "A2", "F3"], 4, 50, ms=60)
piano.strum(s + 12, ["D2", "A2", "F3", "A3", "D4", "F4"], 6, 56, ms=90)

desk = Desk(
    channels={
        "piano": Channel(-7, pan=-0.1, fx=[fx.low_cut(45), fx.bell(300, -2)], sends={"hall": -11}),
        "oboe": Channel(-6, pan=0.2, fx=[fx.low_cut(180), fx.bell(2800, -2.5)], sends={"hall": -7}),
        "bassoon": Channel(-6.5, pan=-0.3, fx=[fx.low_cut(120)], sends={"hall": -7}),
        "harp": Channel(-12, pan=0.45, fx=[fx.low_cut(120)], sends={"hall": -9}),
        "sax": Channel(-4.5, pan=0.05, fx=[fx.low_cut(130), fx.compress(-16, 2.5, 10, 140), fx.bell(2800, -2)], sends={"club": -9}),
        "rhodes": Channel(-8.5, pan=-0.25, fx=[fx.low_cut(90), fx.saturate(4, 0.4), fx.tremolo(0.5, 0.25)], sends={"club": -13}),
        "upright": Channel(-6, pan=0, fx=[fx.low_cut(38), fx.shelf_low(90, 2), fx.compress(-16, 3, 15, 120)], sends={"club": -20}),
        "bass": Channel(-6.5, pan=0, fx=[fx.low_cut(32), fx.shelf_low(90, 2), fx.saturate(5, 0.4), fx.compress(-14, 3.5, 20, 120)]),
        "violins": Channel(-4.5, pan=-0.15, fx=[fx.low_cut(200), fx.width(1.3), fx.shelf_high(6000, 1.5)], sends={"hall": -8}),
        "horn": Channel(-6, pan=0.3, fx=[fx.low_cut(110)], sends={"hall": -7}),
        "low strings": Channel(-11, pan=0.2, fx=[fx.low_cut(60)], sends={"hall": -9}),
        "inner strings": Channel(-12, pan=-0.2, fx=[fx.low_cut(180), fx.width(1.4)], sends={"hall": -8}),
        "timpani": Channel(-14, pan=0, fx=[fx.low_cut(45)], sends={"hall": -9}),
        "kick": Channel(-10, pan=0, fx=[fx.bell(300, -4, 0.8), fx.shelf_high(2500, 6), fx.width(0.3, 150)], sends={"club": -24}, bus="drums"),
        "snare": Channel(-11, pan=0, fx=[fx.low_cut(120), fx.shelf_high(5000, 3)], sends={"club": -13}, bus="drums"),
        "hats": Channel(-19, pan=0.2, fx=[fx.low_cut(400)], sends={"club": -20}, bus="drums"),
        "cymbals": Channel(-16, pan=-0.1, fx=[fx.low_cut(300)], sends={"club": -16}, bus="drums"),
    },
    returns={
        "hall": [fx.space("Musikvereinsaal", 30, 200, 7500)],
        "club": [fx.space("Nice Drum Room", 10, 200, 8000)],
    },
    buses={"drums": Bus([fx.compress(-12, 2.5, 25, 100), fx.saturate(2, 0.25)])},
    ducks={"bass": Duck("kick", 3.0, 90)},
    scenes={"thread": -1, "shadow": -2.5, "club": -2, "lift": (-5, -1), "all": 0, "coda": (-1, -5)},
    master=Master(lufs=-14, genre="pop", match=0.5, drive=0.5),
)  # fmt: skip

if __name__ == "__main__":
    sys.exit(not produce(song, desk, "out/one-thread", lead=("piano", "oboe", "sax", "violins")))
