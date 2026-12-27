# How it works

```
clay.py, harmony.py ──► score.py ──► feel.py ──► a digit for each bar
 holes and laws          │
                         ▼
score.py ──► engine.py ──► mix.py ──► session.py ──► WAV, MP3, stems, MIDI, credits
 notes        takes        a master       │
              │  ▲                        ▼
    sfizz ◄───┤  └── audition.py       ear.py ──► findings and a picture
  Surge XT ◄──┘      octave, attack
```

| Module | Holds |
| --- | --- |
| `score.py` | `Song`, `Track`, `Note`: beats, pitches, feel, tempo map, and the MIDI they become |
| `lattice.py` | the solver: every way that a row of choices can go, the best, how many, a fair draw |
| `laws.py` | what a melody has to obey, each law said twice |
| `taste.py`, `data/taste.npz` | how likely each note and each chord is, in bits, learnt by `tools/learn` |
| `clay.py`, `harmony.py` | melodies, chords and voices with holes, and why there is none |
| `pianist.py`, `data/pianists.npz` | passages of real pianists, and the way from their chords to others |
| `guitarist.py`, `data/guitarists.npz` | what a left hand can hold on a neck and what it chooses, and the strokes of real right hands |
| `trio.py`, `data/trio.npz` | a walking bass, and when the left hand of a jazz pianist comes down |
| `breath.py` | what a player does to a flat line: strength, joins, lateness, vibrato |
| `page.py`, `data/reading.npz` | the score written back as text, and the name of the chords that sound in it |
| `eyes.py`, `data/cuts.npz` | where one picture of a film ends and another begins, and where a title comes in |
| `film.py` | the tempo that has the cuts fall on the beat, and the film with its music on |
| `midi.py` | a MIDI file from anywhere as a `Song`, and a `Song` as one file for a sequencer |
| `feel.py` | tension, distance, roughness, surprise: a digit for each bar |
| `square.py`, `data/people.npz` | where a score is unlike the songs of people |
| `rhythm.py`, `data/rhythms.npz` | when the notes of a tune begin, as people place them |
| `band.py` | what all the parts do at once: come in before the bar, go round, and stop |
| `chop.py` | some bars played and mixed as a record, and the instrument that plays it from any beat |
| `tones.py` | from a recording to what begins in each moment and which notes sound |
| `hear.py`, `data/hearing.npz` | the beat, the key, the chords, the tune and the form of a recording, as the solver finds them |
| `apart.py`, `weights.py` | a recording taken apart in drums, bass, voice and the rest, and the files of weights that it takes |
| `cast.py`, `data/cast.npz` | who plays in what is left, and whether somebody sings or raps |
| `notes.py`, `data/notes.npz` | every note of a recording, chords and all |
| `dictation.py` | those notes in the beats and the bars of `hear.py`, as a `Song` |
| `loops.py`, `data/strokes.npz` | the bars that a beat goes round in a recording, with its kick, its snare, its hats and its swing |
| `hum.py`, `data/humming.npz` | the notes, the rhythm and the bars that a voice alone meant |
| `sketch.py`, `data/arrangement.py` | the song file that `levare hum --song` writes |
| `balance.py` | how much each part is heard among the others, and the faders that make it so |
| `tape.py` | audio that waits on the disk and is worked on by blocks |
| `aside.py` | processes that do one thing each and give all their memory back |
| `drums.py` | the kits by the name of each piece |
| `drummer.py` | the human performance that comes nearest to a pattern, and what its hands do there |
| `sfz.py` | what an SFZ can play and what it answers to: keys, keyswitches, controls |
| `touch.py` | what an instrument lacks for a stronger note to be louder, and the instrument made with it |
| `held.py` | recordings with no end: where each one can go round, and the instrument made of them |
| `engine.py` | names to instruments, and tracks to takes: which player, in parallel, and the cache |
| `surge.py` | the process that hosts the Surge XT plugin |
| `wheel.py` | how far the pitch wheel of each instrument goes, so that a bend is as many semitones as written |
| `still.py` | an hour of the day that is always that of the score, so that a synth repeats itself |
| `audition.py` | what an instrument does when it plays alone |
| `atlas.py`, `data/atlas.npz` | how each instrument sounds, in ten digits, and the search by them |
| `dsp.py` | the arithmetic under the desk, by blocks: filters, convolution, oversampling, peaks, spectra |
| `loudness.py` | LUFS, as BS.1770 and EBU R 128 define it |
| `fx.py`, `dynamics.py` | the effects, all functions of `(audio, song)` |
| `mix.py` | channels, sends, buses, ducks, scenes and the master |
| `aim.py`, `genres.py` | what a master goes towards and is measured against: a genre, or a file |
| `files.py` | any audio file, as samples and as a meter reads it |
| `ear.py` | the measurements and the checks on the score |
| `picture.py`, `sheet.py` | the picture, and the sheet it is drawn on |
| `rounds.py` | a piece that goes round for ever, and where one turn is sewn to the next |
| `cues.py` | short pieces that share a song: each waits for the one before, and is cut where nothing is left of it |
| `session.py` | `produce`: all of it, in order |
| `sounds.py`, `install.py`, `data/` | the pinned downloads, and `levare setup` |

