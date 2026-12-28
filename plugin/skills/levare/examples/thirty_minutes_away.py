"""Thirty Minutes Away: surf noir in E minor. A band, a sax and an orchestra."""

import sys

from levare import fx
from levare.drums import Drums
from levare.engine import Sfz, Surge
from levare.mix import Bus, Channel, Desk, Duck, Master
from levare.score import Song, chord, pitch, voiced
from levare.session import produce

song = Song("Thirty Minutes Away", 152, "E minor")
at = song.form(
    ("intro", 8), ("theme", 16), ("bridge", 8), ("theme 2", 8),
    ("noir", 8), ("build", 4), ("solo", 8), ("theme 3", 8), ("coda", 6),
)  # fmt: skip
BAR = 4

THEME = ["Em", "Em", "C", "B7", "Em", "G", "Am", "B7"]
BRIDGE = ["Am", "Am", "Em", "Em", "C", "G", "F#m7b5", "B7"]
NOIR = ["Em9", "Cmaj7", "Am9", "B7b9"]

# One motif, long short long long, and what it turns into. Everything the lead plays comes from it.
CALL = "E4:1.5! G4:.5 F#4:1 E4:1"
A = (
    f"{CALL} | B3:2.5 D4:.5 D#4:1 | {CALL} | D#4:2 F#4:1 B4:1"
    "| B4:1.5! C5:.5 B4:1 G4:1 | D4:1.5 G4:.5 B4:2 | A4:1.5! B4:.5 C5:1 A4:1 | {end}"
)
OPEN, CLOSED = "B4:1 A4:1 F#4:1 D#4:1", "F#4:1! D#4:1 E4:2"

lead = song.track("lead", Sfz("EGuitarFSBS-clean bridge 20260807"), late=4)
harmony = song.track("harmony", Sfz("07-black_twang"), late=9)
chop = song.track("chop", Sfz("emily_basic"), late=3)
bass = song.track("bass", Sfz("05-darkblack_pluck"), late=2)
organ = song.track("organ", Surge("Organs/Leslied Organ"))
keys = song.track("rhodes", Sfz("jRhodes3d-st.sfz"), late=8)
baritone = song.track("baritone", Sfz("emily_clean"), late=6)
upright = song.track("upright", Sfz("d_smolken_rubner_bass_pizz"), late=5)
sax = song.track("sax", Sfz("Weresax/Programs/Sax.sfz"), late=10)
trumpets = song.track("trumpets", Sfz("TrumpetStac"), late=3)
trombones = song.track("trombones", Sfz("TromboneStac"), late=3)
strings = song.track("strings", Sfz("ViolinEnsSusVib"))
shiver = song.track("shiver", Sfz("ViolinEnsTrem"))
timpani = song.track("timpani", Sfz("Timpani.sfz"))
drums = Drums(song, "vintage", {"kick": "rock", "cymbals": "jazz", "hats": "jazz"})


def picked(track, beat, name, beats, soft=70, loud=98):
    """Tremolo picking: sixteenths that swell and lean on the beat."""
    count = round(beats * 4)
    for i in range(count):
        swell = soft + (loud - soft) * (i / max(1, count - 1))
        accent = 9 if i % 4 == 0 else (-5 if i % 2 else 0)
        track.note(beat + i * 0.25, name, 0.24, swell + accent)


def melody(track, start, closed_at_end=True, velocity=96):
    track.line(start, A.format(end=CLOSED if closed_at_end else OPEN), velocity)
    for bar in (0, 2, 4, 6):
        track.scoop(start + bar * BAR)


def surf_bass(start, chords, velocity=98):
    """Root, root, fifth, and a step into the next chord."""
    for i, name in enumerate(chords):
        root = pitch(chord(name)[0]) - 12
        root -= 12 if root > pitch("D#2") else 0
        after = chord(chords[(i + 1) % len(chords)])[0] % 12
        goal = min(
            (root + d for d in range(-6, 7) if (root + d) % 12 == after),
            key=lambda n: abs(n - root),
        )
        step = goal - 1 if goal - 1 >= pitch("E1") else goal + 1
        beat, fifth = start + i * BAR, root + (6 if "b5" in name else 7)
        fifth = fifth - 12 if fifth > pitch("A2") else fifth
        for when, note, how in (
            (0, root, 8), (0.5, root, -10), (1, root, 0), (1.5, fifth, -4),
            (2, root, 4), (2.5, root, -12), (3, fifth, 0), (3.5, step, -6),
        ):  # fmt: skip
            bass.note(beat + when, note, 0.44, velocity + how)


