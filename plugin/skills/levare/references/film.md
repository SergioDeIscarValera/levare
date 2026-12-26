# Music for a film

`levare spot clip.mp4 --picture shots.png` looks at it and prints:

```
clip.mp4, 0:30.0, 25 frames a second, 9 cuts. It has sound of its own.
118.4 bpm, 4/4, 14.8 bars, and the tempo bends 1.1% at most. Beat 0 is at 0.24 s.

cut  second   bar  beat  much
  1    4.30     3  1     9
  2    6.32     4  1     5
...
moves   2243 4212 1532 354
light   3689 8213 3635 366
sound   0000 4755 0000 000
or 96 bpm: 8 on a beat, 5 on the one
```

**Open the picture first**: the shots, each with its bar. It is how you know what the film is about, who is in it, where it turns. `much` is how much changes in a cut, 9 at the biggest. A cut with `-` falls on no beat: it was let go so that the others would land.

Not every cut matters. Choose by what you see: a title that comes in without a cut is `--at 41.2`, and it will land; a cut that is nothing is `--without 5 8`. `--bpm 90 120` keeps the tempo where the genre lives, `--beats 3` counts in three. Run it again until the moments that count are on the one, and then keep those options in the score:

```python
film = spot("clip.mp4", bpm=(90, 120), more=[41.2], without=[5, 8])
song = film.song("Title", "D minor")  # its tempo, and it ends with the film
hit = film.beats  # {1: 8.0, 2: 12.0, ...}: the beat of each cut, by its number
song.sections = [("snow", 0), ("fall", hit[4]), ("title", hit[9])]
...
produce(song, desk, "out", lead="lead", film=film)
```

`spot` is in `levare.film`. A cut keeps its number whichever you leave out, and those that you add go after the last one. `produce` leaves the film with the music on it, `NAME.mp4`. Its own sound stays, with the music 9 dB lower where it speaks; `spot(..., own=False)` leaves the music alone.

## What to do with it

- A form comes from the film: a section for each scene, and what changes is who plays. Lengths in bars are odd, and that is right: place sections on `hit[n]` and not by eight bars.
- **Hit three to six moments, not all.** The first picture, the turn, the title. Something has to stop or begin there, in every part at once. The rest of the cuts pass over a pulse that already goes with them.
- Before a big one, take away: half a bar of silence, or a riser that ends just there. `levare find riser` has some.
- A slow fade has no beat of its own. Let the music come in with it, held notes and no attack.
- Where `moves` is high and `light` low, less is more: low and short. Where nothing moves, long notes.
- Where people speak, no tune in the octave of the voice, from C3 to C5, and few notes.
- The end is written: the last chord on the last title, and it rings until the picture goes. What still sounds then is faded with it.
- Drums and grooves follow the tempo as it bends. `song.ritard` and `song.sway` would move the cuts off their beats: leave them out.

`levare feel` says which cuts have nothing that begins with them. Ask for the seconds that do not feel right, not for bars.