## Decisions

**The model writes, the code plays.** Form, rhythm, colour and what a tune has to do belong to the agent. Pitch, time, loudness and every check are arithmetic, so they are code: the same score gives the same piece.

**A melody is solved, not guessed.** A language model picks notes one by one and cannot take one back, so it breaks in bar 6 what it promised in bar 2. Here the model says what it wants, and `lattice.py` goes over every line there is: 2^80 of them for eight bars, in a third of a second, because what a note costs depends on the two before it and on a small memory. The same sum read in three ways gives the best line, the exact number of lines, and a fair draw among them. Taste is a cost in bits and a law is an infinite one, so nothing has to be tuned against anything.

**A law is said twice.** `bind` writes it in the tables of the solver, and `kept` reads a finished line, note by note, with other code. Nothing leaves `mould` without the second. The tests compare the two over every line of a small problem. When no line obeys, laws are taken away one at a time until what is left is a set where each one is to blame.

**Bars that answer each other are not a chain.** A bar that is another one again (`Echo`) is folded over it: the pair pays together, which gives a bound that nothing can beat, and the best folds are finished exactly. A canon goes a stretch at a time, with several lines side by side. There the count is the most there can be, and `why()` says "at most".

**Taste is learnt, small, and measured on tunes it never saw.** A note costs 2.2 bits in folk, 2.4 in pop and 3.3 in jazz, where any note of the range would cost 5.2 and the last interval alone gives 3.4 to 3.7. A chord costs 1.9, 3.9 and 3.2 bits out of 8.2. It is a table of weights for what is true of a note, 28 KB, and not a network: it can be read, added to a solver, and it holds no tune.

**What makes a piece simple was counted, not guessed.** Nine pieces that agents had written were set against 8,589 songs of the Lakh MIDI Dataset in some sixty numbers. What everybody would blame was not it: they change who plays at least as often as people do, and spread their notes as wide. What sets them apart is that they are square. Nothing at all began before its bar in five of the nine. Their tunes said a note again one time in seventeen, and people do one in four. Half of their bars had the rhythm of the bar before, and of people's one in four. Two or three parts came in at once, where people bring one or two. `square.py` counts the twelve things that were left, in a score and in the songs with the same code, and keeps of these only 21 quantiles, with drums and without. One song of people in three has no sign, and one in three has one. That says what is rare, and not what is good. A song with three signs was written again to have two, with a new tune out of `rhythm` and `mould`, and a listener who compared them blind chose the first by far, and pointed at the second where the tune changed: 38 notes in place of 27, and twenty in a row without a breath in place of nine. So the signs are told as news, and the skill asks for a motif written by hand.

**A rhythm is a chain with its form given.** `rhythm.py` counts how long people wait until the next note, by the place in the bar, the wait before and the bars since the last breath: 1.95 bits a note in pop tunes it never saw, and 2.37 without looking at the place. A chain forgets, and would never bring a bar back. So the form is asked for, a letter for each bar; two hundred tunes are drawn with their bars back in their places, and one is taken by how likely it is to go from each bar to one that was known already. That choice leaves out the notes that lean over a bar line, since a known bar tends to begin on the one, so as many of them are asked for as people sing.

**Breath is a table of eleven numbers for each style, not a network.** How loud a player plays a note, against the ones around it, was fitted to 195,547 notes of the Weimar Jazz Database and 307,394 of POP909: decibels for an octave of height, for twice the length, for the first and the last of a phrase. On players it never saw it tells 14 % of what they do in jazz and 7 % in pop: the rest is the person, the day and the noise of the measure, and no score holds it. So the shape is theirs, widened until it can be heard. The ends of the phrases are found with 93 % of the real ones and 85 % right, and 83 % and 74 % when the line has no rests. `tools/learn/breath.py` fits it all again, through the same code that plays.

**A drummer is found, not modelled.** How hard a drummer hits was fitted too, by the place in the bar and what sounds around, and on drummers it never saw that tells 13 % for the kick, 7 % for the snare and 3 % for the hats: each one has a way of their own, and a mean of ten ways is nobody's. So `drums.play` looks for the bars of one person that are nearest to what is written, and keeps that person for the whole passage. It compares 500 performances in a tenth of a second.

