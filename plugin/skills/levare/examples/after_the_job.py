"""After the Job: deep house in F minor, 122 bpm. Synths, a human drummer, vibraphone, filters."""

import sys

from levare import fx
from levare.drums import Drums, grooves
from levare.engine import Sfz, Surge
from levare.mix import Bus, Channel, Desk, Duck, Master
from levare.score import Song, chord, pitch, voiced
from levare.session import produce

song = Song("After the Job", 122, "F minor")
at = song.form(("intro", 8), ("groove", 8), ("theme", 8), ("break", 8), ("drop", 16), ("outro", 6))
CHORDS = ["Fm9", "Dbmaj9", "Bbm9", "C7#9"]
BAR = 4

kick = song.track("kick", Surge("Percussion/Kick 909ish"))
bass = song.track("bass", Surge("patches_factory/Basses/Sub 2"), late=4)
pad = song.track("pad", Surge("patches_factory/Pads/MKS-70 Warm Pad"))
stab = song.track("stab", Sfz("jRhodes3d-st.sfz"), grid=0.5, swing=1.2, late=5)
vibes = song.track("vibes", Sfz("Vibraphone - Soft Mallets"), late=8, grid=0.5, swing=1.2)
pluck = song.track("pluck", Surge("patches_factory/Plucks/Clean"), grid=0.5, swing=1.2)
drums = Drums(song, "jazz-full", late=6, grid=0.5, swing=1.2)
human = grooves("soul/groove10")[0]["midi_filename"]


def bars(section, count):
    start = at[section]
    return [(i, start + i * BAR, CHORDS[i % 4]) for i in range(count)]


def four(section, count):
    for _, beat, _ in bars(section, count):
        for step in range(4):
            kick.note(beat + step, "C2", 0.4, 112 if step == 0 else 106)


def bassline(section, count):
    for i, beat, name in bars(section, count):
        root = pitch(chord(name)[0]) - 24
        root += 12 if root < pitch("E1") else 0
        for when, note, long, how in (
            (0.5, root, 0.4, 100), (1.25, root, 0.2, 84), (1.5, root + 12, 0.35, 96),
            (2.5, root, 0.4, 100), (3.25, root + 7, 0.2, 82), (3.5, root + (10 if i % 2 else 12), 0.4, 94),
        ):  # fmt: skip
            bass.note(beat + when, note, long, how)


def stabs(section, count, velocity):
    near: list[int] = []
    for i, beat, name in bars(section, count):
        near = voiced(name, near, 53, 77)
        for when, long, how in ((0.75, 0.3, 0), (1.5, 0.5, 8), (3.25 if i % 2 else 2.75, 0.3, -6)):
            stab.note(beat + when, near, long, velocity + how)


def pads(section, count, velocity):
    near: list[int] = []
    for _, beat, name in bars(section, count):
        near = voiced(name, near, 48, 70)
        pad.note(beat, near, 3.95, velocity)


def tops(section, count, busy=True):
    for i, beat, _ in bars(section, count):
        drums.steps(beat, hat_open="..x...x...x...x.", shaker="oxXxoxXxoxXxoxXx" if busy else "")
        if busy:
            drums.steps(
                beat,
                conga="...x..x....x..x.",
                conga_low="......" + "..x..." + "...o",
                snare="....x.......x...",
            )
        if i % 8 == 7:
            drums.steps(beat + 3, snare="oxxX")


MOTIF = "C5:.75 Eb5:.75 F5:1! -:.5 Eb5:.5 C5:.5 | Ab4:1.5 -:2.5"
ANSWER = "C5:.75 Eb5:.75 F5:1! -:.5 Ab5:.5 F5:.5 | E5:1.5 -:.5 Eb5:.5 C5:.5 Bb4:.5 G4:.5"

