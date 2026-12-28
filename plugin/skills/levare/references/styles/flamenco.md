# Flamenco

The compás comes first, and the rest is laid on it. `levare.compas` writes it for each palo:

| Palo | Bar | BPM of its beat | Leans on |
| --- | --- | --- | --- |
| bulerías | 12, from the "12" | 190 to 240 | 12 3 6 8 10 |
| soleá, alegrías | 12, from the 1 | 80 to 120, 130 to 170 | 3 6 8 10 12 |
| siguiriya | 12, from the 8 | 100 to 130 | 1 3 5 8 11 of its bar |
| tangos | 4 | 130 to 165 | 2 3 4, and a hole on 1 |
| rumba | 4 | 200 to 230 in eighths, 100 to 115 in quarters | 1, the "and" of 2, 4 |
| sevillanas | 6 | 160 to 190 | 1 and 4 |

```python
from levare.compas import cajon, palmas, rasgueo, tremolo
from levare.engine import Sfz
from levare.score import Song

song = Song("Bulerías", 208, "E minor", beats_per_bar=12)
at = song.form(("compas", 4), ("copla", 4), ("remate", 2))
NYLON = Sfz("SpanishClassicalGuitar", fingers=3)
guitar, tune = song.track("guitar", NYLON), song.track("tune", NYLON)
TURN = "Bb:3 C:3 Bb:4 A:2 | Dm:3 C:3 Bb:4 A:2"  # as the hand holds them: the capo does the rest
CAPO = 2
rasgueo(guitar, at["compas"], f"{TURN} | {TURN}", how="ABAR", capo=CAPO, bpm=208)
rasgueo(guitar, at["copla"], f"{TURN} | {TURN}", how="DEDR", capo=CAPO, velocity=78, bpm=208)
rasgueo(guitar, at["remate"], TURN, how="RA", capo=CAPO, velocity=98, bpm=208)
tune.line(
    at["copla"],
    "-:2 B4:1 E5:2! D5:1 C5:1! B4:1 A4:1! B4:1 G4:2! |"
    "-:2 A4:1 D5:2! C5:1 B4:1! A4:1 G4:1! A4:1 F#4:2!",
    velocity=100,
)
tremolo(tune, at["copla"] + 24, "G5:3 F#5:3 E5:4 D#5:2", "E3 B3 G3 D3 A3 F#3")
palmas(song, at["compas"], 4)
palmas(song, at["copla"], 4, how="low")
palmas(song, at["remate"], 2)
cajon(song, at["compas"] + 24, 2, how="light")
cajon(song, at["copla"], 6)
```

- **Harmony**: the Phrygian mode with a major chord at home. In A, *por medio*, `Dm C Bb A`, and in E, *por arriba*, `Am G F E`: write one of those and move it with `capo`. Bb rubs with the open strings, and has to. Alegrías are in a major key, `E B7`, and rumba in a minor one.
- **A tune** rests on 12 and 1 and falls on the accents, 3, 6, 8 and 10. It moves by step inside a sixth, comes back to one note, and has a turn of three notes on the long one. After the 10 there is a hole: leave it.
- **Form**: a guitar alone and free, the call that ends on 10, the compás bare, a falseta of eight, a verse, a run in triplets, `stop` and silence, and the last one faster. The tempo climbs from start to end, a tenth or more.
- **Guitar**: chords in rolls with nails, falsetas low with the thumb, `gate=0.9`. `rasgueo` stops the strings that are struck again. A second guitar holds the compás while the first sings, on the other side.
- **Palmas** at `heard` 5 to 6, one to each side, hollow under whoever sings. They are quieter than the guitar and never stop. Heels: `Sfz("Steps on Wood", tuned=False)` in the solos.
- **Mix**: near, dry, a small room of wood, `genre="folk"`, -15 to -13. A bass and a few held strings are of today and stay behind.
- **What spoils it**: castanets, a kick on every beat, clapping on 2 and 4, a harmonic minor scale from end to end, chords that ring over the holes.
