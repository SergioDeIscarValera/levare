# Carnival samba, with the drums of the street

130 to 145, in bars of 4/4 that are two of the samba. The drums are the piece, and a song goes over them. One made so was the "clear winner" beside a published one that was drums alone: "a finished song by itself, it needs nothing more". The [quiet samba](samba.md) is another music.

```python
from levare.engine import Sfz
from levare.score import Song

song = Song("Carnival", 140, "C major")
at = song.form(
    ("drums", 4), ("chorus", 4),
)  # fmt: skip
LEAN = {"swing": 1.12, "grid": 0.5}


def drum(name, path, tune=0):
    """A drum of its own, tuned so many semitones from how it was recorded."""
    track = song.track(name, Sfz(path, tuned=False), **LEAN)
    return track.bend((0, tune)) if tune else track


big, body = drum("surdo 1", "Tom 2", -5.3), drum("surdo body", "Bass Drum 1", -4)
second, third = drum("surdo 2", "Tom 2", 1.7), drum("surdo 3", "Tom 2", 4)
caixa, ganza = drum("caixa", "drum3_marching"), drum("ganza", "Shaker, Large")
tamborim, rim = drum("tamborim", "Bongos.sfz", 14), drum("tamborim 2", "Tom 1", 12)
bells, repique = drum("agogo", "Agogo Bells"), drum("repique", "Tom 1", 14)
whistle = song.track("whistle", Sfz("Ball Whistle", tuned=False))
cavaco = song.track("cavaco", Sfz("Ukulele", fingers=3), **LEAN)
HIT = {"X": 114, "x": 92, "o": 68, "g": 44}


def play(track, beat, text, key="C4", gain=0):
    for i, mark in enumerate(text.replace(" ", "")):
        if mark in HIT:
            track.note(beat + i / 4, key, 0.25, min(127, HIT[mark] + gain))


CUTS = ("..x..... ..x..ox.", "..x..ox. ..o..ox.", "..x..... x.x...x.", "..o.x.x. ..x.xxXX")
GRIPS = ["C4 E4 A4", "C4 E4 A4", "D4 F4 A4", "D4 F4 B4"]
for bar in range(8):
    beat = bar * 4
    for half in (0, 2):
        second.note(beat + half, "D4", 0.22, 84)  # stopped with the hand
        big.note(beat + half + 1, "D4", 0.9, 116)
        body.note(beat + half + 1, "C4", 0.8, 100)
    play(third, beat, CUTS[bar % 4], "D4")
    play(caixa, beat, "XggXggXg XggXgXgg" if bar % 4 < 3 else "XggXggXg ggXggXgX", gain=-8)
    play(ganza, beat, "XooxXooxXooxXoox", "C#4", -14)
    for who, less in ((tamborim, 0), (rim, -14)):
        play(who, beat, "x.x.x.xx .x.x.xx." if bar < 4 else "X.xX.xX. X.xX.xX.", "C#4", less)
    play(bells, beat, "x..x..x. ....x...", "C4", -12)
    play(bells, beat, "........ x.x.....", "C#4", -8)
    if bar >= 4:
        for i, mark in enumerate("x.xx.x.x.x.xx.x."):
            if mark == "x":
                cavaco.strum(beat + i / 4, GRIPS[bar % 4].split(), 0.18, 82, ms=7)
play(repique, 12, "X.xxx.xx x.x.X...", "E4")  # it calls, and all of them answer
whistle.note(16, "C4", 1.2, 96, shift=-240)  # the long one speaks late
```

- **Three surdos**: the first, low, on two; the second, a fifth over it, stopped, on one; the third cuts between them, another way in each of four bars.
- **A row that talks**: the repique calls in the last bar of each section, the tamborins turn their sentence for the chorus, a whistle gives the order.
- **The song**: a verse for one trombone over fewer drums, a chorus of brass, a sax with a flute that answers. Once the band stops and people sing over one surdo, and the repique brings everybody back.
- **Begin at once**: the published one "takes ages to start". A call, four bars, and the tune is given away.
- **Cuíca**: there is none here. A synth in its place, alone in front for fourteen seconds, was "strange noises, too experimental". Leave it out, or far to a side for a bar.
- **Mix**: all the drums to one bus, one row of `heard`, at 8; `genre="latin"`, -13. `short="TrumpetStac"` for brass in sixteenths.
