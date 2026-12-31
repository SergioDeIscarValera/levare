# Clay

Write what you know and leave holes. A solver looks at every melody there can be, keeps the ones that obey, and gives you one, as people would sing it. Each law is checked again on the finished line. Nothing is played: a melody takes under a second.

```python
from levare.clay import fit, mould, moved
from levare.harmony import progression, voices
from levare.laws import Canon, Echo, Height, Leaps, OnChord, Peak, Repeats
from levare.rhythm import rhythm

tune = mould(
    "E4:1.5 _:.5 _ _ | _:3 -:1 | _:1.5 _:.5 _ _ | _ *:2 B4 | _:1.5 _:.5 _ _ | _:3 -:1 | _ _ _ v | E4:4",
    chords="Em | C | D | B7 | Em | G | Am B7 | Em",
    key="E minor",
    style="folk",
    low="B3",
    high="G5",
    laws=[Echo(3, 1, steps=1), Echo(5, 1), Peak(6), Leaps(9), Repeats(2), OnChord(1)],
)
lead.line(at["theme"], tune)  # it is text, as any other line
print(tune.why())  # how many obey, how free each note was, a digit for each bar
```

In 3/4, `beats=3` in each of these functions; in 6/8, `beats=3` with eighths of `.5`. `upbeat=1` when it begins a beat before the bar.

**You own** the rhythm, the form, the first idea and the laws. **It owns** the notes between them.

## Rhythm
Rhythm is half of a tune. The one of the motif is best written by hand: short, with a long note and a rest, the same each time it comes. For what goes round it, or when no idea comes, `rhythm("abac abad", "pop", busy=4, seed=0)` gives you one with its holes, ready for `mould`, that places its notes as often between beats and before the bar as people do:

```
_:1.5 _:.5 _:.5 _:.5 _:.5 _:.5 | _:.5 _:1.5 _:.5 _:1 _:.5 | _:1.5 _:.5 _:.5 _:.5 _:.5 _:.5 | _:2.5 -:.5 _:.5 _:.5 | ...
```

A letter for each bar: the same letter is the same rhythm, so `Echo` can answer it. A space ends a phrase with a breath, and what comes after may begin before its bar. `-` is a silent bar. `busy` 0 to 9. Styles `pop`, `folk`, which has `beats=3` too, and `jazz`, with thirds of a beat. It knows how people place notes and not which tune is good. Print five seeds, keep the one that you remember and that breathes most, and then take notes out: it is text. A note may last over the bar line, `D5:1.5` on the last half beat, and that is what makes a tune lean forward.

## Holes
`_` any note, `*` one of the chord, `1 3 5 7` that one of the chord, `E` any E, `E4/G4` one of them, `^` higher than the last, `v` lower, `^^ vv` by a leap, `=` the same. Lengths, marks and rests as in `Track.line`.

`style`: `pop` sings, and says one note in four again; `folk` is a fiddle, that runs and seldom does; `jazz` wanders, and `walk` is a double bass. `heat`: 0 is the likeliest line, and the dullest; 0.5 to 0.8 is a tune; over 1 is a surprise. `seed` for another one.

## Laws
| Law | Says |
| --- | --- |
| `Echo(bar, of, steps=0, bars=1, upside_down=, backwards=)` | that bar is the other one again, so many steps of the key higher. Same rhythm in both. This is what makes a tune: use it |
| `Peak(bar)` | the highest note sounds once, there |
| `Leaps(most=12, back=7)` | no wider jump, and after one over `back` a step the other way |
| `OnChord(1, 3)` | notes of the chord on those beats |
| `Repeats(2)`, `InKey()`, `Arrives()` | no longer runs of a note; no stranger; a note of each chord where it comes in |
| `Resolves()` | what is not of the chord nor of the key is short, and goes on by a step to what is. For solos |
| `Against(line, crossing=, strict=)` | goes with another line: no clash, no parallels, its own side |
| `Canon(8, steps=0)` | goes with itself 8 beats later: `moved(tune, key, steps, later=8)` is the second voice, 7 steps for an octave |
| `Row()` | twelve notes, none twice |
| `Height("3586")`, `Tension("0252")` | pull each bar to a digit, 0 to 9: where it lies, how far from rest; `pull=3` to insist. The same digits that `why()` prints: read, change one, mould again |

When nothing obeys, the error names the fewest things that cannot live together. Drop one.

