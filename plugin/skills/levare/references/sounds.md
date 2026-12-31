# The sounds

`levare find` lists all of them; these are where to start. What is written is what sounds: the octave and the slow attack of each instrument are measured once and corrected.

| Need | Name | Notes |
| --- | --- | --- |
| Grand piano | `Sfz("salamander")` | 16 strengths, only its strings: no hammer nor pedal; the best sound here |
| Upright piano | `Sfz("Upright Piano, Knight")` | two strengths, darker and nearer than the grand. For a felt piano: soft hands, the `pedal`, and `fx.toned` if there is a recording to follow. `Sfz("Upright Piano, Yamaha")` is bright |
| Rhodes | `Sfz("jRhodes3d-st.sfz")` | add `tremolo` and light `saturate` |
| Other electric pianos | `Sfz("CP80.sfz")`, `Sfz("Wurlitzer EP200")`, `Sfz("Pianet T.sfz")` | the electric grand of the ballads of the eighties, into `chorus`; the one of soul, that barks when it is hit, into `saturate`; and a soft one |
| Electric organ | `organ("888000000", "third")` from `levare.tonewheel` | a Hammond, with drawbars, percussion and a speaker that turns: [below](#the-electric-organ). C1 to C6 |
| Church organ | `Sfz("OrganLoud.sfz")`, `Sfz("OrganQuiet.sfz")` | pipes, with `Pedal` files for the feet; into `fx.space("St Nicolaes Church")` |
| Choir | `Sfz("Choir - Aah")`, `Oh`, `Ooh`; `Choir Women - Aah`, `Choir Men - Aah` | people, and no words. As four parts, women F3 to C6 and men D2 to A4, each a line that moves little, or as a pad behind a chorus. Softly it is another recording, not the same with less. Half a second of `fx.space("St Nicolaes Church")` on a send and it is a church |
| Accordion | `Sfz("Button Accordion")` | recorded from B3 to G6; under it, as a bass of chords, it is a stretch, and over G5 it is thin. It has two reeds, 18 cents apart: no `double` on it: musette, France, a cumbia, a polka |
| Bandoneon | `Sfz("Bandoneon")` | two dry reeds an octave apart, C2 to B6, and three strengths of bellows: soft it breathes and hard it bites. `Sfz("Concert Accordion")` is one reed alone, for a line that sings, a concertina or a harmonica that is far |
| Bagpipe | `Sfz("Bagpipe 2026")` | the chanter from F4 to G5; G2 and G3 are the drones, held all through. In G |
| Banjo | `Sfz("Banjo.sfz")` | a guitar banjo, D2 to F5, dark and short: as it is, an ear says piano. The skin and the pick: `[fx.low_cut(280, order=4), fx.bell(420, -4, 0.8), fx.bell(1200, 5, 1), fx.bell(3500, 10, 0.7), fx.shelf_high(6000, 9)]`, and `Strumstick.sfz`, `release=0.12`, on the same notes with that same `fx`. Rolls over three strings, thumb on the beat, and no strums |
| Ukulele, hang | `Sfz("Ukulele")`, `Sfz("Hang-D")` | the hang has only its nine notes, in D minor: A3 D4 E4 F4 G4 A4 Bb4 C5 D5 |
| Steel drum | `Sfz("jSteelDrum.sfz")` | of Trinidad, F#3 to F6 |
| Drums | `Drums(song, "vintage" / "jazz" / "jazz-full" / "rock" / "brushes")` | mix kits: `{"kick": "rock"}`, and [other snares and claps](#what-each-kit-is-made-of): `{"snare": "aluminium", "clap": "people"}`. The rock kick has the real low end. All of them play bongos, congas, claves, shaker, guiro, tambourine, clap |
| Electric bass | `Sfz("05-darkblack_pluck")` from B0, `Sfz("03-babyblue_all")` from E1 and lower | `01-darkblack_keysw` has staccato, ghost |
| Upright bass | `Sfz("d_smolken_rubner_bass_pizz")`, `..._arco` | up to C4. The bowed one dies away in 3 s: for a drone, `Solo Cello - Plain`, `CelloEnsSusVib` or `ContrabassSusVB` |
| Twang guitar | `Sfz("EGuitarFSBS-clean bridge 20260807")` | into `crunch(8)` or `amp()` |
| Clean and low guitar | `Sfz("emily_clean")` | goes down to A1, so it does the baritone lines |
| Archtop | `Sfz("Shinyguitar/Programs/main.sfz")` | jazz; CC 101 is the tone, CC 110 mutes |
| Acoustic guitar | `Sfz("Shinyguitar/Programs/main.sfz", controls=((100, 115),))` | the same one through a microphone: folk, strums. `levare audition Shinyguitar/Programs/main.sfz --cc 100=115` |
| Second electric | `Sfz("07-black_twang")` | E2 to D6; `08-black_staccato` for muted parts |
| Metal guitars | `guitars(song, low="D2")` from `levare.heavy` | two of them, muted by the palm and open: `riff` writes them. Each key of `Sfz("Heavy Muted L")` and `Sfz("Heavy Open L")` is a chord of a fifth by its root, B1 to G3, with no amplifier: into `high_gain()` |
| Rock guitars | `Sfz("04-green_twang")` one side, `Sfz("emily_clean")` the other, or `guitars(song, low="E2")` with `g.channels(gain=24, amp=fx.crunch)` | into `fx.crunch(24)`: whole chords by the first two, with `strums`, and chords of a fifth by the others. [styles/rock.md](styles/rock.md) |
| Lead guitar | `Sfz("Heavy Single L")` | B1 to E6, clean, into `fx.crunch(28, mid=4, bright=-3)`, or `high_gain(24)` in a metal. `R` is another take, for a second voice |
| Distorted guitar | `Sfz("EGuitarFSBS-dist1")` | the amplifier is in the recording: single notes and fifths |
| Nylon | `Sfz("SpanishClassicalGuitar")` | small, fine in a mix. Over B4 a note is gone in a second |
| Harp | `Sfz("Concert Harp")` with `fx.ring(-9)` | E1 to F#7. Nobody damps a harp: give it no `release`, which cuts each string and turns it into a piano, but where the harmony moves, 3. It leans to the left: `pan=0.12` or more, until `centre` is quiet. `Harp`, of the orchestra, is for a chord that ripples behind others |
| Tenor sax | `Sfz("Tenor Saxophone - Vibrato")` for the notes that stay, `Sfz("Tenor Saxophone - Non-Vibrato")` for the ones that run, as two parts with the same channel | G#2 to F6, soft up to 4 kHz and still a sax. `Tenor Saxophone - Staccato` for short tongued notes. `Weresax/Programs/Sax.sfz` bends well and is pretty, but the ear takes it for a synth: not where the sax is what names the piece |
| A section of saxes | `Sfz("MTG Alto Sax.sfz")`, `Soprano`, `Tenor`, `Baritone` | dry, close and in tune, and they hold for as long as you write. Alto C#3 to A5, soprano G#3 to E6, tenor G#2 to E5, baritone C2 to A4. For five of them, two altos, two tenors and a baritone: `harmony` in [api.md](api.md). `breathe(..., shakes=True)` gives the lead its vibrato. The alto alone in front pinches at 3 kHz: there, the tenor of the row above |
| Players who play alone | `Sfz("Solo Violin", short="Solo Violin - Spiccato")`, `Solo Viola`, `Solo Cello`, `Solo Double Bass`; `Solo Flute`, `Solo Oboe`, `Solo Clarinet`, `Solo Bassoon`, `Solo Alto Sax`; `Solo Trumpet`, `Solo Horn`, `Solo Trombone`, `Solo Tuba` | one person, every semitone recorded in three strengths, with their own vibrato: what is written softly is played softly and not only lower, so write 40 to 120. Near, dry and in one place: `pan`, and a hall of its own, `space` at -8 to -5. For who has the tune, a quartet, a film that comes near; the `Sus` of the orchestra are behind them. `short=` for a wind is its `Stac`: `short="ClarinetStac"` |
| Strings without vibrato | `Sfz("Solo Cello - Plain", short="Solo Cello - Spiccato")`, `Solo Viola`, `Solo Violin`; `Pizz` | another hand: a fiddle, old music, a whisper; and the plucks and the bouncing bow of the ones above |
| Orchestra | `SViolinVib` (one violin: a fiddle; from 63 up), `ViolinEnsSusVib` (up to D6), `CelloEnsSpic`, `FHornSus`, `TrumpetStac`, `Harp`, `Timpani`... Up to where: `TrumpetSus` and `Stac` C6, `FHornSus` F5, `TromboneStac` Bb4, `TromboneSus` F4 and no more, `TubaSus` D4 | winds, brass and percussion are strong; layer the strings with a Surge pad and a big hall |
| Mallets, bells | `Sfz("Vibraphone - Soft Mallets")`, `Sfz("Struck Idiophones/Marimba.sfz")`, `Sfz("Kalimba, Kenya")` | the orchestra has some of the same names, so give the folder too. The vibraphone rings for seconds whatever length you write, as with its pedal down: `release=0.3` for a tune of short notes |
| Thumb pianos, balafon | `Sfz("Kalimba, Kenya")`, `Sfz("Mbira dzaVadzimu")`, `Sfz("Balafon - Soft")` | brought in tune with a piano, to play with others. Alone, `tuned=False` leaves them as their makers tuned them |
| Hand percussion | `Sfz("Conga.sfz", tuned=False)`, Bongos, Cajon, Darbuka, `Frame Drum` (a bodhran), Cowbells (a campana), Guiro, Claves, Cabasa, Shaker | `levare show` says what each key plays. Of the Cajon, C4 is the slap and C#4 and D4 the low ones |
| Hands and feet | `Sfz("body.sfz", tuned=False)` | claps (C#4, and C4 with the fingers alone), snaps, stomps, slaps: `levare show body.sfz`. Under 100 Hz there is only the floor of the room: `low_cut(120)` for a clap. Palmas are three people, three tracks a few milliseconds apart: soft strokes are the deaf ones, hard ones the clear ones |
| World | harmonicas, recorders, saxello, Dan Tranh, harpsichords, two harps, mbiras, didgeridoo | `levare find world` |
| Things | `Sfz("Rain", tuned=False)`, Thunder, Wind, Sea, Stream, Fire, Crickets, Frogs, Birds, People, City, `Record Crackle`: they go round for as long as the note. `Clock`, `Heartbeat`, `Door Creak`, `Door Slam`, `Door Knock` (each key a hand that knocks several times: for one knock, `Steps on Wood`), `Steps on Wood`, `Steps Outside`, `Breath`, `Glass Break`, `Whoosh`, `Church Bells`, `Telephone`, `Train`, `Applause`... | recorded, one on each white key from C4: `levare show Rain` says which. A tick and its tock, or the two strokes of a heart, are two keys, to be written in time |
| Electronic drums | `Drums(song, "808" / "909" / "eighties" / "dembow")` | trap and rap, techno and house, synthwave and pop, reggaeton: [below](#the-drum-machines). Others are patches, `levare find kick`, as tracks of their own, one pitch |
| 808 bass | `Sfz("808 Bass")` | the long kick of the 808 in tune, C0 to C6 |
| Synths | `Surge("Basses/...")`, `Leads`, `Pads`, `Plucks`, `Polysynths` | 3,000 patches: ask by sound, below, and audition the one you pick |

## The drum machines

`Drums(song, "909")` plays as any other kit, and `{"kick": "dembow"}` swaps its parts with those of all of them.

| Kit | What it is | Kick |
| --- | --- | --- |
| `808` | round and soft, with a snare of two tones, metal hats, `cowbell`, `claves`, `shaker` (the maracas) and three congas: `conga_mute` is the high one | G1, 0.75 s until it is 20 dB down |
| `909` | hard: a kick that falls and clicks, a snare of noise, the clap of house, hats and cymbals in 6 bits | G1, 0.4 s |
| `eighties` | drums that were recorded, in 8 bits, and toms of a hexagonal pad that fall more than an octave. Its snare is dry: the room is `fx.space("Large Wide Echo Hall", gate=0.25)` on a send | Bb1, 0.2 s |
| `dembow` | `snare_tight` and `snare`, the fat one, take turns; `timbale_high`, `timbale_low`, a tight `shaker` | 50 Hz, 0.2 s: it leaves the bottom to the sub |

- **Harder is another sound**, not only a louder one: more click, more noise, a higher start. Hats in three strengths say more than sixteen alike.
- **The 808 that plays the tune** is `Sfz("808 Bass")`: written in the key, E1 to C2 for most, each note as long as it should sound, for the next one cuts nothing. `~` ties, and `t.bend` slides. Its strokes are the kick: under it, `Drums(song, "808", {"kick": "dembow"})` with a kick only where the bass begins, or none, and `Duck("kick", 5, 70)`. Hard, over 85, it has the overtones that a telephone needs. The kick of the kit has one note, G1: alone it is a bass in G, and in another key a drum.
- What a machine never had, a guiro or a triangle, it borrows from the `eighties`.

## The electric organ

```python
from levare.tonewheel import draw, organ

right = song.track("right", organ("888000000", "third"))
left = song.track("left", organ("848000000"))
draw(
    right, (at["solo"], "888400000"), (at["shout"], "888888888")
)  # over=2 to pull them in two beats
speaker = Bus(
    [fx.scanner("C3"), fx.saturate(5, 0.7), fx.leslie((0, "slow"), (at["shout"], "fast"))]
)
```

- Nine digits, one for each drawbar, 0 to 8: how much of 16', 5 1/3', 8' (the note), 4', 2 2/3', 2', 1 3/5', 1 1/3' and 1'. `888000000` with `"third"` is jazz; `888888888` the shout of a gospel or a rock; `848000000` a left hand that stays behind; `800000888` a whistle over a rumble; `008000000` a flute; `008806004`, with nothing under 8', stood in for the small organ of a surf band.
- It has no strength: `velocity` does nothing. What an organist has in its place is the bars, the foot, `fx.swell((beat, dB), ...)` on the bus, and the lever of the speaker.
- The percussion, `"third"`, `"second"`, `"third slow"`, `"third soft"`, sounds only when no other key is down: tie a run with `~` and it has it in its first note, leave a gap and each note pings. With it, leave the ninth bar at 0, as in the real one.
- A chord is held until the next one, with `~`: there is no pedal, and nothing rings.
- Both hands go to one bus: it is one speaker. `fast` for the end of a phrase and for the top of the piece, `slow` for the rest: the lever is played as another key, and one that stays in fast is a carousel. The vibrato, V1 to V3 or C1 to C3, is part of the organ and goes before the `saturate`.
- `fx.leslie` is for a guitar and a piano too.

## What each kit is made of

One stroke of each, at 112. A kit takes any part from another, and `drums.layer("snare", "rock")` puts two together.

| Kit | Kick | Snare |
| --- | --- | --- |
| `vintage` | 84 Hz, a knock with no low end: a third of it is over 500 Hz | the crack: 57 % of it is over 1.5 kHz |
| `rock` | 75 Hz, the only one with something under 60, short | body at 216 Hz and no crack: 2 % over 1.5 kHz, gone in 0.1 s |
| `jazz` | 84 Hz, round, all of it from 60 to 120, long | between both, short |

Four snares and some people who clap go into any kit, `{"snare": "aluminium", "clap": "people"}`, each with its side stick:

| Part | What it is |
| --- | --- |
| `aluminium` | 14 by 8 inches: body at 200 Hz and the wires over it, with rimshots. The one of a rock |
| `maple` | 14 by 6.5, body at 350 Hz, open; `snare_tight` is the same one with a cloth on it |
| `piccolo` | 12 by 5, of steel: high and with much wire |
| `deep` | 16 by 7: the lowest and the widest |
| `people` | claps of three persons and of some more, across the room |

For a snare that hits, `aluminium`, with a shelf of 5 dB from 2.5 kHz. In front of a band the vintage one, that is all from 1 to 4 kHz, is nearer to a clap than to a drum, with the rock one under it too. For a kick that does, the rock one with the vintage one over it.

## By how it sounds

Every one of them was played and measured, so ask for the sound and not for the name:

```
$ levare find pad --sounds "dark slow wide" --many 2
bright quick held tail noise bell rough moves wide touch
  1      0    8    9     2    3     1     4    9     0    surge:patches_3rdparty/...
```

- `levare find WORDS` writes the same ten digits beside each name, and `levare audition` under what it says of one: there is no need to play them to know which is dark, short or wide.
- `--sounds WORDS`: best first. bright dark, quick slow, held short plucked, ringing dry, noisy breathy pure, metallic glassy, rough smooth, moving still, wide narrow, expressive even, and warm, soft, lush, thin, aggressive, percussive. Any other word filters by name.
- `--like NAME`: what sounds nearest to an instrument, for a double, or for a second choice when one is out of range. `--like note.wav`: nearest to one long note that somebody recorded. `levare find surge snare --like drums.flac@74.7`, or `@74.7-74.9`: a stroke of a recording, that each one plays to be laid over it. 5 s for 40, 20 s for 200.
- `levare audition NAME` ends with who the ear takes it for: `sax 45%, trumpet 24%`. If the piece needs a sax that everybody knows for one, an instrument that is taken for another will not do, however it is called.
- A digit is a place among all: 9 is the tenth that has most of it. `touch` is how much a stronger hand changes it: a lead wants it, a pad does not.
- `levare audition "Door Knock"` says which pieces of a kit or a thing strike late, or several times in one recording: its `Wood` is five knocks, and a stomp of `body.sfz` comes 0.1 s after the heel.
- `levare feel SONG.py` ends with these digits for the parts of the piece. Pick parts that differ in `bright` and in `quick`: two that are alike in both, in the same octave, hide each other.

Real spaces for `fx.space()`: Voxengo ("Musikvereinsaal", "Masonic Lodge", "Nice Drum Room", "Scala Milan Opera Hall", "French 18th Century Salon", "St Nicolaes Church") and EchoThief, plus `"spring"`. Cabinets: "Direct Cabinet N1" to "N4"; N3 is the all-rounder, N4 is bright and full.

How long they last, in seconds: "Masonic Lodge" 0.5, "Nice Drum Room" 0.6, "Scala Milan Opera Hall" 0.9, "Musikvereinsaal" 1.4, "Parking Garage" 2.3, "LittlefieldLobby" 3.0, "SquareVictoriaDome" 3.2, "St Nicolaes Church" 3.3, "Large Bottle Hall" 3.8, "Large Wide Echo Hall" 4.6, "On a Star" 5.2. A hall that has to last longer: `fx.space("Musikvereinsaal", decay=2.5)`.

`levare sounds` lists the libraries with their licences, and `levare sounds NAME` downloads one.
