# Sung songs

ACE-Step 1.5 (MIT weights) runs on the processor. Up to 5 GB of memory and about three minutes of work for each minute of song and take, so run it in the background and tell the person when it will be ready. See `examples/llego_en_diez.py`.

```python
from levare.sing import sing

sing(
    "out/name",
    caption,
    LYRICS,
    language="es",
    seconds=165,
    bpm=150,
    key="E minor",
    takes=2,
    genre="rock",
    lufs=-12,
)
```

It keeps every take, masters it, transcribes the singer and ranks by the words that come through.

- **Caption**, in English: genre and era, mood, 4 to 6 instruments by name, the voice (sex, range, manner), "very clear diction", the kind of mix. No names of artists.
- **Lyrics**: `[Verse 1]`, `[Pre-Chorus]`, `[Chorus]`, `[Guitar Solo]`, `[Outro]`. Lines of 6 to 10 syllables, the same count in lines that answer each other, stress on the last syllable of the line. In Spanish write every accent and spell numbers out. A chorus that says one thing, twice.
- **Length**: about 15 s for four sung lines at 100 BPM, plus 8 to 15 s for each instrumental part. Too short and it drops lines; that shows as a low share of words.
- **Under 80 % of the words**: more seconds, or shorter lines, or another seed. In that order.
- A different `seed` is a different song. Make two or three takes, never one. The model picks part of its chance by itself, so the same seed does not repeat a take: keep the files you like.
- The words must be original or belong to the person. Never clone a real singer.
- The backing is the model's: there are no separate stems. For full control of the band, compose it.