**A hand is transported, not transposed.** To play somebody's passage over other chords, moving it all by the same interval breaks the voice leading, and moving each note to the nearest tone of the chord makes fingers cross and collide. `pianist.py` asks for the map from the old keys to the new ones that keeps their order, gives each finger the part of the chord it had when that is not far, and moves the hand the least: optimal transport in one dimension, solved exactly for each chord in a millisecond. Over its own chords a passage comes back as it was, 93 notes of each 100. The 360 passages were taken out of 8,110 of POP909, farthest first: each one is the least like all the ones before it. They take 157 KB.

**A tempo is solved for the film, and not looked for.** A cut wants to fall on the first beat of a bar, or on the third, or on any; it can be let go; and between two that land the tempo may bend, up to 3 %, which few people notice. Each of those has a price, and `film.py` finds the cheapest way through all the cuts at once for each tempo of a hundred, by dynamic programming: for each cut, every beat that it could be on, from every beat of the eight before it. A test compares it with trying them all. On 57 minutes of documentaries, cut by people who knew nothing of a beat, 97 % of the cuts land, 93 % on a whole beat and 57 % on the first of a bar, none further than a frame; the best steady tempo gets 57 % and 31 %. With cuts thrown at random, 86, 79 and 47 %. A title seldom comes with a cut, and it is what the music waits for: it is found as what stays still after something else, at the moment when its brightest dots are half there. In 197 minutes of documentaries that gives six.

The cuts are found by fifteen weights over pictures of 48 by 27 pixels: how far a frame is from those before it, near and far, against how much there is always moving. They were learnt from two episodes of a series whose shots people marked, and from their shots edited again as a trailer is, fast and through the black. On two episodes that it never saw it finds 91 % of the cuts, and 87 % of what it finds is one. A flash counts as a cut, since a hit goes there all the same.

**A page is written in the words of the score.** What `mould`, `accompany` or a drummer leave is notes, and an agent that cannot see them works blind. `levare see` prints them as `Track.line` and `Drums.steps` take them, so nothing new has to be learnt to read it, and a line can go back with a word changed. A test holds it to that. The chords over the page are heard by the chain of `levare hear`, learnt again from scores and not from sound: 68 pop songs and 48 basses of jazz whose chords people wrote down, the left hand of `comp` over those, and 180 tunes that a made-up band plays. The tune has signs of its own, or a sixth in it would turn G into Em7. One song in five was kept apart: there it names 89 % of the beats of pop and 75 % of those of a trio whose bass was played by a person, root and kind.

**A bass that walks looks ahead.** A melody follows from the two notes before it. A walking bass also knows how long its chord has been there and which one comes, so its taste has two tables more: what each note is over its own chord, by its place in it, and what the last three are over the root that they lead to. It was learnt from 38,000 notes of FiloBass, lines of double bass players that were checked by ear. On tunes that it never saw a note costs 2.7 bits, where any note would cost 4.8, the interval alone gives 3.9, and the tables of a melody 2.9. It is one more style of `mould`, so every law and hole goes with it.

**A left hand is a rhythm and a grip.** The rhythm cannot be computed: when a pianist comments on a solo is theirs. So `comp` takes it from 1,294 recordings of trios, 4,332 passages of eight bars with a solo over them, 360 of them kept, farthest first. The keys can: each chord has some tens of ways to be held without its root, and `trio.py` finds the row of them that moves the hand least, exactly. What falls half a beat before a chord belongs to it, as there: the last half of the bar is where those hands come down most.

**A guitar is two hands, and only one can be copied.** What the right hand does, which strings, when and how hard, is a person's: `guitarist.py` keeps it whole from the 180 accompaniments of GuitarSet, where each string had a pickup of its own. What the left hand does depends on the chords, so it is worked out. All the grips of a chord are listed, up to the 14th fret, and those that ask for more than four fingers or more than three frets are left out: of 18,797 strokes that people played, 98.8 % are inside that rule. Among the ones left, people choose by habit, and habit was fitted as a choice among many: what each grip lacks of the chord, what it has in the bass, how wide it is, how far the hand goes and which strings stay. For a player who was left out of the fit, the first of 233 grips is the one that was held 65 % of the times, and it is among the first five 89 %. Without knowing which strings will be struck, 23 % and 59 % out of 684. The row of grips for a whole passage is the best one of all, by the same solver as everything else. A stroke that comes before its chord belongs to it, as there, and a note beside the grip stays beside it, in tune. Those six people had the root under the rest in six chords of ten. A guitar alone is asked for more: its thumb may go to another of the three low strings, and eight of ten begin with it. `tools/learn/guitarists.py` does it all again.

