"""Window Down: a road song in G major, 104 bpm, for a ukulele that is its own backbeat, with bongos, wood,
a low flute and an accordion. Nobody claps, and nothing is bright."""

import sys

from levare import fx
from levare.breath import breathe
from levare.engine import Sfz
from levare.mix import Channel, Desk, Master
from levare.score import Song, pitch
from levare.session import produce

SW = 1.25
BAR = 4
song = Song("Window Down", 104, "G major")
at = song.form(
    ("intro", 4), ("tune", 8), ("again", 8), ("sky", 8), ("alone", 8), ("home", 8), ("turn", 8),
    ("sky 2", 8), ("last", 8), ("end", 3),
)  # fmt: skip

VERSE = ["G", "Bm7", "C", "D", "Em7", "C", "Am7 D", "G"]
SKY = ["C", "D", "Bm7", "Em7", "C", "D", "G", "G"]
ALONE = ["Em7", "C", "G", "D", "Em7", "C", "Am7", "D"]
TURN = ["Cmaj7", "Cm6", "Bm7", "E7", "Am7", "Bm7", "Cmaj7", "D"]
GRIP = {
    "G": "G4 D4 G4 B4", "Bm7": "A4 D4 F#4 B4", "C": "G4 C4 E4 C5", "D": "A4 D4 F#4 A4",
    "Em7": "G4 D4 E4 B4", "Am7": "G4 C4 E4 A4", "Cmaj7": "G4 C4 E4 B4",
    "Cm6": "G4 C4 D#4 A4", "E7": "G#4 D4 E4 B4",
}  # fmt: skip
ROOT = {
    "G": "G1", "Bm7": "B1", "C": "C2", "D": "D2", "Em7": "E2", "Am7": "A1", "Cmaj7": "C2", "Cm6": "C2",
    "E7": "E2",
}  # fmt: skip

uke = song.track("uke", Sfz("Ukulele", fingers=3), swing=SW, grid=0.5)
pluck = song.track("uke lead", Sfz("Ukulele", fingers=3, player=2), swing=SW, grid=0.5, late=4)
bass = song.track("bass", Sfz("03-babyblue_all"), swing=SW, grid=0.5, late=3)
marimba = song.track("marimba", Sfz("Struck Idiophones/Marimba.sfz", fingers=3), swing=SW, grid=0.5)
flute = song.track("flute", Sfz("Solo Flute"), swing=SW, grid=0.5, late=8)
squeeze = song.track("accordion", Sfz("Concert Accordion"), swing=SW, grid=0.5, late=8)
glock = song.track("glock", Sfz("Struck Idiophones/Glockenspiel", release=0.6), swing=SW, grid=0.5)
bongos = song.track("bongos", Sfz("Bongos.sfz", tuned=False), swing=SW, grid=0.5)
conga = song.track("conga", Sfz("Struck Membranophones/Conga.sfz", tuned=False), swing=SW, grid=0.5)
shaker = song.track("shaker", Sfz("Shaker, Small", tuned=False), swing=SW, grid=0.5, late=4)

tree = song.track("mark tree", Sfz("Mark Trees", tuned=False))


def bars(chords):
    for bar, names in enumerate(chords):
        parts = names.split()
        for i, name in enumerate(parts):
            yield bar * BAR + i * BAR / len(parts), name, BAR / len(parts)


