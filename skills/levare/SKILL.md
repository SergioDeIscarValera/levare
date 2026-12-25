---
name: levare
description: Compose, arrange, record, mix and master original music on this machine, for free and offline - instrumentals played by real sampled instruments and synths from a score in Python, and full sung songs with lyrics (Spanish included). Use whenever somebody wants a song, a theme, a soundtrack, a beat, a jingle, background music, lyrics set to music, a mix, a master, stems, MIDI, or a judgement on an audio file. "hazme una canción", "compón", "música para", "una banda sonora", "un tema de", "una base", "masteriza esto".
---

# Music studio

The studio is `~/Documentos/mr-wolf/levare`. Run everything from there with `.venv/bin/python` and `.venv/bin/levare`. Nothing here costs money or leaves the machine. Never add a paid service or a subscription.

You cannot hear. Say what you measured, never that it sounds good: the person is the ear, and their word beats every number here.

## Which way

| They want | Way | Cost here |
| --- | --- | --- |
| A singer, lyrics, "a song" | `levare.sing` ([singing.md](references/singing.md)) | about 3 min of work for each minute of each take |
| An instrumental, a theme, a score, exact control, stems, MIDI | compose it: below | 1 min for a 2 min piece |
| A judgement or a master of their audio | `levare check FILE --genre G --picture P.png`; `levare.mix.master` | seconds |

Ask at most one question, and only if the genre or the use cannot be guessed. Otherwise decide, make it, and let them react to sound.

## Compose

1. **Brief.** Genre, BPM, key, length, where the loudest moment is, two or three real pieces it should sit beside. Take the idiom from them, never a melody.
2. **Read** [craft.md](references/craft.md). It is short and has the numbers.
3. **Cast.** `levare find WORDS`, `levare show NAME` for range and keyswitches, `levare audition NAME` for tuning, attack and strength. Pick 6 to 14 parts. [sounds.md](references/sounds.md) says what is good at what.
4. **Write** `examples/<name>.py`. Start from `examples/thirty_minutes_away.py` (a band and an orchestra) or `examples/after_the_job.py` (electronic, with filters, echoes and a human drummer); [api.md](references/api.md) is the reference. Form first, then one motif, then everything out of that motif.
5. **Produce.** `systemd-run --user --scope -q -p MemoryMax=5G .venv/bin/python examples/<name>.py`. It renders, mixes, masters, measures and draws. Takes are cached: only the parts you change are played again.
6. **Listen the way you can.** Read every `warn` and `fail`, then open the PNG with Read. Then fix **one** family of faults and run again: notes, then arrangement, then levels, then tone, then master. Four or five rounds. If a round is worse, go back.
7. **Hand over** the MP3 with the send_file tool, and offer the WAV, the stems and the MIDI, which are beside it. Name whoever `credits.txt` names. Ask for one thing: what bothers them, and at which second.

## Reading the picture

- Waveform: a brick means no dynamics. Sections must differ at a glance; the last chorus is the top.
- Spectrogram: a hole under 80 Hz is a missing bass. A bright line that never stops is a part that never breathes.
- Form: stripes off the diagonal are the motif coming back. None means it wanders.
- Spectrum: within about 5 dB of the genre line. A bump at 2 to 4 kHz is harsh, at 200 to 400 Hz is mud.

## Faults that numbers do not catch, and you make them

- Everybody plays all the time. Take parts out; the entrance is the event.
- Every bar the same strength. Velocity follows the phrase.
- Melody that runs up and down a scale. Leave rests; repeat the motif; one highest note in each section.
- Bass written an octave high. Its home is E1 to A2.
- An ending that stops because the bars ran out. Write it.

## After a complaint

Turn it into a note in the song file and, if it would happen again, into a rule in `references/craft.md` or a check in `src/levare/ear.py` with its test. Commit it.
