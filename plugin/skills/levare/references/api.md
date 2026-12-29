# Reference

Beats count from 0. Pitches are `"E4"` (C4 is 60) or numbers, and `pitch("E4")`, of `levare.score`, is the number. Velocity 1 to 127, and in every instrument twice as much is 12 dB: 90 speaks, 64 is 6 dB under it, 45 is a ghost. Organs and harpsichords do not answer to the hand.

## Song (`levare.score`)
- `Song(title, bpm, key, beats_per_bar=4, tempo=[(beat, bpm), ...])`: the tempo changes at each of those beats, in a step. `beats_per_bar=3` for a waltz and for 6/8, whose eighths are of 0.5, and then `beats=3` in `mould`, `progression`, `voices` and `changes`
- `at = song.form(("verse", 8), ("chorus", 8))` gives the first beat of each section. Names must differ.
- `t = song.track("name", Sfz("...") or Surge("..."), late=ms, swing=ratio, grid=beats)`
- `t.note(beat, "E4" or ["E3", "G3"], beats, velocity, shift=ms)`
- `t.line(beat, "E4:1.5! G4:.5 -:1 | C4+E4:1? B3:2~", velocity, gate=0.95)`: `gate` is how much of its beats a note sounds, all of them in a record of `chop`; `!` accent, `?` ghost, `~` joined to the next (another pitch touches it, the same one is held on as one note, over a bar line or into the next `line`), `-` rest, `+` together, `|` where a bar ends: it changes nothing, and the run says so when it is not there, `C4:1/3` a third of a beat
- `up=12` in a `line` plays all of it so many semitones higher, and `up=-12` lower
- A letter after the beats is an ornament: `D5:1t` a trill, `m` a mordent, `c` a cut, which is the note above for an instant where it begins, `r` a roll, `g` reached from below, `k` a sob, that breaks it off upwards. They go by the clock and not by the beat, with the note beside it that the line has. What is blown or bowed does them in one breath, with the wheel, and the rest strikes them. `D5:1!m~` goes too
- `t.strum(beat, notes, beats, velocity, ms=16, up=False)`, and `t.strums(beat, grips, "b.dua.du", step=0.5, velocity=90)` for whole bars, a grip for each: `D` down over all the strings, `d` plain over the thin ones, `U` `u` up, `x` damped, `b` the lowest string alone, `a` the next one, `1` to `6` one string that rings until it is plucked again, `1` the highest of the grip, `.` lets ring, `-` stops. `|` parts bars, that go round
- `t.bend((beat, semitones), ...)`, up to 24 either way and the same in every instrument: `t.bend((b, 23), (b + 0.2, 0))` on an E1 is a kick that falls from 160 Hz to 41; `t.control(cc, (beat, value), ...)`; both are curves
- `t.pedal(beat, beat, ...)` is the right foot of a pianist: down at the first, changed at each of the next, where the harmony changes, and up at the last
- `t.copy(start, end, to)` brings a passage back
- `t.notes` holds what is written, to be read or changed: `note.start`, `length` in beats, `pitch`, `velocity`, `shift` in ms
- `swing=2` moves what is written on the half beat, `.5`, and what is on thirds stays. `grid=0.5` moves the sixteenths, `.25` and `.75`, and leaves the eighths. Give the same to every part that plays with the drums, `Drums(song, "jazz", swing=2)` too. Without it they fall apart, and `levare feel` says so
- Time that gives, once the form is there: `song.ritard(start, end, to=0.6)` ends a piece, `song.hold(beat, beats=1, times=2)` is a fermata, `song.sway(start, end, every=16, much=0.06)` is rubato, a phrase at a time. No drum loop under them. `song.hurry(start, end, to=1.3)` is a dance that runs away: a little more in each beat, and it stays there
- `chord("F#m7b5", octave)` knows 36 kinds, from `5` to `13sus4`, `69`, `maj13` and `7#11`: a wrong one is answered with all of them. `voiced("Am9", near, low, high)`: near is the last voicing. With `wide=True` it parts the notes that rub: for chords of five notes or more, that closed are half a scale side by side. `most=3` or 4 is how a guitar or a keyboard chops in a band: it leaves out who says least, the root and the fifth first, and nobody rubs: `voiced("Am9", near, 57, 79, most=3)` is C G B

