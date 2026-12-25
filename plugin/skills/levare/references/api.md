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
- `chord("F#m7b5", octave)`, `voiced("Am9", near, low, high)`: near is the last voicing

Melodies with holes, laws, canons, harmonies and voices (`levare.clay`, `levare.laws`, `levare.harmony`): [clay.md](clay.md).

## Instruments (`levare.engine`, `levare.drums`)
- `Sfz("part of the path", switch=key, controls=((cc, value),), transpose=0)`
- `Surge("Pads/Name", set=(("parameter", 0..1),), transpose=0)`
- `d = Drums(song, "vintage", {"kick": "rock"}, late=0)`: tracks `kick snare hats toms cymbals percussion`
- `d.steps(beat, step=0.25, kick="X...x...", snare="....X..g")`: `X` 112, `x` 92, `o` 70, `g` 34
- Pieces, for `steps` and `hit`: `kick snare rimshot sidestick hat hat_open hat_pedal tom_high tom_mid tom_low crash crash2 ride bell splash`, and in the jazz and vintage kits also `tambourine cowbell bongo_high bongo_low conga conga_mute conga_low cabasa shaker claves guiro triangle`. There are no brushes: ghost notes, `sidestick` and `hat_pedal` stand in for them
- `d.hit("crash", beat, velocity)`
- `grooves("funk", 90, 110)` lists human performances; `d.groove(row["midi_filename"], at, beats, start=0, gain=1)`

## Desk (`levare.mix`)
- `Channel(level, pan, [fx], {"return": dB}, bus, ride=[(beat, dB), ...])`
- `Desk(channels, returns={"hall": [fx.space(...)]}, buses={"drums": Bus([fx])}, ducks={"bass": Duck("kick", 3)}, scenes={"verse": -2, "build": (-8, -1)}, master=Master(lufs, genre=, match=, drive=, fade=(beat, beat)))`
- Channels and tracks must have the same names. A return is as loud as what is sent to it, so a send of -10 is 10 dB under the dry part.

## Effects (`levare.fx`)
Each one goes in the list of a channel, a bus, a return or the master.

`low_cut(hz) high_cut(hz) bell(hz, dB, q) shelf_low(hz, dB) shelf_high(hz, dB) compress(threshold, ratio, attack, release) saturate(drive, mix) amp(drive, bright, cab) cabinet(name) tremolo(per_beat, depth) double(ms, cents) chorus(hz, ms, mix) width(amount, mono_below) sweep((beat, hz), ..., resonance, high=False) echo(beats, feedback) space(name, predelay, low, high, decay)`

`echo` and `space` are wet only: use them in returns. Any function of `(audio, song)` that returns the audio, an array of 2 by samples at 48 kHz, fits in the same lists.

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
