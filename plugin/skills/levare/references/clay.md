# Clay

Write what you know and leave holes. A solver looks at every melody there can be, keeps the ones that obey, and gives you one, as people would sing it. Each law is checked again on the finished line. Nothing is played: a melody takes under a second.

```python
from levare.clay import fit, mould, moved
from levare.harmony import progression, voices
from levare.laws import Canon, Echo, Height, Leaps, OnChord, Peak, Repeats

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

**You own** the rhythm, the form, the first idea and the laws. **It owns** the notes between them. Rhythm is half of a tune: write it with care, and repeat it.

## Holes
`_` any note, `*` one of the chord, `1 3 5 7` that one of the chord, `E` any E, `E4/G4` one of them, `^` higher than the last, `v` lower, `^^ vv` by a leap, `=` the same. Lengths, marks and rests as in `Track.line`.

`style`: `folk` sings, `pop` stays close, `jazz` wanders. `heat`: 0 is the likeliest line, and the dullest; 0.5 to 0.8 is a tune; over 1 is a surprise. `seed` for another one.

## Laws
| Law | Says |
| --- | --- |
| `Echo(bar, of, steps=0, bars=1, upside_down=, backwards=)` | that bar is the other one again, so many steps of the key higher. Same rhythm in both. This is what makes a tune: use it |
| `Peak(bar)` | the highest note sounds once, there |
| `Leaps(most=12, back=7)` | no wider jump, and after one over `back` a step the other way |
| `OnChord(1, 3)` | notes of the chord on those beats |
| `Repeats(2)`, `InKey()` | no longer runs of a note; no stranger |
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
- `voices(chords, ranges=("E2 C4", "C3 G4", "G3 D5", "C4 A5"), top="")`: a line for each voice from the bass up, that move as little as can be, with no parallels. For strings, choirs and brass.
- A walking bass: `mould("1 _ _ _ | 1 _ _ _", chords, key, "jazz", low="E1", high="A2", laws=[Leaps(9), Repeats(1), OnChord(1, 3)])`

## Feeling it
`levare feel song.py` reads the whole score in a second, without playing it: rows, clashes, notes out of range. `levare run` ends with the same rows, where `loud` and so `tension` come from the master and not from the desk:

```
        intro 1    theme 9              bridge 25
tension 3445 4454  5455 5555 4344 4445  6544 6565
away    0323 0033  0133 0233 0133 0232  3300 2232
```

A digit for each bar: `away` from home, `rough` in the ear, `new` in the lead, `high` in its range, `busy`, `loud`, and `tension`, all together. Look for the shape: a piece climbs, falls and climbs higher. A flat row is a flat piece. `new` at 0 for eight bars is a loop; over 6 for eight is a stranger. `rough` over 6 down low is mud.
