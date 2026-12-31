# Third parties

This repository holds code, text and three scores. It holds no sample, no impulse response, no synth and none of its sounds: `levare setup` downloads them from their authors to your computer.

## Programs

| Program | Licence | How it is used |
| --- | --- | --- |
| [sfizz](https://github.com/sfztools/sfizz) | BSD-2-Clause | built from its source with the changes of [`sfizz.patch`](src/levare/data/sfizz.patch), which are under its same licence, and run as a program |
| [Surge XT](https://surge-synthesizer.github.io/) | GPL-3.0 | downloaded from its release, optional |
| [pedalboard](https://github.com/spotify/pedalboard) | GPL-3.0 | the host of Surge XT, optional: installed by you with the `synths` extra, and run as a program of its own |
| [FFmpeg](https://ffmpeg.org/) | LGPL or GPL, by its build | the one of your system, run as a program |

Levare does not include or link any of them. If you distribute a bundle that carries Surge XT or pedalboard, the GPL applies to that bundle.

The container is such a bundle: it carries sfizz, pedalboard and FFmpeg, each a program of its own beside Levare, and no Surge XT and no sound, which `levare setup` downloads there as anywhere else. FFmpeg is built from its release without changes and without its GPL parts, with [LAME](https://lame.sourceforge.io/) (LGPL-2.0) and [dav1d](https://code.videolan.org/videolan/dav1d) (BSD-2-Clause) as Debian packs them. The [`Dockerfile`](Dockerfile) says where the source of each one is and how it was built, and the image keeps their licences in `/usr/share/doc`, in `/opt/levare/players` and beside each Python package.

## Networks

`levare hear` does the sums of three networks that others taught, in code of its own. `levare setup` downloads the weights of the first two from their authors, and of the third from a [release of Levare](https://github.com/SergioDeIscarValera/levare/releases/tag/character-1): the half of it that hears, with its numbers rounded to whole ones from -127 to 127 by rows, as `tools/learn/character.py` leaves it.

| Network | Licence | What for |
| --- | --- | --- |
| [Hybrid Transformer Demucs](https://github.com/adefossez/demucs), by Simon Rouard, Francisco Massa and Alexandre Défossez | MIT, © Meta Platforms, Inc. and affiliates | tells drums, bass, a voice and the rest apart |
| [EfficientAT](https://github.com/fschmid56/EfficientAT), by Florian Schmid, Khaled Koutini and Gerhard Widmer | MIT, © 2022 Florian Schmid | hears what makes each sound |
| [CLAP](https://huggingface.co/laion/larger_clap_music_and_speech), by Yusong Wu, Ke Chen, Tianyu Zhang, Yuchen Hui, Marianna Nezhurina, Taylor Berg-Kirkpatrick and Shlomo Dubnov, of LAION | [Apache License 2.0](src/levare/data/basic-pitch-license.txt) | hears what a recording is like |

And `levare see`, of a third one, whose weights are small and are here, in `src/levare/data/notes.npz`: [Basic Pitch](https://github.com/spotify/basic-pitch), by Rachel Bittner, Juan José Bosch, David Rubinstein, Gabriel Meseguer-Brocal and Sebastian Ewert, © 2022 Spotify AB, under the [Apache License 2.0](src/levare/data/basic-pitch-license.txt). They were taken out of its file `nmp.onnx` as they are and given other names. The four tables that begin with `real` in the same file are not of Spotify: they were learnt here from Levare's own instruments and from GuitarSet, below.

## Libraries

Python libraries: NumPy, SciPy, soundfile, mido (permissive licences) and py7zr (LGPL-2.1).

The letters of the pictures are drawn from [Inter](https://github.com/rsms/inter) (OFL-1.1), and their colours are the `magma` map of Matplotlib (CC0).

## What the taste was learnt from

`src/levare/data/taste.npz` holds a few thousand weights: how often people do each thing, and no tune. `hearing.npz`, beside it, holds what a beat, a chord or a tune sounds like, learnt from Levare's own band playing the first three, and `humming.npz` which note and which rhythm follows which in them. The scripts are in [tools/learn](tools/learn), and they read:

| Collection | Licence |
| --- | --- |
| [Nottingham Music Database](https://abc.sourceforge.net/NMD/), by Eric Foxley: 947 folk tunes, traditional | none stated |
| [POP909](https://github.com/music-x-lab/POP909-Dataset), by Ziyu Wang and others: 909 songs | MIT |
| [Weimar Jazz Database](https://jazzomat.hfm-weimar.de/), by the Jazzomat Research Project: 408 solos | ODbL-1.0 |
| [McGill Billboard](https://ddmal.ca/research/The_McGill_Billboard_Project_(Chord_Analysis_Dataset)/) annotations: the chords of 807 songs | CC0-1.0 |

`src/levare/data/rhythms.npz` counts how long people wait from one note to the next in the first three. `src/levare/data/people.npz` holds 21 quantiles of twelve things counted in 8,589 songs of the [Lakh MIDI Dataset](https://colinraffel.com/projects/lmd/), by Colin Raffel, CC-BY-4.0, and nothing of any of them. *Colin Raffel. "Learning-Based Methods for Comparing Sequences, with Applications to Audio-to-MIDI Alignment and Matching". PhD Thesis, 2016.*

`src/levare/data/pianists.npz` does hold music: 360 passages of eight bars, the piano part alone, out of POP909. Its licence asks for this notice: *MIT License. Copyright (c) 2020 Music X Lab. Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the following conditions: The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software. The software is provided "as is", without warranty of any kind, express or implied, including but not limited to the warranties of merchantability, fitness for a particular purpose and noninfringement. In no event shall the authors or copyright holders be liable for any claim, damages or other liability, whether in an action of contract, tort or otherwise, arising from, out of or in connection with the software or the use or other dealings in the software.*

`src/levare/data/cast.npz` gives thirty-one instruments a name in what the second network hears. It was learnt from [OpenMIC-2018](https://zenodo.org/records/1432913), 20,000 pieces of ten seconds, by Eric Humphrey, Simon Durand and Brian McFee, with Spotify and MARL@NYU, CC BY 4.0, and from 9,712 short arrangements of the [Lakh MIDI Dataset](https://colinraffel.com/projects/lmd/), by Colin Raffel, CC BY 4.0, played by [GeneralUser GS](https://www.schristiancollins.com/generaluser.php), of S. Christian Collins, whose licence leaves it free for any music and any software, and by the libraries that Levare downloads. Nothing of their sound nor of their notes is here. How often each one plays was counted in 4,500 songs of Lakh. How far the recordings of a genre lie from its mean, in `src/levare/genres.py`, was counted in 2,600 pieces of OpenMIC.

`src/levare/data/pieces.npz` holds what `levare check --like` measures in a published piece of each style, a thousand numbers for each: its tone, its groove, how it grows. No sound of them is here, no chord and no tune. `levare style` names each with its author. Those by [Kevin MacLeod](https://incompetech.com) are under CC BY 4.0, and the rest were made with Levare.

How finely `src/levare/hum.py` listens was set on half of [vocadito](https://zenodo.org/records/5578807), 40 recordings of people who sing, by Rachel Bittner and others, CC BY 4.0. Nothing of it is here.

`src/levare/data/cuts.npz`, fifteen numbers, was learnt from the shots of the [BBC Planet Earth dataset](https://zenodo.org/records/14865504), marked by Lorenzo Baraldi and others, CC BY 4.0. Nothing of the films is here. `src/levare/data/reading.npz` was learnt from the tunes and the chords of the table above and from FiloBass, and holds no notes. The style "walk" was learnt from [FiloBass](https://zenodo.org/records/10069709), 48 lines of double bass written down and checked by Xavier Riley and Simon Dixon, CC BY 4.0. `src/levare/data/trio.npz` holds when the left hand of a pianist came down, for how long and how hard, in 360 passages of eight bars out of the [Jazz Trio Database](https://github.com/HuwCheston/Jazz-Trio-Database), by Huw Cheston and others, MIT, and the names of the pianist and the tune, but no notes.

`src/levare/data/guitarists.npz` holds the strokes of 180 accompaniments, twelve or sixteen bars each, out of [GuitarSet](https://zenodo.org/records/3371780), by Qingyang Xi, Rachel Bittner, Johan Pauwels, Xuzhou Ye and Juan Pablo Bello, CC BY 4.0: the string, the fret, the time and the strength of each note, brought to a grid of 96 parts of a beat, and none of the sound.

`src/levare/data/speaker.npz`, two curves of 208 numbers, says how loud each pitch comes out of a guitar speaker. It was measured in [EG-IPT](https://zenodo.org/records/15205644), a guitar recorded straight and before its speaker at once, by Marco Fiorini, Nicolas Brochec, Joakim Borg and Riccardo Pasini, CC BY 4.0. No sound of it is here, and no impulse response: the filter is worked out from the curves.

The numbers of `src/levare/breath.py`, how players lean on a line, come from the same solos and from the melodies of POP909.

## Sounds

`levare sounds` prints this list too. The addresses are in [manifest.json](src/levare/data/manifest.json).

| Library | What | Licence | Credit |
| --- | --- | --- | --- |
| `salamander` | Grand piano, 16 velocity layers | CC-BY-3.0 | Salamander Grand Piano by Alexander Holm, restored by the Accurate-Salamander project of Chisato Yamauchi |
| `virtuosity-drums` | Jazz and pop drum kit, six microphones | CC0-1.0 |  |
| `muldjordkit` | Rock and metal drum kit | CC-BY-4.0 | Drum samples provided by DrumGizmo.org |
| `black-and-blue-basses` | Electric basses, finger and pick | CC0-1.0 |  |
| `grooves` | Groove MIDI: human drum performances | CC-BY-4.0 | Groove MIDI Dataset by Google LLC |
| `impulses-voxengo` | Impulse responses, halls and plates | Voxengo: royalty-free, commercial use allowed |  |
| `impulses-echothief` | Impulse responses of real spaces | EchoThief: derivative works allowed, no redistribution |  |
| `guitar-nylon` | Spanish classical guitar | CC0-1.0 |  |
| `emilyguitar` | Electric guitar | CC0-1.0 |  |
| `guitar-clean` | Clean electric guitar | CC0-1.0 |  |
| `rhodes` | 1977 Rhodes, five velocity layers | CC-BY-4.0 | jRhodes3d by Jeff Learman |
| `guitar-distorted` | Distorted electric guitar | CC0-1.0 |  |
| `sax` | Tenor sax | CC0-1.0 |  |
| `guitars-rock` | Rock guitars, black and green | CC0-1.0 |  |
| `double-bass` | Double bass, pizzicato and bowed | CC0-1.0 |  |
| `shinyguitar` | Archtop guitar | CC0-1.0 |  |
| `orchestra` | VSCO 2 CE: strings, winds, brass, percussion | CC0-1.0 |  |
| `world` | VCSL: congas, bongos, vibraphone, claves, mallets, keys | CC0-1.0 |  |
| `choir` | A choir of men and women on three vowels, soft and strong | CC-BY-4.0 | VocalSet by Julia Wilkins, Prem Seetharaman, Alison Wahl and Bryan Pardo |
| `soloists` | Flute, oboe, clarinet, bassoon, alto sax, trumpet, horn, trombone, tuba, violin, viola, cello, double bass, bandoneon and accordion, that play alone | CC-BY-4.0 | TinySOL by Carmine-Emanuele Cella, Daniele Ghisi, Vincent Lostanlen, Fabien Lévy, Joshua Fineberg and Yan Maresz, Ircam |
| `solo-strings` | Violin, viola and cello that play alone, without vibrato: held, bounced and plucked | University of Iowa: any project, without restrictions | Musical Instrument Samples by the University of Iowa Electronic Music Studios |
| `accordion` | Button accordion | CC0-1.0 |  |
| `bagpipe` | Bagpipe in G, with its drones | CC0-1.0 |  |
| `heavy-guitars` | Metal guitars: chords of a fifth muted by the palm and open, twice each, and single notes | CC0-1.0 |  |
| `things` | Things that sound: rain, thunder, wind, sea, fire, birds, people, doors, steps, clocks, a heartbeat | CC0-1.0 |  |
| `saxophones` | Soprano, alto, tenor and baritone sax | CC-BY-4.0 | Solo saxophones by the Music Technology Group, Universitat Pompeu Fabra, mapped by kinwie |
| `hands-and-feet` | Body percussion: claps, snaps, stomps | CC0-1.0 |  |
| `banjo` | Guitar banjo of six strings | CC0-1.0 |  |
| `brushes` | Drum kit played with brushes | CC0-1.0 |  |
| `snares` | Four snares, of aluminium, maple, steel and a deep one, and some people who clap | CC0-1.0 |  |
| `machines` | Four drum machines, 808, 909, eighties and dembow, and the 808 as a bass | CC0-1.0 |  |
| `electric-pianos` | Electric grand CP80, Wurlitzer and Pianet | CC-BY-3.0 | E-Pianos by Greg Sullivan |
| `steel-drum` | Steel drum of Trinidad | Unlicense |  |
| `ukulele` | Ukulele | CC0-1.0 |  |
| `hang` | Hang, or handpan, tuned in D minor | CC0-1.0 |  |

The orchestra is [VSCO 2 CE](https://github.com/sgossner/VSCO-2-CE) and the instruments of the world are [VCSL](https://github.com/sgossner/VCSL), both by Versilian Studios. [`tools/learn/archives.py`](tools/learn/archives.py) packs their recordings to the bit, without the ones that no map plays, in a [release of Levare](https://github.com/SergioDeIscarValera/levare/releases/tag/libraries-1).

The piano is the Salamander of Alexander Holm as the [Accurate-Salamander project](https://www.ir.isas.jaxa.jp/~cyamauch/AccurateSalamander/) of Chisato Yamauchi restored it, key by key. [`tools/learn/piano.py`](tools/learn/piano.py) leaves its strings alone, in 16 bits, and it is in a [release of Levare](https://github.com/SergioDeIscarValera/levare/releases/tag/piano-1) under their licence.

The choir was put together here, by [`tools/learn/choir.py`](tools/learn/choir.py), out of twenty people of [VocalSet](https://zenodo.org/records/1442513) who sang alone, and is in a [release of Levare](https://github.com/SergioDeIscarValera/levare/releases/tag/choir-1) under their licence. The metal guitars were put together the same way, by [`tools/learn/heavy.py`](tools/learn/heavy.py), out of two instruments that Carbonthief [gave to the public domain](https://files.renoise.com/forum/downloads/Instruments/Carbonthief-Power_Chords_Std_DI/). The things that sound were chosen, by [`tools/learn/things.py`](tools/learn/things.py), among the recordings that their authors gave to the public domain in Freesound and that people listened to one by one for [FSD50K](https://zenodo.org/records/4060432), by Eduardo Fonseca, Xavier Favory, Jordi Pons, Frederic Font and Xavier Serra. Their `LICENCE.txt` names who recorded each one. The kit with brushes was chosen and mixed, by [`tools/learn/brushes.py`](tools/learn/brushes.py), out of [Swirly Drums](https://github.com/sfzinstruments/karoryfer.swirly-drums), by Karoryfer Samples; the four snares and the people who clap, by [`tools/learn/snares.py`](tools/learn/snares.py), out of [Frankensnare](https://github.com/sfzinstruments/karoryfer.frankensnare), by Karoryfer Samples too; and the banjo was tuned, by [`tools/learn/banjo.py`](tools/learn/banjo.py), from [ganjo](https://github.com/sfzinstruments/ganjo), by itsclipping. All of them are in the public domain. The drum machines were made from nothing, by [`tools/learn/machines.py`](tools/learn/machines.py), out of what is published of their circuits: no sample of any machine is in them, and who made those machines has nothing to do with these. Their cymbals and the strokes of the eighties are of [Virtuosity Drums](https://github.com/sfzinstruments/virtuosity_drums), in the public domain too, through the few bits that those machines had.

The players who play alone were cut, tuned and made to last by [`tools/learn/soloists.py`](tools/learn/soloists.py) out of [TinySOL](https://zenodo.org/records/3685367), that fourteen people recorded at Ircam, and are in a [release of Levare](https://github.com/SergioDeIscarValera/levare/releases/tag/soloists-1) under its licence. The bandoneon is their accordion, with two reeds to a key. The strings without vibrato were made by [`tools/learn/bowed.py`](tools/learn/bowed.py) out of the [Musical Instrument Samples](https://theremin.music.uiowa.edu/MIS.html) of the University of Iowa, "freely available" since 1997 and that "may be downloaded and used for any projects, without restrictions".

CC0 asks for nothing. CC-BY asks for a credit in what you publish: `credits.txt`, beside each piece, writes the ones it needs. Voxengo and EchoThief let you use their spaces in your music, and do not let you pass the files on.

## Formulas

- Equaliser: *Audio EQ Cookbook*, Robert Bristow-Johnson.
- Compressor: *Digital Dynamic Range Compressor Design*, Giannoulis, Massberg and Reiss, 2012.
- Final ritard: *Does music performance allude to locomotion?*, Friberg and Sundberg, 1999.
- Loudness and true peak: ITU-R BS.1770 and EBU R 128.
