---
name: levare
description: Compose, arrange, record, mix and master original instrumental music on this machine, free and offline, played by real sampled instruments and synths from a score in Python. Use whenever somebody wants a song, a theme, a soundtrack, a beat, a jingle, background music, a mix, a master, stems, MIDI, a judgement on an audio file, or a hummed tune turned into a piece. "compose", "make me a tune", "music for my video", "put music to this trailer", "hazme una canción", "compón", "música para", "una banda sonora", "un tema de", "una base", "masteriza esto", "te tarareo una idea". It does not sing or speak.
---

# Levare

You write the score, the players play it, you mix it, and numbers and a picture tell you what came out. Everything runs here: never add a paid service, a subscription or an upload.

You cannot hear. Say what you measured, never that it sounds good: the person is the ear, and their word beats every number here.

## Before the first piece

`levare sounds` lists the libraries that are here. If there is no such command, read [setup.md](references/setup.md): the install takes a while and 8 GB, so say so and ask before you start it.

## Which way

| They want | Do |
| --- | --- |
| An instrumental, a theme, a score, a beat, stems, MIDI | compose it: below. A few seconds of work for each minute of music, every time you run it |
| A song out of a tune that they hum, sing or whistle | `levare hum FILE --song NAME.py`, then go on from step 5: [recordings.md](references/recordings.md), `From a voice` |
| Music for a film, a trailer, an advert, a video | `levare spot FILM --picture P.png`, open the picture, then [film.md](references/film.md) |
| Music that goes round for ever: a game, a page, a stream | compose it, and `produce(..., loop="section")`: [mixing.md](references/mixing.md), `Produce` |
| Short pieces for the moments of a game or a video: a win, a miss, a sting | a section for each in one song, and `produce(..., cues=True)`: the same place |
| Their MIDI played by real instruments, or a song out of it | `levare see FILE.mid`, then [mixing.md](references/mixing.md), `A MIDI file` |
| What a recording is like and what it holds: character, who plays, tempo, key, chords, tune, form | `levare hear FILE`, or several files, and `levare see FILE 9 12` for its notes: [recordings.md](references/recordings.md), `From a recording` |
| Their own playing as a score, or by another instrument | `levare see FILE --whole --to NAME.mid`, then [mixing.md](references/mixing.md), `A MIDI file` |
| Something that sounds like a recording they give you | [recordings.md](references/recordings.md), `Like a recording` |
| A judgement on an audio file | `levare check FILE --genre G --picture P.png`, or `--like OTHER`, a file or a style as `disco`, that lays their grooves side by side as well, then open the picture |
| A master of their mix | [mixing.md](references/mixing.md), `Mastering a file` |
| Somebody singing | Levare has no voice. Say so, and offer the instrumental |

Ask at most one question, and only if the genre or the use cannot be guessed. Otherwise decide, make it, and let them react to sound.

## Compose

1. **Brief.** Genre, BPM, key, length, where the loudest moment is, two or three real pieces it should sit beside. If they give you one as a file, `levare hear` writes down its character, who plays, its tempo, its chords and its form: look first for what it is like and for the sound that names it. Take the idiom from them, never a melody. If they give you none, `levare style disco` has the numbers of a published piece of that style, and `levare style` says of which there is one: its groove in digits, what is left between its strokes, how it grows, who plays, and for most of them the form, a digit for each bar: who comes in, who goes away, and how little changes from one section to the next. Read it before you write. Name what it is **not** as well: a request for the rap of a radio station was answered twice with the smooth kind, and it meant the heavy one.
   Then write `idea.md` beside the song, in a hundred words: the **one thing** that somebody will still remember an hour later, concrete enough to be hummed or told in a sentence; three words for its character, asked of the person or read in the recording, that every choice has to serve, out of the 64 that `hear` knows: `raw dirty gritty rude aggressive menacing smoky dusty polished clean silky luxurious sensual romantic nostalgic melancholic tired lonely intimate tender fragile sweet hopeful joyful playful epic triumphant hypnotic frantic lazy drunk cold warm mysterious sinister cinematic solemn childlike peaceful dreamy urban rural oriental jazzy elegant chaotic groovy danceable heavy delicate harsh shrill distorted lo-fi sad happy calm energetic soulful dark bright sparse dense scratched`; the two or three sounds without which it is not that genre; and what the piece does from its first second to its last. Everything serves one of them or goes out. One idea is not a short piece: what comes round has to be led up to, taken away and brought back, or it is a loop with nothing in it.