Melodies with holes, laws, canons, harmonies and voices (`levare.clay`, `levare.laws`, `levare.harmony`): [clay.md](clay.md).

## Instruments (`levare.engine`, `levare.drums`)
- `Sfz("part of the path", switch=key, controls=((cc, value),), transpose=0, release=0, fingers=1, player=0, glide=0, short="")`: `release=0.3` is a hand that stops each note, in so many seconds, when its length is over. For what rings on whatever you write, as a vibraphone does; with `t.pedal` it rings again. `fingers=3` is for an instrument with one recording for each note, a nylon guitar, a trombone, a fiddle: a note that is struck again comes from the key beside it, as tuned and as loud, and not from the same recording. Ask for it in every part that repeats notes: strummed chords, tremolo, a riff of horns. `player=1` and `player=2` begin with another of the three: for each of a section that plays in unison, or two trombones are one that is louder. The run tells which ones with `again` and `twins`
- `Sfz("ClarinetSus", short="ClarinetStac")` plays the notes under 0.3 s with the recordings that were made short, as loud as the others, in the same part and the same channel. What is tied with `~` stays in one breath. `levare show` says who has a brother like that, and the run asks for it with `tongue`
- `Surge("Pads/Name", set=(("a_filter_1_cutoff", 0.6),), transpose=0, glide=0)`: any parameter on top of the patch, from 0 to 1. A patch has two halves, `a_` and `b_`, and most use the first. The ones that serve most: `a_filter_1_cutoff`, `a_filter_1_resonance`, `a_amp_eg_attack`, `a_amp_eg_decay`, `a_amp_eg_sustain`, `a_amp_eg_release`, `a_osc_1_unison_detune`, `a_noise_volume`, `a_highpass`. A wrong name is answered with the ones near it
- `glide=120`: one voice, that slides for so many milliseconds between notes that touch, as `"G4:1~ D5:2"`, and strikes the ones that do not. For a whistle, an acid bass, a siren. An `Sfz` has it too: `Sfz("808 Bass", glide=80)` for the slides of trap, a slide guitar, a voice. It is one recording that is taken to the other notes, so a few tones are well, and an octave only in a bass that is nearly a sine
- `d = Drums(song, "vintage", {"kick": "rock"}, late=0)`, or `jazz`, `jazz-full`, `rock`, `brushes`, and the machines `808`, `909`, `eighties`, `dembow`: tracks `kick snare clap hats toms cymbals percussion`, each one there once it is played, a side stick and a rim in that of the snare, as `d.kick` or `song.tracks["kick"]`, and each with its channel. A human drummer adds the ones that you do not name: give channels to all, the ones that do not play do no harm
- A piece can come from anywhere, with the key that it is struck on: `Drums(song, "909", {"kick": (Surge("Databroth/FX/Kick"), "G1"), "hat_open": (Surge("Hat Electro"), "C2")})`. `levare find surge snare --like REF-parts/drums.flac@74.7` says which one and on which key. It has a track with the name of the piece, `song.tracks["hat_open"]`, and all that a kit does plays on it
- `d.steps(beat, step=0.25, kick="X...x...", snare="....X..g")`: `X` 112, `x` 92, `o` 70, `g` 34
- Pieces, for `steps` and `hit`: `kick snare rimshot sidestick hat hat_open hat_pedal tom_high tom_mid tom_low crash crash2 ride bell splash`, `china` in the rock kit, and `tambourine cowbell bongo_high bongo_low conga conga_mute conga_low timbale_high timbale_low cabasa shaker claves guiro triangle`, which the vintage and the rock kit borrow from `jazz-full`. `clap` is of the machines, and the others borrow the one of the 909. `snare_tight` is of the dembow
- A machine plays every piece: [what each one is](sounds.md#the-drum-machines). `X` and `x` on it are the accent and the plain stroke, and `play` gives it the hands of a person: for a grid, `steps`
- `Drums(song, "brushes")` is played with brushes, for a ballad, a bossa, a waltz, a country song. It has too `stir`, `stir_fast` and `flutter`, the wire that goes round on the snare: `d.stir(beat, beats, every=2, velocity=60)` writes the turns, and the other hand goes over it with `steps` or `play`
- `d.hit("crash", beat, velocity)`, and `d.roll("hat", beat, 1, 6, (52, 100))`: six strokes in one beat, from one strength to the other
- `d.layer("kick", "vintage", gain=0.9)`: what the kick plays, on the kick of that kit too, in a track of its own, `kick_vintage`, with its channel. After the part is written. [sounds.md](sounds.md) says what each kit is made of. Or on a sound from anywhere: `d.layer("snare", (Surge("Clap"), "C2"), name="slap")`
- `d.play(beat, bars, kick="X..x..x...x.....", snare="....X.......X...")`: a human drummer plays that. Out of 500 performances it takes the bars that come nearest and lays your pattern with their hands: strength, time, ghost notes. Lanes that you do not write are up to the drummer; `hat="-"` leaves out the hats and the ride, which are one hand, `ride="-"` keeps the time on the hats, and `tom_low="-"` leaves out all the toms. `style="funk"` asks for a kind, `fill=True` leaves the last two beats to them, `take=1` is somebody else, `step=1/3` is for triplets. A person strays some 12 ms from the beat: `loose=0.3` keeps a third of that, for a disco, a house, whatever has a bass or a machine on the beat. It returns who it was and `fit`, how much of yours they had played too: under 0.7 the feel is a guess. `kick snare rimshot sidestick hat hat_open hat_pedal tom_* crash ride bell`, one bar long or several, in 4/4, and in bars of 3 beats: a waltz, or 6/8 with `step=0.5, kick="x.....", snare="...X.."`. With `swing=` in `Drums`, how late the person was off the beat gives way to that swing, and the rest of their time stays
- Swing, played by a person: `d.play(beat, 12, style="jazz", step=1/3, ride="X..X.xX..X.x", hat_pedal="...X.....X..", fill=True)`: three steps to a beat, so it needs no `swing=`. The kick and the snare are left to them, who comment as they like
- `grooves("funk", 90, 110)` lists human performances, of rock 212, funk 63, latin 53, jazz 50, hiphop 34, soul 28, afrobeat 13, samba 10, reggae 8, afrocuban 7, punk 7, disco 5, bossa 2, country 2, highlife 2; `d.groove(row["midi_filename"], at, beats, start=0, gain=1, pieces={"ride": "hat", "kick": ""})` lays one, with the ride on the hat and no kick

## A jazz trio (`levare.trio`)
- `bass.line(at["solo"], walk("Dm7 | G7 | Cmaj7 | A7", "C", low="E1", high="G3", skips=2, heat=0.6, seed=0))`: a bass that walks, learnt from 48 lines of double bass players. The root when a chord arrives, a way to the next one, and after the last chord it leads to the first. `skips` are the light notes between beats, for every eight bars. Another `seed` for each chorus. It is a line of `mould`: `.again(...)`, `.others(5)`. `beats=3` for a waltz. Then `breathe(song, "bass")`
- `comp(piano, at["solo"], CHORDS, "C", busy=3, off=7, held=4, lead=lead)`: the left hand of a pianist under a solo. It comes down when and as hard as one of 360 passages of trio pianists, in the rests of the `lead` if you give it, announces each chord half a beat before, and plays it without its root, moving as little as it can. `low="C3"`, `high="G4"`, `velocity=62`, `take=1` for another. For a Rhodes, a guitar or an organ too. 4/4. The track has the `swing` of the band: `swing=swinging(bpm)`
- `four(guitar, at["tune"], CHORDS)`: the guitar of a swing band, three strings on each beat, felt and not heard, `heard=2`
- The bass, the hand and the drums of `d.play` are three people: let the lead rest, and change `take` and `seed` from chorus to chorus

## A pianist (`levare.pianist`)
- `accompany(track, beat, "Am7 | D9 | Gmaj7 | C G/B", bpm=90)`: a human accompaniment over your chords, one bar of four between bars, for pop, ballads and film: for jazz there is `comp`. Out of 360 passages of eight bars it takes the one that fits, and moves each finger to your chord by the shortest way: the rhythm, the voicing and the strength are of somebody who played it
- Wishes, a digit from 0 to 9 against all the passages: `busy=3, broken=8, off=2, held=7, high=4`. `broken` 9 is arpeggios and 0 is blocks, `off` is off the beat. `take=1` is the next that fits
- `low="C3"` leaves the right hand alone, for when there is a bass; `high="A4"` keeps it under the tune. `velocity=74` is its middle. For a Rhodes, an organ or a guitar too, with its own `low` and `high`
- It returns who it was, with its digits: ask for the next section with others, or the same song comes again

## A guitarist (`levare.guitarist`)
- `pick(track, beat, "Am7 | D9 | Gmaj7 | C G/B", "folk", bpm=90)`: somebody plays your chords on a guitar, in the style of `bossa funk jazz rock folk`. The right hand, its strokes, its time and its strength, is one of 180 accompaniments of six guitarists. The left hand is worked out: every grip can be held with four fingers, has the third, the seventh and the last extension that give the chord its name wherever the strings allow it, and is the one that people choose
- Wishes, a digit from 0 to 9: `busy=3, full=8, off=5, held=7, high=2`. `full` 0 plucks the strings one by one and 9 strums them all, `high` is where on the neck. `take=1` is the next that fits
- Each chord has its root in the bass. `low="D3"` leaves the low end to a bass, and with it that care
- `own={"G": "320033", "Cadd9": "x32033"}` gives it your grips for those chords
- It returns who it was, their digits and the grips, `[("Am7", "5x555x"), ...]`
- `shapes("C | G | Am | F")` gives the grips alone and their pitches, for `strum`: `for (at_, _), (tab, keys) in zip(changes(CHORDS), shapes(CHORDS)): guitar.strum(beat + at_, keys, 4, 80)`. `shapes(CHORDS, 4)` uses the four high strings, `fret=7` goes up the neck
- `levare feel` names a chord on a guitar that no left hand can hold

## The band (`levare.band`)
A hand on all the parts, once they are written and before `breathe`:
- `push(song, at["chorus"], at["chorus"] + 16, by=0.5, but=["lead"])`: the band comes in half a beat before each of those beats and holds over it. What begins on the beat begins before, what it meets gives way; of a kit, the kick and the crashes. `but` are the ones that wait. `by=0.25` in funk. Two or three in a chorus, where the tune does it too, and not on every bar
- `stop(song, at["chorus"] - 1, 1, but=["fiddle"])`: nobody plays for a beat, but one. The loudest thing before a chorus. A note that begins in its last beat and is held past it stays: it announces what comes
- `loop(song, 0, 8, at["outro"])`: what is written in the first 8 beats goes round until there, the same to the last stroke, a take of `d.play` too. Write the loop, call it, and then what goes over it
- `harmony([trumpet, second, (trombone, -12), low], at["mambo"], LINE, CHORDS, velocity=96)`: a section that moves as one. The first track has the line; each of the next, the nearest note of the chord a third or more under the one before; a pair plays the tune itself so many semitones away, and who comes after goes under that. For horns, two guitars, voices or strings. `up=2` takes the tune and its chords a tone higher, for the last chorus, in `brass` too and in `line`
- `harmony(..., slide=[4, 12])`: into those beats of the line the whole section comes from a semitone under. The note before has to be there
- `brass(trumpets, trombones, at["shout"], LINE, CHORDS)`: the shout of a big band, the trumpets close together and the trombones with the same chord an octave under. `catch(drums, 4, 5.5, crash=[8])`, after `d.play`: the drummer plays the hits of the band with it
- `t.shake(beat, by=1.6, every=0.46)`: the held note that begins there trembles wider and wider, the first trumpet at the top of a chorus
- `t.fall(beat, by=-6, over=1)`: the note that begins there drops off its end and fades, as a horn section lets go of a long one; the next one has to leave room. `t.scoop(beat, by=-1, over=0.12)`: it is reached from below. Two or three in a chorus. Neither on a piano

## Metal guitars (`levare.heavy`)
Two guitarists that play the same, one on each side, over a real palm mute:
- `g = guitars(song, low="D2")`: tuned down to a D. `E2` is the usual one and `B1` a guitar of seven strings
- `hits = g.riff(at["riff"], "x6 Eb/2 x4 F/2 Eb/2 | x6 Eb/2 Bb/3 x1 A/4", bass=bass)`: bars of sixteen sixteenths. `x6` is six muted ones on the open string and `e2` two muted eighths, `x2@G` two on G, `F/3` a chord that rings for three, `F^/3` an octave up, `-/2` a rest, `%` the bar before again. The bass does the same an octave under. It returns the beats where the hand comes down: `for b in hits: drums.hit("kick", b)`
- `Desk({**g.channels(heard=7), "lead": ...}, {"room": ...})`: hard to each side, each through an `fx.high_gain` of its own. `gain=45`

## Tango (`levare.tango`)
- `walk(song, beat, "Em y | F#m7b5 s | B7 m | Em C7 3 | B7 -", gain=0, also=[bandoneon])`: the band that is the beat, on the tracks "piano", "bass" and "bow". The chords of each bar and how it walks: `m` marcato, `s` sincopa, `y` yumba, `3` three, three and two, `2` in two under who sings, `-` nobody. It returns the beat where it ends
- `drag(track, beat, "E2", long=1, velocity=104, by=5, before=0.5)`: a bow that leaves early and climbs into the beat. `fraseo(song, "bandoneon", start=0, end=None, much=1)`: the tune late and in a hurry over a band that is a clock, after `breathe`

## Flamenco (`levare.compas`)
All of it goes by the palo: `bulerias solea alegrias siguiriya tangos rumba sevillanas`. The bars of the song have its beats, 12, 6 or 4, and bulerías begin on the "12":
- `palmas(song, at["copla"], 4, "bulerias", "full")`: two people clap for four times round, on the tracks `palmas` and `palmas 2`. `"holes"` leaves the accents to the guitar, `"low"` is with hollow palms, on tracks of its own, `palmas low`, under a tune, and `"hits"` only the accents, for a stop
- `rasgueo(guitar, at["compas"], "Bb:3 C:3 Bb:4 A:2 | Dm:3 C:3 Bb:4 A:2", "bulerias", how="ABAR", capo=2, bpm=208)`: the right hand, with a figure for each bar. A and B are the usual ones, R is all rolls and leads somewhere; bulerías have C, D and E, that leave more room. The chords are grips, with the open strings of a flamenco guitar, and the capo moves them. `Sfz("SpanishClassicalGuitar", fingers=3)`
- `cajon(song, at["copla"], 4, "bulerias", "light")`, or `"full"`, with the fingers in between
- `tremolo(guitar, at["slow"], "E5:3 F5:1", "A2 E3 C4 E3", many=4)`: the thumb walks and the other fingers never stop saying the tune. `many=3` for a classical piece. No compás needed

## A salsa band (`levare.clave`)
For the salsa that is danced fast; that of the street, with the hands in front, has [a page](styles/salsa.md). All of it agrees with one clave, that is said by the side of its first bar, `side=3` or `side=2`. Count each section in pairs of bars and never change it:
- `percussion(Drums(song, "jazz-full"), at["theme"], 16, "tune", side=3)`: congas, shaker and kick, and over them the clave, the shell of the timbales and the bongo under a `"tune"`; the two bells and the guiro in a `"chorus"` or a mambo; little under a `"solo"`. A section at a time, and leave the fills to `d.steps`
- `montuno(piano, at["theme"], CHORDS, side=3)`: both hands, two bars that go round with the chords. `full=True` at the top of the song, `near="F#4"` is where it is, `then="Cm"` the chord that comes after the last of these
- `tumbao(bass, at["theme"], CHORDS, then="Cm")`: the "and" of two and a four that is already the next chord. `busy=True` in the mambo

## A record to cut up (`levare.chop`)
- `record = chop(old, old_desk, 0, 1.5, 4, pitch=4)`: writes, plays and mixes some bars of another `Song`, with its own `Desk`, and hands them over as one instrument. `C2` plays them from beat 0, `C#2` from beat 1.5, `D2` from beat 4, each until its note ends or another begins. `tune=-25` leaves it a quarter of a semitone flat and in time, as a loop taken from vinyl: a bass that has to agree with it gets `t.bend((0, -0.25))`: `song.track("record", record).line(0, "C2:8")` is all of it, and `"C2:1.5 D2:.5 C2:1 C#2:1"` is another tune out of the same bars
- With `pitch=4` the old band plays four semitones higher and faster, and the record turns slower until it is back in the tempo and the key that you wrote: heavier, darker, slower to speak, its drums too. It is what those samplers did
- Give both songs one tempo, and `old.end`. It takes a second or two each time that the file is read. The key of a chop is no note: `feel` and `see` leave it out of the harmony, so think of what the bass plays under it

## Breath (`levare.breath`)
- `breathe(song, "lead", "oboe", style="song" or "jazz", much=1, shakes=False)`: plays those tracks as people do, once, after their last note is written and before `produce`. It finds the phrases and moves the strength of each note, how long it is held and, in jazz, how late it falls. Your accents are never made softer. `much` 0 is as written, 1 a player, 2 a ham. `shakes=True` adds vibrato to long notes: for synths and samples that hold still, one note at a time. It is that of a singer; `shakes=0.4` is a string quartet
- `bow(song, "violin", "cello", much=1, blown=False)`: what the arm does inside a held note, after `breathe`: the first one of a phrase comes in from under and grows, and the last one before a rest dies away in place of being let go like a switch. `blown=True` for winds and brass, that come in at once. For one who plays alone and is heard to stop as a switch. In a quartet, where the others hold, a person preferred it without. Notes under half a second stay as they are
- `swinging(bpm)`: the `swing=` of a jazz soloist at that tempo
- One line to a track: a left hand in the same track as the tune hides its phrases

## Desk (`levare.mix`)
- `Channel(heard=7, pan=0, fx=[fx], sends={"return": dB}, bus="", ride=[(beat, dB), ...])`: `ride` moves the fader in a straight line from each point to the next, so a step is two of them, a hundredth of a beat apart. `pan` goes from -1, all left, to 1. A harp or a piano that was recorded with its low strings on one side may pull the piece there: `centre` says so
- `heard` is how much the part is heard among the others, to the ear and not to the meter: 9 in front, 1 behind, two digits less half as loud. Levare finds the fader, and moves it 3 dB at most from section to section to keep it there. `heard={"": 4, "solo": 9}` asks for more in one section. It is of the part alone: what a return gives back comes on top, so a snare that is half room asks for a digit less. In every channel or in none; the table of [craft.md](craft.md) has the digits of each genre
- `Channel(level, ...)`, with a number in place of `heard`, is a fader set by hand: LU under the reference while the part plays
- An effect of your own is a function of `(audio, song)`, two rows at 48,000 samples a second, that gives back as many. `song.played(song.tracks["lead"])` are the notes as they sound, `(on, off, pitch, velocity)` in seconds, and `song.seconds(beat)` is when a beat comes. What it makes is kept, and a slow one is slow once, unless it opens a file, prints or takes from `np.random` with no `default_rng(SEED)` of its own
- `Desk(channels, returns={"hall": [fx.space(...)]}, buses={"drums": Bus([fx])}, ducks={"bass": Duck("kick", 3)}, scenes={"verse": -2, "build": (-8, -1)}, master=Master(lufs, genre=, match=, drive=, fade=(beat, beat)))`
- `Duck("kick", 4, 120)` lowers a part 4 dB while the kick sounds and lets it back in 120 ms. Several may push the same one: `ducks={"record": (Duck("kick", 3.5, 160), Duck("snare", 7, 350))}`. The name of a bus lowers all that goes to it
- `scenes` moves the whole band by so many dB from what it was. `arc={"verse": -6, "build": (-8, -2), "chorus": 0}` says how loud each section comes out, in LU under the loudest, whoever plays in it: it names them all and goes alone, without `scenes`
- `Master(like="ref.mp3")` sounds like a file in place of a genre: its tone and its width, 6 dB at most, and its loudness, unless you give `lufs`
- `Master`: `match` is how far it goes, 0 to 1, to the spectrum of the genre, 3 dB at most, half of the way unless told, or all of it to `like`; `drive` is dB into the limiter; `fade=(from, to)` in beats; `fx=[...]` goes before all that.
- Every track needs a channel of its name. A return is as loud as what is sent to it, so a send of -10 is 10 dB under the dry part. A `Bus` has no sends: its channels do.

## Effects (`levare.fx`)
Each one goes in the list of a channel, a bus, a return or the master. `levare show fx` says what each one takes, what it is when you say nothing, and what it does. So does `levare show score.Track`, or `mix.Master`, or `fx.echo`, for all that is on this page.

`low_cut(hz) high_cut(hz) bell(hz, dB, q) shelf_low(hz, dB) shelf_high(hz, dB) compress(threshold, ratio, attack, release) saturate(drive, mix) amp(drive, bright, cab) high_gain(gain, tight, bright, cab) cabinet(name) tremolo(per_beat, depth) double(ms, cents) chorus(hz, ms, mix) leslie((beat, "slow" or "fast"), ...) scanner("C3") width(amount, mono_below) sweep((beat, hz), ..., resonance, high=False) swell((beat, dB), ..., bright=0.15) rise((from, to), ..., low, high) echo(beats, feedback) tape(beats, feedback, low, high, dirt, wow, wide) throw((beat, beats), ...) brake((beat, beats), ...) wah(rock=1) space(name, predelay, low, high, decay, gate) toned(like, most=24, lift=6) ring(much=-10, seconds=2, strings) sampler(pitch, bits, rate) vinyl(dust) air(hiss) damp(times, most) scratch(beat, ...) backwards((from, to), ...)`

The cuts fall 12 dB an octave, 24 with `order=4`.

`swell` is a hairpin on notes that are already held: strings, brass, pads. The highs grow a little more, as when somebody plays harder: `bright=0.3` for brass. `sampler()` is the machine that old hip hop was made on: 12 bits, 26 kHz, a record taken in too fast and played back slow. Drums get a rasp and a loop goes dark; `pitch=0` is cleaner, `pitch=9` ruined. On the bus of the drums, on the bus of the loop, with a `high_cut` after it if the rasp is too much. `vinyl(-30)` is the dust of the record, so many dB under what plays: once, on the bus of the loop. `damp(2.5)` is a cloth on a drum, that dies so many times sooner while its front stays as it was: a boom becomes a hit. `air(-35)` is the room and the amplifiers under it, once in a piece, for drums that are shut leave holes of nothing. `scratch(4, 12, 28)` is a hand on the turntable: what begins to sound at each of those beats goes to and fro for a beat, and nothing else of that part is heard. A horn stab or a chop of one beat, in a track of its own, first in its `fx`. `backwards((28, 32))` plays what sounds between those beats from its end to its beginning: a crash struck at 28 grows out of nothing and is cut at 32, where the chorus begins. In a track of its own, first in its `fx`. `space("Large Wide Echo Hall", gate=0.25)` is a hall that somebody shuts a quarter of a second after each stroke, the snare of the eighties: on a return, with the snare sent at 0. `rise((24, 32))` on a channel makes what is held there climb out of nothing and stop at beat 32: with `Surge("Noise Make")` and a note from 24 to 32 it is a riser, and on a chord a band that comes nearer. `toned("note.wav")` takes a part to the tone of a recording, by thirds of an octave: up to `most` dB down and `lift` up, and nothing lifted under 100 Hz nor over 8 kHz, where a lift only brings noise. It is for whoever plays alone, or alone in both; a whole mix gives a part the tone of the others. `ring(-9)` are the strings that nobody plays: in a harp every note wakes up the ones that share something with it, and samples of one string at a time have none of that. They are the ones of the key of the song, so many dB under the part; `strings=range(21, 109)` are the ones of a piano with its pedal down. `wah()` is a pedal rocked once a beat, heel on it and toe between; `rock=2` twice, `wah((beat, 0 to 1), ...)` a foot that you move, and `wah(touch=True)` one that opens as hard as each note is struck, for a clavinet or a funk bass. `tape(0.75, 0.6)` is the echo of a dub, each repeat narrower and dirtier than the one before, and `feedback=((beat, 0.6), (beat, 1.05))` is a hand that turns it up until it feeds itself. `throw((7, 0.5), (15, 0.5))` lets into a return only what sounds then: `returns={"throws": [fx.throw((7, 0.5)), fx.tape()]}` repeats one stroke of the snare and not the rest. `brake((31, 1))` is a finger on the record: it slows down until it stops, and at 32 all goes on; on the master, a loop or a return. `echo`, `tape` and `space` are wet only: use them in returns. `decay=0.5` makes a space drier and `decay=3` lasts three times as long: [sounds.md](sounds.md) says how long each one is. Any function of `(audio, song)` that returns the audio, an array of 2 by samples at 48 kHz, fits in the same lists.

## Produce (`levare.session`)
`produce(song, desk, folder, lead="name" or ("name", ...))` with `film=film` puts it on the film too: [film.md](film.md). It leaves in the folder the WAV (24 bit), the MP3, the PNG, a MIDI file with all the parts, for a sequencer, `stems/` in FLAC, with a note of whose they are so that `hear` can use them, `midi/` with each part alone in real time, `credits.txt`, and `report.txt` with all that the run said. The files are called as the title, without its accents.

`loop="chorus"`, or `loop=("verse", "chorus")` for sections that follow each other, makes music that goes round for ever: for a game, a page, a stream. What comes after the last of them is left out, and the run says from which second to go back to which, in seconds and in samples, with a check of the `seam`:
- `NAME.mp3` and `NAME.wav` have the introduction, the loop and its first bars again. Play it from the start and go back when it says: in a browser, `source.loopStart` and `source.loopEnd`. The jump is not on a bar line, and is right a moment early or late, so what a codec adds at the start does no harm
- `NAME-loop.wav` and `NAME-loop.ogg` are one turn alone, bar 1 at 0, for a player that only repeats a whole file. An MP3 cannot do that: it adds silence at its ends
- `stems/` go round at the same place, so a game can bring parts in and out
- Its last bar has to lead into its first one: write the pickup and the fill there. A `fade` of the master is left out

`cues=True` makes a short piece of each section, for the moments of a game or a video: `song.form(("win", 3), ("miss", 1), ("prize", 2))`. They share the band, the desk and the master, and nothing of one is heard in the next:
- `cues/win.wav` and `cues/win.ogg`, and so on: from the first beat of the section until the last of its tail is gone, some 60 dB under. Beat 6 of a section at 120 is at 3 s of its file, for a page that shows the name on the stroke
- `NAME.wav` and `NAME.mp3` have them all with half a second of silence in between, and `NAME-cues.json` says for each its `start` and its `length` in seconds, its `lufs` and its `file`: one download for a page that plays them by the second
- Write no rest at the end of a section: the band stops by itself until the room is quiet, 6 s at most. A note that is held over the end rings on for 3 s. What still rings after that fades, and `tails` warns
- An upbeat belongs to its section: put it in the first bar, and not in the last one of the section before
- `arc={"win": 0, "miss": -3}` says how loud each one is against the others. With `heard`, one digit for each part is enough

## A MIDI file (`levare.midi`)
`levare see their.mid` names its parts and writes down its bars. `read` makes a `Song` of it, with its tempo, its bars and its sections. Each part needs an instrument; a track of drums has one already, a jazz kit.

```python
song = read(Path("their.mid"))
song.tracks["piano"].instrument = Sfz("salamander")
del song.tracks["part 7"]
breathe(song, "lead")  # if it was written with a mouse, all of it as strong
```

If it says that it was played with no click, its notes are right and its bars are not: play it as it is, with no drums, and do not cut it by bars.

## Mastering a file
```python
import soundfile
from levare.engine import RATE
from levare.mix import Master, master
from levare.score import Song

audio, rate = soundfile.read("mix.wav", dtype="float32", always_2d=True)
assert rate == RATE  # 48000: convert it first with ffmpeg -ar 48000
how = Master(lufs=-12, genre="rock", drive=1)  # or Master(like="theirs.mp3")
done = master(audio.T, how, Song("mix", 120))
soundfile.write("master.wav", done.T, RATE, subtype="PCM_24")
```
