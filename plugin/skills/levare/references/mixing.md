# Reference of the desk: levels, effects, `produce`, MIDI and mastering

The score and who plays it are in [api.md](api.md). Beats count from 0.

## Desk (`levare.mix`)
- `Channel(heard=7, pan=0, fx=[fx], sends={"return": dB}, bus="", ride=[(beat, dB), ...])`: `ride` moves the fader in a straight line from each point to the next, so a step is two of them, a hundredth of a beat apart. `pan` goes from -1, all left, to 1. A harp or a piano that was recorded with its low strings on one side may pull the piece there: `centre` says so
- `heard` is how much the part is heard among the others, to the ear and not to the meter: 9 in front, 1 behind, two digits less half as loud. Levare finds the fader, and moves it 3 dB at most from section to section to keep it there. `heard={"": 4, "solo": 9}` asks for more in one section. It is of the part alone: what a return gives back comes on top, so a snare that is half room asks for a digit less. `still=True` is for rain, a street, a crowd: one digit, and neither the `arc` nor the balance moves it from there. In every channel or in none; the table of [craft.md](craft.md) has the digits of each genre
- `Channel(level, ...)`, with a number in place of `heard`, is a fader set by hand: LU under the reference while the part plays
- An effect of your own is a function of `(audio, song)`, two rows at 48,000 samples a second, that gives back as many. `song.played(song.tracks["lead"])` are the notes as they sound, `(on, off, pitch, velocity)` in seconds, and `song.seconds(beat)` is when a beat comes. What it makes is kept, and a slow one is slow once, unless it opens a file, prints or takes from `np.random` with no `default_rng(SEED)` of its own
- `Desk(channels, returns={"hall": [fx.space(...)]}, buses={"drums": Bus([fx])}, ducks={"bass": Duck("kick", 3)}, scenes={"verse": -2, "build": (-8, -1)}, master=Master(lufs, genre=, match=, drive=, fade=(beat, beat)))` A `Bus` has effects and a `gain`, and no `sends`: those are of each channel.
- `Duck("kick", 4, 120)` lowers a part 4 dB while the kick sounds and lets it back in 120 ms. Several may push the same one: `ducks={"record": (Duck("kick", 3.5, 160), Duck("snare", 7, 350))}`. The name of a bus lowers all that goes to it
- `scenes` moves the whole band by so many dB from what it was. `arc={"verse": -6, "build": (-8, -2), "chorus": 0}` says how loud each section comes out, in LU under the loudest, whoever plays in it: it names them all and goes alone, without `scenes`. A section is as loud as its loud bars: a fill in the last bar of a quiet one takes the rest of it down, so give the fill a section of its own
- `Master(like="ref.mp3")` sounds like a file in place of a genre: its tone and its width, 6 dB at most, and its loudness, unless you give `lufs`
- `Master`: `match` is how far it goes, 0 to 1, to the spectrum of the genre, 3 dB at most, half of the way unless told, or all of it to `like`; `drive` is dB into the limiter; `fade=(from, to)` in beats; `length=60` in seconds, for a video or a spot: the files last just that, what still rings goes in the last half second, and if the form is longer it says how many bpm would do; `fx=[...]` goes before all that.
- Every track needs a channel of its name. A return is as loud as what is sent to it, so a send of -10 is 10 dB under the dry part. A `Bus` has no sends: its channels do.

## Effects (`levare.fx`)
Each one goes in the list of a channel, a bus, a return or the master. `levare show fx` says what each one takes, what it is when you say nothing, and what it does. So does `levare show score.Track`, or `mix.Master`, or `fx.echo`, for all that is on this page.

`low_cut(hz) high_cut(hz) bell(hz, dB, q) shelf_low(hz, dB) shelf_high(hz, dB) compress(threshold, ratio, attack, release) saturate(drive, mix) amp(drive, bright, cab) high_gain(gain, tight, bright, cab) cabinet(name) tremolo(per_beat, depth) double(ms, cents) chorus(hz, ms, mix) leslie((beat, "slow" or "fast"), ...) scanner("C3") width(amount, mono_below) agree(below=1200) sweep((beat, hz), ..., resonance, high=False) swell((beat, dB), ..., bright=0.15) rise((from, to), ..., low, high) echo(beats, feedback) tape(beats, feedback, low, high, dirt, wow, wide) throw((beat, beats), ...) brake((beat, beats), ...) wah(rock=1) space(name, predelay, low, high, decay, gate) toned(like, most=24, lift=6) ring(much=-10, seconds=2, strings) sampler(pitch, bits, rate) vinyl(dust) air(hiss) damp(times, most) scratch(beat, ...) backwards((from, to), ...)`

The cuts fall 12 dB an octave, 24 with `order=4`.