**A swell is on the desk, not in the notes.** A note that is already sounding cannot be struck harder, and most free samples have no control for it. `fx.swell` turns the level, and the highs a little more: 1.1 times in strings and 1.3 in brass, which is what the samples do from their soft layers to their loud ones.

**Hearing is composing backwards.** To write a tune the solver adds up what each note costs after the ones before it. To hear one it does the same, and the cost of a note is how little it is there. So the tempo, the chords and the melody of a recording come out of the same `lattice.py`, each as the one best path, and what people usually play, `taste.py`, helps to hear a chord through the noise. First the spectrum is explained as a sum of notes, each with its overtones and none below zero: what is left over is nobody's note.

**The voice goes out first.** Somebody who sings is louder than all the tunes under them. On 24 recordings of the bench with a singer laid 3 dB over the band, the ear fell from 52 % of the tune to 34 %. A light network that only takes the voice out gave 38, for what it leaves of a rapper is still the loudest thing there. Hybrid Transformer Demucs gives 47, and names the key better than with nobody singing, since it hears it without the drums as well. Its sums are written in `apart.py` with numpy, 84 dB from what PyTorch answers: PyTorch weighs 800 MB, more than four times numpy, scipy and all of Levare, to do here some products of matrices. They go in blocks that fit near the processor, and what evens the numbers of a layer is folded into the sum before it.

**Who plays is asked of what is left.** A network that was taught two million sounds of every kind hears them as 960 numbers, and as the names that it would give itself. Two layers over that, learnt here, tell thirty-one instruments. The first lesson was 20,000 pieces that people had listened to, and with that alone everything in company was a guitar or a piano: of 53 pieces of ours with an organ it found none, of 38 with a sax four, and the harp was not even among its names. People had said of each piece one thing or two, and never who else was there. So `tools/learn/company.py` makes the other lesson: 9,712 stretches of real arrangements of the Lakh collection, two to six parts played by a General MIDI bank and by Levare's own libraries, where nobody has to be asked who plays. Both lessons are chosen for what is in them, so what comes out leans too far to yes, and the chance goes half of the way back to how often each one plays in the songs of that collection. It is asked once for each bar and only of the rest, with no voice, no drums and no bass, and says a name from 30 % up. On 160 recordings with a voice laid over them and taken out again, none of them seen in school, nine in ten of the names were right, and it said 45 of a hundred that it could, 38 before. A piece is always heard ten seconds full: half a window of silence at the end of a song used to change what it made of the other half. A sax that plays four soft notes in a song is found in its bars.

Whoever takes a voice out may take a flute for one: in a piece of Levare's own the wind that carries the tune was gone from it. So the voice is asked who it is as well. In seventeen recordings where somebody sings, a voice was at worst 1 behind the likeliest instrument, as a logit, and in three where nobody does, 2.2 to 5.3 behind: from 1.5 on, it goes back to the band.

**A recording is taken down, not guessed.** `hear` says chords and a tune, which is what somebody hums on the way home; whoever wants to know what the guitar did needs its notes. Basic Pitch, of Spotify, tells them with six small layers, 16,702 numbers in 60 KB, so they are in the repository and `notes.py` does the sums: 0.998 of what its authors get, in 6 s for two and a half minutes. The network says well what sounds and badly what was played. An octave that rings over a bass and a string that goes on under another look like new notes, and with the threshold of its authors 97 % of the notes of twenty stems were there with four of ten that nobody had played. So each place where one may begin is looked at again: how much louder that pitch gets there, what sounded before, and what sounds an octave, a twelfth and two octaves under it. Twenty-four cells weigh that, taught by `tools/learn/notes.py` with 195 passages that Levare's own instruments play and 72 recordings of the six guitarists of GuitarSet. On the same twenty stems, that were not in the lesson, 95 % of what it writes was played and 95 % of what was played is written, 2 thousandths of a second from its place. Those stems are dry and clean. Of instruments kept apart from the lesson it gets 88 % alone and 71 with two or three together, and of two of the guitarists, 90 in solos and 73 in strummed chords, where half of the strings double another one. In the masters of the three examples, once taken apart, `evals/heard_is_written.py` counts 73 % of the bass and 60 of the rest.

The notes go to the nearest quarter of a beat, and what is left over is kept as the `shift` of each, so a page reads like one and still knows how far back it was played. Thirds are written only if they are many: one alone is a hand that was late.

