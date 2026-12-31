# Craft, in numbers

(R) measured, in published research or in songs that people made; the rest is working convention: bend it for a reason, not by accident.

## Writing
- Phrases of 4 bars, sections of 8 to 16. One or two motifs in a piece; vary one thing at a time: rhythm, pitch, register, harmony or instrument.
- Generated music fails first on long-range repetition (R). Use `copy()` and shared strings, so that a return is exact and then ornamented.
- A melody moves mostly by step, turns back after a leap, and has one peak in each section. One note in four is the one before it again (R). In half of the pop tunes the longest run without a breath, over eight bars, is 12 notes or fewer (R): in doubt, take notes out.
- People lean over the bar line: one bar in ten begins half a beat early and holds over it (R). `push` for the band, a note of `1.5` on the last half beat for a tune, with no `|` in that place of the `line`: there a bar has to end.
- A bar has the rhythm of the one before it one time in four, not every time (R). What comes back is the phrase, after one that was not it.
- One or two chords a bar. Change the rate of harmony to change energy: slower is wider, faster pushes.
- Inner voices move as little as they can: `voiced()`, `wide=True` for ninths, elevenths and thirteenths, and `most=3` for a guitar or keys that chop over a bass: with all of their notes they rub.
- Tension comes from what is withheld: a bar without drums, a bass that stays on the fifth, a chord that waits for its root.
- Before the chorus: shorter fragments, faster harmony, away from the tonic. The chorus is louder than the verse (R).
- End on a cadence and let the last chord ring. Beats after it are part of the piece.

## Arranging
- Something changes every 8 bars; something small every 4. One or two parts at a time (R): a pad a bar before the chorus, a tambourine four bars into it. In 148 changes of section of 18 published pieces, what plays over the drums and the bass grows or thins in half of them, how loud it is in a third, and all of it at once in one of twenty. In a disco and a funk the drums stay as they are, and what changes is who is over them. `levare style` shows it bar by bar. An element leaves just before a big entrance.
- **Who has heard five pieces of yours knows the sixth.** A disco as good as the published one was known for ours by its sounds and its shapes alone. Four agents had written four discos with these pages: the same kit, the same hands, guitar and electric piano in all of them, a stop at two thirds, and the last tune a tone higher. Of 21 published pieces two at most end in another key, and they stop anywhere between a fifth and four fifths of the way, or never. `levare habits` says what your last ones shared: another cast, and another place for what surprises.
- One lead at a time. A second line plays in the holes of the first or moves with it in thirds and sixths.
- Below 150 Hz only kick and bass. Pads live over 200 Hz.
- **Leave holes: what strikes is heard by what shuts up around it.** It is what people chose. Side by side with published pieces of the same style, the ones made here were named every time, and what gave them away was that nobody ever stopped: 4.8 dB from the soft moments to the loud ones in a salsa where the other had 11.7, 7.5 against 16.8 in a funk. **The bass is who fills them**: `gate=0.75` or rests written in, a whole beat of the bar without it, and the end of its note before the snare. Then cut the chord, let one bar in eight stop, and only then think of the desk: `ducks={"record": (Duck("kick", 3.5, 160), Duck("snare", 7, 350))}`. `levare run` says in `moves` how many recordings of the genre move less, and who is in the holes: aim at the middle of them or over it in what is danced. A drone, a wall of guitars or a techno do not move, and are right.
- **A synth changes its colour while it holds a note.** Three pieces fell short of published ones for lack of it. Sampled strings, a sax and horns in their place sound mechanical. Over each long note of a saw, `fx.sweep((b, 1500), (b + 3, 10000), (b + 3.2, 5000), resonance=0.6)`; `glide=75`, and into the note from an octave under it, `"G4:.12~ G5:2.88"`; brass that opens over a bar, and three short chords that answer it; a laser, which is a `bend` from 24 to -24 in half a beat into an echo, every eight bars or so. Two chords and a dozen parts are enough for it: with 28 nobody hears what moves.
- Energy plan first, as the `arc` of the desk, in LU under the loudest section: a quiet one at -5 to -8, a verse at -1 to -3. It comes out as you write it.
- Fills lead into sections; a crash marks the first beat of the next.
- Four or five times in a piece something happens that never comes back the same: a crash backwards into a chorus, `fx.backwards`, a tom that falls, a run of bells far away, one beat of the snare thrown into an echo. Nobody follows them and everybody misses them.
- The moment that a listener remembers of a piece may be a way back in: four bars with no drums, and then the whole band plays the fill together, the snare and the toms down in sixteenths while the keys go up, a crash on the one and the loop at its full weight. Give each piece one of those, made of its own parts. A fill of the drummer alone is not it.
- The first bars say where the one is and what the piece is. A long note alone over a beat that nobody has understood yet sounds odd.
- What hooks in the first bars stays when the drop comes. A piece that began with a thin brushed break worked up to second 16, where the break left and a washed hit of snare, crash and open hat came in on every first and third beat, strident. With the break kept to the end, no such hit, and the weight put in the bass, the kick and the chords, the same piece was approved.
- Write the way out, as you wrote the way in. Two beats that played on whole for two bars more, a hit, and nothing, both ended too abruptly: one was gone in 1 s, and the other let its last chord ring for 3.5. Of a hundred songs half take nearly 4 s or more to leave after their last full moment. Take the drums out four bars before, then the bass, and let what named the piece say it once more alone; or ring the last chord for two bars, which a string that is plucked does by itself (through distortion write three, and strike it again where the run says `long`, or a fade), and who blows or bows only with an `fx.swell` that goes down or a `fade` at its end; or `fade` over eight. `ending` and `goodbye` warn in `levare run`. A stop dead is for who asked for one.
- A base with nobody singing over it has nothing to cover an edge. Listen for what is bright, washed and always the same: once in a section it is an accent, twice in a bar it tires.

