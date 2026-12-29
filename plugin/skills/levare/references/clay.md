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
| `Repeats(2)`, `InKey()` | no longer runs of a note; no stranger |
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

## From a recording
`levare hear FILE` reads any format that ffmpeg does. `levare hear ONE.mp3 TWO.mp3` hears several, one after another, and takes less than one by one. It takes the recording apart first, drums, bass, voice and the rest, and hears the chords and the tune without whoever sings. That is a quarter of a minute for each one of music, once: it is kept. A piece of yours takes a few seconds, while its `stems/` are beside it: hear it as often as you change it. It is heard in the bars of its own score; to know where somebody who has never seen it would count the one, hear a copy of the file in another folder.

```
2:01, 151.9 bpm, 4/4, E minor. Bar 1 begins at 0.00 s.
Taken apart to be heard. Somebody sings in bars 9-24: the rest is without them.

character, out of a hundred songs of all kinds, how many are less so
  most    urban 99, groovy 98, cold 98, lazy 98, lo-fi 98, silky 95, dirty 90 ...
  least   childlike 0, solemn 8, elegant 11, rude 12 ...
  others  hard 81, sad 74, hopeful 61, tender 44 ...
  moves   8.4 dB from its quiet moments to its loud ones, more than 69 of a hundred songs

        A 1   B 5   B 9
loud    6666  8788  8888 8888 ...
drums   0000  8788  8888 8888 ...
bass    0000  7777  7777 7777 ...
voice   0000  0000  8878 8878 ...
rest    6666  6666  5555 5555 ...

B, bars 9 to 24, 0 LU
  like    urban 99, groovy 98, dirty 96, cold 95, smoky 90
  plays   guitar 91%, sax 78% in 12, 16, 20, 24
  chords  Em | Em | C | B7 | Em | G | Am | B7 ...
  tune    E5:1.5 G5:.5 F#5:1 E5:1 | ...
```

**Read `character` before any other number.** It is what the song is, and all the rest is only how it is made. Two pieces were made after a song with its tempo, its chords and its drums, and whoever asked for them said that they were good, and that they were jazz: "the original is dirty, rude, raw, it holds nothing back". Nobody had asked what it was like. Take the three or four words that say most, also those that it is *least*, and look for the two that do not usually go together, silk and dirt, sad and hopeful: that is where a song lives. `like` says the same of each section, by the ten seconds in its middle: a verse that is tired and a chorus that is hopeful are the way that it goes. Write them down as the person would say them, ask whether that is it, and let them decide what comes after: who plays, how hard, how near, how much is left out. The words are 64: `raw dirty gritty rude aggressive menacing smoky dusty polished clean silky luxurious sensual romantic nostalgic melancholic tired lonely intimate tender fragile sweet hopeful joyful playful epic triumphant hypnotic frantic lazy drunk cold warm mysterious sinister cinematic solemn childlike peaceful dreamy urban rural oriental jazzy elegant chaotic groovy danceable heavy delicate harsh shrill distorted lo-fi sad happy calm energetic soulful dark bright sparse dense scratched`. A piece of yours can be judged by these and by no other, so write down the nearest of them. They are told without whoever sings, and at one loudness for all, so that a master does not pass for a feeling. A network that compared recordings with sentences says them. Of eighteen things that somebody had said of two pieces, one rawer, or harsher, or more like jazz than the other, it agreed with the fourteen where its numbers were 15 apart or more, and with three of the other four: under 15 there is little to hear.

**Then `plays`, and ask which sound of all those names the song.** Two pieces were made after a song that somebody loves, chords, tempo and drums all in place, and both failed for one reason: it had a sax, a few soft notes in every second bar, and nobody had looked for it. What says whose song it is may be the quietest thing in it. Look where it plays and where it keeps quiet, against the digits of the others: it often answers when they stop.

It knows thirty-one, from the piano to the harp, the sitar and the steelpan. An electric guitar is a `guitar` as well, a flute may be a soft lead, and a harp that is picked is easily a guitar to it. From 30 % take it as true, nine times in ten. It names nearly half of those that play under a voice, so a silence proves nothing: when no name looks like the one, tell the person who you found and ask who is missing. They know that song by heart, and it is one question.