**A loop is heard by what comes back.** Whoever raps over a beat hides it, but never twice in the same place. So each sixteenth of the loop is the middle one of all the times that it goes round, and the voice is gone without anybody taking it out. Who is struck there is a logit on how much ten bands rise and how loud they are, taught by `tools/learn/beats.py` with 200 loops made for it, of any kit, bass and balance, pressed hard, and one in five with no kit at all: of the ones it never heard it finds 83 % of the kicks, 65 % of the snares and 98 % of the hats, and is right in 78, 67 and 89 % of what it says. In the finished mixes of ten other pieces, 82, 53 and 78 %, right in 69, 64 and 91 %: a kick is taken for a bass that begins with it, and a rim under the hats is not heard. The same signs were tried twice to choose between the ways to count a recording. As they are they mended the beats and broke the tunes, from 77 % to 64; against where the drums of 2,935 other songs fall in the bar, they changed nothing in the tunes and lost one piece in eight elsewhere. Both were thrown away.

**The ear went to school.** What a beat, a downbeat, a chord or a tune looks like is not written by hand. Levare's own band plays pop songs of POP909, folk tunes of the Nottingham collection and solos of the Weimar Jazz Database, some of them as house, with other instruments, drummers, keys and balances each time, so the answer is known to the note, and `tools/learn/hearing.py` finds the weights that make the right answers likely: a conditional logit, along the whole chain where there is one. The problem has one best answer, takes seven minutes for 464 recordings, and leaves 3 KB.

A pulse can be counted in six ways, each with seven places for the bar, and since the choice is a logit it comes with its chance. On 67 recordings that it never heard, the chance of what it chose is 84 % on average and it is right in 84 %: under 60 % it is right in 4 of 9, from 60 to 90 % in 17 of 21, over that in 35 of 37. So `levare hear` prints the ways that have more than 5 %, with the options that choose them: the right one is among them in 87 %. In a swing the second half of a beat is not in the middle, and it is found before anything is counted. Told where a bar begins and the tempo, it goes from 83 to 93 % of the beats and from 78 to 92 % of the bars.

Two things are known before any weight. Who plays to a click does not slip: when three quarters of the beats are where a machine would have them, a stretch that is as regular and half a beat off, as the tracker leaves in an introduction that is all syncopation, goes back to the click. And most pieces begin on the one, so a bar that begins with the first sound has something in its favour, half of what it would deserve if all of them did: in pieces that begin elsewhere it costs nothing that can be measured, and in those 67 it goes from 78 to 84 %.

**Nobody sings what they mean.** A voice is a third of a semitone off from one note to the next, slides, goes flat, rushes, and still everybody knows the tune. So `hum.py` does not round anything. It says what each choice costs, how far the voice was from it and how seldom people write it, and finds the cheapest row of choices: the pitch at each moment, as in YIN, then where notes begin and end, then the semitones that were meant in each of the 24 keys while the voice drifts, then the sixteenths at a tempo that drifts too. What people write is counted in 2,500 tunes, 6 KB, by `tools/learn/humming.py`, which also learns to weigh the signs of a key and of a bar line, as the ear does.

Two people wrote down the 40 voices of vocadito, and they agree in 74 % of the notes. Levare agrees with them in 74 %. Of six tunes that everybody knows, sung there by who they may be, 63 % of the notes are right if the voice is rounded to the nearest semitone and 81 % as meant. On 195 phrases that it never saw, sung by a machine that errs like a person, it goes from 75 to 94 % of the notes, and finds the rhythm of 90 %, the tempo in 73 %, the key in 72 % (90 % if A minor counts for C major), the bars in 38 % and the right bars among the four that it offers in 65 %. A bar line is not in the voice: somebody who counts along has to say it, so the command says its doubt first.

**Each player is a process of its own.** sfizz and Surge XT are called as programs, with a MIDI file in and a WAV out. A plugin that crashes loses its take and nothing else.

**The same score is the same sound, to the bit.** sfizz repeats itself. Surge XT draws its chances from the hour of the day, so a pad came out as another one each time, some tenths of a decibel up or down, and nobody could say what a change had changed. Now the hour that it is told is a number made of its own score: `still.py` stands in front of the clock of the system for that process alone. Two parts that play almost the same get two hours, or they would sound as one.

**The code is MIT, so nothing GPL is imported.** The effects are written here with numpy and scipy, from published formulas. Surge XT needs a plugin host, `pedalboard`, which is GPL-3: it is an optional extra, only `surge.py` loads it, and only when run as a separate program. A test fails if any module imports it.

**Instruments are measured, not trusted.** The first time one plays, `audition` hears it at four pitches and three strengths, and keeps its octave, its attack and how long each key sounds in `catalogue.json`. The engine shifts the notes by both. A kit is `tuned=False`, because its keys are pieces and not notes.

