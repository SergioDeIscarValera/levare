# Tavern, medieval

A dance in 6/8 at 100 to 126 to the dotted beat, a round in 4/4 at 96 to 120, or a song by the fire at half of that. Dorian or mixolydian, hardly any chords and never a dominant with its seventh. What a game or a film calls medieval, and what a table full of people can clap.

```python
from levare.engine import Sfz
from levare.score import Song

# In 6/8 a bar is three beats and an eighth is half of one: 168 is 112 to the dotted beat.
song = Song("A round", 168, "D major", beats_per_bar=3)
at = song.form(("tune", 8), ("again", 8))
lute = song.track("lute", Sfz("SpanishClassicalGuitar", fingers=3, release=0.2))
PIPE = "Baroque Alto Recorder - "
pipe = song.track("recorder", Sfz(f"{PIPE}SusVib", short=f"{PIPE}Staccato"))
fiddle = song.track("fiddle", Sfz("SViolinVib", short="SViolinSpic", fingers=3))
drone = song.track("drone", Sfz("CelloEnsSusVib"))
tabor = song.track("tabor", Sfz("Frame Drum", tuned=False))
bells = song.track("tambourine", Sfz("Tambourine 1", tuned=False))
mugs = song.track("mugs", Sfz("Steps on Wood", tuned=False))
GRIPS = {"D": ("D3", "A3", "D4"), "C": ("C3", "G3", "C4"), "G": ("G2", "D3", "G3")}
TUNE = "D5:1!c D5:.5 A4:1 D5:.5 | E5:1c F#5:.5 E5:1.5 | B4:1 C5:.5 A4:1.5c | -:3 | "
TUNE += "D5:1!c D5:.5 A4:1 D5:.5 | F#5:1c G5:.5 A5:1.5! | G5:.5 E5:.5 C5:.5 D5:1.5c | -:3"
for turn, start in enumerate((at["tune"], at["again"])):
    for bar, name in enumerate(("D", "C", "G", "", "D", "D", "C", "")):
        beat = start + 3 * bar
        if not name:  # the band stops, and the table answers: long, short, long
            for when, how in ((0, 104), (1, 88), (1.5, 118)):
                mugs.note(beat + when, "F4", 0.4, how)
            continue
        lute.strums(beat, [GRIPS[name]], "b.db.u")
        for half in (0, 1.5):
            tabor.note(beat + half, "C4", 0.4, 100 if half == 0 else 80)
            tabor.note(beat + half + 1, "C4", 0.3, 62)
            for eighth in range(3):
                bells.note(beat + half + eighth / 2, "C4", 0.2, (88, 52, 66)[eighth])
        drone.note(beat, ["D2", "A2"], 3, 60)
    pipe.line(start, TUNE, 94)
    if turn:
        fiddle.line(start, TUNE.replace("c", "g"), 86, up=-12)
```

- **Fifths and drones**: root, fifth, octave, and few thirds. The chord moves a step, D, C, D, or to the fourth, and under it something stays on the root for the whole tune. The flat seventh, C in D, is the colour.
- **The tune** has two halves of eight bars, each played twice, in the time of the dance: long, short, long, short. Steps, and a leap at the start. Everybody plays that same tune, an octave apart or a fourth under, and the variation is in the ornaments: `c` a cut at the start of a strong note, `m`, `r` on the long ones.
- **The room plays too**: leave a hole that comes back, a bar in four, in eight, or the end of a line, and let somebody in the room fill it: a table, a foot, a clap, a shout of the pipe. After two times whoever listens does it. Then it can come late, or one alone, or not at all. Which hole, and who answers, is yours to choose.
- **Who plays**: recorder, fiddle, lute (`SpanishClassicalGuitar`, and `Harpsichord, English - Lute` over it for the double strings), `Button Accordion` or a viola with a drone for a hurdy-gurdy, `OboeSus` for a shawm, bagpipe, `Frame Drum`, `Tambourine 1`, `Bass Drum 1` low. No kit, no electric bass.
- **Form**: one alone asks, the band comes in part by part, a story in the minor with lute and tenor recorder, and the last round faster: `song.hurry`.
- Strokes that fall alone, one knock, one foot, and a lute alone at the end, go in a section of their own or with a `ride`: a fader goes by where a part is loud.
- **Mix**: tune 8, lute 6, drum 6, drone 3, mugs 7. A room of wood with a low roof, near. `Master(-14, like="tavern")`.
- **Beside `--like tavern`**, which is a round in 4/4, a dance in 6/8 is always another rhythm: there read `strokes`, `moves` and the tone, and not the groove. One in 6/8 could not be told from a published piece.
- **What spoils it**: a leading note in every cadence, chords of pop, a reverb of cathedral on a dance, a drum loop of an epic film.