def chops(start, chords, velocity=78):
    """Short chords off the beat, down on the two and up after the three."""
    near: list[int] = []
    for i, name in enumerate(chords):
        near = voiced(name, near, 52, 74)
        for when, up, how in ((1, False, 8), (1.5, True, -14), (3, False, 6), (3.5, True, -16)):
            chop.strum(start + i * BAR + when, near, 0.2, velocity + how, ms=9, up=up)


def pads(track, start, chords, velocity, low=55, high=79, beats=BAR):
    near: list[int] = []
    for i, name in enumerate(chords):
        near = voiced(name, near, low, high)
        track.note(start + i * beats, near, beats * 0.98, velocity)


def stabs(start, chords, velocity=100, busy=False):
    """Brass: a push into the bar and an answer, never on top of the call of the lead."""
    near: list[int] = []
    for i, name in enumerate(chords):
        near = voiced(name, near or [70], 62, 79)
        root = 40 + (chord(name)[0] - 40) % 12
        hits = ((2.5, 0.3, -8), (3, 0.45, 6)) if i % 2 == 0 else ((1.5, 0.3, -6), (3.5, 0.4, 4))
        for when, length, how in (*hits, *(((0, 0.3, 2),) if busy else ())):
            trumpets.note(start + i * BAR + when, near, length, velocity + how)
            trombones.note(start + i * BAR + when, [root, root + 7], length, velocity + how - 4)


def beat(start, bars, ride=False, crash=True):
    """The surf beat: the snare doubles on the two and answers on the four."""
    for bar in range(bars):
        here = start + bar * BAR
        if bar % 8 == 7:
            drums.steps(
                here, kick="X...x...x...x...", snare="....X.X.........", hat="x.o.x.o........."
            )
            drums.steps(here + 2, snare="xoxX....", tom_high="....xx..", tom_low="......xX")
            continue
        drums.steps(here, kick="X.....x.x.....o." if bar % 2 else "X.......x.x.....")
        drums.steps(here, snare="....X.x..g..X..g" if bar % 4 != 3 else "....X.x..g..X.xx")
        cymbal = {"ride": "X.o.x.o.X.o.x.o."} if ride else {"hat": "X.o.x.o.x.o.x.o."}
        drums.steps(here, **cymbal)
    if crash:
        drums.hit("crash", start, 108)


# Intro: the guitar alone, then the band falls in.
s = at["intro"]
for i, (_, notes) in enumerate(
    (("Em", "E3 B3 E4 G4"), ("C", "C3 G3 E4 G4"), ("Am", "A2 E3 C4 E4"), ("B7", "B2 F#3 A3 D#4"))
):
    for j, note in enumerate(notes.split()):
        lead.note(s + i * BAR + j * 0.5, note, 4 - j * 0.5, 74 + 4 * i + 3 * j)
drums.steps(s + 14, snare="g.goxoxX")
for bar in range(4, 8):
    picked(lead, s + bar * BAR, ("E3", "E3", "G3", "F#3")[bar - 4], 3, 74, 100)
    picked(lead, s + bar * BAR + 3, ("G3", "D3", "A3", "D#3")[bar - 4], 1, 86, 102)
baritone.line(
    s + 16, "E2:1.5! G2:.5 F#2:1 E2:1 | B1:3 -:1 | E2:1.5! G2:.5 F#2:1 E2:1 | D#2:2 F#2:1 B2:1", 100
)
surf_bass(s + 16, ["Em", "Em", "C", "B7"])
beat(s + 16, 3)
drums.steps(s + 28, kick="X.......X.......", snare="....X.X.xoxoxxXX", hat="x.x.x...........")

# Theme: said twice, the first time left open and the second closed.
s = at["theme"]
melody(lead, s, closed_at_end=False)
melody(lead, s + 32)
for half in (0, 32):
    surf_bass(s + half, THEME)
    chops(s + half, THEME)
    beat(s + half, 8)