`swell` is a hairpin on notes that are already held: strings, brass, pads. The highs grow a little more, as when somebody plays harder: `bright=0.3` for brass. `sampler()` is the machine that old hip hop was made on: 12 bits, 26 kHz, a record taken in too fast and played back slow. Drums get a rasp and a loop goes dark; `pitch=0` is cleaner, `pitch=9` ruined. On the bus of the drums, on the bus of the loop, with a `high_cut` after it if the rasp is too much. `vinyl(-30)` is the dust of the record, so many dB under what plays: once, on the bus of the loop. `damp(2.5)` is a cloth on a drum, that dies so many times sooner while its front stays as it was: a boom becomes a hit. `air(-35)` is the room and the amplifiers under it, once in a piece, for drums that are shut leave holes of nothing. `scratch(4, 12, 28)` is a hand on the turntable: what begins to sound at each of those beats goes to and fro for a beat, and nothing else of that part is heard. A horn stab or a chop of one beat, in a track of its own, first in its `fx`. `backwards((28, 32))` plays what sounds between those beats from its end to its beginning: a crash struck at 28 grows out of nothing and is cut at 32, where the chorus begins. In a track of its own, first in its `fx`. `space("Large Wide Echo Hall", gate=0.25)` is a hall that somebody shuts a quarter of a second after each stroke, the snare of the eighties: on a return, with the snare sent at 0. `rise((24, 32))` on a channel makes what is held there climb out of nothing and stop at beat 32: with `Surge("Noise Make")` and a note from 24 to 32 it is a riser, and on a chord a band that comes nearer. `toned("note.wav")` takes a part to the tone of a recording, by thirds of an octave: up to `most` dB down and `lift` up, and nothing lifted under 100 Hz nor over 8 kHz, where a lift only brings noise. It is for whoever plays alone, or alone in both; a whole mix gives a part the tone of the others. `ring(-9)` are the strings that nobody plays: in a harp every note wakes up the ones that share something with it, and samples of one string at a time have none of that. They are the ones of the key of the song, so many dB under the part; `strings=range(21, 109)` are the ones of a piano with its pedal down. `wah()` is a pedal rocked once a beat, heel on it and toe between; `rock=2` twice, `wah((beat, 0 to 1), ...)` a foot that you move, and `wah(touch=True)` one that opens as hard as each note is struck, for a clavinet or a funk bass. `tape(0.75, 0.6)` is the echo of a dub, each repeat narrower and dirtier than the one before, and `feedback=((beat, 0.6), (beat, 1.05))` is a hand that turns it up until it feeds itself. `throw((7, 0.5), (15, 0.5))` lets into a return only what sounds then: `returns={"throws": [fx.throw((7, 0.5)), fx.tape()]}` repeats one stroke of the snare and not the rest. `brake((31, 1))` is a finger on the record: it slows down until it stops, and at 32 all goes on; on the master, a loop or a return. `echo`, `tape` and `space` are wet only: use them in returns. `decay=0.5` makes a space drier and `decay=3` lasts three times as long: [sounds.md](sounds.md) says how long each one is. Any function of `(audio, song)` that returns the audio, an array of 2 by samples at 48 kHz, fits in the same lists.

## Produce (`levare.session`)
`produce(song, desk, folder, lead="name" or ("name", ...))` with `film=film` puts it on the film too: [film.md](film.md). It leaves in the folder the WAV (24 bit), the MP3, the PNG, a MIDI file with all the parts, for a sequencer, `stems/` in FLAC, one for each part and called as it is, spaces too, with a note of whose they are so that `hear` can use them, `midi/` with each part alone in real time, `credits.txt`, and `report.txt` with all that the run said. The files are called as the title, in small letters and without its accents: `Song("Última moneda")` leaves `ultima-moneda.wav`.

`levare run NAME-2.py --hold out` keeps the mix of the piece that is in `out`, which its run left in `mix.json`: the faders, the arc, the push of each duck, the returns and the master. It is for a change in a piece that somebody likes already. Let the new one leave in another folder, `out-2`, and each try begins from what they like, and not from the last try. `--hold` alone holds what is in its own folder:
- Another instrument in the place of one: keep the name of the part and change its sound, or give it a track of its own, for some bars only too, and take the notes from the other. With the same digit it comes out as loud as the one that was there, and each digit less is 2 dB less
- A part that is new finds its place among the rest, by its digit. More players on a blow make it bigger, and nobody goes down to let them in. Where the band is full they come out some digits under what they ask, as all the others: `ride=[(0, 6)]` lifts one
- `[ok  ] hold: ... Bars 1-8 (-2.3 LU), 33-36 (+0.5 LU) changed`: these are to be the bars that were asked for. Others may `sound alike`: a sampler took another recording of the same notes, or what changed is very soft. If what took the place of another came out quieter than you want, `ride=[(0, 2)]` in its channel
- A digit or an arc that you change does move, and that one only. A form may lose sections, change their order or have new ones: each one is held by its name. When the mix is what they do not like, run without it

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