def strum(start, chords, loud=74):
    """The hand is the backbeat: on 1 and 3 a touch that is stopped, on 2 and 4 a stroke that falls away."""
    for i, (when, name, long) in enumerate(bars(chords)):
        grip = GRIP[name].split()
        for two in range(int(long // 2)):
            beat = start + when + two * 2
            uke.strum(beat, grip[:3], 0.3, loud - 16, ms=14)
            if (i + two) % 2:
                uke.strum(beat + 0.75, grip[1:], 0.2, loud - 22, ms=10, up=True)
            uke.strum(beat + 1, grip, 0.48, loud + 8, ms=26)
            uke.strum(beat + 1.5, grip[1:], 0.24, loud - 4, ms=12)
            uke.strum(beat + 1.75, grip[1:], 0.22, loud - 9, ms=12, up=True)


def low(start, chords, loud=84):
    flat = list(bars(chords))
    for when, name, long in flat:
        root = pitch(ROOT[name])
        fifth = root + 7 if root + 7 <= pitch("A2") else root - 5
        bass.note(start + when, root, 1.2, loud)
        if long == 4:
            bass.note(start + when + 1.75, root, 0.25, loud - 18)
            bass.note(start + when + 2, fifth, 1.0, loud - 6)
            bass.note(start + when + 3.5, fifth, 0.35, loud - 20)


OPEN, SHUT, LOW = 60, 61, 63  # the high bongo, the same with the hand on it, and the low one
# When, which, and how much softer. The skins fill what the ukulele leaves: a figure of two bars.
ONE = {
    0: (LOW, 0), 0.75: (OPEN, -12), 1: (OPEN, -3), 1.25: (SHUT, -14), 1.5: (SHUT, -9), 1.75: (SHUT, -16),
    2: (LOW, -8), 2.75: (LOW, -6), 3: (OPEN, -2), 3.25: (SHUT, -14), 3.5: (OPEN, -8),
}  # fmt: skip
TWO = {
    0: (LOW, -2), 0.75: (SHUT, -16), 1: (OPEN, -3), 1.25: (SHUT, -14), 1.5: (OPEN, -8), 1.75: (SHUT, -16),
    2.5: (LOW, -5), 2.75: (LOW, -12), 3: (OPEN, -4), 3.5: (OPEN, -8), 3.75: (SHUT, -12),
}  # fmt: skip
TALK = {
    0: (LOW, 0), 0.75: (OPEN, -8), 1: (OPEN, -3), 1.5: (OPEN, -8), 1.75: (OPEN, -12), 2: (LOW, -4),
    2.5: (OPEN, -8), 2.75: (OPEN, -10), 3: (OPEN, -2), 3.25: (OPEN, -8), 3.5: (LOW, -2), 3.75: (LOW, -8),
}  # fmt: skip


def hands(start, count, loud=76, turn=True):
    """Bongos and a low conga: the figure is of two bars, the last of eight talks."""
    for bar in range(count):
        way = TALK if turn and bar == count - 1 else (ONE, TWO)[bar % 2]
        for when, (key, less) in way.items():
            bongos.note(start + bar * BAR + when, key, 0.25, loud + less)
        for when, less in ((0, 0), (0.75, -8), (2, -3), (2.75, -8), (3.5, -9)):
            conga.note(start + bar * BAR + when, 64, 0.5, loud + less)


def shake(start, count, loud=56):
    for bar in range(count):
        for i in range(16):
            if i % 4 != 1:
                key, less = 64 if i % 4 == 0 else 65, 0 if i % 4 == 2 else 14
                shaker.note(start + bar * BAR + i / 4, key, 0.2, loud - less)


HOOK = (
    "D5:.5 E5:.5 G5:.5 G5:.5 -:.5 D5:.5 B4:.5 D5:.5 | D5:.5 E5:.5 F#5:.5 F#5:.5 -:2 |"
    "E5:.5 F#5:.5 G5:.5 G5:.5 -:.5 E5:.5 C5:.5 E5:.5 | D5:.5 F#5:.5 A5:1! -:2 |"
    "D5:.5 E5:.5 G5:.5 G5:.5 -:.5 D5:.5 B4:.5 G5:.5 | D5:.5 E5:.5 A5:.5 A5:.5 -:.5 G5:.5 E5:1 |"
    "C5:.5 E5:.5 A5:.5 G5:.5 F#5:.5 E5:.5 D5:.5 A4:.5 | G5:1! -:3 |"
)

SKYWARD = (  # the chorus, low in the flute: it goes up without raising its voice
    "E4:1.5 G4:.5 C5:1.5! B4:.5 | A4:2! -:.5 F#4:.5 A4:1 | B4:1.5 A4:.5 F#4:1 D4:1 |"
    "G4:2.5! -:.5 E4:.5 F#4:.5 | E4:1.5 G4:.5 C5:1.5! B4:.5 | A4:1 D5:1.5! C5:.5 A4:1 |"
    "B4:.5 G4:.5 -:.5 D4:.5 G4:1 B4:1 | G4:2.5 -:1.5 |"
)


def groove(start, chords, loud=0, much=8, turn=True):
    """Everybody who holds: the hand, the bass, the skins and the shaker."""
    strum(start, chords, 74 + loud)
    low(start, chords, 84 + loud)
    hands(start, much, 77 + loud, turn)
    shake(start, much, 57 + loud)


def drops(start, chords, loud=60):
    """Wood behind the flute: two notes of the chord where the ukulele rests."""
    for when, name, long in bars(chords):
        keys = sorted(pitch(k) for k in GRIP[name].split())
        for at_, pick_, less in ((0.5, keys[1:3], 0), (2.5, keys[1:3], -4), (2.75, keys[2:4], -10)):
            if at_ < long:
                marimba.note(start + when + at_, pick_, 0.3, loud + less)


# Intro: the hand and the skins from the first bar. The flute only opens the window.
s = at["intro"]
strum(s, ["G", "C", "G", "D"], 68)
hands(s, 4, 72, turn=False)
shake(s, 4, 52)
glock.line(s + BAR, "-:2.5 E6:.5 G6:.5 -:.5 |", 44)
low(s + 2 * BAR, ["G", "D"], 78)
flute.line(s + 2 * BAR, "B4:3 D5:1 | A4:3 -:1 |", 58)

s = at["tune"]
groove(s, VERSE, -2)
marimba.line(s, HOOK, 84)

# Again: a long flute under it, and a second ukulele that answers in the holes.
s = at["again"]
groove(s, VERSE)
marimba.line(s, HOOK, 88)
flute.line(
    s,
    "B4:3.5 -:.5 | A4:3 F#4:.5 -:.5 | G4:3.5 -:.5 | F#4:2.5 A4:1 -:.5 | B4:3.5 -:.5 |"
    "G4:2.5 E4:1 -:.5 | A4:1.5 -:.5 F#4:1.5 -:.5 | G4:3 -:1 |",
    64,
)
pluck.line(s + BAR, "-:2.25 B4:.25 D5:.5 F#5:.5 -:.5 |", 78)
pluck.line(s + 3 * BAR, "-:2.25 F#5:.25 E5:.5 D5:.5 A4:.5 |", 78)
glock.line(s + 7 * BAR, "-:1.5 D6:.5 B5:.5 G5:.5 -:1 |", 46)
tree.note(s + 7 * BAR + 2, 60, 2, 50)

# Sky: the flute has the tune, low; the wood goes behind.
s = at["sky"]
groove(s, SKY, 1)
flute.line(s, SKYWARD, 80)
drops(s, SKY)
glock.line(s + BAR, "-:2.5 F#6:.5 D6:.5 -:.5 |", 44)
glock.line(s + 3 * BAR, "-:2.5 G6:.25 F#6:.25 E6:.5 -:.5 |", 44)
glock.line(s + 7 * BAR, "-:2 G5:.25 B5:.25 D6:.25 G6:.75 -:.5 |", 44)

# Alone: the floor goes, and two ukuleles are left with the bongos.
s = at["alone"]
strum(s, ALONE, 70)
hands(s, 8, 66)
shake(s, 8, 48)
pluck.line(
    s,
    "B4:.5 D5:.5 E5:.75 D5:.25 -:.5 G5:.5 E5:1 | E5:.5 D5:.5 C5:1.5 -:1.5 |"
    "B4:.5 D5:.5 G5:.75 D5:.25 -:.5 B4:.5 D5:1 | A4:.5 B4:.5 A4:1.5 -:1.5 |"
    "B4:.5 D5:.5 E5:.75 D5:.25 -:.5 G5:.5 B5:1 | A5:.5 G5:.5 E5:1.5 -:1.5 |"
    "C5:.5 E5:.5 G5:.5 E5:.5 A5:1 G5:.5 E5:.5 | F#5:1.5 -:2.5 |",
    86,
)
flute.line(s + 1 * BAR, "-:2 G4:1.5 -:.5 |", 56)
flute.line(s + 3 * BAR, "-:2 F#4:1.5 -:.5 |", 56)
flute.line(s + 5 * BAR, "-:2 G4:1 A4:.5 -:.5 |", 58)
low(s + 7 * BAR, ["D"], 80)
tree.note(s + 7 * BAR + 2, 60, 2, 46)

# Home: the tune again, and an accordion that finishes its lines.
s = at["home"]
groove(s, VERSE, 1)
marimba.line(s, HOOK, 88)
squeeze.line(
    s,
    "-:4 | -:2 A4:1 B4:.5 -:.5 | -:4 | -:2 F#4:.5 A4:1 -:.5 | -:4 | -:4 | -:4 | -:1.5 B4:.5 D5:1.5 -:.5 |",
    72,
)

# Turn: the road bends. The skins rest, the wood asks, the accordion sings.
s = at["turn"]
for bar, name in enumerate(TURN):
    grip = GRIP[name].split()
    uke.strum(s + bar * BAR, grip, 1.9, 66, ms=60)
    uke.strum(s + bar * BAR + 2.5, grip[1:], 0.9, 54, ms=36, up=True)
    root = pitch(ROOT[name])
    bass.note(s + bar * BAR, root, 1.8, 80)
    bass.note(s + bar * BAR + 2.5, root + 7 if root + 7 <= pitch("A2") else root - 5, 1.0, 70)
    keys = sorted(pitch(k) for k in grip)
    for i in range(8):
        key = keys[(0, 1, 2, 3, 2, 1, 2, 1)[i]] + 12 * (i == 3)
        marimba.note(s + bar * BAR + i / 2, key, 0.45, 64 if i % 4 == 0 else 54)
    for when, less in ((0, 0), (1.5, -12), (2, -6), (3.5, -10)):
        conga.note(s + bar * BAR + when, 64, 0.5, 70 + less)
squeeze.line(
    s,
    "-:.5 E5:1 G5:.5 B5:1.5 -:.5 | A5:2.5 G5:.5 Eb5:.5 -:.5 | -:.5 D5:1 F#5:.5 A5:1 B5:.5 -:.5 | G#5:2.5 -:1.5 |"
    "C5:1.5! B4:.5 A4:1 E5:1 | D5:1.5 F#5:.5 A5:1.5 -:.5 | B5:1.5 G5:.5 E5:1 G5:1 | A5:2.5! -:1.5 |",
    80,
)
shake(s + 4 * BAR, 4, 48)
hands(s + 4 * BAR, 4, 62)
tree.note(s + 7 * BAR + 2, 60, 2, 56)
glock.line(s + 7 * BAR, "-:2.5 A5:.25 B5:.25 D6:.25 F#6:.75 |", 46)

# Sky again: flute and wood say it together, an octave apart, and the accordion holds.
s = at["sky 2"]
groove(s, SKY, 3)
flute.line(s, SKYWARD, 86)
marimba.line(s, SKYWARD, 72, up=12)
squeeze.line(
    s,
    "G4:3.5 -:.5 | F#4:3.5 -:.5 | F#4:3.5 -:.5 | G4:3.5 -:.5 | G4:3.5 -:.5 | F#4:3.5 -:.5 | D5:3.5 -:.5 | B4:2.5 -:1.5 |",
    58,
)
pluck.line(s + 3 * BAR, "-:2.5 E5:.25 G5:.25 B5:.5 -:.5 |", 80)
pluck.line(s + 7 * BAR, "-:1.5 D5:.25 E5:.25 G5:.5 B5:.5 -:1 |", 80)
glock.line(s + BAR, "-:2.5 F#6:.5 D6:.5 -:.5 |", 44)
glock.line(s + 5 * BAR, "-:3 F#6:.25 A6:.25 -:.5 |", 44)

# Last: they go home one by one.
s = at["last"]
strum(s, VERSE, 73)
low(s, VERSE[:6], 82)
hands(s, 6, 74, turn=False)
hands(s + 6 * BAR, 1, 60, turn=False)
shake(s, 4, 54)
marimba.line(s, HOOK, 84)
flute.line(s, "B4:3.5 -:.5 | A4:3 F#4:.5 -:.5 | G4:3.5 -:.5 | F#4:2.5 A4:1 -:.5 |", 62)
pluck.line(s + BAR, "-:2.25 B4:.25 D5:.5 F#5:.5 -:.5 |", 78)
pluck.line(s + 3 * BAR, "-:2.25 F#5:.25 E5:.5 D5:.5 A4:.5 |", 76)

end = at["end"]
uke.strum(end, GRIP["G"].split(), 9, 76, ms=70)
bass.note(end, "G1", 8, 78)
marimba.note(end, ["G4", "D5"], 2, 48)
flute.note(end, "B4", 6, 54)
glock.note(end + 0.5, "G6", 3, 34)
tree.note(end + 1, 60, 4, 40)

breathe(song, "flute", "accordion", much=0.7)
breathe(song, "marimba", "uke lead", much=0.5)

desk = Desk(
    channels={
        "uke": Channel(heard=8, pan=-0.25, fx=[fx.low_cut(200), fx.bell(300, -2, 0.8), fx.shelf_high(5000, 2), fx.high_cut(10000)], sends={"room": -9}),
        "bass": Channel(heard=7, fx=[fx.low_cut(34), fx.shelf_low(80, 5), fx.bell(240, -5, 0.8), fx.high_cut(2500), fx.compress(-20, 3, 15, 120)]),
        "marimba": Channel(heard={"": 6, "sky": 3, "turn": 5, "sky 2": 5}, pan=0.2, fx=[fx.low_cut(150)], sends={"room": -10, "hall": -14}),
        "flute": Channel(heard={"": 5, "sky": 7, "sky 2": 6, "alone": 5}, pan=-0.1, fx=[fx.low_cut(220), fx.bell(1700, -5, 0.7), fx.high_cut(6000)], sends={"hall": -7}),
        "uke lead": Channel(heard={"": 6, "alone": 8}, pan=0.3, fx=[fx.low_cut(220), fx.bell(300, -2, 0.8), fx.bell(1900, -3, 0.8), fx.high_cut(10000)], sends={"room": -9, "hall": -14}),
        "accordion": Channel(heard={"": 6, "turn": 8, "sky 2": 4}, pan=-0.3, fx=[fx.low_cut(260), fx.bell(3000, -7, 0.8), fx.high_cut(7000)], sends={"hall": -8}),
        "mark tree": Channel(heard=3, pan=0.5, fx=[fx.low_cut(2000), fx.high_cut(12000)], sends={"hall": -8}),
        "glock": Channel(heard=5, pan=0.45, fx=[fx.low_cut(600)], sends={"hall": -8}),
        "bongos": Channel(heard=6, pan=0.35, fx=[fx.low_cut(110), fx.high_cut(9000)], sends={"room": -10}),
        "conga": Channel(heard=6, pan=-0.05, fx=[fx.low_cut(45), fx.shelf_low(110, 4), fx.bell(260, -4, 0.8), fx.high_cut(3000)], sends={"room": -14}),
        "shaker": Channel(heard=5, pan=-0.5, fx=[fx.low_cut(600)], sends={"room": -12}),
    },
    returns={
        "room": [fx.space("French 18th Century Salon", 10, 220, 9000)],
        "hall": [fx.space("Musikvereinsaal", 24, 250, 7000)],
    },
    arc={
        "intro": -2.5, "tune": -1.5, "again": -0.5, "sky": 0, "alone": -4.5, "home": -0.5, "turn": -4,
        "sky 2": 0.5, "last": (-1, -3), "end": -4,
    },
    master=Master(lufs=-16, genre="folk", match=0.3),
)  # fmt: skip

if __name__ == "__main__":
    leads = ("marimba", "flute", "accordion", "uke lead")
    sys.exit(not produce(song, desk, "out/window-down", lead=leads))
