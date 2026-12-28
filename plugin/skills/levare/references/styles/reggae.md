# Reggae and dub

70 to 80 BPM, written so that the guitar falls on every "and" and the drop on two and four. Two chords that go round, minor for roots and dub, major for a sunny one. All of it late, short and calm.

```python
from levare.band import harmony
from levare.breath import breathe
from levare.drums import Drums
from levare.engine import Sfz
from levare.score import Song
from levare.tonewheel import organ as wheels

song = Song("Reggae", 74, "A minor")
at = song.form(("riddim", 4), ("tune", 8))
feel = {"swing": 1.25, "grid": 0.5}  # the sixteenths lean, and all of them the same
drums = Drums(song, "vintage", {"kick": "rock"}, late=4, **feel)
bass = song.track("bass", Sfz("04-babyblue_warm"), late=12, **feel)
skank = song.track("skank", Sfz("07-black_twang", release=0.04), late=6, **feel)
piano = song.track("piano", Sfz("Upright Piano, Knight", release=0.05), late=4, **feel)
organ = song.track("organ", wheels("868000000"), late=4, **feel)
horns = [song.track(name, Sfz(which), late=10, **feel) for name, which in (
    ("trumpet", "TrumpetSus"), ("tenor", "Tenor Saxophone - Vibrato"), ("trombone", "TromboneSus"))]  # fmt: skip
GRIPS = {
    "Am": [57, 60, 64, 69],
    "Dm": [57, 62, 65, 69],
    "G": [55, 59, 62, 67],
    "Em": [55, 59, 64, 67],
}
RIDDIM = ("-:.5 A1:.5 A1:.25 C2:.25 E2:.5 -:.5 D2:.25 C2:.25 A1:.5 -:.5",
          "-:.5 G1:.5 G1:.25 B1:.25 D2:.5 -:1 E2:.25 D2:.25 G1:.25 -:.25")  # fmt: skip
CHORDS = ["Am", "G"] * 4 + ["Dm", "Em", "Am", "G"]
for bar, name in enumerate(CHORDS):
    beat, grip = song.bar(bar + 1), GRIPS[name]
    up = {"Dm": 5, "Em": 7}.get(name, 0)
    bass.line(beat, RIDDIM[0 if up else bar % 2], 100, gate=0.8, up=up)
    for k in range(4):
        skank.strum(
            beat + k + 0.5, [key + 12 for key in grip[:3]], 0.14, 92 if k % 2 else 82, ms=7, up=True
        )
        piano.note(beat + k + 0.5, grip[:3], 0.12, 80 if k % 2 else 72)
        if bar >= 4:  # the left hand shuffles round the chop of the right one
            organ.note(beat + k + 0.25, grip[0], 0.14, 62).note(beat + k + 0.75, grip[0], 0.14, 70)
            organ.note(beat + k + 0.5, grip[1:], 0.16, 88)
    last = bar in (3, 11)
    drums.steps(
        beat, kick="....x.......x..." if not last else "....x..x..x.x...",
        sidestick="....x.......x..." if not last else "....x...", hat="x.o.x.o.x.o.x.oo",
        snare="" if not last else "........x.xX..X.", tom_low="" if not last else "...........x.xx.",
    )  # fmt: skip
drums.hit("crash", at["tune"], 96)
harmony(
    horns, at["tune"],
    "-:1 E4:.5 G4:.5 A4:1.5 -:.5 | G4:.5 E4:.5 D4:1 -:2 | -:1 E4:.5 G4:.5 C5:1 A4:.5 -:.5 | B4:1 G4:1 -:2",
    "Am | G | Am | G", velocity=88,
)  # fmt: skip
breathe(song, "trumpet", "tenor", "trombone", much=0.6)
```

- **The drop**: kick and rim together on two and four, nothing on one. *Rockers* adds a kick on one and three, *steppers* on all four, for the last third. Every eight bars a fill of timbale and toms, and the crash after it, the only time that somebody strikes the one.
- **The bass is the tune**: low, round, `high_cut(1400)`, two bars that go round for minutes and begin after the one. `gate=0.8`, and a whole beat of nothing in each bar.
- **The chop**: guitar and piano on every "and", three strings, as short as a word, a little spring behind. It never changes nor stops, but for a dub.
- **Who sings**: horns that say one short thing and shut up for as long, or a melodica: `Sfz("Button Accordion")`, one note at a time from A3 to C6, `high_cut(5000)`. Never a harmonica: high up, two thirds of it are a whistle near 4 kHz, where an ear hurts most.
- **Dub** is that same piece at the desk, once people know it. The chop goes, then the horns, and bass and drums stay for eight bars; one chop or one rim flies off into `tape(0.75, 0.6)` on a return, opened by `throw((beat, 0.5))`, and falls into the hole that it left. One thing at a time. `high_cut(2600)` on the echo, and no siren.
- **Mix**: bass 9, kick 7, rim 7 with a spring, horns 7, chop 6 to a side, organ 4 to the other. `genre="reggae"`, -14.
- **What spoils it**: a kick on the one, a bass that holds through, a snare of rock, chords of jazz, noises for atmosphere.
