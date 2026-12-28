# Afrobeat, highlife, afrobeats

Afrobeat, of Lagos in the seventies: 100 to 126 BPM, one chord, ten players that each say one small thing for ten minutes. Afrobeats, of now, with an s: 98 to 112, soft, a syncopated kick, a rim that says 3+3+2, a sub and a sweet tune. Highlife: 110 to 130, major, guitars in thirds.

```python
from levare.drums import Drums
from levare.engine import Sfz
from levare.score import Song

song = Song("Afrobeat", 112, "G dorian")
at = song.form(
    ("groove", 8),
)
drums = Drums(song, "vintage", swing=1.15, grid=0.5)
feel = {"swing": 1.15, "grid": 0.5}
bass = song.track("bass", Sfz("03-babyblue_all"), late=5, **feel)
tenor = song.track("tenor guitar", Sfz("emily_clean"), **feel)
chops = song.track("chops", Sfz("07-black_twang"), **feel)
bari = song.track("bari", Sfz("MTG Baritone Sax.sfz"), **feel)
trumpet = song.track("trumpet", Sfz("TrumpetSus", short="TrumpetStac"), **feel)
for bar in range(0, 8, 2):
    beat = song.bar(bar + 1)
    drums.steps(
        beat,
        kick="x..x..x...x..x.. x..x..x...x.x...",
        snare="..g.g..x.g..x.g. ..g.g..x.g..x..x",
        hat="x.xxx.xxx.xxx.xx x.xxx.xxx.xxx.x.",
        hat_open="................ ..............x.",
        shaker="xoxoxoxoxoxoxoxo xoxoxoxoxoxoxoxo",
        claves="x..x...x..x.x... x..x...x..x.x...",
        conga="....x.....xx.... ....x.....xx..x.",
    )
    bass.line(beat, "G1:.75 G1:.5 Bb1:.75 -:.5 C2:.5 D2:.5 F1:.5 | G1:.75 G1:.5 Bb1:.75 -:2", 104)
    tenor.line(beat, ("D4:.25 -:.25 F4:.25 G4:.25 -:.5 D4:.25 -:.25 " * 2 + "| ") * 2, 78)
    for off in (0.5, 1.5, 2.5, 3.5, 4.5, 5.5, 6.5, 7.5):
        chops.strum(beat + off, ["Bb4", "D5", "G5"], 0.12, 70, ms=8)
    if bar >= 4:
        for horn, name in ((trumpet, "D5"), (bari, "G2")):
            horn.line(beat, f"-:2 {name}:.25! {name}:.25 -:.5 {name}:1! | -:4", 100)
```

- **Nobody plays the whole pattern.** Six rhythms of one or two bars, each with holes where another speaks: bass, tenor guitar with muted single notes, a chop off the beat, claves or sticks, congas, shaker, and the drums that talk with all of them. Not one of them changes for minutes: who comes in and who leaves is the form.
- **The drums** have no backbeat that is always there: the snare falls just before or after where you wait for it, ghost notes all along, the hat open at the end of two bars. `grooves("afrobeat")` has thirteen performances by people, some of four minutes, and `grooves("highlife")` two: one of them under a long piece breathes as no bar that comes back does. Write the fills and the whisper yourself.
- **Horns** come at the third minute, in unison, a riff that shouts and is answered; baritone sax under it. Then a solo of tenor sax or organ over the groove, `breathe(style="jazz")`.
- **Harmony**: one minor chord with its sixth and its ninth, or two a tone apart.
- **Highlife**: I IV V in major, two clean guitars in thirds that turn like bells, high, one in each ear, with a trumpet.
- **Afrobeats of now**: kick on one and the "a" of two, rim on 4, 7 and 11 of the sixteen, a log drum or a sub that slides, `glide`, a marimba or a guitar with four notes, a lot of air. -10 LUFS, warm.
- **Mix**: bass 8, drums 7 all together, guitars 5 hard to each side, horns 8 when they speak. `genre="funk"`.
- **What spoils it**: a crash each eight bars, chords that change, a snare of rock on two and four.