## Playing
- No random jitter: listeners rate it no better than the grid, often worse (R). Feel is steady: a snare 10 to 20 ms late is laid back, a part 5 to 10 ms late sits behind.
- Swing falls as tempo rises: about 3:1 in a slow jazz, 2:1 around 120 to 150, near 1:1 over 250 (R). `swing=2.0`; for hip hop sixteenths `grid=0.5, swing=1.15 to 1.35`, and up to 2 where it has to sound drunk. `levare hear` measures the one of a record.
- Ghost notes 25 to 45, body 70 to 95, accents 100 to 118. Hats alternate strong and weak.
- Chords in blocks on the one are an exercise, not a part. `accompany(piano, beat, CHORDS, busy=3, broken=8)` plays them as a pianist did, and `busy` and `broken` are what changes from verse to chorus.
- A guitar is not a piano: its chords have holes and doublings that nobody guesses. `pick(guitar, beat, CHORDS, "folk")` has a guitarist play them, `shapes(CHORDS)` gives the grips for a strum of your own. Strum in 10 to 30 ms, down on the beat and up off it. A last chord may take 60.
- For drums that must feel human, write the kick and the snare, which belong to the piece, and have them played: `drums.play(beat, 8, kick=..., snare=..., fill=True)`. `steps` is for machines: house, techno, trap.
- A line at one strength is a machine. `breathe(song, "lead")` gives it what players do, measured on 500,000 notes of theirs: more on the high notes, less on the last of a phrase, repeated notes let go, air between phrases (R). For every tune, and `style="jazz"` for a solo.
- A bowed or blown note lasts as long as you write it: past the end of its recording it goes round. A soloist still has to breathe: after 8 to 10 seconds, let them, or hand the note to another part. A section of strings needs no air.
- The last note before a rest dies, 9 dB from its first moment to its last, and with a bow the first of a phrase grows 5 (R). Where somebody alone is let go like a switch, `bow(song, "violin")` after `breathe` does it, `blown=True` for winds; in a quartet it is too much. Over what they hold for bars, a hairpin of your own: `fx.swell((beat, -6), (beat + 8, 3))`, and notes that touch (`~`).
- A soloist in jazz comes 25 ms late on the beat and in time off it, and swings less than the ride: 1.6 to 1 where the drums do 2 (R). `breathe(style="jazz")` and `swing=swinging(bpm)`.
- Slow, solo or romantic: `song.sway` for the phrases and `song.ritard` for the end. A band with drums keeps its tempo until the last bar.
- Short notes want recordings of short notes: `Sfz("TrumpetSus", short="TrumpetStac")` and the like for all that is blown or bowed. The long ones speak late and swell, and cut short they are sighs.
- A folk tune without its ornaments is a scheme of it: `D5:1t`, `m`, `c`, `r`, `g`, `k` in a `line`, on the strong notes, and other ones when it comes back.
- Bends into a note from a semitone below are what makes a guitar or a sax speak: `bend()`. A synth that leads slides: `glide=` in its `Surge`, on the notes that you tie.
- A piano that rings has its pedal: `pedal()`, changed with the harmony. Write each hand in a track, `breathe` the one that sings, and then `song.hands("piano", "left", "right")` makes them one: two tracks are two pianos, and the same string of both beats and sounds dirty.

