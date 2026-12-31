# Changelog

The format follows [Keep a Changelog](https://keepachangelog.com/) and the versions follow [SemVer](https://semver.org/).

## Unreleased

## 0.77.3 (2026-12-31)

- **With `--hold`, a stroke or two go up with the digit of their part.** In a section where a kick strikes once there is not enough of it to say how loud it is, and it stayed where it was while the others went up 4 dB.
- `hold:` tells apart who has another digit, another sound, and other effects or another place. An organ whose Leslie turns two bars sooner was told as another sound.
- The page of changes says which warnings are of the whole piece and not of the change.

## 0.77.2 (2026-12-31)

- **A drum that is doubled stays doubled.** `drums.layer("snare", "rock")` took the strokes that were written until then, and a fill that was written below it had one drum where the rest of the piece has two. What the kit plays later is now on both.
- `hold:` says in other words that a fader went up or down because a cut had moved the part.

## 0.77.1 (2026-12-31)

- **With `--hold`, who is told to step back further stays back.** In a piece that was also made shorter, a part that lost 1 dB or more to a deeper `Duck` was taken for one that a cut had left softer, and its fader gave it back: a second guitar came out 1.5 dB louder between the strokes of the snare.
- **`hold:` says who comes out of the desk louder or softer than they did, and how many do not**: `kick, snare, toms +4.0; organ -1.6 (-3.0 in solo); the other 4 as loud as they were`. An agent had to write a program that compared the stems to know it. What moved as much all along is no longer told again in each bar.
- The recipe for drums that hit harder leaves the tune as it was: only the loudest of who holds steps back.

## 0.77.0 (2026-12-31)

- **`drums:` says how far the snare and the kick stand over all the rest where they strike**, and with `--hold` how far they did before. `strokes` listens to the master and hardly moved when a snare went from 1 dB over the rest to 7, so an agent that was asked for more punch had it at the first render and went on for four more.
- **The page of changes has another recipe for drums that hit harder**: two digits up, and who holds steps back at each stroke and keeps its place between them. On the same rock it gives 6 dB more, and 4 without the step back.
- `give(..., joined=True)` is for a bow in place of a wind: each note lasts until the next one, but where there is a rest.
- `hold:` no longer names the bar before a section that changed, when only its last tenth of a second did.

## 0.76.1 (2026-12-31)

- **An `arc` may go on naming a section that `cut` took out.** The run stopped and asked for its name to be deleted.
- **With `--hold`, who takes the place of another is as loud as it was out of the master**, and not only before it. The tone of a master took 1.3 dB more from a horn than from the viola that came in its place, and the viola came out that much louder. Now they are 0.2 apart.
- `length:` says `fit(song, 60)` when the piece is over before its film, and nothing more when it ends with it.

## 0.76.0 (2026-12-31)

**What nobody asked to change stays closer to what it was.** Three pieces were changed once more by an agent with the skill alone, and none came out right at the first render: they took 2, 6 and 7. In two of them the notes that nobody had touched came out by other recordings, or with another strength, and the agent went after them. That is mended here, with a tempo for the third one.

- **`fit(song, 60)` ends a piece with its film**: after the cuts, by a tempo that nobody tells from the old one, with time for the last note to ring. If it would take more than a twentieth, it says how many bars to cut or to open. It is known before anything is played.
- **`hold:` knows where each bar was before a `cut` or a `widen`**: a section that lost its first bars was laid over them, and told as changed.
- **With `--hold`, a note that was there is the same recording as before**, whatever is taken out or written around it. A sampler goes round its recordings note by note, so one stroke less in the first bar gave another take to all the rest: nobody hears it, and whoever compared found no bar alike. In a jazz made twice as long, what is left of difference in the bass of the last minute is 38 dB under it, where it was as loud as the bass itself. Nothing has to be written in tracks apart.
- **`give(song, "horn", "viola", at["intro"], at["verse"])`** hands over what a part plays in some bars, as it was played, and leaves the rest of it alone. With `""`, nobody plays them.
- **Another digit in one section leaves the others to the sample.** Where a part rested, what still rang of it went up or down by a decibel.
- An ending that the length of the piece cuts is no longer a warning.

## 0.75.0 (2026-12-31)

**Seven more changes, asked in everyday words, made again by an agent with the skill alone.** Two came out right at the first render. What made the other five take two to five is mended here.

- **`hold:` names who changed**, from the stems of the piece that is held: `Bars that changed: 23 (+3.5 LU) by violin +2.5 LU; 55-56 (-2.6 LU) by bow -5.2 LU, bass out`. A part with another sound is told in every bar where it plays, though it is under the rest. Before, somebody had to compare the stems one by one.
- **With `--hold`, a section that goes up in the `arc` goes up, and no other moves.** When it was the loudest one already, all the others went down in its place and it stayed as it was.
- **A new section no longer moves a fader in the last beat of the one before it**, when that one is held.
- **`length:` says where the last note falls** in a piece that has a length in seconds, and at which bpm it would end with it. And an ending that is cut by that length says that it was so.
- **A bass that walks has a note of the chord where each chord comes in.** One in sixteen was a stranger to it.
- `breathe` and `bow` take `only=(from, to)`, in beats, for what is written later in a piece that breathes already.
- The page of changes has a bigger last blow, a sadder instrument, and what to look at after another key or another instrument.

## 0.74.0 (2026-12-31)

**A change comes out right the first time more often.** Three pieces were changed again by an agent with the skill alone, for what somebody asked in their own words. Two were right at the first render, where they had taken 3 and 4, in a third of the time and with a fifth fewer tokens, and what the third one had to mend by hand is mended here.

- **After a cut, who came out softer goes back by itself.** A compressor goes by the loudest note of a part, and with that note gone the part came out 1.5 dB lower. With `--hold`, in a piece made shorter or longer, it is put back, and the run says so.
- **`hold:` says plainly what became of the other bars**: `the other 45 of 54 sound as they did, at the other tempo`. At another tempo it no longer takes for a change that the same strokes in less time are louder.
- **`midi/` has each part over the bars and the tempo of the piece**, and not in seconds: it falls on the grid of any other program.
- The page of changes says that a silence before a chorus takes with it what was rising into it.
- **A section that comes in before the bar**: `harmony(..., pickup=0.5)`, and `brass` too. The line begins half a beat before and its chords stay where they are, so that who sings under the tune is no longer in the chord of the next half beat.

## 0.73.0 (2026-12-31)

**A snare that is a drum.** The one that the page of rock asked for is all from 1 to 4 kHz, with little body: in front of a band it is nearer to a clap than to a drum.

- **Four snares that go into any kit**: `Drums(song, "rock", {"snare": "aluminium"})`, or `maple`, `piccolo` and `deep`, each with its side stick, and the first with rimshots. They are of Frankensnare, by Karoryfer Samples, in the public domain, with its three microphones in one file and brought to the same moment: 30 MB, that `levare setup snares` brings. Beside those of seven published rocks, the aluminium one has their body and dies away as they do.
- **Some people who clap**: `{"clap": "people"}`, or `Sfz("People Clap.sfz", tuned=False)`. No two claps are the same.
- **The drummer goes with the band.** A person who plays with nobody runs ahead for a bar and lags in the next, and over guitars that do not, a stroke that all of them give sounded twice, above all in the fills. `drums.play` takes away what changes slower than a beat, and keeps where each hand falls and how it strays from one stroke to the next. In a rock, the strong strokes of drums and guitars that were more than 20 ms apart went from 27 to 6, of 274. A piece that has a drummer is not the same to the bit as before.

## 0.72.1 (2026-12-31)

- **`run` and `feel` broke in 0.72.0 on any piece whose lead goes through a filter**, as `fx.low_cut`: what looks for a guitar that holds still asked each effect for its name, and a filter has none.
- A rock on other chords than those of its page no longer sends its guitars under their lowest string.

## 0.72.0 (2026-12-31)

**A rock guitar has an amplifier of its own.** The one there was is of metal, and whoever wrote a rock had to turn it down by guess, into a speaker that a program had worked out and that let all the highs by.

- **`fx.crunch(gain, mid, bright, tight)`**: two valves one after the other and a real speaker. It takes whole chords, from a guitar that only breaks up, at 8, to a lead that sings, at 32. `heavy.guitars` goes through it with `g.channels(gain=24, amp=fx.crunch)`.
- **`fx.speaker(ribbon)`**: four of twelve inches behind a valve amplifier, as a dynamic and a ribbon microphone heard them, measured with 70 notes that were recorded straight and before it at once. It gives back what those microphones took down within 0.3 dB up to 3 kHz.
- **A guitar that holds as still as a key is told.** A run counts the long notes of a tune through an amplifier that nobody bends nor shakes, and says how to. `breathe(shakes=...)` now shakes a note that was bent into as well, once it is there.
- **A page of rock**, with a riff, a chorus and the band written out, and a published piece to lay one beside: `levare style rock`, `levare check --like rock`. In the published ones the riff is the tune and the guitars are in front, where ours had them at 3 of 9 under a lead that never stopped. It says what makes one hard and what merry: the thirds, the chords, and how high the lead sings.

**Every key is in tune.** The recordings of a library are made on different days, and some of them are a quarter of a semitone off: the short notes of a clarinet were 30 hundredths under its long ones in the same phrase, a xylophone was 16 high from end to end, the low reeds of an accordion 25 low. Now each recording of each instrument is brought to 4 hundredths of its note, as its loudness already was.

- 119 of the 307 instruments with a scale had a key that is put right by ten hundredths or more, and 94 are not touched at all: the good piano, the vibraphones and whatever was in tune already.
- It is learnt for the whole library, and for an instrument of your own the first time that it plays. A bell, or whatever has no clear note, is let be, and so is a track with `tuned=False`.
- `levare audition` says how far it was.

## 0.71.0 (2026-12-31)

**On a Mac without a container.** `levare setup` builds the sampler and brings the synth there as it does on Linux, for Apple's processors and for Intel's. With three cores of an Apple processor it went from nothing to a piece in a minute and a half. Every month a Mac with nothing on it does what the README says, plays the same scores twice to the bit, and passes all the tests.

## 0.70.1 (2026-12-31)

- The loops of long notes were kept for ever: 1.6 GB after two weeks of use, over the 3 that the setup says. Those of an instrument that nobody has played for a month go, and come back when somebody plays it.
- The takes that are kept leave three quarters of the free disk alone, where they took 3 GB of whatever there was.
- **A string that dies away is no held note.** `run` asked for the notes of a nylon guitar, of the rock guitars and of a few more to be played again, for they end in less than two seconds and were taken for a short recording of a horn.
- `levare setup first` says `begin` too, and the guide how much disk it takes.
- `levare find` puts what its digits are over them, and says which library is on its way already.
- `voiced` takes its reach and what it is near as `"A3"` too, as everything else.
- An ending that is cut short is told to strike its last chord louder, where letting it ring was not enough.

## 0.70.0 (2026-12-30)

**A first song long before all the sounds are here.** `levare setup` brought 8 GB before a note could be played. Now it says `begin` after the first 1.3 GB, with a drum kit, a bass, pianos, guitars, solo strings and all the synths, and the rest comes meanwhile, what is most used first.

- **What is not here yet is known by its name.** `levare find` and `levare show` know all the instruments from the start. A score that plays with some that lack says all of them at once, with the command that brings them: `levare sounds soloists`, before its turn, while `setup` goes on. A name says the same instrument on any computer, whatever is there, and is never taken for another.
- `levare setup first` stops there, for who wants to try it.
- **The whole of it is 8 GB, where it had grown to 12.** The orchestra and the instruments of the world came straight from their repositories, that GitHub packs on the spot and sends at a megabyte a second: 6.6 GB, fifty minutes. They are now in a release of Levare, the same recordings to the bit in 2.7 GB. Who has them already downloads nothing.
- A download that is cut, or that nobody answers, is asked for three times more and goes on from where it was. One slow server among twenty ended the whole of `levare setup`.

**Ten changes asked in plain words, ten done, and none at the first render.** Drums with more punch, half a solo, a minor third down for an accordion, twice as long, less bass for a car. These are the tools that lacked:

- **`levare.alter`**: `cut` takes bars out of a finished score, `widen` opens room for new ones and `transpose` takes it to another key. Each note goes with the hand that played it, where writing the form again gave another performance.
- **`stop(..., silence=True)`**: nothing at all is heard, neither the pedal nor the rooms nor the dust of a record. A stop cut the notes, and the rest rang on.
- **Under `--hold` a filter gives nothing back.** Bass taken out on the master made it find its tone and its gain again, and taken out of a part its fader lifted the rest of it. Now -4 dB under 100 Hz is that, and 0.1 dB in all the other bands.
- **Bars are laid side by side at another tempo and in another key.** After 92 to 96 bpm it said that no bar was as it was. Now it says that one changed and 53 sound alike, and that one was the silence that had been asked for.
- `hold` tells the parts that come out louder or softer of their own effects, because a cut took their loudest note; the bars where somebody new plays, however soft; and a bar that stops halfway as quieter, and not louder.
- `--hold out` finds the piece in `out/its-name`, and says which there are if there are several.
- A page of the skill for changes, [changes.md](plugin/skills/levare/references/changes.md), with what people say and the line that does it: it stands in for the two long ones.
- `levare see NAME.py verse chorus` takes several sections. A form that is laid out twice is refused.
- Parts that never sound at once sent the balance to infinity, and the render stopped with an error of numbers. It stops at what still can be counted, and the pieces that came out before come out the same.

## 0.69.0 (2026-12-30)

**A change asked in plain words, tried on three pieces.** A sadder player for the opening of a trailer and a bigger blow at its end, a saxophone that distracts in a café, a birthday cut to one minute without its whistle. All three came out, and these are the places where whoever made them had to work by hand:

- **`--hold out`** holds the piece that is in that folder while the new one goes to another, so that each try begins from what somebody likes and not from the last try.
- **A form may change under `--hold`**: sections that go, that come or that change places. Each one is held by its name, and the bars are compared with the ones that they were.
- **Who takes the place of another is as loud as it was**, for some bars only too, and each digit less is 2 dB less. A viola in the place of a horn came in 4 LU under it.
- **`Master(length=60)`**: the files last just that, in seconds. What still rings then goes in the last half second, and a form that is longer is told how many bpm would do.
- The run tells apart the bars that changed from those that sound alike and are another wave, because a sampler took another recording of the same notes.
- It says how much softer the MP3 is than the WAV, when the codec lifted its peaks over the ceiling: up to half a decibel, and nobody told it.
- In the skill: a supersaw melts short notes that come back on the same key; a tango can walk with a bow; and two rounds, no more, for a character that a style pulls its own way.

## 0.68.0 (2026-12-30)

**A change moves only what it changes.** A trailer was right but for two things: a cello in place of the horn of its opening, and a bigger blow at the end. With `heard` and `arc`, every fader comes from what the whole band sounds like, so those two moved all the others. Whoever made the change had to render the new parts apart and splice them over the first master.

- **`levare run SONG.py --hold`** keeps the mix of the last run: faders, arc, ducks, returns and master. In that trailer, of 36 bars, the 24 between the two changes come out as they were, 97 dB or more under the music, and most of them to the sample. Without it they were 30 dB under.
- **It says which bars changed and by how much**: `Bars 1-8 (-2.3 LU), 33-36 (+0.5 LU) changed, and 24 of 36 are as they were`. Whoever asked for a change can be told what else moved, and it is nothing.
- Another sound under the name of a part comes out as loud as the one that was there, and a part that is new finds its place among the rest.
- **`strokes` is said of every piece with a snare or claps**, and not only of those with a published one beside them. A rock song had its snare 4 dB over its guitars in the chorus, and no check told it: of 144 published pieces, seven have it so far back.
- `levare style` tells a style with no published piece as that, and not as a lost file, and the plan of a tango tells of a bar with two ways to walk. A piece with `genre="hiphop"` is no longer sent to compare itself with a boom bap.
- A run leaves `mix.json` beside the piece. With no `--hold` it sounds the same as before, bit for bit.

## 0.67.0 (2026-12-30)

**Less to read for the same piece.** Each run said all of it again, and pages were read that the piece had no use for. The sound is the same, bit for bit.

- **The second run says only what is new**: what warns, the rows of digits that moved, and the names of what is still right. For a piece of thirty parts it is a quarter of the text. `report.txt` has it all, and `levare run --whole` says it.
- **The page on clay is a third of what it was.** What a recording holds, how to make a piece like one and what somebody hums are now a page of their own, `recordings.md`, that nobody reads without a recording.
- **`twice`** warns of a line that was written over itself. `harmony` writes the tune in its first track, and whoever had already written it there got sixteenths in place of held trumpets for six versions, with no word of it.
- `levare find bass guitar` found only synths, and says now under which word the recorded ones are.
- `habits` says that a tempo is within 2 of those of other pieces, and not that it is the same.
- `levare check` no longer takes a copy that was put away for the score that changed.

## 0.66.0 (2026-12-30)

**The grand piano is clean, and takes a third of the disk.** The recordings of the Salamander carry the noise of their room. `Sfz("salamander")` is now the same piano as the Accurate-Salamander project restored it. A song that has it changes a little: `levare setup` brings it.

- **15 dB less noise between the partials** of a note, and 12 dB less rumble under 160 Hz. From 315 to 2500 Hz the tone is the same, within 0.2 dB.
- **More even.** From one key to the next it was 1.5 dB off, and is 0.6. A key spoke from 3 to 9 ms before or after its neighbours, and now all of them do within 1.
- 227 MB on the disk in place of 716. The noises of its hammers and its pedal are not in it.
- **A run says which of its libraries is older than this Levare**, with the order that brings the new one, and `levare sounds` lists it as `old`. Until now only `levare setup` knew.
- The `again` warning lets be what has eight strengths or more to a key: a hand that is never twice as hard already changes the recording.

## 0.65.0 (2026-12-30)

**A piano with its pedal sounds clean.** A piece for piano alone sounded dirty on two different pianos, and most of it was done here. What has no pedal sounds the same, bit for bit.

- **A key is one string.** Under the pedal the sampler added a voice for each blow, up to seven copies of a string that cancelled each other: a chord struck again went from 4 dB less to 7 dB more, by chance. Now the new blow takes the place of the last one, as a hammer does. One chord that came back varied by 3.8 dB, and varies by 0.7.
- **`song.hands("piano", "left", "right")`** joins the hands of a player in one track once each has breathed. Two tracks are two pianos on the same strings, and the skill used to teach just that. The run says so when it finds them.
- **`fx.agree()`** brings two microphones far apart to one place. Over a piano they take up to 12 dB from each other between 100 and 300 Hz as soon as something adds them, a phone or a `width` under 1.
- **A page for a piano alone**, counted in a dozen published pieces: a wheel of sixteenths that never stops, a slow tune on top of it, chords that share their notes, a tempo that breathes.
- The skill says that a page of style is a place to leave from and not a mould.
- **`Channel(heard=3, still=True)`** is for rain, a street or a crowd: as loud in all of the piece, whatever the band does. The `arc` and the balance moved it with everybody, 4 dB in one piece, and a hand had to undo it.
- `centre` says to which side to turn the `pan`, and by how many dB each part leans.
- `check --like` says which of the two has less in the lows or the highs.
- `levare show fx` says what `width`, the cuts and the shelves do.

## 0.64.0 (2026-12-30)

Two pieces by an agent with only the skill, each beside a published one with no names on them. **What sounded sounds the same.**

- **A page for eurobeat.** The half minute had no fault beside the published one. The whole drove from end to end with one short rest, and was approved once it fell three times and came back in layers.
- **A page for city pop.** The chords, the bass and the kit held up. The alto sax of its chorus did not: it pinched at 3 kHz, in one channel, and the tenor took its place.
- The skill says that the alto is for a section and not to lead alone.

## 0.63.2 (2026-12-30)

- `levare run song.py --parts` stopped with `no such channels` where a part that was left out ducks under another, or pushes it down.

## 0.63.1 (2026-12-30)

- Nothing works another way: comments in the code say what was learnt and nothing else.

## 0.63.0 (2026-12-29)

- **`levare run song.py --only chorus --parts kick snare bass`** plays some bars and some parts of a song and nothing else: the base alone, or the place where something changed, in a third of the time and with no second file to write. Curves, echoes, throws and faders stay on the beats where they were written.
- `levare audition` finds a synth by its name, as `levare show` does.
- The check `shrill` says which cut takes a whistle out: a wide one hardly touches it.
- The lowest note of the two electric basses is the one that they have.

## 0.62.0 (2026-12-29)

A boom bap by an agent with only the skill, beside a published instrumental of 2007, half a minute of each with no names on them, was found as good as it. What told them apart was a voice in the other.

- **A page for boom bap**: a record of your own, written, mixed and cut up with `chop`, under a break that goes round the same. It is the first page that writes one out.

And what that agent stumbled on:

- **What is lost inside a record of `chop` is said.** To the song it is one part, and a loop that nobody would hear gave no warning. Now `levare run` ends with who is heard at each cut, how loud each cut is, and a `warn` for whoever is lost.
- The pops of `vinyl` are no longer a `fail` of the wave: they are told as what they are.
- A master between -16 and -13 LUFS is no fault beside a louder piece: it is where people approved theirs.
- A tempo over 140 is said with its half: boom bap at 86 was read as 171, and nothing else.
- `levare show fx.scratch` says what a stroke is, and the pages, how `arc` hears a fill and what `old.end` is.

## 0.61.0 (2026-12-29)

A surf by an agent with only the skill, and no page of its own, beside a published one with no names on them: ours was preferred, for being livelier, and was taken for the published one.

- What it was made of is in the table of styles: drums that mark all the time as near the front as the lead, long notes picked in sixteenths, toms that answer the guitar.
- Drawbars for the small organ of a surf band.

And a samba of carnival, made the same way, was preferred as well. With the ukulele and the surf they are three blind tests in a row that the skill won alone.

- **A page for the carnival samba**: three surdos, caixa, tamborins, bells and a repique that calls, tuned and written out. With what that person did not like: a synth in the place of a cuíca.
- A short note that nobody recorded short is played by the long recording, where a brass with `short=` stopped the whole run.
- `levare find` knows the caixa, the tamborim, the repinique, the chocalho, the ganza and the apito.
- `levare zoom stems/*.flac --bars` finds the score where several pieces were made in one folder.
- `levare audition` says how a drum is tuned: with `bend`, and not with `transpose`.

## 0.60.0 (2026-12-29)

A second ukulele by an agent with only the skill, beside a published one with no names on them, was preferred to it. It is the first one made so that was.

- **A rhythm of its own is no fault.** The skill asked for `groove alike` over 0.6 of every base, and that ukulele is at 0.14 of the published one. Now it asks for it only when a piece has to pass for a recording, and `levare check` says so.
- The page of the ukulele has another tune than the example, more players to choose from, and says that `like="ukulele"` is brighter.
- `levare style ukulele` counts the two that people approved among those of its style.
- A note of a line that is written wrong is named, with its part and its beat. `voiced` takes `[]` or a pitch for the first chord.
- `levare audition` says of a woodblock that it may have no note, and not only that it is out of tune. What each key of the Cajon is.

## 0.59.0 (2026-12-29)

A ukulele by an agent with only the skill, beside a published one with no names on them, lost, for its loud claps. The page that it had read asked for them. Made again with no claps, a softer hand, wood and bongos from the first bar, it was approved whole.

- **A page for the ukulele, and that whole piece in the examples, `window_down.py`**: the hand itself is the snare, nearly nothing on one and three and a stroke that falls away on two and four.
- The page of music for a video no longer sends a ukulele to a bright mix with claps in front.
- `levare style ukulele` is the published piece that won, with bass, flutes and bongos. The one that was there is `ukulele-swing`. There are 28.
- `genre="ukulele"` is known: it is asked of the folk.
- Where a page and `levare style` say different things, the skill says which goes first.

## 0.58.0 (2026-12-29)

A tavern by an agent with only the skill, beside a published one with no names on them, was a tie: nobody could say which was which.

- `levare check --like` calls its two measures `character alike` and `groove alike`: both were `alike`, and only one of them is the one to follow.
- When there is no groove to compare it says why, eight bars of 6/8 are enough when the score is beside the file, and a piece in another metre than its model is told that it is no fault.
- The warning that too many ask to be in front says what does not help: a digit less for everybody is the same mix.
- `shapes(CHORDS, 3, fret=5)` leaves out the open strings, that ring where a chop has to stop.
- The page of the tavern no longer has the same hole and the same last round for everybody.

## 0.57.0 (2026-12-29)

A fourth disco by an agent with only the skill, beside a published one with no names on them, was found as good as it, and was known all the same: by now the habits of Levare give it away.

- **`levare habits` says what the last pieces made on this machine have in common**: their sounds, their tempos, their keys, and whether they end in another one. The four discos of four agents had the same kit, the same hands, guitar and electric piano, and the last tune a tone higher. The skill asks for it before the cast, and a run says it at its end when a piece has much of the ones before.
- No style page asks for the last chorus a tone higher by habit: of 21 published pieces, two at most end in another key.
- `levare check` takes the metre of a piece made here from its score: a base of eight bars over eight chords was read in threes, and nothing of its groove could be believed.
- The warning of `strokes` names who sounds between the snare and the claps, and `moves` gives advice only when it warns.
- In a disco the skill asked for more in front than there is room for, and the run warned every time. A digit less for everybody is the same mix.
- `levare find surge bass funk` says that funk is the style, `levare style disco-strings` answers as a disco, and a noise that rises is no longer counted as a note that clashes.

## 0.56.1 (2026-12-29)

- The first command of the README for the container failed in a new home: it wrote in a folder that was not there yet. It makes it, and says what to do when the terminal does not find `levare`.

## 0.56.0 (2026-12-29)

A third disco by an agent with only the skill, beside a published one with no names on them, and the third that lost. The published one is full of synths that move inside each note; ours was well written, and mechanical.

- **The skill says that a synth changes its colour while it holds a note**, and how: a filter that climbs, notes that slide in from an octave under, brass that opens over a bar, lasers. The person had asked for it beside three pieces, and it had been mended in each song and never written down.
- **A new page for disco, with synths, and a whole piece in the examples, `bolt.py`**, that the person called perfect. The page that there was is now that of disco with strings.
- `levare style spacedisco`: the published piece that won, to be laid beside. There are 27.
- The reference is in two files, the score and the desk: who read it had to come back four times.
- `strokes` and `moves` say when other published pieces of the style have no more than yours, and the run no longer asks for a shorter bass in a piece that moves as much as its model.
- No compressor on the drums of what people dance to: with the one that the skill asked for, their strokes fell from 12.5 dB to 7.9.
- `levare find --sounds` knows punchy, spacey and swirling.
- `voiced(..., most=3)` is a chord as a guitar or a keyboard chops it over a bass: it leaves out the root and the fifth first, keeps what names the chord, and nobody rubs. A thirteenth was six notes side by side.
- The skill says what changes from one section to the next in published pieces: seldom all of it, and in a disco or a funk never the drums.

**Levare runs on any computer that has Docker or Podman**: Windows, macOS and Linux, on x86_64 and on ARM. **What sounded sounds the same.**

- **A container that holds what plays and nothing that only builds**, with a script called `levare` that passes on what you ask. Nothing stays running between two commands, and a score has no network. The README says how.
- **`levare setup` works on Linux on ARM**, with the synth that its authors build for it since Surge XT 1.4.2.
- The maps of the instruments of the world come without git.

## 0.55.0 (2026-12-29)

A second disco by an agent with only the skill, beside a published one with no names on them, and it lost as well: the claps of the other stand out, and it moves more. With its notes as they were, the drums in front, a softer master and a string machine behind the violins, it was approved. This brings that to the skill.

- **`levare check --like` and `levare run` say when the drums are buried**: `strokes`, by how many dB the snare and the claps stand over what goes on around them. It and `moves` warn under two thirds of the published piece: that finds eight of nine pieces that a person had turned down, and none of the seven approved.
- **A master goes to -14 LUFS when nobody says, and follows a file up to -13.** It was -12 and -9. **A score with no `lufs` comes out 2 dB softer**, and with the peaks that the limiter used to take. The table of the skill asks for less too.
- **`levare style disco` shows the form of the published piece**, a digit for each bar of how loud, busy and wide it is, its drums, its bass and the rest: who comes in and who goes away. Six of the 26 have none, for nobody was sure where their bars begin. For twelve styles it also says from where to where other published pieces go, for one alone may be the odd one.
- **The disco page is mixed again**, from the piece that was approved, and strings are a machine behind violins, an octave above too, in a long bright hall. The table of levels has a column for disco.
- `levare check` warns of a jump in the wave where it used to fail: it cannot tell a click from a clap, and `levare run` can. It rounds what it says of the other piece, and says so when the song has changed since the file was made: a run that failed left old numbers to be read as new.

## 0.54.0 (2026-12-29)

An agent with the skill and nothing else made a disco, and a person heard it beside a published one with no names on them. Ours was known at once: simpler, less lively and less clean. Every check had been green. The last five pieces, all of them approved beside a published one, had been made with a recording at hand, and this one had none. **What sounded sounds the same.**

- **`levare style disco`**: what a published disco measures, to read before you write one. Its groove in digits, what is left between its strokes, its tone, how it grows, who plays. `levare style` lists the styles.
- **`levare check mine.wav --like disco`** lays yours beside it with no file at hand, and so does `Master(like="disco")`. `levare run` ends by saying the command.
- The skill makes the base first and alone, for every piece and not only for those that come with a recording.
- **The disco page is written again.** Its own bass jumped octaves and left holes: the lows fell 29 dB between two strokes where a published one falls 9. Now the bass holds the floor over the drums, hands and a guitar never stop, and the example comes mixed: 0.71 alike in groove, from 0.45. No person has heard it yet.
- **A style is a genre by its own name**: `Master(genre="disco")`, `levare check --genre techno`, "Hip-Hop". There were sixteen names, and who made a disco had to know that it is among the funk. The big band page asked for the tone of a jazz trio, and its own pieces never did.
- **`play(loose=0.3)`** keeps a third of the time of the drummer. People stray some 12 ms from the beat, and a disco stands on it.
- `harmony(..., up=2)` and `brass(..., up=2)` take the tune and its chords a tone higher, as `line` did.
- `levare find congas` finds what is called conga. `levare see NAME.py back out` says that sections are asked for one at a time, and the table `heard` that a dash is somebody who is silent or who plays too little. The pages say up to where each horn goes, and that there are drummers of disco.

## 0.53.0 (2026-12-29)

A funk made after a published one. Its base was approved at once, and the whole of it too, as good as the other. **What sounded sounds the same.**

- **The page for funk is written again**, from that piece: a bass that is the boss, a third beat where nobody plays, a tune that begins right there, and stairs that never stop until everybody does.
- **A kit takes a drum from anywhere**: `Drums(song, "909", {"snare": (Surge("T9 Snare"), "C3")})`, and `layer` too. The last two pieces were played on drums that `levare find --like` had found, one track and one loop for each, written by hand.
- The skill says what to do with a tune that `levare hear` does not write down: it was thin, and an octave too high.

## 0.52.0 (2026-12-28)

A song of the eighties, made after a published one from its base up. The whole of it lacked two things that the published one has, effects that come once in a while and a wide, bright space, and was approved with both in it. **What sounded sounds the same.**

- **The page of the eighties is written again**, from the piece that was approved: a bass that gallops and weighs as much as all the drums, a riff that says one bar and shuts up in the next, a bright room, one far string, and what happens once in a while.
- **`levare find WORDS --like FILE@SECOND` finds who sounds like one stroke of a recording.** It has each one play that very note, for as long as it lasts there, and lays both one over the other. The digits of `--like NOTE.wav`, that were learnt on long notes, had the right snare tenth and the right synth 98th: now both are second, a tenth of a dB from the first.
- **`fx.backwards((4, 8))`** plays a stretch from its end to its beginning: the cymbal that grows into a chorus.
- **`levare check --like` says where a piece is narrower than the other**, tenth by tenth. The width of the whole was ok, and the piece that lacked space was 7 dB narrower where it opens; the eight others with a verdict, 4 at most.
- The first render of a piece with many synths that nobody has played before meets them all at once: 4.7 seconds in place of 12.5 with eight.

## 0.51.0 (2026-12-28)

A jig made after a published one, from its base up, and approved whole. **What sounded sounds the same.**

- **A page for Celtic music**, from the piece that was approved: a big frame drum, strings that are its air and not its motor, one strum every four bars, and one tune that everybody says with ornaments of their own.
- **`levare hear` keeps the beat of a tune in pairs over a drum in threes.** It went from 144 to 108 and back six times in that jig. Where one tempo explains nearly as much as a path that jumps, it is one tempo: of 135 published pieces whose author wrote the tempo, those that are counted right from end to end go from 78 to 82 of a hundred, and real changes of tempo stay. `levare check --like` lays its groove on the same beats, and says the tempo of what swings, and not five sixths of it.
- The skill says to read who fills the holes before a base is sent, for that number had said that a base was crowded before anybody heard it.

## 0.50.0 (2026-12-28)

A battle for an orchestra, made after a published one with the ear of a person from its base up, was preferred to it. This is how it was made. **What sounded sounds the same.**

- **A page for battle music**: an engine of low strings that never stops, two bars that fall and come running back, the big drums with their keys, a floor that moves by steps, and a tune that is the engine said very slowly by a brass that is kept for the end.
- **`levare check --like` lays the shape of the two pieces side by side**, in tenths and in four heights: who comes in too soon, who is kept for the end, and how much each piece changes on its way. The reggae that was called flat changed half as much as the record.
- The page for films says on which keys the big drums are.

## 0.49.0 (2026-12-28)

The salsa that was thrown away is approved, beside the published one that it was made after. This is what was missing. **What sounded sounds the same.**

- **A page for salsa**, from the piece that was approved: the hands that go round, the guitar and the small piano that never stop behind, the trumpets that come in, stop and leave it to the street. `levare.clave` stays for the one that is danced fast.
- **`levare check --like` says what there is between two strokes**: where a piece falls to nothing and the other does not, somebody behind it never stops, a strum, a shaker, an organ. It was missed twice by the same person, in a reggae and in a salsa, and no number here could say it.
- The groove of a waltz, or of a piece in six, is laid in bars of three.
- The skill says to write down who is silent, and to believe `levare hear` over what a page says of a recording.

## 0.48.0 (2026-12-28)

A salsa made after a published one had its tone, its levels and its character, and was thrown away, for its rhythm was another. Nothing here could see it. **What sounded sounds the same, but for a master that goes by `genre="funk"`, `"latin"`, `"blues"` or `"metal"`.**

- **`levare check MINE --like THEIRS` compares the grooves.** It lays two bars of each one over the other, eighth by eighth, in four heights, and says how alike they are, how many pairs of songs are less so, and how much each one changes from one loop to the next. It agrees with the five verdicts there were: the three versions that a person turned down are under 0.6, and the two that they approved are over. A second for each piece.
- The skill says to start there: the drums, the hands and the bass alone beside the recording, and the rest when they are right.
- **Funk, latin, blues and metal have their lows.** Their curves were the middle of recordings of which half have no bass. Under 125 Hz they go now by the fullest quarter: 5 to 11 dB more at 40 to 60 Hz, before the `match` of the master. Laid on both, published pieces are nearer to the new curves 24 times of 25.

## 0.47.0 (2026-12-28)

Ten duels against published records, heard by a person without knowing whose each was: two won, a metal and a big band, a tie, and seven lost. This is what they taught, and the reggae that lost was written again until it stood beside the other one. **What sounded sounds the same, but for a long note that `breathe` finds twice in a row, and a drummer who was asked for no ride.**

- **`fx.damp(2.5)` makes a hit of a boom.** In two published reggaes a stroke of the drums falls 20 dB in 22 thousandths of a second, and in ours it took 122. Each stroke dies so many times sooner, and its front stays as it was.
- **`fx.air(-35)` is the room under it.** Damped drums leave holes of nothing, and that was heard at once. It is a breath so many dB under the part, from its first stroke to its last.
- **The page of reggae and dub is that of the piece that was approved**: three things at once on the drop, dry and 2 to 4 dB over guitar and keys, a shaker that never stops, one event every second bar from somebody else each time, and a guitar that sings where there was a harmonica. It says how to be fresh and not heavy.
- **`bow(song, "violin", "cello")`**, after `breathe`: the last note before a rest dies away in place of being let go like a switch, and the first of a phrase comes in from under and grows. `blown=True` for winds, that come in at once. As it was counted in 2148 notes that people hold in recordings. It is there for who plays alone: a person who heard a quartet with it and without preferred it without.
- `breathe(..., shakes=0.4)` is a vibrato of less than half: `True` is that of a singer, and too much for a quartet.
- A long note that is struck again is let go an eighth of a second before, and not an eighth of its length: two of four beats had a hole of half a second between them.
- `levare hear` says where each of the 64 words of the character is, and not only the first ten and the last six: whoever wants a piece more tender can see it move.
- **`shrill` finds the moment that hurts**: a listener said that a reggae had a strident noise, and every check was green. For a third of a second one line of its harmonica, at 3.9 kHz, was half of all that was heard. `levare run` and `levare check` look for the worst of those moments between 2500 and 6500 Hz, warn if only eight of a hundred published pieces have one like it, and say when, how high and who.
- `drums.play(..., ride="-")` keeps the time on the hats. It took them away too, since one hand does both, and nothing said so.
- **A song with no form no longer comes out silent.** With `heard` digits and neither `form` nor `end`, no section had anything in it and the faders were no number at all. It ends now with its last note.
- **The guitar with the wah of the funk page is heard as a guitar**, 98 % sure and not 87 in the bars where all play: its dead strings are a track of their own, damped by a control of the instrument and not cut short, and both go through an amplifier after the pedal. Its trombone reaches over F4.
- `bands` says how many of a hundred recordings a piece is nearer to its genre than, in place of how many it is farther than: 0 was the best and read as the worst.
- `levare show Track.fall` and `levare show levare.fx.echo` find what they name: it had to be `score.Track.fall` and `fx.echo`.
- The table `heard` marks with a dot a part that is written in a section and that its digit does not reach, because it is far softer there than elsewhere, and says what to do.

## 0.46.0 (2026-12-28)

What three duels said. A person heard pieces made here beside published ones of the same style, with no names, and knew all three: a bossa hardly, a funk that was simpler, a reggae that hurt. **What sounded sounds the same: this is about what is written.**

- **`moves` knows its genre and says who fills the holes.** From the soft moments to the loud ones a salsa of ours had 4.8 dB, and the one beside it 11.7. 3800 recordings say now what is usual in each genre, `levare run` warns under the fifteenth of a hundred of them, and names the part that holds on where the others stop: nearly always the bass, and without it a funk would move 4.4 dB more.
- **Two pages more, with a groove that runs: funk, and reggae and dub.** Theirs move 17 and 20 dB.
- The loudness that the skill gives for funk, reggae, latin and big band is 1 to 2 LU lower, which is where the records are.
- **The groove of the samba page plays**: its surdo was written on a key that the drum does not have. `evals/pages_can_play.py` asks it now of every page, in 5 s.
- The second violin of the quartet page stays over 63: under it, the recordings swell up to 15 dB inside a note.
- `D4?` in a line says that a mark goes after a length, as `D4:1?`.

## 0.45.0 (2026-12-28)

A scale sounds like a scale. **Whatever sampled instruments play sounds another way.**

- **Every key is as loud as the keys around it.** Libraries share a recording between three or four keys, and the next one was made on another day: in 109 of 126 instruments two neighbours were more than 3 dB apart, and in 57 more than 6. A tune had accents that nobody wrote. Each key is heard in each of its layers and in each of the recordings that take turns, and is given what it lacks: 1.5 dB off became 0.6 in the instruments that the skill names. Repeated notes of a pizzicato no longer jump 5 dB either.
- **Every key speaks on time.** In a third of them some keys were 30 to 200 thousandths of a second later than the rest, and the engine made up for the usual lateness only. Each note begins as much sooner as its own key needs. A flute went from 45 thousandths of a second off to 2, a clarinet from 41 to 3, a tenor sax from 19 to 1.
- **The library comes measured.** An instrument that plays for the first time does not have to be learnt, which took 2 to 15 seconds for each and a minute for a kit.
- What draws lots between recordings takes turns: the same one never comes twice in a row.
- `levare audition` says how uneven the keys were, and `evals/keys_are_even.py` plays the scales.
- **The right hand of a guitar in a bar of marks**: `t.strums(beat, grips, "b.dua.du")`, with strokes down and up, damped, the bass of the thumb, and one string at a time, a grip for each bar: `"43214321"` is a roll of banjo.
- **Tango, `levare.tango`**: `walk` is the band that keeps the beat without a drum, bar by bar in marcato, sincopa, yumba, 3+3+2 or in two, `drag` the bow that climbs into the beat, and `fraseo` how a tune is said behind it.
- **Thirteen players who play alone**: `Sfz("Solo Violin")`, viola, cello and double bass, flute, oboe, clarinet, bassoon and alto sax, trumpet, horn, trombone and tuba. One person each, every semitone recorded in three strengths, with their own vibrato: a soft note is another colour and not the same with less. And **a bandoneon**, `Sfz("Bandoneon")`, two dry reeds to a key. They come from TinySOL, of Ircam, 250 MB, and with them `Solo Violin - Plain`, `- Spiccato` and `- Pizz`, and so the viola and the cello, of the University of Iowa, 110 MB: `levare sounds soloists solo-strings`, or `levare setup` again.
- **A long piece is mixed in a third of the time**: eight minutes of a band of 22 in 91 s and not in 265, with the same samples. Each block read the whole curve of a pump, a fader or a leslie, so the time grew with the square of the length.
- `levare check` says that a jump may be how something struck begins, which `levare run` knows because it has the parts.
- The table `heard` has a row for each bus with several parts, as if they were one: six horns in unison are in front, and each of them read as somebody behind.
- `levare hear ONE.mp3 TWO.mp3` hears several recordings, and takes less than one by one.
- The pages of the skill say how many human performances `grooves` has of each style, what a swell does before its first point, that a bus has no sends, and where the violins end.
- A brush that goes round is one in the MIDI file too, for whoever opens it in another program.
- `levare find` knows what stands in for a mandolin, a balalaika and a bouzouki, and a guitar in the place of a mandolin or a banjo is no longer asked for grips of a guitar.

## 0.44.0 (2026-12-28)

What a klezmer, a cumbia, a trap and a round in a tavern tripped over. **What already sounded sounds the same, but for a part that plays alone in the silences of the rest.**

- **Ornaments in a line**: `D5:1t` is a trill, `m` a mordent, `c` a cut, `r` a roll, `g` a note reached from below and `k` a sob that breaks off upwards. They go by the clock and not by the beat, and to the note beside it that the tune has. What is blown or bowed does them in one breath, and the rest strikes them.
- **Short notes with their own recordings**: `Sfz("ClarinetSus", short="ClarinetStac")` is one part, and its notes under 0.3 s are played by who was recorded short, as loud as the others. A clarinet speaks 13 ms after the beat and not 69. For all the winds and the strings of the orchestra and the recorders: `levare show` says who has such a brother, and the run, with `tongue`, which part asks for it.
- **`Sfz("808 Bass", glide=80)`** slides between the notes that are tied, as a `Surge` with a glide does, and the score says the notes that are heard.
- **Four pages more**, with a groove that runs: trap, cumbia, klezmer, and the tavern of a medieval town.
- `song.hurry(start, end, to=1.3)` is a dance that runs away, `d.roll("hat", beat, 1, 6, (52, 100))` a roll of any piece, `t.line(..., up=12)` the same line higher, and `ducks={"loop": Duck("kick")}` pushes a whole bus down.
- **`levare hear` says what each section is like**, and not only the whole piece: an introduction that is dusty, tired and fragile, a hook that is cold and hopeful. Three seconds more.
- `levare see` and `levare feel` read a song that is not finished, with no desk and no `produce` in it.
- `levare audition KIT` says which pieces strike late, or several times in one recording: a knock on wood that is five knocks, a stomp that lands 102 ms after the beat.
- `levare find` knows what stands in for a gaita, a guacharaca, a tambora, a cittern or a mug, and says so also when something else has that name.
- **A part that sounds alone in the silences of the rest**, a knock on the table where the band stops, comes out as loud as its digit: it was left up to 30 dB under everybody. No other part moves. If a `ride` was holding it up, take the ride out.
- A note that a bend leaves on another is judged as that one, by `clashes`, `rubs` and the digits of `feel`.
- What a shell had still to read is no longer eaten by `levare run`, when it is one line of a script that comes by its standard input.
- The run names all the notes that are held for longer than their recording, and says it when digits were written in the place of a level.

## 0.43.0 (2026-12-28)

The players that were missing, a page for each of fifteen styles, and what a reggaeton, a flamenco, a big band and a synthwave tripped over. **Nothing that already sounded sounds another way.**

- **A drum kit with brushes**: `Drums(song, "brushes")`, which taps, and stirs with `d.stir(beat, beats)`. **Four saxes**, soprano, alto, tenor and baritone, for a section. **A banjo**, **a steel drum**, three electric pianos besides the Rhodes (a CP80, a Wurlitzer and a Pianet), and **claps, snaps and stomps** of real hands and feet. 280 MB: `levare sounds brushes saxophones banjo steel-drum electric-pianos hands-and-feet`, or `levare setup` again.
- **Four drum machines**: `Drums(song, "808")`, `"909"`, `"eighties"` and `"dembow"`, that play as any other kit: `hit`, `steps`, `play`, `layer` and `swap`. They are made from their circuits, in the public domain, 13 MB: `levare sounds machines`, or `levare setup` again. **`Sfz("808 Bass")`** is the kick of the 808 in tune over the whole keyboard.
- **A kit has a `clap`**, on a track and a channel of its own, and `timbale_high` and `timbale_low`. The kits of real drums borrow the clap of the 909.
- **A page for each of fifteen styles** in the skill, with a groove that runs: afrobeat, ambient, big band, chiptune, country, disco, flamenco, gospel, reggaeton, string quartet, samba, synthwave, tango, trance and uplifting.
- `d.play` in a bar of three quarters also finds the drummers who played in 6/8.
- **`Sfz(NAME, fingers=3)`**: a note that is struck again no longer plays the same recording to the last sample, as a machine does, where there is only one for each note. The keys beside it take turns, moved to its pitch and as loud, as tuned and as early as the one they stand in for. For the nylon guitar, the orchestra, the solo sax and some 220 instruments. With `player=1`, `player=2` each player of a section begins with another one, and two trombones in unison are no longer one that is louder. The run says with `again` and `twins` which parts need it.
- **Flamenco, `levare.compas`**: `palmas`, `rasgueo`, `cajon` and `tremolo` write two people who clap, the right hand of the guitar and the box, all of them on the compás of a palo: bulerías, soleá, alegrías, siguiriya, tangos, rumba or sevillanas.
- **A big band**: `brass` puts the trombones under the trumpets, `harmony(..., slide=[4])` brings a section from a semitone under, `t.shake` trembles the top note of a shout, `catch` has the drummer play the hits of the band and `four` is the guitar in four.
- **`fx.rise((24, 32))`**, a riser that stops on the beat, and **`fx.space(..., gate=0.25)`**, the room that somebody shuts after each stroke, for the snare of the eighties.
- `levare find` writes ten digits beside each name, how bright, quick, long, wide it is, and `levare audition` too.
- A clap no longer passes for a click where it begins, and a `bend` that goes back says from which beat to which.
- A drum of a synth no longer clashes with the bass for the key that it is written on, and `Surge(..., tuned=False)` says so of any other.
- The 64 words that `levare hear` has for the character of a piece are written down, to choose from them.
- The run names the one note that jumps out of its part, 8 dB over the loudest of those around it.
- The run says when the sends of a channel were given to a bus, before anybody plays, and `levare hear` listens to a single bar without a warning of its own arithmetic.
- `levare audition` says which note each drum and each thing sounds, to tune a tom or a bell to the key.

## 0.42.0 (2026-12-28)

The sounds that no instrument makes, and a way to ask Levare what its own functions take. **Nothing that already sounded sounds another way.**

- **Things that sound**: `Sfz("Rain", tuned=False)`, thunder, wind, the sea, a fire, crickets, people in a room, a train; doors, steps, clocks, a heartbeat, glass, a telephone. 35 instruments with 137 recordings, in the public domain, 32 MB: `levare sounds things`, or `levare setup` again. What is a place goes round without a seam, for as long as its note, and in stereo.
- **`levare show fx`** says what each effect takes, what it is when nobody says it, and what it does. So does `levare show score.Track`, `mix.Master` or `fx.echo`: any function of Levare, out of its own code.

## 0.41.0 (2026-12-28)

A salsa band, a section of horns and the guitars of a metal band: what the salsa and the metal of the last four pieces had to write by hand. **Nothing that already sounded sounds another way.**

- **A salsa band, `levare.clave`**: `percussion`, `montuno` and `tumbao` write the hands, the piano and the bass, each on its side of a clave that never turns round.
- **`levare.band.harmony`**: a tune for a section, in as many voices as it has. `Track.fall` lets go of a long note as horns do, down and softer, and `Track.scoop` reaches one from below.
- **Metal guitars, `levare.heavy`**: `guitars(song, low="D2").riff(BEAT, "x6 Eb/2 x4 F/4")` plays a riff twice, once to each side, over real chords of a fifth, muted by the palm and open, from B1 to G3. They are in the public domain, 37 MB: `levare sounds heavy-guitars`, or `levare setup` again. `Sfz("Heavy Single L")` is the same guitar for a lead, up to E6.
- **`fx.high_gain`**, the amplifier for them, with its pedal and its speaker, set against a real one.
- The rock kit has its `china`.
- `levare find salsa`, `metal` and `jazz` say which module writes them.
- The run says once, and not in each section, that too many parts ask to be in front, and which ones ask most.
- A bar that is lost under a loud one is told with what to do: a section of its own.

## 0.40.0 (2026-12-28)

A choir, an electric organ with the speaker that turns, and what four more pieces tripped over: a horror, a salsa, a jig and a metal. **Nothing that already sounded sounds another way.**

- **A choir**: `Sfz("Choir - Aah")`, `Oh` and `Ooh`, of men, of women or of both, soft and strong, made of twenty people who sang alone (VocalSet, CC BY 4.0). It sings vowels and no words. `levare sounds choir` brings it, 84 MB.
- **An electric organ**: `organ("888000000", "third")` from `levare.tonewheel`, a Hammond with its nine drawbars, that `draw` moves while it plays, its click, and its percussion, that sounds in the first note of a phrase and not in the tied ones. Levare plays it by itself, wheel by wheel: there is nothing to download.
- **An accordion, a bagpipe, a ukulele and a hang**, in the public domain, 40 MB: `levare sounds accordion bagpipe ukulele hang`, or `levare setup` again.
- **`fx.leslie`**, the speaker that turns, with a lever from slow to fast; its horn, its drum and what they weigh are those of a real one, measured. **`fx.scanner`**, the vibrato of the organ.
- **`levare hear` counts a piece made here by its own score**, that is beside it: its bars, its sections and its tune fall where they were written, also when the tempo breathes. A bossa that leads into each bar was heard with the one three beats and a half late, and 90 % sure of it. A copy of the file in another folder is heard as anybody would.
- Two pieces that are rendered at the same time no longer take a kept take from each other, which stopped one of them with a `FileNotFoundError`.
- The digits of how loud each bar is were 0 in every bar shorter than a second, in `levare run`, `feel` and `hear`: the loudest part of a jig said nothing.
- `levare hear` of a stem goes by all the beats of its piece, and not by one tempo.
- Three notes of a third of a beat end on the beat, and not a hair before it.
- The skill has starting points for salsa, Irish music, metal and horror.
- `levare find` knows the soloists of the orchestra by their name, `violin`, and the percussion that has a key of what is asked for, `bowed`.
- A note that only sounds with another keyswitch down is refused, and the error says with which: it was silence in the mix. `levare show` says what each keyswitch plays, and no longer stops at a guiro.

## 0.39.0 (2026-12-28)

The rest of what those four composers tripped over. **Some pieces sound another way when they are rendered again**: those with a guitar over rich chords, those that tie a note to the same pitch, and those with a note that leans over the end of a `stop`.

- **A tie is a tie.** `D5:.5~ | D5:1.5` is one note held over the bar line, as it is written and as `levare hear` writes it. It was struck twice. It holds from the end of a `line` into the beginning of the next one too, and in a chord for the notes that both have. To another pitch it joins them, as before.
- **A guitar keeps the notes that give a chord its name**: its third, its seventh or sixth, and its last extension. In `pick` and `shapes`, one in five of the rich chords of a bossa lacked one of them, and one in five on four strings; now 3 % and none.
- `stop` leaves the note that begins in its last beat and is held past it: it belongs to what comes after.
- An echo that goes on after the last note is no longer cut where the note ended, in a piece with `song.end`.
- **`levare show` says what each key of a percussion instrument plays**, `D2 (38) Rim Shot`, for 59 instruments whose files say it, and says the keys as they are written in a score: some were an octave away.
- `levare audition` listens to an instrument of two or three keys, where it stopped with an error.
- The run says who asks to be in front when too many do, and what a doubled line can ask for.

## 0.38.0 (2026-12-28)

What whoever composes writes by hand is not made twice, and four of the things that they wrote are here. **Nothing sounds another way.**

- **An effect of one's own is kept as a take is.** A wah, a tape echo and a choir written in the song were two thirds of the mix in three of four commissioned pieces, again at each render, also at the one that only moved a fader. What they make is kept under all that could change it: their code and what it reaches, the sound, the clock and the tracks that they ask for. The three pieces go from 46, 79 and 72 s to 17, 20 and 26, and the one that took 825 MB takes 315. An effect that opens a file, prints, or takes from the noise that all share is run each time, as before.
- **Those effects are mixed two at once**, in processes of their own, when it is known that they leave nothing behind and there is memory for it. The limit of memory of the group that Levare runs in counts for that.
- **`fx.wah`**: a pedal rocked in time, moved by a foot, or that opens as hard as each note is struck.
- **`fx.tape` and `fx.throw`**: the echo of a dub, each repeat narrower and dirtier, with a hand on its feedback that can make it feed itself; and a hand on the send that lets one stroke in. **`fx.brake`**: a finger on the record.
- The skill has starting points for reggae and dub, and for drum and bass.

## 0.37.0 (2026-12-28)

Four agents composed a bossa, a funk, an orchestral battle and a reggae with nothing but the skill, and this is what they tripped over. **Nothing sounds another way.**

- **Six genres more, `funk`, `reggae`, `latin`, `blues`, `metal` and `dnb`**, for `Master(genre=)` and `levare check --genre`: each the middle of 77 to 238 recordings.
- **`levare find funk` says who plays funk**: the performances of the drummer, with their tempos and the longest of them, the hands of the guitarist and the master. It said that no instrument is called so. Twenty-four instruments more that no library has say what does it here: a clavinet, a melodica, a wurlitzer, timbales, a kora.
- `levare audition` of many names goes on after a wrong one, and says at the end which they were. `levare show` finds a synth without `surge:` before it, and `levare see --parts ride` one piece of a kit.
- `levare see` of a script that never calls `produce` says so, where it drew nothing and said nothing.
- `guitarist.fingers` takes a shape with the same fret on strings that do not lie together, `x57677`, when it is asked whether a hand can hold it.
- The skill says how an effect of one's own is written, and what `song.played` and `song.seconds` give it.

## 0.36.1 (2026-12-28)

- `levare zoom` over all the stems of a piece takes a third of the time and a quarter of the memory: 1.5 s and 0.18 GB for eleven of them, where it took 4.3 s and 0.77 GB. A blow counts as much in its octaves at the edge of a stretch as in the middle of it, where it counted for less.

## 0.36.0 (2026-12-28)

What agents wrote by hand, again and again, is a command. **Nothing sounds another way.**

- **`levare zoom FILES`** looks at a stretch of any files close up: how loud each is at each moment, its pitch, how much it has of each octave, how wide it is, how it strikes and dies away, and the notes that sound in it. `--bars 12 13`, or a section, for a piece made here, whose stems find their score by themselves; `--at 1:12.5 1:13` for any recording; and all of it when nobody says where, a column for some bars. In 25 of 39 sessions an agent had written scripts for that, 89 in all.
- **`levare see` and `levare hear` know a stem when they see one**: it is not taken apart, and it goes by the tempo of the score beside it. The notes of a sax took 34 s and came out in bars of 65 bpm in a piece at 85; now it takes 3, in its bars.
- **Two genres more, `classical` and `ambient`**, for `Master(genre=)` and `levare check --genre`: a piano or a harp alone was judged as folk or jazz. They lie on no line, so each is a curve, the middle of 400 recordings.

## 0.35.0 (2026-12-28)

What whoever composes trips over, counted in 39 sessions of agents at work. **Nothing sounds another way.**

- **The checks of tone no longer cry wolf.** `bands` warned at 36 of 39 pieces on their first render, and at 27 of them on the last, and nobody read it any more: held to the same rule, more than eight in ten real recordings of any genre fail. 2,600 of those were asked how far they lie from their own genre, and now `bands` says "2.6 dB from rock on the whole, more than 5 of a hundred recordings of it", and warns over eighty. Where it is farthest, and who plays there, it still says. `tone` allows the slopes that eight in ten of them have. Against a recording, near is what only four in a hundred pairs of songs are.
- `touch` is one line, and only for whoever has an instrument that sounds another way when it is struck harder, or a kit with no accent at all: no longer an organ, a drum machine or a record.
- **`levare find` of a name that is not there says what does it here.** A braam, a felt piano, a ukulele, a whoosh or a flugelhorn are not called so in any library, and the answer was an advice; now it is the nearest instruments. Several words that no name holds together bring the nearest too, and `--many` counts for names.
- **`levare run -` runs a script from the standard input**, and `levare run x.py ARGUMENTS` one with its arguments, with the Python of Levare: numpy, scipy and soundfile are there, which the Python of the machine may lack.
- `Master(like=)` and `fx.toned` say that their file is not there before anybody plays, and not after.

## 0.34.0 (2026-12-28)

The same music, sooner and with less. **Nothing sounds another way**: twelve pieces of all kinds give the same files, bit by bit, master, stems, MIDI, picture and report. A whole session from an empty cache, six rounds of a piece of three minutes and a half with a sax that slides, a recording heard, its instruments tried and two hearings of one's own, waits 2 minutes for Levare and not 8, with a fifth of the processor and a quarter of the memory.

- **`levare hear` of a piece made here takes seconds and not a minute.** Its parts are beside it, in `stems/`, and they are no longer looked for in the master: the first hearing of a piece of three and a half minutes goes from 73 s to 7, from 490 s of processor to 19, and from 3.1 GB of memory to 0.5. Against the scores of 23 pieces it hears more than the network did: 65 % of the notes where that had 59, 54 % of the tune and not 51. It cuts the form as well on the whole, 79 against 79, but not in each one, and says a cut that is not there a little more often. A new note there, `stems/whose.json`, says whose each stem is. Move the MP3 away from its stems, or touch it, and it is heard as any other recording.
- **To take a recording apart costs half**: all the processors work on one stretch of it, and share its weights. A song of two and a half minutes is heard in 36 s and not in 73, and in 0.9 GB of memory where it took 3. What comes out differs by one step of 16 bits in one or two samples of a thousand.
- **`levare run` takes a tenth to a third less**, and a third less goes to the disk; its processor and its memory are the ones it had, but for a piece that slides or bends many notes, that takes a quarter of the time: how far a wheel goes was asked once for each bend.
- `levare see` of one's own piece goes from 15 s to 4, and `levare check --like` from 17 to 4.
- What the networks made of a recording is kept, so that `hear`, `see` and `check --like` of the same one do not start again.

## 0.33.1 (2026-12-27)

- **What still rings when a piece runs out of tape falls away in its last three seconds**, where it was cut. A part is played for six seconds after its last note, and a harp that nobody damps, a cathedral or `fx.ring` go on for longer. A piece that already died out is the same, bit by bit.

## 0.33.0 (2026-12-27)

Two beats were good and ended as if somebody had pulled the plug, and the check of the ending had passed both. **Nothing sounds another way.**

- **`ending` says how long a piece takes to leave** after its last full moment, and sooner than how many of a hundred songs: under 1.5 s it warns that it is cut short. A jingle, a cue and a loop may stop as they like.
- **`goodbye`, new in `levare run`, warns of a band that plays on whole to the last bar** and is gone soon after: the last chord rings and it still sounds as if the bars had run out.
- **`fx.ring` is what the strings that nobody plays answer**: a harp, or a piano with its pedal down, that is made of samples of one string at a time. By itself it takes the strings of the key of the song.
- The guide of sounds has a harp, and says why it must not be damped. The guide of craft says how to write a way out.

## 0.32.0 (2026-12-27)

A piece had the tempo, the chords, the drums and the tone of its model, and was a carpet: everything sounded all the time. **Nothing sounds another way.**

- **`moves` says how far the loud moments of a piece stand over its quiet ones**, within three seconds, and more than how many of a hundred songs: in `levare hear`, `levare check` and `levare run`, that warns of a piece that hardly moves, or much less than its model.
- **`levare hear` shows the holes of a beat**: two rows of digits, `low` and `others`, for how much there is in each sixteenth, held or struck.
- **Several parts may push the same one down**: `ducks={"record": (Duck("kick", 3.5, 160), Duck("snare", 7, 350))}`.
- `levare audition` no longer says that a note is out of tune where only an overtone is louder than it: a vibraphone, two oboes, two organs and a psaltery were in tune all the time.
- The skill says how to leave holes, and what that is worth.

## 0.31.0 (2026-12-27)

Two pieces had the tempo, the chords and the drums of a song, and were smooth jazz where the song is dirty and raw. Nothing here could hear that. **Nothing sounds another way.**

- **`levare hear` says what a recording is like**: the words that say most of it and least of it, raw, tender, hypnotic, cold, 64 of them, each as how many of a hundred songs are less so. Without whoever sings, and at one loudness for all.
- **`levare check MINE --like THEIRS` says what yours lacks and what it has over**, in those words, and how alike the two are.
- They come from CLAP, of LAION, Apache-2.0, worked out with numpy and cut down to a tenth of its size: 66 MB. `levare setup` brings them, and **whoever has Levare already runs `levare sounds ears`**.
- **`levare hear` knows thirty-one instruments, and not sixteen**: the harp, the electric guitar and the electric piano, the horn, the oboe, the sitar. It was taught with 9,712 arrangements where several play at once. Under a voice it names 45 of a hundred that play, 38 before, and nine in ten of the names are right, as they were.
- **`levare hear` finds more of the tune**: it looks for it among the notes that are played and no longer only in the sound. In 17 recordings that it never heard, 61 % of it and not 54, and 60 in jazz, where it was 45.
- **`fx.toned("note.wav")` gives a part the tone of a recording**, by thirds of an octave. For an instrument that plays alone it does more than another instrument.
- **`levare run` warns of the bars that are nearly lost**, `faint`: those where somebody comes in 15 LU under the rest of their section, which is what a fader found for its loud bars does to the quiet ones.
- **`centre` warns of a piece that weighs 2 dB more on one side**, and names the parts that pull it there.
- `dynamics` no longer says "under 3 it is flat" of a piece whose fault is to move more than the recording it is measured against.
- `levare show` says where each control of an instrument starts, so that somebody can turn the noise of a hammer up or down and know from where. The guide of sounds has an upright piano.
- The skill asks for three words of character before anything else, and has a recording read for its character before its chords.

## 0.30.0 (2026-12-27)

To make a piece after another one has to know what is played in it, and `hear` stops at the chords and the tune. **Nothing sounds another way.**

- **`levare see` reads a recording**: `levare see song.mp3 9 12` writes down the notes of those bars, chords and all, in the same words as a score: the bass, the voice and the rest. `--whole` for a stem or for somebody who plays alone, and `--to FILE.mid` to have it as MIDI, that other instruments can play.
- How far to trust it, measured on what it had never heard: 88 % of the notes of an instrument alone, 90 of a guitar that picks and 73 of one that strums. In the masters of the three examples, 73 % of the bass and 60 of all the others together.
- It does the sums of [Basic Pitch](https://github.com/spotify/basic-pitch), of Spotify, Apache-2.0, in numpy. Its 60 KB are inside: nothing to download. A layer that was learnt here tells the notes that somebody played from the ones that only ring.
- `levare hear` no longer takes for a voice what is left of a piano in a part with nobody in it.
- `drums.hit("hats", 0)` says which pieces there are, where it broke with a bare `KeyError`.
- The skill says what a listener singled out in a piece: the bar in which the whole band plays its way back in.

## 0.29.0 (2026-12-27)

Where whoever made the next pair of pieces stumbled. **Nothing sounds another way.**

- **`clicks` names whose effects made a jump** that nobody played, or says that it was a bus or the master.
- `clashes` and `rubs` say when one of the two notes is still held from a bar before: the fault is there and not where it rubs.
- `levare see` calls a drum that is under another by the name of its part, `snare_rock`, and no longer writes `snare` twice.
- `levare hear --whole` says who plays too. With a voice over them it names fewer than when it takes the recording apart, but it is a matter of seconds for a stem.
- `levare apart FILE --to FOLDER` puts `NAME-parts` in the folder. Two songs in the same one wrote over each other. The parts have one channel, and it says so.

## 0.28.0 (2026-12-27)

A sax was put in that piece, and the one who asked for it heard something from the East. Part of it was in the notes. The rest was who played them: alone, the new ear gives `Weresax` 5 % of being a sax, and it was the one that the skill sent everybody to.

**One thing sounds another way**: the lead of what `levare hum --song` writes, which is a recorded tenor now.

- **`levare audition` ends with who the ear takes an instrument for**: `sax 45%, trumpet 24%`. Of the seventeen that the skill names for a piano, a guitar, a sax, strings, a trumpet or mallets, it knew them all but that one, and `evals/named_can_play.py` holds them to it.
- The skill names the recorded tenor, with vibrato on the notes that stay and without it on the ones that run: together in a phrase the ear says sax at 96 %, and at 90 with nothing left over 2.5 kHz.

## 0.27.0 (2026-12-27)

Two pieces were made after a song with everything in its place, the chords, the tempo, the drums, and the one who asked for them missed one thing: the sax. `levare hear` had never said that there was one.

**Nothing sounds another way.** What changes is what is heard.

- **`levare hear` takes a recording apart before it listens**: drums, bass, voice and the rest. The chords and the tune are heard without whoever sings over them. With a singer 3 dB over the band, on 24 recordings, it writes 47 % of the tune and not 34, 81 % of its silences and not 65, and the key of 83 % and not 62. Where nobody sings the tune is the same, the chords go from 72 to 76 % and the key from 68 to 82, on 22 others. A flute that is taken for a voice goes back to the band.
- **It says who plays**, section by section and in which bars: accordion, banjo, cello, clarinet, flute, guitar, mallets, mandolin, organ, piano, sax, strings, synth, trombone, trumpet and ukulele. And whether somebody sings or raps, and where. Each part has its row of digits.
- **`levare apart FILE`** writes the four parts as files.
- The two networks that do it, HTDemucs and EfficientAT, are worked out with numpy, with no other library. Their weights are 104 MB, and `levare setup` brings them; **whoever has Levare already runs `levare sounds ears`**. A song of two and a half minutes takes 72 s on 16 threads the first time, and 7 s from then on. `--whole` hears it as before, in seconds.
- The skill asks first which sound people would know the song by.
- `evals/heard_is_written.py --voices FOLDER` has forty people sing over the examples: heard whole, their tunes fall from 49 % to 18, and taken apart they stay at 49.

## 0.26.0 (2026-12-26)

Whoever made the music of that game went on with its short pieces, eight for each of its four versions, and cut them out by hand with a script. No more.

**One thing sounds another way**: the first 5 thousandths of a second of every piece.

- **`produce(..., cues=True)` makes a short piece of each section**, for a game or a video: a win, a miss, a prize. Each comes out alone in `cues/`, in WAV and OGG, with all of its tail and nothing of the one before. The band stops after each section until the room is quiet, so there is no need to write a rest at its end. `NAME-cues.json` has the second where each one begins in the file that has them all, how long it is and how loud, for a page that plays them from one MP3. The run warns if one still rings where it is cut.
- **A piece no longer begins with a step in the wave.** A bow or a slow bass starts some hundredths of a second before its beat, to be there in time, and at bar 1 that was cut dry: one of four pieces began at 9 dB under full scale in its first sample. It is let in now. A drum on the first beat keeps all of its stroke.

## 0.25.0 (2026-12-26)

Eight pieces were made for a game with this skill, and whoever made them wrote down nine places where they stumbled. All nine were so.

**One thing sounds another way**: a piece that asks for `heard`, in the parts that play loud in one section and soft in another.

- **`produce(..., loop="chorus")` makes music that goes round for ever**, for a game or a page. The band goes on into the next turn under what still rings, and the two are sewn where they sound the same, far from the bar line. The run says from which second to go back to which and measures the seam. One turn alone comes out too, in WAV and OGG, and the stems go round at the same place.
- **`levare hear` finds the first bar more often**, 84 % of the recordings that it never heard and not 78 %. It could be half a beat off through an introduction full of syncopation, with no doubt told, and never offered a bar that began with the file.
- It writes A flat major, with its chords, where it said G sharp major with E#m and B#, and names the notes of the bass by the key.
- **`heard` keeps to the digit where the part is played out.** The toms of a loud fill came out two digits over what was asked, for the few soft strokes that they had elsewhere.
- **`clicks` names the part**, and an attack is no fault: a clap or a shaker whose first sample jumps was one when it fell in the middle of the band. So was a piece that began with a blow at its first sample.
- **`Sfz(..., release=0.3)`** puts a hand on what rings too long. The vibraphone rang for seconds after a short note.
- **`genre="bigband"`**, measured on 35 records. The one that was there for jazz is a trio, 12 dB darker in the bass and 8 in the highs.
- Eleven more kinds of chord: `9sus4 13sus4 69 m69 maj13 m13 7b5 7#5 7#11 maj7#11 7b13`.
- The files of a piece have its title without accents: `gran-plato.wav`.

## 0.24.0 (2026-12-26)

Seven songs were given as references for beats, and four pieces made after the first two. This is where whoever made them stumbled.

**One thing sounds another way**: a bend or a `control` on a Surge patch.

- **A bend on a synth goes where it is written.** The host of the plugin only heard the wheel once in each sixth of a second, so a fall of two tenths was two steps, and a vibrato almost none. It hears it 750 times a second now, and a wide bend has as many steps as it needs. A kick whose pitch falls from 160 Hz to 41 is a line. Samplers were always right.
- **`levare hear` writes down the beat of a recording**: how many bars it takes to come back, the kick, the snare and the hats in sixteenths, with how loud each is, the bass, and how much it swings. Whoever sings or raps over it is left out. At a fast tempo it says how to count it at half.
- **`chop(tune=-25)`** leaves a record a hair out of tune, as the ones that loops are taken from, and in time. In a line of a record each note lasts until the next one: it left a hole of a twentieth between two.
- A part that is left with no notes, as the toms after a `stop`, is told and goes. It stopped the run.
- `levare find rim` finds rims and no marimbas, `find hat` no `What`, and the name of a drum is answered with how to strike it.
- An MP3 given as a reference no longer fills the screen with complaints about its tags.
- The skill explains `grid`, `gate` and what `clear` does not say, and has a row for slow trap.

## 0.23.0 (2026-12-26)

Two of the six pieces made to order were beats for a rapper, and were refused: smooth, where heavy was meant. This is what the next two needed, and what the one that was chosen did.

- **The skill asks for the idea before the score.** Of three pairs of pieces, a listener chose blind the one whose maker had first written down the one thing to be remembered in two, a piano and a beat. In the third, a hard techno, the other won by far, because it had a whole form round its idea, and the step says so.
- **`chop()` presses a record and cuts it up**: some bars of another song, played and mixed by a band of its own, come back as an instrument that plays them from any beat. With `pitch=4` they are played higher and faster and turned slower, as on the first samplers, so all of it is heavier and in the key that was written.
- **`loop()`** has what is written go round to the last stroke the same, **`drums.layer()`** puts the drum of one kit under that of another, and **`fx.scratch()`** is a hand on the turntable.
- **A part between two drum strokes is no longer taken for a lead.** `heard` measured each instant by itself, so in a beat a sound 24 dB under the band was in front, and a snare asked for at 8 came out buried. It counts what stays in the ear now. A piece that asks for digits is mixed another way: by less than 2 dB in a dense techno, and by up to 13 in a beat, where the loop comes up. On the three examples its faders are now 1.4 dB from the ones that were set by hand, and were 1.9. Its table reads up to one digit lower. A piece with its faders set by hand is the same to the bit.
- A `|` in a line that is not where a bar ends is told, with its bar.
- The skill has a chapter on beats made of loops, a row for the hard rap of the west coast, and what the kick and the snare of each kit are made of, measured.

## 0.22.0 (2026-12-26)

- **`fx.sampler()` is the sound of the first samplers**, the ones that hip hop of 1990 was made on: 12 bits, 26 kHz, a record taken in too fast and played back slow, and the images that no filter took out. It is for a kit or a loop that has to be dirty and not only darker.
- **`fx.vinyl()` is the record that the loop came from**: its pops and its hiss, the same every eight turns, where the loop plays.

## 0.21.0 (2026-12-26)

Six pieces were made to order with this skill, two each of a piano, a hard techno and a beat for a rapper, and whoever made them wrote down where they stumbled. This is what they found.

**Two things sound another way, and a piece that uses them will change when it is played again**: what is set on a Surge patch, and bends on some instruments.

- **`Surge(set=...)` had never been heard.** The patch landed a moment later and wiped it. Twenty settings out of twenty did nothing; now each is where it was put. A piece that has some will sound as it was meant to, which nobody has heard yet.
- **A bend is as many semitones as you write, in any instrument, up to 24.** On the tenor saxophone a semitone was two and a half, on some guitars six and on others it went up in place of down, and past two it stopped without a word. Vibrato from `breathe(shakes=True)` was as wide. `bend_range=` is gone from `song.track`: nobody has to know. A bend also takes the place of the vibrato under it.
- **`Surge(..., glide=120)`** slides between the notes that touch: a whistle, an acid bass, a siren.
- **`track.pedal(0, 4, 8)`** is the right foot of a pianist.
- **`fx.space(name, decay=3)`** makes a room last three times as long. Over 1 it used to stop with an error.
- **`voiced("G13", near, wide=True)`** parts the notes that rub, as a pianist does with chords of five notes or more.
- The MIDI files say how far the wheel goes when a bend needs more than two semitones, so another program bends as much, and a file from outside that says it is read so.
- `levare run` leaves what it said in `report.txt`.
- A fader found from a digit goes 6 LU up at most. A part that hardly sounds asked once for 80, and the others went down to let it. The run says that it does not get to its digit.
- `clicks` says when each one happens, and no longer takes the strike of a distorted kick for one.
- `levare see` shows the rests that it hid, names a chord by the only third that sounds, and takes the lowest part for the bass: a hand of roots and fifths under a tune was major whatever the tune said.
- `levare show` says how many notes a patch plays at once and whether it slides, and `levare audition` no longer calls out of tune a key that is heard in another octave.
- A parameter that Surge does not have is answered with the ones near it.
- The skill has digits for the mix of hip hop, a line for boom bap, G-funk and hard techno, and how long each hall lasts.

## 0.20.0 (2026-12-26)

**Run `levare setup` once more after this one.** It builds the sampler again and packs the sounds that you have, without downloading them: some four minutes. Until then everything works, and takes the room that it took.

- **A piece is made in a quarter of the memory, and is the same piece.** Nineteen parts of two minutes, from nothing, went from 1,260 MB to under 300, and no longer grow with the number of parts. Every stem and every master of the three examples comes out the same to the last bit. It is made inside 300 MB with nothing to spare; the version before stopped at three times that.
- **The sounds take half the disk**: 7 GB in place of 15, and 5 in place of 9 for `core`. Each file was read back and compared with the original, and all 320 instruments play the same.
- The sampler reads each recording as far as it is played, and a synth hands over its take in pieces.
- `levare check` takes 95 MB and not 319. Each command loads what it uses and nothing else: `show` and `feel` answer in half the time.
- A script that loads numpy before levare no longer has sixteen threads that burn the processor while they wait for each other.
- If a part cannot be mixed for lack of memory, it says which one.

## 0.19.1 (2026-12-26)

- **The advice on tunes was wrong, and is put right.** 0.19.0 told an agent to take the rhythm of its tune from `rhythm` and to answer every sign of `square`. One of the songs was written again that way and compared blind with itself: the listener chose the first by far. Its tune had 27 notes where the new one had 38, and breathed. Now the skill asks for a motif written by hand, short, with a long note and a rest, and `square` says what is rare and does not call it a fault.
- **Two parts that rub are found wherever in the bar they do it.** `clashes` looked at the first beat only. `rubs` says which notes of two parts stay a semitone apart for 0.7 seconds or more, with the bar, and leaves alone the colour of a chord and a note that is early for the next one.

## 0.19.0 (2026-12-26)

- **`levare feel` says what gives away that a machine wrote it.** Twelve things are counted in the score and in 8,589 songs that people made. What agents write turned out to be square: nothing comes in before its bar, no note is said twice, each bar has the rhythm of the last, and the whole band changes on the same line. Each sign says how much there is, what people do, where it is worst and what to do.
- **`rhythm("abac abad", "pop")` gives a tune its rhythm**, learnt from how people place their notes, in pop, folk and jazz. A letter for each bar, a breath after each phrase. It leaves the beat, leans over the bar line and shares out its notes as they do, and `mould` finds the pitches.
- **`push` and `stop` lay a hand on the whole band**: all of it comes in half a beat before a bar and holds over it, or is quiet for a beat but for one.
- A note may last a fraction of a beat, `C4:1/3`, in every text that has notes.
- A MIDI file whose key is written wrong, one in five hundred, is read and no longer stops with an error.

## 0.18.0 (2026-12-26)

- **A stronger note is louder, in every instrument and by as much.** Free libraries level each of their layers, so in the blue bass a note of strength 64 came out 11 dB under one of 63, and in two of the examples the bass was softer where it was written harder. Now each instrument is measured at some twenty strengths, once, and each note is given what it lacks: twice the strength is 12 dB, as in a piano. In the ten that needed it, of the nineteen that the skill names, the notes were 5.0 dB off what was written and are 1.4. Organs and harpsichords do not answer to the hand, and the timpani, whose layers change from key to key, are left as they were.
- **And in every piece of a drum kit.** In the rock kit a ghost note of the snare was 4 dB under a stroke, and now it is 17, as somebody plays it. In the jazz kits the closed hat leapt 11 dB between two strengths, and it does not. A human drummer is heard with their own hands.
- Basses, guitars, the sax, the Rhodes and the drums sound another way in a piece that you made before: play it and listen. `evals/stronger_is_louder.py` measures all of it.
- One soft note in four of the double bass was mute from G#3 up: its library forgot to say the turn of a sample.
- Two pieces that are played at the same time do not trip on each other when both clean the cache.

## 0.17.0 (2026-12-26)

- A desk where every part is over the reference is not mixed: whoever writes `Channel(8)` for a digit is told that it is `Channel(heard=8)`.
- **The same score is the same sound, to the bit.** A synth was a little different each time that it was played again, some tenths of a decibel up or down, because Surge XT draws its chances from the hour. Now it takes them from the score. The parts for synths are played again once. `evals/same_twice.py` plays 64 instruments three times.
- **A guitar alone has the root in the bass.** `pick` moves the thumb to the string where the root of each chord is, as people do: eight chords of ten begin with it, nine in folk and in rock, and it was six. With `low="D3"`, when somebody else has the bass, it chooses as before. `own={"G": "320033"}` gives it your grips.
- Tambourine, shaker, congas and the rest are in every kit: the vintage and the rock one borrow them.
- `d.groove(..., pieces={"ride": "hat", "kick": ""})` plays a human performance on other pieces, or without some.
- A control that an instrument does not answer to is told, with what to do in its place. It was silence.
- `levare audition NAME --cc 100=115 --switch C1` hears an instrument as the song will have it, and `levare show` lists the controls that have no name.
- `levare find` leaves out three files that are parts of others and alone make no sound.
- The picture draws the genre of the piece, whichever it is.
- "Holds G3 for 1 s, and there its recording stops at 2" says now for how long the recording is good.

## 0.16.0 (2026-12-26)

- **`pick(guitar, at["verse"], "Am7 | D9 | Gmaj7 | Cmaj7", "bossa")`** has a guitarist play your chords, in bossa, funk, jazz, rock or folk. The strokes are of six people, 180 accompaniments, with their time and their strength. The left hand is solved on the neck, and no grip asks for more than four fingers.
- **`shapes("C | G | Am | F")`** gives the grips that people choose, `x3201x 32003x x0221x`, and their pitches, for a strum of your own.
- `levare feel` and `levare run` name a chord written for a guitar that no left hand can hold.
- `levare audition` says that a note goes round after its recording only when it does.

## 0.15.0 (2026-12-26)

- **A note can be held for longer than its recording.** A horn of 4.5 seconds holds for a minute: where a part asks for it, each sample is given a loop between two places where its wave is the same, and nothing is heard at the join. What fits in its recording plays as before, to the byte. `evals/held_notes.py` measures it on twelve instruments.
- **A desk that does not fit is told before anybody plays**, in a sentence: a send to a return that is not there, which was silent until now, a bus, a duck, a section, a genre or a file in `like`. `levare feel` says it too.
- `song.form` gives whole beats, so that `range(at["verse"], at["chorus"])` works, and does not take two sections with one name.
- The hall is heard to its end after a last note of samplers alone. In a piece like that the master differs from before by a thousandth, 62 dB under the music.
- A duck from a part that nobody plays does nothing, and does not stop the mix.

## 0.14.0 (2026-12-26)

- **`Master(like="theirs.mp3")`** takes a piece to the tone, the width and the loudness of a file, in place of a genre: 6 dB at most, the middle and the sides each on its own, and the bass never wider.
- **`levare check FILE --like OTHER`** measures one file against another: tone, bands, width, dynamics and loudness, with both spectra in the picture. In `levare run` with `like`, each band that is far says which parts live there.
- `levare hear` says how many LU each section is under the loudest one, as an `arc` takes them.

## 0.13.0 (2026-12-26)

- **`levare spot FILM`** looks at a film, finds its cuts and the titles that come in without one, and solves the tempo that has them fall on the beat: which bar and beat each is on, with the tempo bent by 3 % at most between them, and what other tempos would do. For each bar, how much moves, how light it is and how loud its own sound is. `--picture` draws what is seen after each cut and along the long shots, with its bar.
- In a score, **`film = spot("clip.mp4")`** gives `film.song("Title", "D minor")`, with that tempo and that length, and `film.beats[3]`, the beat of the third cut; `film.beat(5.0)` is the beat of any second. `produce(..., film=film)` also leaves the film with the music on it, under its own sound where it has any, and `levare feel` and `levare run` name the cuts that the music does not see.
- **`Desk(arc={"verse": -6, "build": (-8, -2), "chorus": 0})`** says how loud each section comes out, in LU under the loudest, whoever plays in it. `scenes` moves the faders; an arc is met, within half a LU.
- `levare feel` and `levare run` say which notes are held for longer than their recording lasts, and `levare audition` when each key stops or dies away.
- `levare audition` does not call a drum out of tune, a part that is not `tuned` clashes with nobody, and `levare show` knows the synth patches.
- `levare find` says what to look for when nothing has that name.
- A part that left the piece takes its stem and its MIDI file with it.
- A song without sections is produced, and does not end in a traceback.

## 0.12.0 (2026-12-26)

- **`levare see SONG.py chorus`** writes down what each part plays, bar by bar, in the same words that a score is written with: the notes that `mould` found, the chords as a pianist broke them, the steps of the drummer. Under each line, a digit for the strength of each note, how late it falls and how much it swings. Over all of them, the chords that sound. What it prints can be changed and written back.
- **`levare see their.mid`** does it with any MIDI file, also with those that swing or that are late as a whole. In a score, `read("their.mid")` from `levare.midi` is a `Song`: give each part an instrument, and it is played, mixed and mastered as any other.
- **`levare run` leaves the whole piece as one MIDI file**, with its bars, its tempo, its key and its sections, that a sequencer opens in its grid. The drums of any kit go out in the keys of General MIDI. The parts alone are in `midi/`, as before.
- The chords of a score are named by a reader that learnt from people who wrote them down: over a bass that walks, without a root, or broken.
- What is not a song file is refused with a sentence, and not with a traceback.

## 0.11.0 (2026-12-26)

- **`walk("Dm7 | G7 | Cmaj7 | A7", "C")`**: a bass that walks as double bass players do. Its taste was learnt from 48 lines that people wrote down and checked, and the solver finds the way through your chords. In `mould` it is one more style, `"walk"`.
- **`comp(piano, beat, chords, key, busy=3, off=7, lead=lead)`**: the left hand of a jazz pianist. It comes down when one of 360 passages of trio pianists did, in the rests of the lead, and plays your chords without their root, moving as little as it can.
- **`Resolves()`**, a law for solos: a note from outside passes, and does not stay.
- `breathe` never makes an accent softer, nor a ghost louder.
- `levare feel` and `levare run` say which part does not swing with the others, which track has no channel, who plays in the bands that are far from the genre, and how long the piece is. A bar with too little tune to tell has a `-` in `clear`.
- A channel for a part that does not play does no harm, and `drums.kick` is the track of the kick.

## 0.10.0 (2026-12-26)

- **`levare hum FILE`** writes down a tune that somebody hums, sings or whistles alone: its notes, its rhythm, its bars, its key and the chords that would carry it. It writes the notes that were meant and not the ones that came out: a voice goes off, and what people usually sing tells what it wanted. It says how sure it is of the bars, and `--beats 3`, `--bpm N`, `--one SECOND` and `--key` tell it.
- **`levare hum FILE --song NAME.py`** makes a song file out of it: the tune on a sax with a piano, and then with a band. All of it is there to be changed.

## 0.9.0 (2026-12-25)

- **`Channel(heard=9)`**: a mix out of digits. You say how much each part is heard, 9 in front and 1 behind, and Levare finds the faders for how the ear covers one sound with another, section by section. `heard={"": 4, "solo": 9}` brings a part forward where you want it.
- **`levare run` shows who is in front**: the table `heard`, a digit for each part in each section. It warns of parts that nobody hears, and of a place where too much is asked to be in front.

## 0.8.0 (2026-12-25)

- **`levare hear`** listens to any recording and writes down its tempo, bars, key, chords, tune and form, in the words that `mould`, `progression` and `track.line` read. It says how sure it is of the beat and what else it could be, and `--one SECOND` and `--bpm N` tell it. In a score, `hear("song.mp3")`.
- **`levare run` says how much of the tune can be followed in the mix**: a digit for each bar in the row `clear`.
- A note before the start of a piece, and a chord with a kind that does not exist, say so.

## 0.7.0 (2026-12-25)

- **`accompany(piano, beat, "Am7 | D9 | Gmaj7 | Cmaj7", busy=3, broken=8)`**: a human accompaniment for the chords that you write. Levare takes one of 360 passages that pianists played, and carries each finger to your chords by the shortest way, with its rhythm, its voicing and its strength.

## 0.6.0 (2026-12-25)

- **`levare find --sounds "dark slow wide"`** finds instruments by how they sound, and `--like` finds what is nearest to another one or to a note in a recording. All 3,300 were played and measured in ten ways. `levare feel` prints the same ten digits for each part of a piece.

## 0.5.0 (2026-12-25)

- **`drums.play(beat, 8, kick="X..x..x...x.....", fill=True)`**: a human drummer plays the pattern that you write. Levare looks for the bars that come nearest to it among 500 performances, and lays yours with that person's strength, time, ghost notes and fill. What you do not write is up to them.

## 0.4.0 (2026-12-25)

- **`breathe(song, "lead")`** plays a flat line as people do. It finds the phrases and moves the strength of each note, how long it is held, how late it falls in jazz and, with `shakes=True`, its vibrato. The numbers were measured on 500,000 notes of jazz soloists and pop melodies.
- **Hairpins on what is held**: `fx.swell((beat, dB), ...)` for strings, brass and pads. The highs grow a little more than the rest, as they do in the samples when somebody plays harder.
- **Time that gives**: `song.ritard`, `song.hold` for a fermata and `song.sway` for rubato, over whatever tempo map is there. `swinging(bpm)` is the swing of a jazz soloist.

## 0.3.0 (2026-12-25)

- **Melodies with holes.** `mould("E4:1.5 _:.5 _ _ | _:3", chords=...)` finds the notes that obey your laws: a bar that echoes another, one peak and where, no wild leaps, a canon with itself. The solver is exact: it says how many lines obey and, when none does, the fewest wishes that cannot live together. `again()` fits a tune to other chords with as few new notes as can be.
- **Chords and voices.** `progression("Em | _ | _7 | B7")` fills in a harmony, or finds a new one under a melody. `voices()` spreads chords over a choir or a string section with no parallels and the least movement.
- **`levare feel`** reads a score bar by bar, without playing it: tension, distance from home, roughness, surprise, height, bustle and loudness, a digit each. `levare run` prints the same from the master.
- The taste behind it was learnt from 2,300 folk tunes, pop songs and jazz solos, and the chords of 800 hits. It takes 28 KB.
- `levare feel` also finds the notes that an instrument cannot play, by their names, before anything is rendered. Clashes say which notes.
- Glockenspiels sound at the octave that is written, as the rest: take out the `transpose=-12` that they needed.
- `produce(lead=...)` takes several tracks, when the tune passes from one to another.
- A third example, One Thread: a tune that is its own shadow, two bars later.

## 0.2.2 (2026-12-25)

- The picture is drawn by Levare itself, in a quarter of the time. Matplotlib and the eight libraries that came with it are gone, and with them Pillow and its CVE-2026-137940, which had no fixed version. Levare never ran the code at fault.
- In the picture, loudness has a strip and a scale of its own under the waveform.

## 0.2.1 (2026-12-25)

- A command whose output is cut, as in `levare find sax | head`, ends in silence and not with a trace.
- `levare setup` builds the sampler again when an update changes how it is made. Nothing has to be deleted by hand any more: run it once to have the lighter sampler of 0.2.0.

## 0.2.0 (2026-12-25)

The same sound, from a fraction of the machine. Every stem of both example pieces is the one of 0.1.1, give or take the last of its 16 bits.

- A piece of two minutes and 19 parts is mixed, mastered and exported in 8 s in place of 42, and played from nothing in 11 s in place of 55, with less than a third of the memory.
- `find`, `show` and the other commands that only look answer in a fraction of a second.
- `levare setup` downloads 34 MB to build the sampler in place of 836, builds and downloads at once, leaves nothing behind, and does not start more compilers than fit in memory.
- The sampler loads less of each instrument: a drum kit takes 300 MB in place of 540. To have it where Levare is already installed, delete `~/.local/share/levare/bin/sfizz_render` and run `levare setup`.
- Surge XT plays from a home of its own: it leaves no folder among your documents, and a synth part starts in a tenth of a second.
- Takes keep their silences as holes, and the cache stops at 3 GB in place of 6.
- `render` hands over a mapping that reads each take when it is asked for, and `mixdown` can hand over each stem when it is done.
- pyloudnorm is no longer needed.

## 0.1.1 (2026-12-25)

- The MP3 stays under the true-peak ceiling of the master. The codec used to lift some peaks over it, by up to half a decibel in the example pieces.

## 0.1.0 (2026-12-25)

The first release: music written in code, played by real instruments, mixed, mastered and measured.

- A score in code: sections, chords, voicings, swing, bends, tempo maps and MIDI.
- Players: 15 libraries of recorded instruments through sfizz, Surge XT, and human drum performances. The octave and the attack of each instrument are measured and corrected.
- A desk with sends, buses, ducking, scenes and a master at a loudness under a true-peak ceiling, with effects of its own under MIT.
- `levare check`: measurements and a picture of any mono or stereo file that FFmpeg reads.
- `levare setup`: the players and the sounds, pinned and verified, without administrator rights.
- A Claude Code plugin with the skill, its references and two complete pieces.
