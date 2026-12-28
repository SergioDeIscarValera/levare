# Cumbia

88 to 108 BPM, a dance that drags its feet. Minor, and two chords are enough: the tonic and its dominant. Three to four minutes. From the coast of Colombia it went to all of America: with gaitas and drums alone, with a band and clarinets, with an accordion, with an organ and a guitar full of echo.

```python
from levare.drums import Drums
from levare.engine import Sfz
from levare.score import Song, chord, voiced

song = Song("Cumbia", 98, "D minor")
at = song.form(
    ("tune", 16),
)
CHORDS = ["Dm", "Dm", "A7", "A7", "A7", "A7", "A7", "Dm"] * 2
FEEL = {"grid": 0.5, "swing": 1.12}  # the scraper is never quite even, and all go with it
drums = Drums(song, "jazz-full", **FEEL)
scraper = song.track("scraper", Sfz("Struck Idiophones/Guiro.sfz", tuned=False), **FEEL)
bass = song.track("bass", Sfz("03-babyblue_all", fingers=3), **FEEL)
piano = song.track("piano", Sfz("salamander"), **FEEL)
squeeze = song.track("accordion", Sfz("Button Accordion", fingers=3), **FEEL)
near = []
for bar, name in enumerate(CHORDS):
    beat = 4 * bar
    drums.steps(
        beat,
        conga="..x...xx..x...x.",  # the alegre, that talks
        conga_mute="x...o...x...o...",
        kick="X.....x.X.....x." if bar % 4 == 3 else "X.......X.......",
        cowbell="x...x...x...x...",
        shaker="o.xoo.xoo.xoo.xo",
    )
    for step in range(4):  # the guacharaca: long, short, short
        scraper.note(beat + step, "C4", 0.5, 102 if step % 2 == 0 else 92)
        scraper.note(beat + step + 0.5, "C#4", 0.2, 90)
        scraper.note(beat + step + 0.75, "C#4", 0.2, 74)
        near = voiced(name, near or [62], 55, 72)
        piano.note(beat + step + 0.5, near, 0.2, 76)  # the llamador and all the chords: off
    root, third, fifth = (key - 12 * (key > 45) for key in chord(name, 2)[:3])
    for half in (0, 2):  # one, and two eighths that lead to the next one
        bass.note(beat + half, root, 0.8, 106)
        bass.note(beat + half + 1, third, 0.4, 90)
        bass.note(beat + half + 1.5, fifth, 0.42, 98)
TUNE = "A5:.5m F5:.5 A5:1 D6:.5m C6:.5 A5:1 | F5:.5 E5:.5 D5:1 -:2 | "
TUNE += "E5:.5m G5:.5 Bb5:1 A5:.5 G5:.5 E5:1 | C#5:.5 E5:.5 A5:1 -:2 | "
TUNE += "G5:.5m E5:.5 G5:1 Bb5:.5m A5:.5 G5:1 | E5:.5 F5:.5 G5:1 -:2 | "
TUNE += "A5:.5 G5:.5 F5:.5 E5:.5 G5:.5 F5:.5 E5:.5 C#5:.5 | D5:1! D5:1! -:2"
for turn in (0, 32):
    squeeze.line(at["tune"] + turn, TUNE, 96)
```

- **The scraper is the dance**: long, short, short, on every beat, from the first bar to the last. Who loses it loses the cumbia. It leans a little, `swing=1.12`.
- **Two weights**: the drum and the bass on one and three, the llamador and the chords on every "and", dry and short. Nothing big on two and four.
- **The bass** says one, and then two eighths that go to the next one: root, third, fifth. In the last bar of eight it walks to the new chord.
- **The tune** is of two bars that ask and two that answer, in eighths, by steps and by thirds of the chord, with a mordent (`m`) on the strong ones, and ends on two dry notes. Accordion, clarinet, flute for a gaita: whoever plays it does it twice, and another one answers. Trumpets and trombone in thirds and sixths put in the riffs.
- **Breaks**: all of them stop on two hits, one voice or the timbales alone for two beats, and in. Every eight or sixteen bars. The hands and the drums alone for four bars near the end, then all of it, louder.
- **Its cousins**: the villera and the sonidera go at 80 to 92, with a cheap organ and a siren; the Peruvian one has a guitar with a spring and a wah for the tune; the digital one, a `dembow` kick under the scraper and an accordion cut with `chop`.
- `Button Accordion` has two reeds of its own, 18 cents apart: it needs no `double`. Over G5 it is thin, and an octave lower in unison gives it body.
- **Mix**: tune 8, scraper 6, bass 7, kick and conga 6, chords 4, bell 3. Dry and near. `genre="latin"`, -11.
- **What spoils it**: a clave of salsa, a snare on two and four, a bass that fills the holes, a piano that sings.