**A strength is a loudness.** All that was learnt here from people, a phrase, a comping hand, a guitarist, says how hard each note is, and counts on a law: twice as hard is 12 dB. A sampler does that by itself, and so do most libraries. Others bring each of their layers up to the same height, and a crescendo falls off a cliff where one layer ends and the next begins. So `audition` plays four keys on both sides of each edge, `touch.py` works out what is lacking at each strength, and writes the instrument again with a curve that the sampler reads for each note by itself. It is done only if what three keys lack is what the fourth lacks too: a timpani whose layers change from key to key is left as it was, and so are a piano, 2 dB from the law, and an organ, that does not answer to the hand. In a kit each piece is an instrument, so it has a curve of its own, measured the first time that it is struck. The strength still chooses the layer, so the colour is the one that was recorded.

**What is asked of an instrument is checked in the sound.** For twenty versions `Surge(set=...)` changed nothing: the patch lands while the plugin runs, a moment after it is loaded, and brought back its own settings over what had been set. Nothing failed, because a wrong name was an error and a right one was silence. Bends had the same fault in another place. The wheel goes as far as whoever made the instrument liked, two semitones in most, five in the saxophone, twelve in some guitars, and Levare took all of them for two: a semitone was two and a half on the saxophone and six on a guitar. Now settings go in after the patch has landed, `wheel.py` writes the reach that the bends of a track need into the instrument, and two evaluations measure what comes out.

**A longer room is made, not stretched.** `space(decay=3)` cannot slow a recording down, or every colour in it would fall, nor loop its tail. The first 80 thousandths stay as recorded, which is what tells one place from another, and the tail is noise, drawn band by band with the level, the fall and the width that the recording has there, and each fall made slower. It is what a tail is by then: too many echoes to be told apart.

**A recording ends, a note does not.** Few of the free recordings of an orchestra have a loop: a horn stops at 4.5 seconds, whoever still holds the key. When a part asks for more, `held.py` gives each sample a way round. It takes the calm stretch between the attack and the end, and looks in it for two places where the last quarter of a second is the same wave, vibrato included. One melts into the other, by a law that depends on how alike they are, and what the note lost on the way is given back on the way. In the twelve instruments of `evals/held_notes.py` all 285 samples go round, and at the join the sound moves no more than it does by itself in one instant of a hundred. A note that dies away gets no loop. A part whose notes all fit in their recordings plays the original files.

**An instrument is chosen by its sound.** A name like `Slewing Glass` tells a model little, and it cannot try three thousand of them. `tools/learn/atlas.py` plays them all, two notes at two strengths, and keeps ten measurements of each as a place among the rest, which is what a word like *dark* means. It takes six minutes once, and 78 KB for everybody.

**A balance is a fixed point.** To turn one part up covers the others, so an agent that moves faders by hand goes round in circles. In `balance.py` each part stirs the bands of the ear, 38 of them, and its share is the loudness that it adds to the rest, over the loudness of all: loudness grows with the energy to the power of 0.3, as in the models of partial loudness of Moore and Glasberg. That share grows with the fader of the part, falls with those of the others, and does not change when all move together. So asking every part at once for what it lacks is a step by a matrix whose rows are positive and add up to one, an average, and averages settle: the same reason why telephones that share a cell can agree on their power without anybody in charge. It takes 0.1 s, gives back within 0.4 dB the faders of a piece that were moved at random by up to 8 dB, and when the wishes are too much for the place, it leaves everybody the same amount short and says how much. How loud a section is as a whole stays free, so it comes from how many play and from `scenes`.

The loudness of all is not that of the instant alone. Between two strokes of a drum there is only a bass, and a sound 24 dB under the band had there the share of a lead: two agents that made beats asked for a snare at 8 and a loop at 5 and had to throw the digits away. So each instant is measured against what stays in the ear too, which comes in 0.1 s and goes in 0.75, the long-term loudness of the model of Moore, Glasberg and Schlittenlacher for sounds that change. It keeps the fixed point: what stays grows with every part, and all of it together with all of them. In a dense techno no fader moves by 2 dB, and in a beat the loop comes up by as much as 13. On the three examples the faders that come out of digits went from 1.9 to 1.4 dB of those that were set by hand.

A fader has one place for the whole piece and 3 dB of its own in each section, so it stands between what each of them asks. It counts each one by how loud the part is played there: the toms of a fill came out two digits over their wish for the sake of four soft strokes in a bridge. In twelve pieces what is asked, weighed so, is missed by less in all of them.

An equalizer worked out by the same model was built and thrown away. Moving every part to where it is heard best sharpened each one where it was already strong, and the tune was followed less. Letting only the others give way to the lead moved it by 0.1 of 9, up or down, since the faders had done that work before.

