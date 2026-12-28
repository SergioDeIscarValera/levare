# A string quartet, and chamber music

Two violins, viola and cello, who talk. Nobody is an accompaniment for more than eight bars. Any tempo, and it gives way: `song.sway`, and `ritard` before a return.

```python
from levare.breath import bow, breathe
from levare.engine import Sfz
from levare.score import Song

song = Song("Quartet", 84, "G minor")
at = song.form(("theme", 4), ("answer", 4))
first, viola, cello = (
    song.track(name, Sfz(f"Solo {who}", short=f"Solo {who} - Spiccato"))
    for name, who in (("first", "Violin"), ("viola", "Viola"), ("cello", "Cello"))
)
second = song.track("second", Sfz("SViolinVib", short="SViolinSpic"))  # another player
pluck = song.track("pluck", Sfz("Solo Cello - Pizz"))
first.line(0, "D5:1.5 Eb5:.5 D5:1 Bb4:1 | A4:2~ G4:1 -:1 | C5:1.5 D5:.5 C5:1 A4:1 | Bb4:3 -:1", 84)
second.line(0, "-:.5 G4:.5 G4:.5 G4:.5 -:.5 G4:.5 G4:.5 G4:.5 | " * 2
               + "-:.5 F#4:.5 F#4:.5 F#4:.5 -:.5 F#4:.5 F#4:.5 F#4:.5 | G4:3 -:1", 64)  # fmt: skip
viola.line(0, "Bb3:4~ | C4:2 Bb3:2 | A3:4 | G3:3 -:1", 62)
pluck.line(
    0, "G2:1 -:1 D2:1 -:1 | Eb2:1 -:1 G2:1 -:1 | D2:1 -:1 F#2:1 -:1 | G2:1 D2:1 G2:1 -:1", 80
)
# The cello takes the tune, and the violins answer over it.
cello.line(
    at["answer"],
    "G3:1.5 A3:.5 Bb3:1 G3:1 | Eb3:2 D3:1 -:1 | C3:1.5 Eb3:.5 D3:1 F#3:1 | G3:3 -:1",
    88,
)
first.line(
    at["answer"], "-:3 D5:.5? Eb5:.5? | -:1 G5:1? F5:.5? Eb5:.5? D5:1? | -:4 | -:1 D5:1 G5:2", 70
)
second.line(at["answer"], "D4:4~ | C4:2 Bb3:2 | A3:2 C4:2 | Bb3:3 -:1", 66)
viola.line(at["answer"], "Bb3:4 | G3:4 | G3:2 A3:2 | G3:3 -:1", 56)
breathe(song, "first", "cello")
bow(song, "first", "second", "viola", "cello")
```

- **Four lines and not four chords.** Each part has to be singable alone. When the tune moves, the others hold; when it holds, somebody moves. No fifths nor octaves in parallel between the outer parts; thirds and sixths under the tune, contrary motion with the bass.
- **Textures**, one for each eight bars: tune and pulse of repeated eighths; a canon at a bar, the `Echo` of [clay.md](../clay.md); all four together in chords, as a hymn; a held note and three that whisper `trem`; pizzicato and one that sings; two against two.
- **One player for each part**: `Solo Violin`, `Solo Viola`, `Solo Cello`, and `SViolinVib`, that is another violin, for the second, from 63 up: under it, its long notes swell by themselves. Whoever has to whisper is asked in the desk, with `heard=`. `ViolaEns` and `CelloEns` are sections, and four sections are a small orchestra.
- **Say it with the bow**: they were recorded in three strengths, each with its own colour, so 45 whispers and 110 digs in. `Solo Viola - Plain`, without vibrato, is cold, old or lost. `short="Solo Viola - Spiccato"` gives the short notes a bow that bounces. `Pizz`, and `Trem` of the sections, go each on its track, with one channel for all of a player. `breathe` who has the tune, `bow` all four, so that a phrase begins from under and dies, and `fx.swell` what is held for bars, from -6 to 0 and back. With a mute, *con sordino*, a violin loses what it has from 1500 Hz up: `fx.bell(2000, -5, 0.7), fx.shelf_high(4000, -7)`, and no louder than 5 of `heard`.
- **Form**: a theme of eight bars, 4 and 4, the first half open and the second closed; a middle in another key that works on a scrap of the theme; and the theme again, changed by what happened.
- **Harmony**: I, V and what leads to them, one bar of borrowed chord where it hurts, suspensions: hold a note over the change and let it fall by step.
- **Mix**: from left to right, first -0.4, second -0.15, viola 0.15, cello 0.35. One hall, `space("Musikvereinsaal")`, -8. No compression. `genre="classical"`, -18.
- **What spoils it**: a pad under it, everybody on the first beat, a tune always on top, and no silence.
