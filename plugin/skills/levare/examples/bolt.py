"""Bolt: space disco in G minor, 115 bpm. Two chords, a dozen parts, and every held note changes its
colour while it lasts: a filter that climbs, notes that slide in, brass that opens, lasers."""

import sys

from levare import fx
from levare.drums import Drums
from levare.engine import Sfz, Surge
from levare.mix import Channel, Desk, Master
from levare.score import Song
from levare.session import produce

F = "patches_factory/"
song = Song("Bolt", 115, "G minor")
at = song.form(
    ("sky", 4), ("call", 8), ("lead", 16), ("bare", 8), ("call 2", 8), ("lead 2", 8),
    ("far", 8), ("still", 4), ("both", 16), ("home", 6), ("last", 2),
)  # fmt: skip
drums = Drums(song, "vintage", {"kick": "rock"})
bass = song.track("bass", Surge("patches_3rdparty/Slowboat/Basses/Bass Guitar 5"), late=2)
clav = song.track("clav", Sfz("TX81Z - Clavisynth", fingers=3))
glass = song.track("glass", Sfz("jRhodes3d-st.sfz"), late=4)
brass = song.track("brass", Surge(F + "Brass/JX-10 Double Brass"))
stabs = song.track("stabs", Surge(F + "Brass/Synth Brass 1"))
WIDE = (("a_filter_1_cutoff", 0.95), ("a_filter_1_resonance", 0.1))  # its own filter stays open
lead = song.track("lead", Surge(F + "Leads/Moogy Saw", glide=75, set=WIDE))
machine = song.track("machine", Surge(F + "Polysynths/Juno-60 Strings"))
laser = song.track("laser", Surge(F + "Leads/Sync Lead", glide=10))
noise = song.track("noise", Surge("Noise Make"))


# the floor: a loop of four bars, with holes
KICK = ("X...X...X.......", "X...X.X.X.......", "X...X...X.......", "..X..X..X...X...")


def floor(start, bars, bottom=True, kick=True, take=0, fill=True):
    drums.play(start, bars, style="disco", kick="".join(KICK[b % 4] if kick else "." * 16 for b in range(bars)),
               snare="....X.......X..." * bars, hat="x...x...x...x.x." * bars,
               hat_open="..x...x...x....." * bars, ride="-", tom_low="-", tom_high="-", loose=0.3, take=take, fill=fill)  # fmt: skip
    for b in range(bars):
        drums.steps(start + 4 * b, clap="....X.......X...")
        if not bottom:
            continue
        bass.line(start + 4 * b, BASS[b % 8], 100, gate=0.8, accent=12)
        for beat, key, how in GHOSTS[b % 4]:
            bass.note(start + 4 * b + beat, key, 0.12, how)


# G G | C C: the low root on the beat, its octave on the "and", silence before the snare, and a run at the end
BASS = (
    "G1:.75 -:.5 G2:.25! -:.5 G1:.5 G2:.5! -:.5 F2:.25 G2:.25",
    "G1:.75 -:.5 G2:.25! -:.5 G1:.5 G2:.5! F2:.25 D2:.25 Bb1:.25 B1:.25",
    "C2:.75 -:.5 C3:.25! -:.5 C2:.5 C3:.5! -:.5 Bb2:.25 C3:.25",
    "C2:.75 -:.5 C3:.25! -:.5 C2:.5 A2:.25 G2:.25 E2:.25 C2:.25 A1:.25 F1:.25",
    "G1:.75 -:.5 G2:.25! -:.5 G1:.5 G2:.5! -:.5 F2:.25 G2:.25",
    "G1:.75 -:.5 G2:.25! -:.5 G1:.25 Bb1:.25 D2:.25 F2:.25 G2:.5! Bb1:.25 B1:.25",
    "C2:.75 -:.5 C3:.25! -:.5 C2:.5 C3:.5! -:.5 Bb2:.25 C3:.25",
    "C2:.5 C3:.5! Bb2:.5 A2:.5! G2:.5 E2:.5! D2:.25 C2:.25 A1:.25 F1:.25",
)
GHOSTS = (((0.75, "G1", 58), (1.75, "G1", 66)), ((0.75, "G1", 54), (1.75, "D2", 62)),
          ((0.75, "C2", 58), (1.75, "C2", 68)), ((0.75, "C2", 52), (1.75, "G1", 64)))  # fmt: skip