pads("intro", 8, 70)
four("intro", 8)
drums.groove(human, at["intro"] + 16, 16, gain=0.7)
four("groove", 8)
bassline("groove", 8)
stabs("groove", 8, 78)
tops("groove", 8)
for section, count in (("theme", 8), ("drop", 16)):
    four(section, count)
    bassline(section, count)
    stabs(section, count, 80)
    pads(section, count, 74)
    tops(section, count)
    for turn in range(count // 4):
        vibes.line(at[section] + turn * 16, MOTIF, 88)
        vibes.line(at[section] + turn * 16 + 8, ANSWER, 94)
pads("break", 8, 84)
vibes.line(at["break"], f"{MOTIF} | {ANSWER}", 70)
for i, beat, name in bars("break", 8):
    notes = voiced(name, [72], 65, 88)
    for step in range(16 if i > 3 else 8):
        gap = 0.25 if i > 3 else 0.5
        pluck.note(
            beat + step * gap,
            notes[(step * 2) % len(notes)],
            gap * 0.8,
            58 + 4 * i + 8 * (step % 4 == 0),
        )
for step in range(32):
    drums.hit("snare", at["break"] + 24 + step * 0.25, 34 + 2.4 * step)
for i, beat, name in bars("drop", 16):
    if i >= 8:
        notes = voiced(name, [72], 65, 88)
        for step in (0, 3, 6, 8, 11, 14):
            pluck.note(
                beat + step * 0.25,
                notes[step % len(notes)] + (12 if step > 8 else 0),
                0.2,
                84 - step,
            )
drums.hit("crash", at["drop"], 104)
drums.hit("crash", at["theme"], 90)
four("outro", 4)
tops("outro", 4, busy=False)
pads("outro", 4, 70)
vibes.line(at["outro"], MOTIF, 78)
pad.note(at["outro"] + 16, chord("Fm9", 3), 7, 70)
stab.note(at["outro"] + 16, ["F2", "C3", "Eb4", "Ab4", "G4"], 7, 72)

desk = Desk(
    channels={
        "kick": Channel(-7.5, pan=0, fx=[fx.width(0)]),
        "bass": Channel(-8, pan=0, fx=[fx.saturate(6, 0.5), fx.width(0)]),
        "pad": Channel(-13, pan=0, fx=[fx.low_cut(220), fx.sweep((0, 350), (at["groove"], 3000), (at["break"], 900), (at["drop"], 9000), (at["outro"], 6000), (song.end, 400)), fx.chorus(0.4)], sends={"hall": -10}),
        "stab": Channel(-12, pan=0.1, fx=[fx.low_cut(180), fx.saturate(5, 0.4), fx.high_cut(5000)], sends={"echo": -14, "hall": -16}),
        "vibes": Channel(-8, pan=-0.1, fx=[fx.low_cut(200), fx.tremolo(1, 0.2)], sends={"echo": -11, "hall": -11}),
        "pluck": Channel(-13, pan=0, fx=[fx.low_cut(300), fx.sweep((at["break"], 500), (at["drop"], 8000), (song.end, 8000)), fx.double()], sends={"echo": -9}),
        "snare": Channel(-14, pan=0, fx=[fx.low_cut(180), fx.shelf_high(5000, 4)], sends={"hall": -14}, bus="tops"),
        "hats": Channel(-17, pan=0.15, fx=[fx.low_cut(500), fx.shelf_high(6000, 4)], sends={}, bus="tops"),
        "percussion": Channel(-16, pan=-0.25, fx=[fx.low_cut(200)], sends={"hall": -18}, bus="tops"),
        "cymbals": Channel(-18, pan=0, fx=[fx.low_cut(400)], sends={"hall": -12}, bus="tops"),
    },
    returns={"hall": [fx.space("Musikvereinsaal", 25, 250, 8000)], "echo": [fx.echo(0.75, 0.42)]},
    buses={"tops": Bus([fx.compress(-14, 2.5, 15, 100)])},
    ducks={"bass": Duck("kick", 5, 110), "pad": Duck("kick", 5, 180), "stab": Duck("kick", 2.5, 120)},
    scenes={"intro": (-5, -3), "groove": -2, "theme": -1.5, "break": (-6, -2.5), "drop": -0.5, "outro": -2},
    master=Master(lufs=-10, genre="electronic", drive=2),
)  # fmt: skip

if __name__ == "__main__":
    sys.exit(not produce(song, desk, "out/after-the-job", lead="vibes"))