**An arc is what comes out, and not what is turned.** An agent that writes "the snow at -13" means how loud it is heard, and 13 dB less on every fader is another thing when three play there and twenty in the battle: one blind agent spent three renders on it. With `arc` the desk adds up what the parts stir in each section, moves each one to its place before the reverbs, so that a tail is never cut, then measures the master and asks again for what the limiter held down. Eleven sections of a trailer, from 0 to -18, came out within 0.3 LU.

**A loop is sewn where nobody looks.** Cut from bar to bar it clicks, loses the reverb of its last chord, and cuts the note that a player strikes ten thousandths early. So `rounds.py` has the band play the first bars again after the end, some six seconds, under what still rings: notes, pedals, wheels, faders and filters where they were the first time. By then both turns are the same music with nothing left of what came before, and one becomes the other in a fiftieth of a second, where their waves are most alike in the last second of it. From there to half a second after the jump the samples of both ends are the same, so a player may jump a little early or late. One turn alone is the second one up to there and the rest of the first: its end goes on in its beginning because the band played it so.

**A cue is cut where nothing is left of it.** Eight short pieces for a game were eight sections of a song, and whoever made them cut each one at the bar and faded what still rang, because the next one was already there. So `cues.py` has the band wait 6 s after each section. Only the clock knows: beats and bars are the ones that were written, a note that ends with its section ends there, a curve and a fader stay where they were until the next one begins, and neither the balance nor the arc counts the silence. The desk plays it as one piece, so they have one sound and one master. Then each cue goes from its first beat to where it is 60 dB under its loudest, and the silence goes. In four versions of those eight, the tails went on for 0.6 to 4.9 s after the last note.

**A piece starts from zero.** A slow attack is played early, up to 0.15 s, to be there on the beat, and where the file begins that is cut: a step in the first sample, 9 dB under full scale in one piece. A fade would blunt a kick on the first beat. `settled` takes away the step alone, that is, its height, less and less for 5 thousandths of a second: what starts from silence is not touched, to the bit.

**A reference is a curve and a width, by thirds of an octave.** A genre is one slope; a file says much more, so `like` may go twice as far. `aim.py` hears it once: how loud the middle is in each band, and how far under it the sides are. The master moves the middle and the sides each with a filter of its own, so the width of the highs can change and the bass stays where it was: under 120 Hz nothing is widened, and a part with no sides gets none. What a codec cut away over 10 kHz is not taken for a wish. Over 42 pairs of finished recordings, from Chopin to electronic, the tone goes from 7.0 dB apart to 3.7 and the width from 5.3 to 2.3; between two of the same kind, to 1 or 2 dB. The rest is who plays, which no filter gives.

**Levels are loudness.** A channel at -8 is 8 LU under the reference while it plays, whatever its samples were recorded at. A return is as loud as what is sent to it. So the numbers in a desk mean the same in every piece.

**A take is kept by what made it**: the instrument, its settings, the date of its file and the MIDI. A silent take is an error and is never kept.

**Silence is free.** Most of a part is silence, and silence is exact zeros. Everything in `dsp.py` goes a block at a time and leaves a silent block as it was born: memory that is never written is never taken, and a take keeps its silences as holes in the file. An effect of your own is welcome to do the same, with `sounding` and `silence`.

**Nothing waits in memory.** A part lies on a `Tape`, a file without a name that the system keeps in the memory that nobody else wants. An effect reads a block of it, and what comes out is a `Flow`: the next effect takes the block from there, so a whole channel goes over its audio once and holds a quarter of a second of it. `wound` puts a flow back on a tape for who has to look at it twice, as a meter does before a fader. Nineteen parts of two minutes are played, mixed and mastered inside 300 MB, where they took 1,260, and every stem and every master is the same to the last bit. An array is still welcome in every effect, and gives an array back.

**Each part is mixed in a process of its own**, four at once. Six threads were as slow as one and burnt twice the processor: the sums are short, and between them all wait for the same lock. A process born from this one knows all that it knows at no cost, takes nothing with it when it ends, and hands its tape back by its open file. An effect that somebody wrote is run here, one part after another: its noise has to go on from where it was, and every process would begin with the same. More than four wait for the memory, and more than five players do too.

**The sounds are packed.** A WAV is kept as FLAC, checked against the original sample by sample, in half the disk: 7 GB in place of 15. It keeps its name, because the maps ask for it by that name and the sampler looks at what is inside, and it keeps its loop points, that go in a block of their own.