`levare see FILE 9 12` writes down what is played there, note by note and chord by chord, as [it does with a score](#seeing-it): the bass, the voice, and the rest, that is all the others in one line. It is how you know what a guitar or a piano does, and not only that there is one: a note that is held through the chords, a stab that comes off the beat, how wide a hand opens. Somebody who plays alone, a stem of yours, or a file of `apart`: `--whole`, and no voice or bass is looked for. `--to FILE.mid` leaves all of it as MIDI, to be read in no time again and [played by other instruments](api.md). Of what sounds alone, a piano, a bass, a sax, a guitar that picks, it gets nine notes in ten, and seven of a guitar that strums. In a whole mix, seven of the bass and six of the rest, more if few play: trust what comes back bar after bar, and doubt a note that is there once. What it misses is an octave inside a chord or a pad that comes in slowly, and a line for somebody who raps means nothing.

`levare apart FILE` writes the four parts as files, each with one channel, to look at one alone: `levare check NAME-parts/rest.flac --picture P.png`.

Where a beat goes round, each section says it too, in sixteenths, with whoever sings or raps over it left out:

```
  beat    comes back every 2 bars, its sixteenths swing 1.6
  kick    9... ...9 9... .... | ..9. .9.. 9... ....
  snare   .... 9... .... 9... | .... 9... .... 9...
  hats    9.6. 9.5. 9.6. 9.5. | 9.6. 9.5. 9.6. 9.5.
  low     8687 3078 9655 3410 | 9757 4367 9755 3543
  others  8787 9568 8756 9565 | 8867 9677 8654 9366
  bass    F#1  F#1  C#2  -    | G1   G1   G1   F#1
```

9 is the loudest stroke of its kind and each digit less 3 dB: `X` in `steps` from 8 up, `o` for 5 or 6. Trust the hats and where the big strokes fall. It hears eight kicks of ten and takes some notes of the bass for one; of the snares it misses half, the rims and the ghosts. A swing is told only when its strokes agree. The bass is the lowest note of each beat, and now and then its octave. In a score, `ref.loops`.

**`low` and `others` are the holes.** They say how much there is in each sixteenth, struck or held, under 130 Hz and over it, 2 dB a digit. Above, the bass shuts up under each snare and the record steps back after it. Run `levare hear` on your own MP3 and put its rows beside theirs: `7888 8997 7888 8986` where they have `8687 3078 9655 3410` is a carpet, however right its notes are, and `moves` says the same in one number.

The chords go as they are into `mould`, `progression` and `voices`, and the tune into `track.line`, `mould` and `fit`. In a score: `ref = hear("ref.mp3")`, from `levare.hear`; then `ref.bpm`, `ref.key.letter`, `ref.harmony(9, 16)`, `ref.melody(9, 16)`, `ref.sections`, `ref.rows["voice"]`, `ref.players["sax"]`, a chance for each bar.

When it doubts the beat it says how much, and what else it could be, each with the options that choose it: `--one 0.24` is a second where some bar begins, `--bpm 122` the tempo. All that follows hangs from the bars, so settle this first: the title, the person, or a cut that has to fall on bar 1, 9 or 17 tell you which. Without a doubt printed, trust it.

It is an ear and not a score. Of ten chords it gets eight; of ten notes of a tune, six, or five where somebody sings over it, and it may take a loud second voice for the tune. What it writes is which notes and not how they are played: the breath, the slides, how far back it sits. `--whole` hears it in seconds, without taking it apart: for a file that nobody sings in, a stem of yours or one of the four parts. Say so when you hand it over, and check what matters: play the chords back.

A melody that somebody wrote is theirs, and so are a riff and a bass line. Take the tempo, the shape, how busy it is, how often the chords change, what each hand does. Use the notes themselves only when they belong to the person or to everybody. And when a piece is made after another, `see` both: a bar of yours that says what a bar of theirs does has to change.

## Like a recording
"I want it to sound like this one", and they give you the file. If there is no file, the name of a style does in its place from step 2 on, in `check --like disco` and in `Master(like="disco")`: `levare style` lists them. What can be taken from it is its form and its sound; the notes are yours.

1. `levare hear REF` for its character first, then who plays, the tempo, the key, how often the chords change, who comes in when. Write down who plays and **who is silent** every eight bars, and believe the ear over what a page says of the recording: the author of one named no guitar and no piano, `hear` was 97 and 88 % sure of them, and the piece made without them came back. Name the one sound that people would know it by, and build the piece around yours. Each section says how many LU it is under the loudest: that is your `arc`.
2. **The base alone, first.** Write its drums, its hands and its bass, eight bars that go round, and nothing else. `levare check BASE --like REF` lays the grooves of the two one over the other, two bars in eighths, theirs over yours, a digit for how hard each stroke is: `low` up to 110 Hz, `skins` to 320, `middle` to 2000, `top` above. Move strokes until `groove alike` is over 0.6, then have the person hear it, beside the other. Before that, read `moves` even where it says ok: if it names who fills the holes and yours moves two thirds of theirs or less, take notes out of that part. A base of a jig went out with a harp on every eighth, 0.81 alike and 5.7 dB against 9.1, and came back as "heavy going"; with two notes in a bar and one strum every four, it was approved. A salsa with the tone, the levels and the character of its reference was thrown away whole for its rhythm, at 0.35; the base alone, written again by that grid, was approved at once, at 0.65. Look also at how far an eighth is from itself two bars later: under 1 dB theirs is a loop, and hands that make something up in each bar are not that music. With the piece whole, read `between strokes`: where yours falls much deeper, somebody behind theirs never stops, a strum, a shaker, an organ, and it is the first thing that a listener misses; where it falls much less, too many hold on. And read `shape`, the piece in tenths: whoever theirs keeps for the end, a brass, a kit, the highs, must not be at 7 in the second tenth of yours; and where theirs `changes` twice as much from a tenth to the next, yours will be called flat. Its last row, `sides`, is how wide each tenth is: a song whose `width` was ok on the whole, and 7 dB narrower than its model in its first tenth, lacked "stars, space".
3. Now the rest, a layer at a time, with parts that live where those of the recording do. `levare apart REF`, find in a part a stroke that sounds alone, and `levare find pluck --like REF-parts/rest.flac@12.5` has every pluck play that note and says who comes nearest: snares, basses, plucks. Then listen to the whole once more for what happens once or twice in it, a cymbal backwards, a tom that falls, a run of bells, and write them down with their bar: a piece with everything else was "nearly there" for lack of them.
4. In the desk, `master=Master(like="REF")`. The master goes to the tone of that file, to how wide it is at each height and to its loudness, 6 dB at most, and never louder than -13 unless you ask for it.
5. `levare run` then measures against it. `bands` says how far the two are on the whole, where two songs taken by chance are 7 dB apart, and names where most and who lives there: that is the arrangement and not the master, so change a part, its octave or its digit. `width` far: `pan`, `fx.width`, `fx.double`.
6. `levare check MINE --like REF` says too what theirs is most, what yours lacks and what yours has over, in words. Run it on the first version that is whole, and again when something of substance changes. Ask of each gap what makes it, and answer with hands before an equalizer: "less tender" is a hard touch, a busy hand, no silence; "less raw" is notes that hold on, a clean loop, a drum too far back; "too rural" is a guitar with its strings too bright. Its `moves` far under theirs: [holes](craft.md#arranging). Do not chase a word that a musician would not follow, and never make a piece worse to win a point.

**A piece for one instrument is its tone.** Before you look for another piano, give the one you have the tone of theirs: `fx=[fx.low_cut(60), fx.toned("REF")]` on the part took one from 0.86 alike to 0.94, and no other piano of six came as near. Then `Master(-14, like="REF", match=0)`: the tone is right already, and a master that looks for the highs of a dark piano finds hiss.

With `--picture P.png` it draws one spectrum over the other as well, of any two files. For a mix that is already made, `Master(like=...)` in [mixing.md](mixing.md), `Mastering a file`.

## From a voice
Somebody hums, sings or whistles a tune alone, into a telephone. `levare hum FILE` writes what they meant, not what came out:

```
0:22, 28 notes, 96 bpm, 4/4, C major, 8 bars. One of them begins at 0.40 s.
54% sure of the beat and the bars. Or else:
  37%  96 bpm, 4/4, a bar at 1.64 s: --bpm 96 --beats 4 --one 1.64

tune    C4:1 C4:1 G4:1 G4:1 | A4:1 A4:1 G4:2 | F4:1 F4:1 E4:1 E4:1 | D4:1 D4:1 C4:2 ...
chords  C | F C | F C | G7 C ...
```

- Trust the notes and doubt the bars: a voice alone does not say where they fall. Try each way that it offers and keep the one where the long notes and the ends of the phrases fall on a one. If two are left, ask whether they count it in three or in four: `--beats 3`. `--bpm`, `--one` and `--key "E minor"` settle the rest.
- `--song NAME.py` writes a song file too: the tune on a sax with a piano, then with a band, already mixed. It is a start and not the piece. Change the cast for what they asked for, write an opening and a middle, and give it a second idea that answers theirs.
- The tune is theirs: leave it as they sang it, and let them hear it before you change a note. A bar that comes out wrong is one word in `TUNE`. The chords are the plain ones: `progression("_ _ | _ _", key, melody=tune)` finds others.
- In a score: `tune = hum(Path("idea.m4a"))`, from `levare.hum`; then `tune.line`, `tune.chords`, `tune.bpm`, `tune.key.letter`.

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