# Bridge: long notes, picked fast, over the organ.
s = at["bridge"]
for beat_, name, beats in (
    (0, "C5", 3), (3, "B4", 1), (4, "A4", 3), (7, "C5", 1), (8, "B4", 3), (11, "A4", 1), (12, "G4", 4),
    (16, "E5", 3), (19, "D5", 1), (20, "B4", 3), (23, "D5", 1), (24, "C5", 2), (26, "A4", 2), (28, "B4", 4),
):  # fmt: skip
    picked(lead, s + beat_, name, beats)
pads(organ, s, BRIDGE, 84)
stabs(s, BRIDGE, 92)
surf_bass(s, BRIDGE)
chops(s, BRIDGE, 70)
beat(s, 8, ride=True)

# Theme 2: a second guitar a sixth below.
s = at["theme 2"]
melody(lead, s, velocity=99)
SIXTHS = (
    "G3:1.5! B3:.5 A3:1 G3:1 | E3:2.5 F#3:.5 F#3:1 | G3:1.5! B3:.5 A3:1 G3:1 | F#3:2 A3:1 D#4:1"
    "| G4:1.5! A4:.5 G4:1 E4:1 | B3:1.5 D4:.5 G4:2 | C4:1.5! D4:.5 E4:1 C4:1 | A3:1! F#3:1 G3:2"
)
harmony.line(s, SIXTHS, 84)
surf_bass(s, THEME)
chops(s, THEME)
pads(organ, s, THEME, 70)
beat(s, 8)

# Noir: half the drums, all the smoke.
s = at["noir"]
for i in range(8):
    name, here = NOIR[i % 4], s + i * BAR
    low = chord(name, 2)
    keys.note(here, low[1:4], 3.6, 62 + 3 * (i % 4))
    keys.note(here + 2.5, voiced(name, [64])[-1] + 12 if i % 2 else voiced(name, [64])[-1], 1.4, 56)
    walk = {
        "Em9": "E1 G1 B1 D2",
        "Cmaj7": "C2 B1 G1 E1",
        "Am9": "A1 C2 E2 C2",
        "B7b9": "B1 A1 F#1 D#2",
    }[name]
    for j, note in enumerate(walk.split()):
        upright.note(here + j, note, 0.9, 92 + (8 if j == 0 else -4 * (j % 2)))
    if i % 4 == 3:
        upright.note(here + 3.66, "D#2", 0.3, 64)
    drums.steps(
        here, kick="x.........o.....", sidestick="........x.......", ride="x...o..ox...o..o"
    )
sax.line(
    s,
    "-:1.5 B3:.5 E4:1 G4:1 | F#4:.5 G4:.5 E4:2.5~ -:.5 | -:1 C4:.5 E4:.5 G4:1! B4:1 | A4:1 F#4:1 D#4:1.5 -:.5",
    78,
)
sax.line(
    s + 16,
    "-:.5 B4:1.5! A4:.5 G4:.5 F#4:.5 G4:.5 | E4:2.5 -:.5 D4:.5 E4:.5 | C5:1.5! B4:.5 A4:.5 G4:.5 E4:1 | F#4:1 A4:1 C5:1 D#5:1",
    88,
)
for when, semis in ((1.5, -1), (10, -2), (16.5, -2), (24, -1.5)):
    sax.scoop(s + when, by=semis, over=0.22)
lead.line(s + 6, "-:.5 B3:.5 E4:.5 F#4:.5", 72)
lead.line(s + 14.5, "D#4:.5 F#4:.5 B4:.5", 74)
lead.line(s + 22, "-:.5 G4:.5 F#4:.5 D4:.5", 76)

# Build: the pedal on B, the snare from a whisper.
s = at["build"]
for i in range(16):
    for j in range(4 if i > 7 else 2):
        gap = 1 / (4 if i > 7 else 2)
        drums.hit("snare", s + i + j * gap, 34 + 4.6 * i + (6 if j == 0 else 0))
    bass.note(s + i, "B1" if i % 2 == 0 else "B2", 0.45, 80 + 1.8 * i)
    drums.hit("kick", s + i, 70 + 2.4 * i)
