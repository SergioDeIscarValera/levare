# Reference

Beats count from 0. Pitches are `"E4"` (C4 is 60) or numbers. Velocity 1 to 127.

## Song (`levare.score`)
- `Song(title, bpm, key, beats_per_bar=4, tempo=[(beat, bpm), ...])`: the tempo changes at each of those beats, in a step. `beats_per_bar=3` for a waltz, and then `beats=3` in `mould`, `progression`, `voices` and `changes`
- `at = song.form(("verse", 8), ("chorus", 8))` gives the first beat of each section. Names must differ.
- `t = song.track("name", Sfz("...") or Surge("..."), late=ms, swing=ratio, grid=beats)`
- `t.note(beat, "E4" or ["E3", "G3"], beats, velocity, shift=ms)`
- `t.line(beat, "E4:1.5! G4:.5 -:1 | C4+E4:1? B3:2~", velocity)`: `!` accent, `?` ghost, `~` joined to the next, `-` rest, `+` together, `|` is only for the eye
- `t.strum(beat, notes, beats, velocity, ms=16, up=False)`
- `t.bend((beat, semitones), ...)` within 2; `t.control(cc, (beat, value), ...)`; both are curves
- `t.copy(start, end, to)` brings a passage back
- Time that gives, once the form is there: `song.ritard(start, end, to=0.6)` ends a piece, `song.hold(beat, beats=1, times=2)` is a fermata, `song.sway(start, end, every=16, much=0.06)` is rubato, a phrase at a time. No drum loop under them
- `chord("F#m7b5", octave)`, `voiced("Am9", near, low, high)`: near is the last voicing

Melodies with holes, laws, canons, harmonies and voices (`levare.clay`, `levare.laws`, `levare.harmony`): [clay.md](clay.md).

## Instruments (`levare.engine`, `levare.drums`)
- `Sfz("part of the path", switch=key, controls=((cc, value),), transpose=0)`
- `Surge("Pads/Name", set=(("parameter", 0..1),), transpose=0)`
- `d = Drums(song, "vintage", {"kick": "rock"}, late=0)`: tracks `kick snare hats toms cymbals percussion`
- `d.steps(beat, step=0.25, kick="X...x...", snare="....X..g")`: `X` 112, `x` 92, `o` 70, `g` 34
- Pieces, for `steps` and `hit`: `kick snare rimshot sidestick hat hat_open hat_pedal tom_high tom_mid tom_low crash crash2 ride bell splash`, and in the jazz and vintage kits also `tambourine cowbell bongo_high bongo_low conga conga_mute conga_low cabasa shaker claves guiro triangle`. There are no brushes: ghost notes, `sidestick` and `hat_pedal` stand in for them
- `d.hit("crash", beat, velocity)`
- `d.play(beat, bars, kick="X..x..x...x.....", snare="....X.......X...")`: a human drummer plays that. Out of 500 performances it takes the bars that come nearest and lays your pattern with their hands: strength, time, ghost notes. Lanes that you do not write are up to the drummer; `hat="-"` keeps one silent. `style="funk"` asks for a kind, `fill=True` leaves the last two beats to them, `take=1` is somebody else, `step=1/3` is for triplets. It returns who it was and `fit`, how much of yours they had played too: under 0.7 the feel is a guess. `kick snare rimshot sidestick hat hat_open hat_pedal tom_* crash ride bell`, one bar long or several, in 4/4
- `grooves("funk", 90, 110)` lists human performances; `d.groove(row["midi_filename"], at, beats, start=0, gain=1)`

## A pianist (`levare.pianist`)
- `accompany(track, beat, "Am7 | D9 | Gmaj7 | C G/B", bpm=90)`: a human accompaniment over your chords, one bar of four between bars. Out of 360 passages of eight bars it takes the one that fits, and moves each finger to your chord by the shortest way: the rhythm, the voicing and the strength are of somebody who played it
- Wishes, a digit from 0 to 9 against all the passages: `busy=3, broken=8, off=2, held=7, high=4`. `broken` 9 is arpeggios and 0 is blocks, `off` is off the beat. `take=1` is the next that fits
- `low="C3"` leaves the right hand alone, for when there is a bass; `high="A4"` keeps it under the tune. `velocity=74` is its middle. For a Rhodes, an organ or a guitar too, with its own `low` and `high`
- It returns who it was, with its digits: ask for the next section with others, or the same song comes again

## Breath (`levare.breath`)
- `breathe(song, "lead", "oboe", style="song" or "jazz", much=1, shakes=False)`: plays those tracks as people do, once, after their last note is written and before `produce`. It finds the phrases and moves the strength of each note, how long it is held and, in jazz, how late it falls. Your accents stay. `much` 0 is as written, 1 a player, 2 a ham. `shakes=True` adds vibrato to long notes: for synths and samples that hold still, one note at a time
- `swinging(bpm)`: the `swing=` of a jazz soloist at that tempo
- One line to a track: a left hand in the same track as the tune hides its phrases

## Desk (`levare.mix`)
- `Channel(heard=7, pan=0, fx=[fx], sends={"return": dB}, bus="", ride=[(beat, dB), ...])`
- `heard` is how much the part is heard among the others, to the ear and not to the meter: 9 in front, 1 behind, two digits less half as loud. Levare finds the fader, and moves it 3 dB at most from section to section to keep it there. `heard={"": 4, "solo": 9}` asks for more in one section. In every channel or in none; the table of [craft.md](craft.md) has the digits of each genre
- `Channel(level, ...)`, with a number in place of `heard`, is a fader set by hand: LU under the reference while the part plays
- `Desk(channels, returns={"hall": [fx.space(...)]}, buses={"drums": Bus([fx])}, ducks={"bass": Duck("kick", 3)}, scenes={"verse": -2, "build": (-8, -1)}, master=Master(lufs, genre=, match=, drive=, fade=(beat, beat)))`
- Channels and tracks must have the same names. A return is as loud as what is sent to it, so a send of -10 is 10 dB under the dry part.

## Effects (`levare.fx`)
Each one goes in the list of a channel, a bus, a return or the master.

`low_cut(hz) high_cut(hz) bell(hz, dB, q) shelf_low(hz, dB) shelf_high(hz, dB) compress(threshold, ratio, attack, release) saturate(drive, mix) amp(drive, bright, cab) cabinet(name) tremolo(per_beat, depth) double(ms, cents) chorus(hz, ms, mix) width(amount, mono_below) sweep((beat, hz), ..., resonance, high=False) swell((beat, dB), ..., bright=0.15) echo(beats, feedback) space(name, predelay, low, high, decay)`

`swell` is a hairpin on notes that are already held: strings, brass, pads. The highs grow a little more, as when somebody plays harder: `bright=0.3` for brass. `echo` and `space` are wet only: use them in returns. Any function of `(audio, song)` that returns the audio, an array of 2 by samples at 48 kHz, fits in the same lists.

## Produce (`levare.session`)
`produce(song, desk, folder, lead="name" or ("name", ...))` leaves in the folder the WAV (24 bit), the MP3, the PNG, `stems/`, `midi/` and `credits.txt`.

## Mastering a file
```python
import soundfile
from levare.engine import RATE
from levare.mix import Master, master
from levare.score import Song

audio, rate = soundfile.read("mix.wav", dtype="float32", always_2d=True)
assert rate == RATE  # 48000: convert it first with ffmpeg -ar 48000
done = master(audio.T, Master(lufs=-12, genre="rock", match=0.5, drive=1), Song("mix", 120))
soundfile.write("master.wav", done.T, RATE, subtype="PCM_24")
```