## Mixing: say how much each part is heard
`Channel(heard=9)`. The digits are what matters, not the decibels, and Levare finds the faders:

| Part | Pop, film | House, techno | Disco | Hip hop | Jazz, chamber |
| --- | --- | --- | --- | --- | --- |
| Lead or solo | 9 | 7 | 7 | 7, and 5 under a voice | 9 |
| Bass | 7 | 8 | 7 | 8 | 7 to 8 |
| Kick | 7 | 9 | 7 | 9 | 5 |
| Snare, clap | 6 | 7 | 6, 7 | 8, 6 | 5 to 6 |
| Hats, cymbals | 3 | 6, 4 | 5, 3 | 5, 2 | 4 to 5 |
| Second voice, answers | 4 to 6 | 6 to 7 | 4 | 6 | 8 |
| Chords: keys, guitars, organ | 4 | 6 | 3 to 5 | 5 | 6 |
| A loop off a record, its stabs | | | | 7 | |
| Brass, percussion, toms | 4 to 5 | 6 | 3 to 6 | 4 | 4 |
| Pads, strings behind | 2 to 3 | 6 | 2 | 3 | 4 |

- Rock has its riff in front, and its own digits in its [page](styles/rock.md).
- `levare run` ends with a table, `heard`: the digit of each part in each section, as it came out, and its fader. Read it as you would listen: who is in front, who is lost, who never lets the lead through. A bus with several parts has a row at the end, as if it were one: six horns in unison are a 9, and each of them a 4.
- **What people dance to stands in front of who holds.** `strokes` in the run says by how many dB the snare and the claps stand over what goes on around them: from 8 to 14 in half of the published pieces, and 5 at least behind a wall of guitars. In seven of ten pieces that somebody turned down beside a published one, it was less than two thirds of what that one had; in none of the eight approved. Do not turn the drums up alone: strings, horns, guitar and keys go one or two digits down in the chorus, that is where they bury them.
- A sub alone in its octave needs little: 3 or 4 is a wall. Look at `bands` in the run, that says by how many decibels it is over a record of its genre.
- Few things in front. When five parts ask for an 8 nobody gets it, and the run says by how much. Take a part out of that section before you turn it down. In a disco the kick, the snare, the clap, the bass and the lead are all in front, and there a 7 is as much as each can have: a digit less for everybody is the same mix, to the tenth of a dB.
- `clear` counts what covers the lead, and no more, as a tune that is written down again from the mix: it says nothing of a lead of one note, of a chord or of a record: listeners have not found what it finds. Low where the lead has its 9, look at the register or the rhythm, and not at the level. Two hands of one piano share their octave by nature: leave it.
- A part has one fader in a section: a loud riff and the soft strokes under it, on one track, keep their distance. Give each its own. What an echo or a hall brings back is in no row of the table.
- With `level` in place of `heard`, by hand: lead -4, bass -7, kick and snare -10, chords -13, pads -14, hats -19.
- Low cut everything but kick and bass. Cut before you boost; boosts under 4 dB.
- Two or three spaces for the whole piece, not one for each part. Pre-delay 5 to 10 ms small, 25 to 60 large. Low cut the reverb at 200.
- Drum bus 2 to 3:1, attack 15 to 30 ms, 2 to 4 dB, for a rock band. None in what people dance to: with it and a little saturation the strokes of a disco fell from 12.5 dB to 7.9. Voice 3:1 fast.

## Mastering
| Genre | LUFS | genre= |
| --- | --- | --- |
| Classical, film, a piano or a harp alone | -18 to -16 | classical |
| Ambient | -20 to -16 | ambient |
| Trailer | -16 to -13 | rock |
| Jazz of a few players, folk, acoustic | -16 to -14 | jazz, folk |
| Big band, swing with brass, funk of horns | -15 to -13 | bigband |
| Pop, rock, metal, blues, synthwave | -14 to -12 | pop, rock, metal, blues, electronic |
| Funk, disco, reggae, dub, latin | -16 to -14 | funk, disco, reggae, latin |
| House, techno, trap, drum and bass | -10 to -8 | electronic, hiphop, dnb |

