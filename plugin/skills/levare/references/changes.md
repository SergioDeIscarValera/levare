# When they ask for a change

They like the piece and want one thing otherwise. This page is enough: the score says the rest, and [sounds.md](sounds.md) if you look for a sound.

1. Copy the score to `NAME-2.py`, let it leave in another folder, `out-2`, and change it there.
2. `levare run NAME-2.py --hold out`, the folder of the one that they like. What you did not touch stays where it was: faders, arc, returns, master, and to the sample if the bars are the same. Each try begins from what they like, and not from the last try. Without `--hold` everybody finds a new place.
3. Read `hold:` in what it says. `Bars 33-36 (+0.5 LU) changed` are to be the bars that they spoke of, or all where you changed all. `out of the desk` says who came out louder or softer all along, and how many did not: with it nobody has to compare the stems. A bar names only who did otherwise in it: `guitar in`, `horn out`, `violin +2.5 LU`. The others `sound as they did`. A note that was there is by the recording that it was, whatever comes or goes around it: no part has to be split in two for that.
4. `balance`, `dynamics` and `strokes` judge all of the piece. What they said of it before the change, or say because of what was asked for, is not yours to mend.
5. Tell them what changed, at which second, and that the rest is as it was. Once it does what they asked, stop: a second change that nobody asked for spoils the first.

## What they say, and what to write

| They say | Write |
| --- | --- |
| Too much bass, it booms in the car | `fx.shelf_low(100, -4)` in the `fx` of the `Master`, -6 for a lot. Under `--hold` a filter gives nothing back: the rest stays where it was, on the master and in a channel |
| It hurts, too bright | `fx.shelf_high(5000, -3)` on the part that hurts, or on the master |
| That one is too loud, or I cannot hear it | its `heard`, a digit for 2 dB. For some bars only, `ride=[(beat, dB), ...]` in its channel |
| Take the whistle out | its notes, its track and its channel, and its name in `ducks` and in every `but`. For some bars only, `give(song, "whistle", "", at["intro"], at["verse"])` |
| Another instrument | keep the name of the part and change its sound. For some bars only, a track and a channel for the new one, empty, and `give(song, "horn", "viola", at["intro"], at["verse"], joined=True)`: it plays them as the other did, a bow with no holes between them, and the rest of the other does not move, as it does if its first notes go before it breathes. With the same digit it is as loud as the one that was there, out of the master. Its filters may ask for others. Sadder is a solo cello, a viola or an oboe with the same notes, softer and joined: no table tells how sad it is |
| A bigger last blow, a bigger chorus | its section 3 up in the `arc`: that one moves and no other. For a blow, a second great drum with it too, `player=1`, at 5 and with a long room: the drum goes down first if it is too much. The peak of that stroke was at the ceiling already, so what grows is its body and its tail, and its peak stands out less: that is what louder is there. More of the same band is a wall and no blow |
| The drums hit harder | the kick, the snare and the toms two digits up, and who doubles them too, and the loudest of who holds through the bar, the guitars or the pads, steps back at each stroke with the digit that it had: `Duck("snare", 6, 90)` in `ducks`. The tune and the rest as they were. `drums:` says how far the snare stands over all the rest where it strikes, and how far it did: 0.8 dB in a rock whose drums were behind, and 5 with this. Two rocks that a person approved have 3 and 8. The price is that the guitars lose half a dB, and 2 in a fill: leave it so. `strokes` hardly moves for it. A thin snare is another matter: `{"snare": "aluminium"}` has more body and less crack |
| Faster, slower | the bpm of `Song` |
| Higher, lower, in A minor | `transpose(song, -3)`: drums stay, and what falls out of an instrument goes an octave back. If `hold:` names somebody in a few bars, another recording or its own filters did it, and `ride` in its channel evens them |
| Shorter, half the solo, a verse less | `at = cut(song, at["solo"] + 8, 16)`: from which beat, how many beats, in whole bars |
| Longer | `at = widen(song, "bridge", ("sax solo", 8), ("answer", 4))` opens empty bars before a section. Write something new there out of the same motif: another who sings, another half of the harmony, fewer players. The same again is not longer, it is twice. [api.md](api.md) has the players: `walk`, `comp`, `drums.play`. What you write there breathes alone: `breathe(song, "sax", only=(at["sax solo"], at["answer"]))` |
| Exactly one minute, to end with the video | `cut`, the last bars first, then `fit(song, 60)`, and `Master(length=60)`. `fit` ends the piece there by a tempo that nobody tells from the old one, with time for the last note to ring, or says how many bars are still too many. `length:` says where that note falls |
| It takes long to start | who keeps the time, from the second bar and as in the verse, with less in it, and a fill into the first section |
| Everything stops before the chorus | `stop(song, at["chorus"] - 2, 2, silence=True)`: nothing at all is heard, pedal, rooms and dust too. Nor what was rising into the chorus, a reversed chord, a sweep: let it end where the silence begins |
| A guitar that answers | a track of its own in the rests of who sings. If `heard` says that it has its digit it is there: do not lift it twice |
| It ends too soon, too slow | `song.ritard(at["end"], song.end, to=0.7)`, to the last beat that is heard, for after it the tempo comes back. Or a last chord that is short and dry |

```python
from levare.alter import cut, fit, give, transpose, widen
```

These go after the last note and after `breathe`, `bow` and `hands`, and before the desk: they move what was played, each note with its hand. If the form is written again in their place, every hand plays it otherwise. `stop` goes there too. What the desk asks of `at`, a sweep, a fade, a `ride`, takes the `at` that they return.

After a cut, a compressor or an amplifier may leave a part louder or softer, for its loudest note is gone: the run puts it back and says so, `as loud as they were`. Where you wrote other notes it says `some come otherwise: clean -1.8 dB`, and if that was not what you wanted `ride=[(0, 1.8)]` in its channel mends it.

`the mp3 is under the WAV` is for its peaks, and no fault of the change. When the mix is what they do not like, run without `--hold`.