def hands(start, bars):
    """The clavinet: one riff that never changes, and leaves the one alone."""
    for b in range(bars):
        two = b % 4 < 2
        notes = ["D4", "F4"] if two else ["E4", "G4"]
        low = ["G3"] if two else ["C4"]
        for step, how in ((1, 70), (3, 98), (5, 72), (6, 96), (9, 74), (11, 100), (14, 88)):
            clav.note(start + 4 * b + step / 4, notes if step in (3, 6, 11) else low, 0.2, how)


def bed(start, bars, soft=0):
    for b in range(0, bars, 4):
        glass.note(start + 4 * b, ["G2", "D3", "Bb3", "F4"], 7.6, 78 + soft)
        glass.note(start + 4 * b + 8, ["C3", "G3", "Bb3", "E4"], 7.6, 78 + soft)


CALLS = (  # what is held, and the chord under it that leads back
    (["G3", "Bb3", "D4", "G4"], ["F3", "A3", "C4", "F4"]),
    (["C4", "E4", "G4", "C5"], ["Bb3", "D4", "F4", "Bb4"]),
)


def call(start, bars):
    """A chord that opens as it lasts, and three short ones that answer it."""
    for b in range(0, bars, 2):
        beat = start + 4 * b
        one, two = CALLS[b // 2 % 2]
        brass.note(beat, one, 4.6, 96)
        stabs.note(beat + 5.5, two, 0.22, 100)
        stabs.note(beat + 6.25, one, 0.22, 108)
        stabs.note(beat + 7.5, one, 0.3, 112)


# the one who sings: whips, and notes that open
TUNE = (
    "G4:.12~ D5:2.88 C5:.5~ D5:.5 | -:.5 C5:.5~ D5:.5~ F5:.5~ D5:1 -:1 |"
    " C4:.12~ E5:1.38~ D5:.5~ C5:.5~ Bb4:.5 C5:1~ | C5:2.5 -:1.5 |"
    " G4:.12~ G5:2.88~ F5:.5~ D5:.5~ | F5:1~ D5:1 -:2 |"
    " Bb4:.25~ C5:.75~ G4:.5 -:.5 Bb4:.25~ C5:.75~ E5:1~ | E5:3 -:1"
)
NEXT = (
    "G4:.12~ F5:1.88 D5:.5~ F5:.5~ G5:1~ | G5:2 -:.5 F5:.5~ D5:.5~ C5:.5 |"
    " C5:.12~ E5:2.38 D5:.5~ C5:.5~ Bb4:.5 | G4:1.5 -:2.5 |"
    " -:.5 D5:.5~ F5:.5~ G5:1.5~ Bb5:1~ | Bb5:1.5~ G5:.5~ F5:.5~ D5:.5 -:1 |"
    " C5:.12~ G5:2.88~ E5:.5~ D5:.5~ | C5:3 -:1"
)
# where a note is held, the filter sings its way up and falls: (beat in the tune, beats, up to)
OPENS = ((0.4, 2.6, 9500), (11.0, 3.4, 8000), (16.4, 2.6, 11000), (27.0, 3.8, 12000))
OPENS_NEXT = (
    (3.0, 3.0, 10000),
    (8.4, 2.0, 8000),
    (19.0, 2.5, 11500),
    (24.4, 2.4, 9000),
    (28.0, 3.0, 11000),
)


def path(start, opens=OPENS):
    points = []
    for beat, long, top in opens:
        points += [
            (start + beat, 1500),
            (start + beat + long * 0.86, top),
            (start + beat + long, 5000),
        ]
    return points


def swells(start, bars):
    points = []
    for beat in range(start, start + 4 * bars, 8):
        points += [(beat, 900), (beat + 3.4, 11000), (beat + 4.6, 2500)]
    return points


def shot(beat, long=0.45, how=100):
    """A laser: a note that falls four octaves in less than a beat."""
    laser.note(beat, "G4", long, how)
    SHOTS.append((beat, long))


SHOTS = []
WAY = []  # of the filter over the lead
OPEN = []  # and of the one over the brass


# sky: one note, that opens
s = at["sky"]
floor(s, 4, bottom=False, fill=False)
bed(s, 4)
lead.line(s, "D4:.12~ D5:3.88~ | D5:3.5 -:.5 | G3:.12~ G5:3.88~ | G5:2 -:2", 92)
WAY += [
    (s, 1500),
    (s + 6.2, 10000),
    (s + 6.5, 5000),
    (s + 8, 1500),
    (s + 13.2, 11000),
    (s + 13.8, 5000),
]

# the brass calls
s = at["call"]
floor(s, 8)
hands(s, 8)
bed(s, 8, -8)
call(s, 8)
OPEN += swells(s, 8)

# the one who sings, twice
s = at["lead"]
floor(s, 8, take=1, fill=False)
floor(s + 32, 8, take=2)
hands(s, 16)
bed(s, 16, -4)
lead.line(s, TUNE, 98)
lead.line(s + 32, NEXT, 100)
WAY += path(s) + path(s + 32, OPENS_NEXT)
machine.line(s + 32, "D6:4~ | D6:4 | E6:4~ | E6:4 | F6:4~ | F6:4 | G6:4 | E6:4", 74)

# the bass, the drums, and one line
s = at["bare"]
floor(s, 8, take=1)
hands(s + 16, 4)
RIFF = "-:1.25 F4:.25~ G4:.5 Bb4:.25~ C5:.5 Bb4:.25~ G4:.5 -:.5"
OTHER = "-:1.25 G4:.25~ C5:.5 D5:.25~ E5:.5 D5:.25~ C5:.5 -:.5"
for b, line, how in (
    (0, RIFF, 94),
    (1, RIFF, 98),
    (2, OTHER, 102),
    (4, RIFF, 98),
    (5, RIFF, 102),
    (6, OTHER, 106),
):
    lead.line(s + 4 * b, line, how)
lead.line(s + 12, "C4:.12~ C5:1.88 -:2", 98)
lead.line(s + 28, "G3:.12~ G4:3.38 -:.5", 100)
WAY += [
    (s, 4500),
    (s + 12, 1800),
    (s + 13.7, 8000),
    (s + 14, 4500),
    (s + 28, 1500),
    (s + 31, 12000),
    (s + 31.5, 5000),
]

# again, with strings over it
s = at["call 2"]
floor(s, 8, take=2, fill=False)
hands(s, 8)
call(s, 8)
OPEN += swells(s, 8)
machine.line(s, "D6:4~ | D6:4 | C6:4~ | C6:4 | D6:4~ | D6:4 | E6:4 | G6:4", 78)
s = at["lead 2"]
floor(s, 8, take=1)
hands(s, 8)
bed(s, 8, -4)
lead.line(s, NEXT, 100)
WAY += path(s, OPENS_NEXT)

# far: no bass and no kick, other chords
s = at["far"]
floor(s, 8, bottom=False, kick=False, take=2, fill=False)
hands(s + 16, 4)
AWAY = (
    ("Eb2", ["Eb3", "G3", "Bb3", "Eb4"]),
    ("F2", ["F3", "A3", "C4", "F4"]),
    ("G2", ["G3", "Bb3", "D4", "G4"]),
    ("G2", ["G3", "Bb3", "D4", "G4"]),
    ("Eb2", ["Eb3", "G3", "Bb3", "Eb4"]),
    ("F2", ["F3", "A3", "C4", "F4"]),
    ("C3", ["C4", "E4", "G4", "C5"]),
    ("D3", ["D4", "F#4", "A4", "D5"]),
)
for b, (low, notes) in enumerate(AWAY):
    brass.note(s + 4 * b, notes, 3.2, 92 + b)
    glass.note(s + 4 * b, [low], 3.6, 80)
    if b % 2:
        stabs.note(s + 4 * b + 2.5, notes, 0.22, 96)
        stabs.note(s + 4 * b + 3.25, notes, 0.22, 104)
    OPEN += [(s + 4 * b, 900), (s + 4 * b + 2.8, 6000 + 600 * b), (s + 4 * b + 3.6, 2500)]
machine.line(s, "G5:4 | A5:4 | Bb5:4~ | Bb5:4 | G5:4 | A5:4 | C6:4 | D6:4~", 84)

# still: a beat of nothing, and everybody
s = at["still"]
machine.line(s, "D6:4~ | D6:4", 80)
bass.line(
    s,
    "D2:.5! -:.5 D2:.5! -:.5 D2:.5! -:.5 D2:.5! -:.5 | D2:.5! -:.5 D2:.5! -:.5 D2:.5! -:.5 D2:.5! -:.5",
    92,
    gate=0.8,
)
bass.line(
    s + 8,
    "D2:.5! D2:.5 D2:.5! D2:.5 D2:.5! D2:.5 D2:.5! D2:.5 | D2:.25 D2:.25 D2:.25 D2:.25 D2:.25 D2:.25 D2:.25 D2:.25 -:2",
    100,
    gate=0.7,
)
drums.steps(s, kick="X...X...X...X...", clap="....X.......X...")
drums.steps(s + 4, kick="X...X...X...X...", clap="....X.......X...")
drums.steps(s + 8, kick="X.X.X.X.X.X.X.X.", clap="....X...X...X.X.")
drums.steps(s + 12, snare="xxxXXXXX........", kick="X.X.X.X.........")
lead.line(s + 8, "D4:.12~ D5:3.88~ | D5:2 -:2", 98)
WAY += [(s, 1500), (s + 8, 1500), (s + 13.8, 12000), (s + 14, 6000)]

# both
s = at["both"]
floor(s, 8, take=1, fill=False)
floor(s + 32, 8, take=2)
hands(s, 16)
bed(s, 16, -10)
lead.line(s, TUNE, 100)
lead.line(s + 32, NEXT, 102)
WAY += path(s) + path(s + 32, OPENS_NEXT)
for b in range(0, 16, 2):  # only the short ones: the lead holds what is long
    one, two = CALLS[b // 2 % 2]
    for beat, notes, long, how in (
        (5.5, two, 0.22, 100),
        (6.25, one, 0.22, 108),
        (7.5, one, 0.3, 112),
    ):
        stabs.note(s + 4 * b + beat, notes, long, how)
machine.line(s + 32, "D6:4~ | D6:4 | E6:4~ | E6:4 | F6:4~ | F6:4 | G6:4 | E6:4", 80)

# home, one by one
s = at["home"]
floor(s, 4, take=1, fill=False)
hands(s, 6)
call(s, 4)
bed(s, 4, -4)
OPEN += swells(s, 4)
drums.steps(s + 16, clap="....X.......X...", hat="x.x.x.x.x.x.x.x.")
drums.steps(s + 20, clap="....X.......X...", hat="x.x.x.x.x.......")
bed(s + 16, 2)
lead.line(s + 16, "G3:.12~ G4:3.88~ | G4:3 -:1", 92)
WAY += [(s, 1500), (s + 16, 1500), (s + 22.6, 9000), (s + 23, 4000)]
s = at["last"]
drums.steps(s, kick="X...............", clap="X...............")
brass.note(s, ["G3", "D4", "G4", "Bb4"], 3.5, 100)
bass.note(s, "G1", 3.0, 108)
glass.note(s, ["G2", "D3", "Bb3", "F4"], 6, 84)
OPEN += [(s, 9000), (s + 3.5, 1200)]

for where in (
    at["call"] - 0.5,
    at["lead"] - 0.75,
    at["lead"] + 31.0,
    at["bare"] + 15.0,
    at["call 2"] - 0.5,
    at["far"] - 1.0,
    at["far"] + 15.0,
    at["both"] + 31.0,
    at["home"] + 15.0,
    at["last"] + 0.5,
):
    shot(where)
shot(at["both"] - 2.0, long=1.4, how=112)  # alone, where everybody shut up
for name in ("call", "lead", "call 2", "lead 2", "far", "both", "home", "last"):
    drums.hit("crash", at[name], 96)
bends = []
for beat, long in sorted(SHOTS):
    bends += [(beat - 0.02, 24), (beat, 24), (beat + long, -24), (beat + long + 0.2, -24)]
laser.bend(*bends)
noise.note(at["bare"] + 24, "C4", 8, 84)
noise.note(at["still"] + 6, "C4", 8, 92)

ROOM = {"room": -10}
SKYE = {"sky": -9, "far": -12}
desk = Desk(
    {
        "kick": Channel(heard=8, fx=[fx.width(0), fx.bell(75, 3)]),
        "snare": Channel(heard=7, fx=[fx.bell(200, -3), fx.shelf_high(5000, 6)], sends={**ROOM, "throws": -6}),
        "clap": Channel(heard=8, fx=[fx.shelf_high(5000, 7), fx.double(14, 6)], sends=ROOM),
        "hats": Channel(heard=6, pan=0.1, fx=[fx.low_cut(500), fx.shelf_high(7000, 4)], sends={"room": -14}),
        "toms": Channel(heard=5, fx=[fx.low_cut(70), fx.width(1.3)], sends=ROOM),
        "cymbals": Channel(heard=3, fx=[fx.low_cut(400)], sends=ROOM),
        "bass": Channel(heard=8, fx=[fx.low_cut(33), fx.shelf_low(110, 4), fx.width(0)]),
        "clav": Channel(heard={"": 5, "both": 4, "lead": 4, "lead 2": 4}, pan=0.5, fx=[fx.low_cut(250), fx.wah(touch=True)], sends=ROOM),
        "glass": Channel(heard=4, fx=[fx.low_cut(120), fx.tremolo(4, 0.35), fx.chorus(0.5, 2.5, 0.5), fx.width(1.6)], sends={"sky": -14}),
        "brass": Channel(heard=7, pan=-0.15, fx=[fx.low_cut(180), fx.shelf_high(3000, 7), fx.chorus(0.6, 2.0, 0.4), fx.width(1.6), fx.sweep(*sorted(OPEN), resonance=0.35)], sends=SKYE),
        "stabs": Channel(heard={"": 7, "both": 5}, pan=0.15, fx=[fx.low_cut(200), fx.shelf_high(4000, 4), fx.width(1.5)], sends={"sky": -11}),
        "lead": Channel(heard=8, fx=[fx.low_cut(200), fx.shelf_high(3000, 9), fx.sweep(*sorted(WAY), resonance=0.6), fx.double(13, 6)], sends=SKYE),
        "machine": Channel(heard={"": 4, "far": 6, "still": 6}, fx=[fx.low_cut(400), fx.shelf_high(5000, 4), fx.chorus(0.6, 2.2), fx.width(1.8)], sends={"sky": -8}),
        "laser": Channel(heard=4, pan=-0.4, fx=[fx.low_cut(250)], sends={"far": -5, "sky": -10}),
        "noise": Channel(heard=3, fx=[fx.low_cut(500), fx.rise((at["bare"] + 24, at["call 2"]), (at["still"] + 6, at["still"] + 14)), fx.width(1.5)], sends={"sky": -12}),
    },
    {
        "room": [fx.space("Masonic Lodge", 10, 300, 14000, decay=0.6)],
        "sky": [fx.space("Musikvereinsaal", 40, 500, 15000, decay=1.5), fx.shelf_high(4000, 4)],
        "far": [fx.echo(0.75, 0.45, 7000), fx.low_cut(500)],
        # one snare that flies off, at the end of some parts
        "throws": [fx.throw(*[(at[n] - 1, 0.6) for n in ("bare", "far", "home")]), fx.tape(0.75, 0.5)],
    },
    arc={"sky": -1.5, "call": -0.8, "lead": -0.5, "bare": -1.8, "call 2": -0.6, "lead 2": -0.4, "far": -2.5, "still": (-4, -1.5), "both": 0, "home": -0.8, "last": -1.5},
    master=Master(-14.5, like="disco"),
)  # fmt: skip

if __name__ == "__main__":
    sys.exit(not produce(song, desk, "out/bolt", lead=("lead", "brass")))