A style goes by its own name too, `genre="disco"` or `"techno"`, and `levare check` says whose recordings it was measured on: a surf is asked of the rock. Where `levare style` has a piece of it, `Master(like="surf")` and `check --like surf` say the same, and a genre may say the opposite: follow the piece.

Streaming plays everything near -14, so louder only buys density, and pays for it with the strokes. The same mix had 10.4 dB from its loudness to its peaks at -11.5, and 12.8 at -14: turned down to stand beside a published piece, the first one was flatter and weaker. The seven pieces that people approved are at -13 to -16. With nothing said, `Master()` goes to -14. True peak at or under -1 dBTP (R). Keep peak to loudness over 8 dB, but in hard techno, which is a wall: 7 is what it sounds like.

## A beat made of loops
What was chosen, of two, for an old school boom bap, heavy: 93 BPM, G minor, two bars from the first second to the last.
- The break is written once, `drums.play(0, 2, ...)`, and goes round to the last stroke the same: `loop(song, 0, 8, until)`. A human take that changes in each bar is a band, not a beat. Before that, one strength for the kick and one for the snare: `for n in drums.snare.notes: n.velocity = 122`, but for its ghosts.
- Then a DJ arranges, with cuts and not with new parts: `stop` takes the drums out for two beats before a hook, or for a bar in the middle of a verse, and the bass goes on. The verse is the loop without its trumpets, 1.5 LU down, with its middle empty for a voice; the hook has the horns and the scratch.
- The dirt is on the buses: `sampler(3)`, `compress(-16, 3, 20, 90)` and `saturate` on the drums; `sampler(3)`, `high_cut(5500)` and `vinyl(-28)` on the loop. The bass stays out of both.
- A loop that has to sound lifted from an old record can be one, with `chop`: the [page](styles/boombap.md) of boom bap has it written out.
- `feel` complains that nothing varies, and that is the idea. An hour later what is left is the riff: spend the time on those two bars.

## Starting points
Some have a page, short, with the groove written out, what it is made of and what spoils it. Read the one that you need and no other. It is a place to leave from and not a mould: what the person asks goes first, and the same page has to give two different pieces. Where it says another thing than `levare style`, which is one piece of many, the page goes first: it has what people said. [afrobeat](styles/afrobeat.md), [ambient](styles/ambient.md), [battle](styles/battle.md), [big band](styles/bigband.md), [boom bap](styles/boombap.md), [carnival samba](styles/carnival.md), [Celtic](styles/celtic.md), [chiptune](styles/chiptune.md), [city pop](styles/citypop.md), [country](styles/country.md), [cumbia](styles/cumbia.md), [disco](styles/disco.md), [disco with strings](styles/disco-strings.md), [eurobeat](styles/eurobeat.md), [flamenco](styles/flamenco.md), [funk](styles/funk.md), [gospel and slow soul](styles/gospel.md), [klezmer](styles/klezmer.md), [piano alone](styles/piano.md), [reggae and dub](styles/reggae.md), [reggaeton](styles/reggaeton.md), [rock](styles/rock.md), [salsa](styles/salsa.md), [string quartet](styles/quartet.md), [samba, bossa and baião](styles/samba.md), [synthwave and the eighties](styles/synthwave.md), [tango](styles/tango.md), [tavern, medieval](styles/tavern.md), [trance](styles/trance.md), [trap](styles/trap.md), [ukulele](styles/ukulele.md), [music for a video that sells or explains](styles/uplifting.md).

