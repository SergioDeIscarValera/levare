# Salsa

140 to 150 BPM in the street, 180 to 210 to dance. The hands are the song. Two bars go round from the first second to the last, a guitar and a small piano never stop behind them, and the trumpets come in, stop, and leave it to the noise of the street.

```python
from levare.band import harmony
from levare.engine import Sfz
from levare.score import Song

song = Song("Salsa", 145, "G minor")
at = song.form(("street", 4), ("strum", 4), ("call", 8))
HANDS = {  # two bars in eighths: a digit is a strength
    ("Conga", 3.2, 63): "8.....99........",  # the small one, open on four
    ("Conga", 4.1, 61): ".......5.....59.",  # the big one answers, a bar later
    ("Conga", 0, 62): "26.2.6..27.2.6..",
    ("Bongos", -2, 61): "..8...4...9...4.",  # the slap on two
    ("Bongos", 0, 61): "5454545454545454",
    ("Cowbells", 0, 65): "..8.6...7..8..8.",
    ("Tambourine 1", 0, 60): "5666566656665667",
    ("Shaker, Small", 0, 64): ".6.3.5.7.7.3.5.4",
}
for (name, up, key), text in HANDS.items():
    track = song.track(f"{name} {up} {key}", Sfz(f"{name}.sfz", tuned=False))
    track.bend((0, up), (0.01, up))
    for i in range(16 * 8):
        if (digit := text[i % 16]) != ".":
            track.note(i / 2, key, 0.4, 127 * (int(digit) / 9) ** 0.75)
bass = song.track("bass", Sfz("04-babyblue_warm", fingers=3), late=3)
piano = song.track("piano", Sfz("Upright Piano, Yamaha"))
steel = Sfz("Shinyguitar/Programs/main.sfz", controls=((100, 115),))
guitar = song.track("guitar", steel, late=5)
guiro = song.track("guiro", Sfz("Guiro.sfz", tuned=False, release=0.05))
trumpets = [
    song.track(f"trumpet {i}", Sfz(f"{name}.sfz", short="TrumpetStac", release=0.06), late=4 * i)
    for i, name in enumerate(("TrumpetSusVib", "TrumpetSus"), 1)
]
GRIPS = [["G2", "D3", "G3", "Bb3", "D4", "G4"], ["F2", "C3", "F3", "A3", "C4", "F4"]]
OVER = ("D4", "Bb3", "G3", "C4"), ("F4", "C4", "A3", "D4")  # the last is of the next chord
INSIDE = ("G3", "Bb3"), ("A3", "C4")
for bar in range(16):
    beat, side = song.bar(bar + 1), bar % 2
    bass.line(beat, ("D2:.5 -:1 G1:1.5 D2:.5 -:.5", "-:1.5 F1:1.5 C2:.5 -:.5")[side], 112)
    if bar < 4:
        continue
    guitar.strums(beat, [GRIPS[side]], "d.uxd.u.d.uxd.u.", step=0.25, velocity=84, ms=9)
    for i in range(4):
        piano.note(beat + i, INSIDE[side], 0.4, 80 if i in (0, 3) else 66)
        low = OVER[side][i]
        piano.note(beat + i + 0.5, [low, f"{low[:-1]}{int(low[-1]) + 1}"], 0.5, 94)
    for when, key, long in ((0, 62, 0.85), (1, 61, 0.2), (1.5, 61, 0.2)):
        guiro.note(beat + when, key, long, 96).note(beat + when + 2, key, long, 90)
harmony(trumpets, at["call"], "-:1 D5:.5! D5:.5 C5:1! Bb4:1 | A4:1.5! G4:1.5! -:1", "Gm | F", 106)
harmony(
    trumpets,
    at["call"] + 16,
    "-:1 D5:.5! D5:.5 F5:1! D5:1 | C5:1.5! A4:.5 G4:1! -:1",
    "Gm | F",
    110,
)
```

- **The base first, alone**: a hole on three, a slap on two, two open congas on four and one lower a bar later. The bass is round, long only on the "and" of two. The hands do not improvise: people join, a layer every eight bars.
- **Behind, always**: guitar in sixteenths and piano in octaves off the beat. Without them there is air between strokes, 10 dB of it, and a listener misses it at once.
- **Trumpets in turns**: two bars and two of street, 30 % of the time at most, one tune that comes back. `ducks={"guitar": Duck("trumpet 1", 9, 260), "piano": Duck("trumpet 1", 7, 260)}`. Trombones under them, clean: `saturate` turns them into saxophones.
- **The street alone**, eight bars, twice: louder than the tune, with claps, bells, tambourine and a `Ball Whistle`. Once three people alone, softly.
- **Mix**: hands and trumpets in front, the bass at their side; congas with `fx.shelf_high(2500, 12)`, guitar and piano from 180 Hz up, the bass under 150. `genre="latin"`, -14.
- **What spoils it**: chords of jazz, brass that never rests, a kit, a hand that changes in each bar. For one to dance, with its clave, `levare.clave` writes hands, piano and bass.