2. **Read** [craft.md](references/craft.md). It is short and has the numbers.
3. **Cast.** `levare habits` first: the sounds, tempos and keys of the last pieces made here, that whoever listens knows by now. The names on a page are one cast of many: keep the ones that make the genre, and give the other parts to somebody else, `levare find guitar --sounds bright quick`. Then `levare find WORDS`, or by sound, `levare find pad --sounds "dark slow wide"`, `levare find --like NAME`, `levare show NAME` for range and keyswitches, `levare audition NAME` for tuning, attack and strength. `surge:` before a name marks a synth patch: `surge:Pads/X` is `Surge("Pads/X")` in the score. Pick 6 to 14 parts, where a row of drums that share a bus is one. [sounds.md](references/sounds.md) says what is good at what.
4. **Write** `NAME.py` in the folder of the person. Start from [thirty_minutes_away.py](examples/thirty_minutes_away.py), a band with an orchestra, [after_the_job.py](examples/after_the_job.py), electronic with filters, echoes and a human drummer, [bolt.py](examples/bolt.py), synths that move inside each note, over two chords, or [window_down.py](examples/window_down.py), a few soft players, its mix by `heard` and `arc`. [api.md](references/api.md) is the reference of the score and [mixing.md](references/mixing.md) of the desk. Form first, then one motif, then everything out of that motif. Write the motif yourself: a bar or two that somebody could hum after hearing it once, with a long note and a rest. Say it three times, and change how it ends. What grows out of it, an answer, a second voice, the same idea over other chords, is for `mould` to find, as [clay.md](references/clay.md) says. [one_thread.py](examples/one_thread.py) is made that way, from its canon to its bass. When no idea comes, `rhythm("abac abad")` is a place to start.
   **The base goes first, and alone**: drums, hands and bass, eight bars that go round. `levare run NAME.py --only chorus --parts kick snare hats bass rhodes` plays that much of the file, in a third of the time and in `only/` inside its folder; `--only 25 32` is some bars of everybody, to judge a change by the place where it is. `levare check BASE.wav --like disco`, or `--like THEIR-FILE`, until it warns of no hole and no carpet that the page of the style does not ask for. If it has to pass for that recording, until `groove alike` is over 0.6 too. Then the rest, a layer at a time. Look at `strokes`, `moves` and `groove alike` again after each layer: a base of 0.74 came down to 0.51 under its strings and horns, and the whole of it was flatter and weaker than the published one, until who holds went down and the drums came to the front. That number is a recipe and not a verdict. All six pieces made after a recording by it were approved; but two published discos are 0.4 alike, and a ukulele at 0.14, with a rhythm of its own, was preferred to a published one.