| Genre | BPM | Bones |
| --- | --- | --- |
| Surf, rock and roll | 140 to 175 | drums that mark all the time: the ride or the floor tom in eighths, the snare on two, its and, and four, as near the front as the lead, 7 and 7. A clean bridge guitar with the `spring`, whose long notes are picked in sixteenths in one of the tunes; another that strums, bass in eighths, organ, a tenor sax. The guitar calls and the toms answer. One made so was preferred to a published one, for being livelier |
| Rock | 90 to 170 | the riff is the tune: two guitars wide through `fx.crunch`, a bass with the kick, drums at 9, and somebody who leads now and then: its [page](styles/rock.md) |
| Metal | 140 to 200, a breakdown at half | the riff is the piece, `levare.heavy` plays it: low string muted and short, chords of a fifth that ring where the riff breathes, a flat second or a tritone. The guitars at 7, lead at 8 where there is one; bass on the same notes at 6, kick with the riff at 7, `china` on the quarters of a breakdown. A quiet bar somewhere, or nothing is heavy |
| Bossa, latin | 100 to 140 | nylon, sidestick, congas and shaker, bass on one and the and of two |
| Salsa | 140 to 150 in the street: its [page](styles/salsa.md). 180 to 210 to dance, felt at half | To dance, `levare.clave` writes the hands, the piano and the bass, on one clave of two bars that never turns round; the tune and the horns are yours and agree with it too: on the side of three they lean on 1, the and of 2 and 4, on the side of two on 2 and 3. Shell under the tune, bells under the chorus and the mambo. Horns in four voices, `harmony`, that answer, with a `fall` where a phrase ends. Form: tune, chorus and answers, mambo of brass, solo, percussion alone, tune |
| Irish, Celtic | jig 110 to 126 in 6/8, or 144 with a big drum: its [page](styles/celtic.md); reel 200 to 230 in 4/4, air 60 to 86 | one tune in eight bars played twice, another eight twice, dorian or mixolydian; everybody plays that tune, each in their way, and nobody has a solo. `SViolinVib`, flute, `Button Accordion`, `Frame Drum`; a guitar in open fifths. A set changes of tune, goes up in key and does not slow down |
| Jazz, blues | 120 to 220 | `walk`, `comp` and `drums.play(style="jazz")` under a head, some solos and the head again; the lead rests every four bars |
| City pop | 98 to 116 | ninths over a drum machine that dances, electric piano, a clean guitar that chops, a tenor sax in the chorus: its [page](styles/citypop.md) |
| Jazz ballad | 60 to 90 | piano or Rhodes, upright, soft drums (ghost notes, `sidestick`, `hat_pedal`), sax |
| Lo-fi, hip hop | 70 to 92 | Rhodes, laid-back snare, swing in sixteenths, `saturate` on the bus, rain on a window far behind |
| Boom bap | 86 to 96 | the drums are the piece: one break, played once and looped, a kick and a snare that crack at 9, `sampler` on their bus. Two dark bars that hardly change, under `vinyl`, and a fat bass at 7: its [page](styles/boombap.md) |
| Hard rap of the west coast, 1990 to 1993 | 93 to 103 | the same, heavier: a bass riff that falls on the flat five or the flat second, horns that shout on that note, a `scratch` in the hooks. See below |
| G-funk | 88 to 98 | a sine that whistles high with `glide`, a round synth bass, ninth chords on a Rhodes, clap over the snare |
| House | 118 to 128 | `Drums(song, "909")`, four on the floor, off-beat hat, strong duck, `sweep` into the drop |
| Techno | 128 to 142 | the `909`, few notes, long `sweep`s, `echo` |
| Drum and bass | 168 to 176 | a human break cut in pieces, snare on two and four, kick on one and the and of three; a sub in long notes under it, and all the rest at half that speed |
| Eurobeat | 150 to 160 | a riff of two bars, a bass in the three sixteenths after each kick, and a kick that leaves three times to come back: its [page](styles/eurobeat.md) |
| Hard techno | 150 to 170 | the kick is the piece: a synth kick through `saturate` on a bus with its rumble, that lets go before the next one; a hat off the beat, one shout of three or four notes, a flat second |
| Piano alone, felt, neoclassical | 60 to 80, in three | a wheel of two to four keys in sixteenths that never stops, a slow tune on top, a waltz under it, chords that share their notes |
| Horror, dark ambient | free, 50 to 66 | one small tune that anybody could sing, in an instrument out of its place, with something wrong in it always at the same point: a note that lacks, a shadow a beat late. Drones and clusters behind, low; bowed metal (`levare find bowed`), `Choir - Ooh` far away, a clock, a door. The silence is what scares: a note that comes 20 dB over it is a cheap trick |
| Film | free, `spot` | strings and brass, timpani, big hall, a wide `arc`: [film.md](film.md). A chase, an army or a boss: [battle](styles/battle.md) |