picked(lead, s, "B3", 8, 50, 84)
picked(lead, s + 8, "D#4", 4, 74, 94)
picked(lead, s + 12, "F#4", 2, 88, 100)
picked(lead, s + 14, "A4", 2, 94, 108)
pads(organ, s, ["B7", "B7"], 74, beats=8)
for i, name in enumerate(("F#4", "A4", "B4", "D#5")):
    shiver.note(s + i * 4, [name, pitch(name) + (12 if i < 3 else 6)], 4, 58 + 16 * i)
for i in range(8):
    timpani.note(s + 14 + i * 0.25, "B2", 0.3, 58 + 7 * i)

# Solo: the organ takes the motif up and answers the guitar.
s = at["solo"]
organ.line(
    s, "B4:1.5 D5:.5 C#5:1 B4:1 | G4:2 A4:.5 B4:.5 D5:1 | E5:1.5 G5:.5 F#5:1 E5:1 | D#5:3 -:1", 96
)
organ.line(s + 16, "-:4 | -:4 | C5:1.5 D5:.5 E5:1 C5:1 | B4:1 D#5:1 F#5:2", 98)
lead.line(s + 16, "G4:.5 A4:.5 B4:.5 D5:.5 E5:1.5! D5:.5 | B4:1 A4:.5 G4:.5 D4:1 G4:1", 98)
lead.scoop(s + 18, by=-2, over=0.18)
sax.line(
    s + 16, "-:4 | -:2 G4:.5 B4:.5 D5:1 | E5:1.5! D5:.5 C5:1 A4:1 | F#4:1 A4:.5 B4:.5 D#5:2!", 100
)
surf_bass(s, THEME, 100)
chops(s, THEME, 80)
beat(s, 8, ride=True)

# Theme 3: everybody.
s = at["theme 3"]
melody(lead, s, velocity=104)
harmony.line(s, SIXTHS, 92)
surf_bass(s, THEME, 104)
chops(s, THEME, 86)
pads(organ, s, THEME, 82)
beat(s, 8, ride=True)
stabs(s, THEME, 106, busy=True)
baritone.line(
    s, "E2:1.5! G2:.5 F#2:1 E2:1 | B1:3 -:1 | E2:1.5! G2:.5 F#2:1 E2:1 | D#2:2 F#2:1 B2:1", 104
)
baritone.line(
    s + 16,
    "B2:1.5! C3:.5 B2:1 G2:1 | D2:1.5 G2:.5 B2:2 | A2:1.5! B2:.5 C3:1 A2:1 | F#2:1! D#2:1 E2:2",
    104,
)
strings.line(
    s,
    "G5:4~ | B5:3~ A5:1~ | G5:4~ | F#5:2~ A5:2~ | B5:4~ | D6:3~ B5:1~ | C6:2~ A5:2~ | F#5:2~ E5:2",
    92,
)
timpani.note(s, "E2", 1, 108)
timpani.note(s + 28, "B2", 1, 100)

# Coda: the call three times, each one with less under it, and the last chord left to ring.
s = at["coda"]
for turn in range(2):
    lead.line(s + turn * 8, f"{CALL} | {'B3:3 -:1' if turn == 0 else 'D#4:4'}", 100 - 8 * turn)
    lead.scoop(s + turn * 8)
surf_bass(s, ["Em", "Em", "C", "B7"], 98)
chops(s, ["Em", "Em", "C", "B7"], 76)
beat(s, 3)
drums.steps(s + 12, kick="X.......", snare="....X...")
drums.steps(s + 14, tom_high="xx......", tom_low="..xX....", kick="....X...", crash="....X...")
bass.note(s + 16, "E1", 7, 108)
drums.hit("kick", s + 16, 112)
drums.hit("crash2", s + 16, 112)
timpani.note(s + 16, "E2", 3, 118)
trumpets.note(s + 16, ["G4", "B4", "E5"], 0.6, 116)
trombones.note(s + 16, ["E3", "B3"], 0.6, 112)
baritone.note(s + 16, "E2", 8, 104)
lead.strum(s + 16, ["E3", "B3", "E4", "G4", "B4", "F#5"], 8, 100, ms=55)
organ.note(s + 16, ["E3", "B3", "G4"], 5, 76)
keys.note(s + 17, ["E2", "D4", "B4"], 7, 60)