**No compiled code of ours, but for a clock.** `still.py` has twenty lines of C, because nothing else can stand between a plugin and the hour. And sfizz is patched as it is built, in `data/sfizz.patch`: it is made to play live, and holds ready what somebody may play next. Here all the notes are known, so it reads each sample as far as it is played and lets go of the ones that are over: a fifth of the memory, and the same bits. The rest stays as it is: the loops that matter already run in C, in numpy, scipy, libsndfile and the players. The filters written in C++ were three times faster and a whole piece only 8 % faster, which does not pay for a second engine that has to say the same as the first.

**Few things to trust.** Each library that is installed is one more to watch for faults, so what a few lines can do is done here: loudness, and the picture, which would bring nine libraries for one PNG.

**Pinned.** Every library, Surge XT, and the commits of sfizz and of what it is made of are fixed, and each download is checked against its SHA-256. An archive cannot write outside its folder.

## Checks

| Lane | What | When |
| --- | --- | --- |
| `uv run pytest` | the rules of the score, the arithmetic against the plain way to do it, the effects at each frequency, the desk, a whole piece with a stand-in player, the ear on faults made on purpose, the installer, the licence, the documents. No sounds needed, a few seconds | every commit, and in CI |
| `uv run mypy` and `uv run ruff check .` | types in strict mode, and the lint | every commit, and in CI |
| `levare run evals/from_nothing.py` | a small piece with both players: every note of the piano is heard back, and the master has no fault | in CI, after an install in an empty Ubuntu: when the installer or the engine changes, and every month |
| `uv run python evals/written_is_heard.py` | plays the reference piece and hears each note back: pitch and time | after a change to the engine, the audition or a library |
| `uv run python evals/stronger_is_louder.py` | notes at any strength in each sampler and each piece of the kits that the skill names: how far they are from what was written, and that none is mute | after a change to `touch.py` or to a library |
| `uv run python evals/held_notes.py` | twelve instruments hold a note for 20 seconds: whether it fades, and how much the sound moves where it goes round | after a change to `held.py` or to a library |
| `uv run python evals/same_twice.py` | 64 instruments of both players, three times each and five at once: the same sound to the bit | after a change to the engine, to `still.py` or to a player |
| `uv run python evals/heard_is_written.py` | plays the examples and listens to them as if they came from anybody | after a change to the hearing |
| `uv run python evals/rhythms_are_sung.py` | draws 192 rhythms in each style and counts what falls between beats and before the bar, as it was counted in people | after a change to `rhythm.py` |
| `uv run python evals/sung_is_written.py FOLDER` | 40 people who sing alone, against what two others wrote | after a change to `hum.py` |
| `uv run python evals/digits_make_a_mix.py` | mixes the examples flat, by hand and from digits: how much of the tune is followed in each | after a change to the balance or to the desk |
| `uv run python evals/sounds_like_it.py FOLDER` | masters each recording of a folder like three others: tone, width and loudness, before and after | after a change to `aim.py` or to the master |
| `uv run python evals/bends_land.py` | seven instruments whose wheels go from two semitones to twenty-four: a bend of so many is that many, and on its way down it is where it was written | after a change to `wheel.py`, to the engine or to a library |
| `uv run python evals/records_turn_true.py` | presses a record at its pace and four semitones faster: when it plays, each note is the one that was written, and nothing comes late | after a change to `chop.py`, or a new version of sfizz |
| `uv run python evals/settings_are_heard.py` | what is set on top of a patch changes its sound, and a glide takes its time | after a change to `surge.py`, or a new version of Surge |
| `uv run python evals/named_can_play.py` | every instrument the skill names exists, sounds and is in tune | after a change to `sounds.md` or a library |

## Where it breaks

- **sfizz is old on purpose.** The pinned commit is the last one before its loader was rewritten. Run both evals before moving it.
- **Surge has no way to load a patch from outside**, so `surge.py` writes the state a host would have saved. A new version of Surge may change that format: `named_can_play` will say so.
- **Two parts on one library can differ by its version.** The cache looks at the date of the SFZ and not at its samples.
- **The genre curves are slopes, not targets.** `match` moves the tone at most 3 dB towards them.
- **Only Linux on x86_64.** Surge XT and sfizz exist for macOS and Windows: `install.py` and the path of the plugin in `engine.py` are what is missing.

## The voice

The branch `voice` holds what was tried: ACE-Step 1.5 on the processor, with lyrics in Spanish checked by speech recognition. It worked, at about 3 minutes of work for each minute of song and take, and with 91 to 97 % of the words understood. It gives a finished mix and not a stem, so it cannot sing over a piece written here. That is the problem to solve before it comes back.

`voice` marks the last commit that had it, and `develop` removed it afterwards, so merging the branch brings nothing back. Take the files from it, and move them to where things are now:

```bash
git checkout voice -- src/levare/sing.py src/levare/data/models.lock \
  examples/llego_en_diez.py skills/levare/references/singing.md setup.sh
```
