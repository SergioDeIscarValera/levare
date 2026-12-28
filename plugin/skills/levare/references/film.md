# Music for a film

`levare spot clip.mp4 --picture shots.png` looks at it and prints:

```
clip.mp4, 0:30.0, 25 frames a second, 8 cuts and 1 title. It has sound of its own.
118.4 bpm, 4/4, 14.8 bars, and the tempo bends 1.1% at most. Beat 0 is at 0.24 s.

  n  second   bar  beat   much  what
  1    4.30     3  1         9  cut
  2    6.32     4  ~1.47     5  cut
  3   10.10     6  1         7  title
...
moves   2243 4212 1532 354
light   3689 8213 3635 366
sound   0000 4755 0000 000
or 96 bpm: 8 on a beat, 5 on the one
```

**Open the picture first**: what is seen after each cut and along the long shots, each with its second and its bar. It is how you know what the film is about, who is in it, where it turns. `much` is how much changes in a cut, 9 at the biggest. A beat with `~` is none: that cut was let go so that the others would land, and that is where it falls. A title is where it is half there.

Not every cut matters. Choose by what you see: a gesture, a blow or a look inside a shot is `--at 41.2`, and it will land; a cut that is nothing is `--without 5 8`. `--bpm 90 120` keeps the tempo where the genre lives, `--beats 3` counts in three. **Start by leaving out all but the three to six moments that count**: the fewer it has to serve, the more of them fall on the one. Then keep those options in the score:

```python
film = spot("clip.mp4", bpm=(90, 120), more=[41.2], without=[5, 8])
song = film.song("Title", "D minor")  # its tempo, and it ends with the film
hit = film.beats  # {1: 8.0, 3: 20.0, ...}: the beat of each cut, by its number
flash = film.beat(5.0)  # the beat of any second, whole or not
song.sections = [("snow", 0), ("fall", hit[4]), ("title", hit[9])]
...
produce(song, desk, "out", lead="lead", film=film)
```

`spot` is in `levare.film`. A cut keeps its number whichever you leave out, and those that you add go after the last one. What was let go can be hit where it is: `boom.note(film.beat(5.0), ...)`. `produce` leaves the film with the music on it, `NAME.mp4`. Its own sound stays, with the music 9 dB lower where it speaks; `spot(..., own=False)` leaves the music alone.

## What to do with it

- A form comes from the film: a section for each scene, and what changes is who plays. Lengths in bars are odd, and that is right: place sections on `hit[n]` and not by eight bars.
- **Hit three to six moments, not all.** The first picture, the turn, the title. Something has to stop or begin there, in every part at once. The rest of the cuts pass over a pulse that already goes with them.
- Before a big one, take away: half a bar of silence, or a riser that ends just there: `fx.rise`.
- A slow fade has no beat of its own. Let the music come in with it, held notes and no attack.
- Where `moves` is high and `light` low, less is more: low and short. Where nothing moves, long notes.
- How loud each scene is, all of it: `Desk(arc={"snow": -13, "chase": (-8, -5), "title": 0})`, in LU under the loudest. It comes out so in one render, however few play in the snow. Silence is an `arc` too: 15 to 20 under the peak.
- Where people speak, no tune in the octave of the voice, from C3 to C5, and few notes.
- The end is written: the last chord on the last title, and it rings until the picture goes. What still sounds then is faded with it.
- Drums and grooves follow the tempo as it bends. `song.ritard` and `song.sway` would move the cuts off their beats: leave them out.

`levare feel` says which cuts have nothing that begins with them. Ask for the seconds that do not feel right, not for bars.

## A trailer
Three acts and a title: nearly nothing, the story, everything at once, the name. Each one louder, faster and higher than the last; a beat or two of black and silence before the name; after it, one low blow and the tail. 85 to 110 bpm, in minor, one motif of three or four notes that grows. `arc` from -18 to 0, master at -13 with `genre="rock"`.

| It is called | Here it is |
| --- | --- |
| Braam | trombones, tuba and basses on a low fifth, with `Surge("patches_factory/Brass/Brassy")` through `fx.saturate(8, 0.6)` and `fx.high_cut(4500)` under them |
| Boom, impact | `Surge("patches_3rdparty/Psiome Send Sound/FX/Boom")` with `Sfz("Bass Drum 2", tuned=False)` and the timpani, on the same beat |
| Taiko | `Sfz("Tom 2.sfz", tuned=False)` on 62 and 64, `Tom 1.sfz`, lighter, on the same two, and `Bass Drum 2.sfz` on 62, in eighths with the accents of the brass. On 60 and 61 is the rim |
| Pulse, ostinato | `CelloEnsSpic` and `ViolaEnsSpic` in sixteenths, a synth an octave over them. Written out, with its drums: [battle](styles/battle.md) |
| Riser | `Surge("Noise Make")` held under an `fx.rise((from, to))`, `Surge("patches_3rdparty/Slowboat/FX/FM Riser")`, a roll of timpani, a crash that swells: they stop where the blow is |

`heard`: the tune 9, boom and big drums 7, pulse 4 to 5, braam 6 where it is alone and 3 under the brass, pads 2, riser 3.