desk = Desk(
    channels={
        "lead": Channel(-4, pan=0.0, fx=[fx.amp(6, 0.0, "Direct Cabinet N3"), fx.shelf_high(3500, 5), fx.compress(-16, 2.5, 12, 140)], sends={"spring": -8, "room": -16}),
        "harmony": Channel(-10, pan=-0.35, fx=[fx.amp(9, 0, "Direct Cabinet N3"), fx.compress(-16, 3)], sends={"spring": -10}),
        "chop": Channel(-14, pan=0.45, fx=[fx.amp(5, 0, "Direct Cabinet N2"), fx.low_cut(220)], sends={"spring": -14, "room": -16}),
        "bass": Channel(-7, pan=0.0, fx=[fx.low_cut(32), fx.compress(-20, 3, 12, 120), fx.saturate(5, 0.4), fx.bell(800, 2.5, 0.8), fx.width(0)]),
        "baritone": Channel(-9.5, pan=-0.15, fx=[fx.amp(7, 0, "Direct Cabinet N3"), fx.low_cut(70), fx.tremolo(2, 0.25)], sends={"spring": -9}),
        "upright": Channel(-8, pan=0, fx=[fx.low_cut(35), fx.compress(-18, 3, 15, 120), fx.width(0)], sends={"hall": -20}),
        "sax": Channel(-5.5, pan=0.1, fx=[fx.low_cut(130), fx.compress(-16, 2.5, 10, 140), fx.bell(2800, -2)], sends={"hall": -9}),
        "trumpets": Channel(-11, pan=0.3, fx=[fx.low_cut(200), fx.saturate(4, 0.3), fx.compress(-14, 2.5)], sends={"room": -10, "hall": -14}),
        "trombones": Channel(-12, pan=-0.3, fx=[fx.low_cut(90), fx.saturate(4, 0.3), fx.compress(-14, 2.5)], sends={"room": -10, "hall": -14}),
        "strings": Channel(-11, pan=-0.1, fx=[fx.low_cut(250), fx.width(1.3)], sends={"hall": -7}),
        "shiver": Channel(-14, pan=0, fx=[fx.low_cut(250)], sends={"hall": -6}),
        "timpani": Channel(-13, pan=0, fx=[fx.low_cut(45)], sends={"hall": -9}),
        "organ": Channel(-13, pan=-0.2, fx=[fx.low_cut(180), fx.saturate(6, 0.6), fx.high_cut(6500)], sends={"room": -12}),
        "rhodes": Channel(-11, pan=0.15, fx=[fx.low_cut(90), fx.saturate(4, 0.4), fx.tremolo(1.5, 0.35)], sends={"hall": -9}),
        "kick": Channel(-10, pan=0, fx=[fx.bell(300, -4, 0.8), fx.shelf_high(2500, 14), fx.width(0.3, 150)], sends={"room": -22}, bus="drums"),
        "snare": Channel(-10, pan=0, fx=[fx.low_cut(120), fx.bell(900, -2), fx.shelf_high(5000, 5)], sends={"room": -10}, bus="drums"),
        "hats": Channel(-21, pan=0.2, fx=[fx.low_cut(400)], sends={"room": -20}, bus="drums"),
        "cymbals": Channel(-17, pan=0, fx=[fx.low_cut(300)], sends={"room": -18}, bus="drums"),
        "toms": Channel(-11, pan=0, fx=[fx.low_cut(60), fx.bell(400, -3), fx.shelf_high(3000, 4)], sends={"room": -10}, bus="drums"),
    },
    returns={
        "spring": [fx.space("spring", 12, 250, 5000)],
        "room": [fx.space("Nice Drum Room", 8, 180, 9000)],
        "hall": [fx.space("Masonic Lodge", 28, 220, 7000)],
    },
    buses={"drums": Bus([fx.compress(-10, 2.5, 25, 90), fx.saturate(2, 0.3)])},
    ducks={"bass": Duck("kick", 3.0, 90)},
    scenes={
        "intro": (-6, -3), "theme": -2, "bridge": -0.5, "theme 2": -1, "noir": -8,
        "build": (-9, -2), "solo": -1, "theme 3": 0.5, "coda": 0,
    },
    master=Master(lufs=-12.5, genre="rock", match=0.6, drive=1.0),
)  # fmt: skip

if __name__ == "__main__":
    sys.exit(not produce(song, desk, "out/thirty-minutes-away", lead="lead"))
