# Craft, in numbers

(R) measured in published research; the rest is working convention: bend it for a reason, not by accident.

## Writing
- Phrases of 4 bars, sections of 8 to 16. One or two motifs in a piece; vary one thing at a time: rhythm, pitch, register, harmony or instrument.
- Generated music fails first on long-range repetition (R). Use `copy()` and shared strings, so that a return is exact and then ornamented.
- A melody moves mostly by step, turns back after a leap, and has one peak in each section.
- One or two chords a bar. Change the rate of harmony to change energy: slower is wider, faster pushes.
- Inner voices move as little as they can: `voiced()`.
- Tension comes from what is withheld: a bar without drums, a bass that stays on the fifth, a chord that waits for its root.
- Before the chorus: shorter fragments, faster harmony, away from the tonic. The chorus is louder than the verse (R).
- End on a cadence and let the last chord ring. Beats after it are part of the piece.

## Arranging
- Something changes every 8 bars; something small every 4. An element leaves just before a big entrance.
- One lead at a time. A second line plays in the holes of the first or moves with it in thirds and sixths.
- Below 150 Hz only kick and bass. Pads live over 200 Hz.
- Energy plan first, as `scenes` in dB: a quiet section sits 5 to 8 dB under the peak, a verse 1 to 3.
- Fills lead into sections; a crash marks the first beat of the next.

## Playing
- No random jitter: listeners rate it no better than the grid, often worse (R). Feel is steady: a snare 10 to 20 ms late is laid back, a part 5 to 10 ms late sits behind.
- Swing falls as tempo rises: about 3:1 in a slow jazz, 2:1 around 120 to 150, near 1:1 over 250 (R). `swing=2.0`; for hip hop sixteenths `grid=0.5, swing=1.15 to 1.35`.
- Ghost notes 25 to 45, body 70 to 95, accents 100 to 118. Hats alternate strong and weak.
- Chords in blocks on the one are an exercise, not a part. `accompany(piano, beat, CHORDS, busy=3, broken=8)` plays them as a pianist did, and `busy` and `broken` are what changes from verse to chorus.
- Strum in 10 to 30 ms, down on the beat and up off it. A last chord may take 60.
- For drums that must feel human, write the kick and the snare, which belong to the piece, and have them played: `drums.play(beat, 8, kick=..., snare=..., fill=True)`. `steps` is for machines: house, techno, trap.
- A line at one strength is a machine. `breathe(song, "lead")` gives it what players do, measured on 500,000 notes of theirs: more on the high notes, less on the last of a phrase, repeated notes let go, air between phrases (R). For every tune, and `style="jazz"` for a solo.
- Bowed and blown parts also need hairpins over what they hold: `fx.swell((beat, -6), (beat + 8, 3))`, and notes that touch (`~`).
- A soloist in jazz comes 25 ms late on the beat and in time off it, and swings less than the ride: 1.6 to 1 where the drums do 2 (R). `breathe(style="jazz")` and `swing=swinging(bpm)`.
- Slow, solo or romantic: `song.sway` for the phrases and `song.ritard` for the end. A band with drums keeps its tempo until the last bar.
- Bends into a note from a semitone below are what makes a guitar or a sax speak: `bend()`.

## Mixing: `level` is LU under the reference while the part plays (R for pop and rock)
| Part | Level | Notes |
| --- | --- | --- |
| Lead or voice | -3 to -5 | centre |
| Bass | -7 to -10 | mono, ducked 2 to 4 dB by the kick |
| Kick | -9 to -13 | mono |
| Snare | -9 to -14 | a little room |
| Hats, cymbals | -16 to -22 | off centre |
| Second leads | -8 to -11 | opposite sides |
| Pads, strings, organ | -12 to -16 | wide, low cut 200 |
| Rhythm guitars, keys | -12 to -15 | 0.4 to 0.7 to a side, in pairs |

- Low cut everything but kick and bass. Cut before you boost; boosts under 4 dB.
- Two or three spaces for the whole piece, not one for each part. Pre-delay 5 to 10 ms small, 25 to 60 large. Low cut the reverb at 200.
- Drum bus 2 to 3:1, attack 15 to 30 ms, 2 to 4 dB. Voice 3:1 fast.

## Mastering
| Genre | LUFS | genre= |
| --- | --- | --- |
| Classical, film | -18 to -16 | jazz |
| Jazz, folk, acoustic | -16 to -14 | jazz, folk |
| Pop, rock, latin | -13 to -10 | pop, rock |
| House, techno, trap | -10 to -8 | electronic, hiphop |

Streaming plays everything near -14, so louder only buys density. True peak at or under -1 dBTP (R). Keep peak to loudness over 8 dB.

## Starting points
| Genre | BPM | Bones |
| --- | --- | --- |
| Surf, rock and roll | 140 to 175 | twang lead, spring, snare doubled on the two |
| Rock | 90 to 140 | two distorted guitars wide, `rock` kit, bass with the kick |
| Funk, soul | 95 to 118 | human groove, sixteenth guitar, bass in the holes |
| Bossa, latin | 100 to 140 | nylon, sidestick, congas and shaker, bass on one and the and of two |
| Jazz ballad | 60 to 90 | piano or Rhodes, upright, soft drums (ghost notes, `sidestick`, `hat_pedal`), sax |
| Lo-fi, hip hop | 70 to 92 | Rhodes, laid-back snare, swing in sixteenths, `saturate` on the bus |
| House | 118 to 128 | four on the floor, off-beat hat, strong duck, `sweep` into the drop |
| Techno | 128 to 142 | few notes, long `sweep`s, `echo` |
| Film | free, `tempo` map | strings and brass, timpani, big hall, wide `scenes` |