## Moulding what is there
- `tune.again(chords="...", key="...")`: another harmony, as few new notes as it needs. Also `text=`, `laws=`, `heat=`; `keep` is how hard it holds on.
- `fit(line, chords, key, low=, high=, laws=)`: the same for any line, also one that you wrote. `tune.bars(9, 16)` is a part of one, as text.
- `tune.others(5)`: five more for the same words. Read them, and take the one with a shape you can remember.
- `moved(tune, key, steps=2)`: in thirds. `steps=-7`: an octave down.

## Chords and voices
- `progression("Em | _ | A_ _7 | B7", key, style)`: `_` any chord, `A_` any on A, `_7` any seventh. `style="jazz"` finds its own two-five-ones.
- `progression("_ _ | _ _", key, style, melody=tune)`: new chords under a tune that you have. Print six seeds and choose.
- `voices(chords, ranges=("E2 C4", "C3 G4", "G3 D5", "C4 A5"), top="")`: a line for each voice from the bass up, that move as little as can be, with no parallels. `top="G4:4 | G4:4"` is a line for the highest one, and the others go under it: a note that never moves while the chords do. For strings, choirs and brass.
- A walking bass: `walk(chords, key)`, in [api.md](api.md). It is `mould` with `style="walk"`, for when you want holes in it: `mould("1 _ _ _ | _ _ 5 _", chords, key, "walk", low="E1", high="G3")`

## Seeing it
`levare see song.py 25 28`, or a bar, or the name of a section, and `--parts bass piano` for some of them. A MIDI file and a recording are read in the same way. It is what they play, whoever wrote it:

```
bars 25 to 28, solo two, F major, 152 bpm
sounds     F7 | Bb7 | F7 | F7
lead       -:.5 B4:.5 C5:.5 Db5:.5 C5:.5 A4:.5 G4 | F4:.5 D4:.5 Bb3:1.5 ...
           888776 | 6545 | 765677 | 75  +19 ms, swing 1.45
bass       G1 Gb1 F1 A1 | Bb1:.5 D2:.5 C2 Bb1 Gb1 | F1 A1 G1 Gb1 | ...
ride       x..X.xx..X.x | x..X.xx..X.x | ...
silent     toms
```

The digits are how hard each note or chord is played, 0 to 9. `sounds` is what the notes add up to and not what you asked for: a chord there that you did not write is a wrong note, or a better idea. To keep a line that was found and change two notes of it, copy it from here into `track.line`.

## Feeling it
`levare feel song.py` reads the whole score in a second, without playing it: rows, clashes, notes out of range. `levare run` ends with the same rows, where `loud` and so `tension` come from the master and not from the desk:

```
        intro 1    theme 9              bridge 25
tension 3445 4454  5455 5555 4344 4445  6544 6565
away    0323 0033  0133 0233 0133 0232  3300 2232
```

A digit for each bar: `away` from home, `rough` in the ear, `new` in the lead, `high` in its range, `busy`, `loud`, and `tension`, all together. Look for the shape: a piece climbs, falls and climbs higher. A flat row is a flat piece. `new` at 0 for eight bars is a loop; over 6 for eight is a stranger. `rough` over 6 down low is mud. `levare run` adds `clear`: how much of the tune an ear that does not know the piece can follow in the mix, 9 for all, `-` where there is none. Under 4 for some bars, look there at what plays at its height or strikes with it, and change it only if the lead has not its 9 in `heard` either: listeners have not found what this one finds. A chordal or a doubled lead reads low by itself.

Under the rows, `square` says where the piece is unlike the songs of people: twelve things counted in the score and in 8,589 of them. A sign is what nine of ten do not do. Two of three songs of theirs have none or one; what an agent writes at the first try has three or four.

```
square 3 of 12: what few songs of people do, no fault by itself. Most songs of theirs have none or one
  block   2.8 parts, people 1.2 to 2.4 parts: parts come and go all at the same time (8 of 12 at bar 49). one brings the next: ...
  again   6%, people 8% to 45%: the tunes hardly ever say a note twice (harmonica). people do, one time in four: ...
```

Rare is not bad: a chorale has no syncopation, and a lullaby stays on the beat. Use it to find where to look when a piece sounds stiff, and never to change a tune that works. One was written again to lose its signs, and the listener chose the first by far: it was simpler, and it breathed.