5. **Breathe.** `breathe(song, "lead")` on every part that sings: it leans on the notes as a player does. `fx.swell` where strings or brass hold, `song.ritard` at the end if there is no drummer.
6. **Feel.** `levare feel NAME.py` reads the score in a second, half written too, and gives each bar a digit for its tension, surprise, height. `levare see NAME.py chorus` writes down what everybody plays there, `mould` and the pianist and the drummer too: read it as you would a score, for what two parts do at once. `feel` ends with `square`: where the piece is unlike 8,589 songs of people. It is news and not an order: a tune that works stays as it is. Shape the piece here, where a change costs nothing.
7. **Produce.** `levare run NAME.py` plays, mixes, masters, measures and draws. Takes are kept: only the parts you change are played again. It takes some 300 MB of memory, whatever the number of parts. The second time it says only what is new, and `report.txt`, beside the piece, has all of it.
8. **Listen the way you can.** Read every `warn` and `fail`, the rows of digits and the table `heard`, which says who is in front in each section, then open the PNG. Then `levare check out/NAME.wav --like disco` for the whole of it, tone, groove, width and shape: what is green against a genre may be 10 dB short of the piece that you follow. Once it is nearly done, `levare hear` your own MP3. Its `character` should be the three words of `idea.md`, and if it is not, that is the first fault to mend: other notes, another register, other players. Two rounds of it, no more: a style has a character of its own, that `levare style` tells, and to this ear a tango is elegant and happy however sad it was written. Then its `tune`: what it does not write down may be covered, so look at what sounds over it, or thin. The lead of a funk was not written at all. An octave lower, and with a patch whose weight is in its own note, all of it was, and the piece was approved. It is wrong at times, with two hands of a piano and with a wall of kicks. To look at one place close up, `levare zoom stems/*.flac --bars 12 13`: how loud each part is at each moment, its pitch, its octaves, its attack and the notes in it, and the same with any file and `--at 1:12.5 1:13`. What no command measures, `levare run - <<'E'` does: a script of yours, with numpy, scipy and soundfile. Fix **one** family of faults and run again: notes, then arrangement, then who is heard, then tone, then master. Four or five rounds. If a round is worse, go back.
9. **Hand over** the MP3, and offer the WAV, the stems and the MIDI, which are beside it: `NAME.mid` is all of it, for a sequencer. Name whoever `credits.txt` names. Ask for one thing: what bothers them, and at which second.
10. **When they ask for a change** in a piece that they like, write it in another file, that leaves its piece in another folder, and `levare run NAME-2.py --hold out`, which is where the one that they like is. What you did not touch stays where the last run left it, to the sample, and the run says which bars changed and by how many LU: they should be the ones that were asked for. Without it `heard`, `arc` and the master find a new place for everybody, and one instrument that changes moves all the others. `Produce` in [mixing.md](references/mixing.md) says what it holds and how to put one player in the place of another. For a change you need no other page but the one of the sounds, if you look for one: the score says the rest.

## Reading the picture

- Waveform: a brick means no dynamics. Sections must differ at a glance; the last chorus is the top.
- Spectrogram: a hole under 80 Hz is a missing bass. A bright line that never stops is a part that never breathes.
- Form: stripes off the diagonal are the motif coming back. None means it wanders.
- Spectrum: the line is the middle of the genre and nobody is on it; `bands` says of how many you are farther. A bump at 2 to 4 kHz is harsh, at 200 to 400 Hz is mud.

## Faults that numbers do not catch, and you make them

- A tune with too many notes. A listener compared two over the same eight bars, one of 27 notes that breathed after nine at most, and one of 38 with twenty in a row, and it was not close: the first. Take notes out, and let it breathe.
- The whole band changes on the same line. One or two parts at a time: one brings the next.
- Everybody plays all the time. Take parts out; the entrance is the event.
- Block chords, or the same arpeggio for two minutes. `accompany` has a pianist play your chords, `pick` a guitarist, and `comp` and `walk` are the piano and the bass of a jazz trio.
- Drums out of a machine in a piece that has none. `drums.play` has a person play your pattern.
- Every bar the same strength. `breathe` the lines, `swell` what is held.
- Melody that runs up and down a scale. Repeat the motif; one highest note in each section.
- Bass written an octave high. Its home is E1 to A2.
- An ending that stops because the bars ran out. Write it: people leave some bars before, and the last chord rings.

## After a complaint

Fix the note, and keep the lesson: a comment in the song file says why that bar is as it is.
