# The sounds

`studio find` lists all of them; these are where to start. What is written is what sounds: the octave and the slow attack of each instrument are measured once and corrected.

| Need | Name | Notes |
| --- | --- | --- |
| Grand piano | `Sfz("salamander")` | 16 strengths; the best sound here |
| Rhodes | `Sfz("jRhodes3d-st.sfz")` | add `tremolo` and light `saturate` |
| Drums | `Drums(song, "vintage" / "jazz" / "jazz-full" / "rock")` | mix kits: `{"kick": "rock"}`. The rock kick has the real low end. The jazz kits also hold bongos, congas, claves, shaker, guiro, tambourine |
| Electric bass | `Sfz("05-darkblack_pluck")`, `Sfz("03-babyblue_all")` | `01-darkblack_keysw` has staccato, ghost |
| Upright bass | `Sfz("d_smolken_rubner_bass_pizz")`, `..._arco` | up to C4 |
| Twang guitar | `Sfz("EGuitarFSBS-clean bridge 20260807")` | into `amp()` |
| Clean and low guitar | `Sfz("emily_clean")` | goes down to A1, so it does the baritone lines |
| Archtop | `Sfz("Shinyguitar/Programs/main.sfz")` | jazz; CC 101 is the tone, CC 110 mutes |
| Second electric | `Sfz("07-black_twang")` | E2 to D6; `08-black_staccato` for muted parts. The green one is 26 cents sharp at the bottom |
| Distorted guitar | `Sfz("EGuitarFSBS-dist1")` | fifths, twice, hard to each side |
| Nylon | `Sfz("SpanishClassicalGuitar")` | small, fine in a mix |
| Tenor sax | `Sfz("Weresax/Programs/Sax.sfz")` | C#3 to G#5; bend into notes |
| Orchestra | `ViolinEnsSusVib`, `CelloEnsSpic`, `FHornSus`, `TrumpetStac`, `Harp`, `Timpani`... | winds, brass and percussion are strong; layer the strings with a Surge pad and a big hall |
| Mallets, bells | `Sfz("Vibraphone - Soft Mallets")`, `Sfz("Struck Idiophones/Marimba.sfz")`, `Sfz("Kalimba, Kenya")` | the orchestra has some of the same names, so give the folder too. A glockenspiel sounds an octave over what is written: `transpose=-12` |
| Hand percussion | `Sfz("Conga.sfz", tuned=False)`, Bongos, Cajon, Darbuka, Guiro, Claves, Cabasa, Shaker | `studio show` for the keys |
| World | harmonicas, recorders, saxello, Dan Tranh, harpsichords, two harps, mbiras, didgeridoo | `studio find world` |
| Electronic drums | `Surge("Percussion/Kick 909ish")`, `studio find clap`, `studio find 808` | as tracks of their own, one pitch |
| Synths | `Surge("Basses/...")`, `Leads`, `Pads`, `Plucks`, `Polysynths` | 3,300 patches; audition the one you pick |
| Sketch of anything | GeneralUser GS (SF2) | not wired: no player for SF2 is installed |

Real spaces for `fx.space()`: Voxengo ("Musikvereinsaal", "Masonic Lodge", "Nice Drum Room", "Scala Milan Opera Hall", "French 18th Century Salon", "St Nicolaes Church") and EchoThief, plus `"spring"`. Cabinets: "Direct Cabinet N1" to "N4"; N3 is the all-rounder, N4 is bright and full.

`studio-sounds NAME` or a set downloads more, pinned and hashed, from `sounds/manifest.json`. Add a library only with a licence that allows commercial music, and write the licence and the credit in the manifest.
