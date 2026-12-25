# Third parties

This repository holds code, text and three scores. It holds no sample, no impulse response, no synth and no patch: `levare setup` downloads them from their authors to your computer.

## Programs

| Program | Licence | How it is used |
| --- | --- | --- |
| [sfizz](https://github.com/sfztools/sfizz) | BSD-2-Clause | built from its source with one line changed, run as a program |
| [Surge XT](https://surge-synthesizer.github.io/) | GPL-3.0 | downloaded from its release, optional |
| [pedalboard](https://github.com/spotify/pedalboard) | GPL-3.0 | the host of Surge XT, optional: installed by you with the `synths` extra, and run as a program of its own |
| [FFmpeg](https://ffmpeg.org/) | LGPL or GPL, by its build | the one of your system, run as a program |

Levare does not include or link any of them. If you distribute a bundle that carries Surge XT or pedalboard, the GPL applies to that bundle.

Python libraries: NumPy, SciPy, soundfile, mido (permissive licences) and py7zr (LGPL-2.1).

The letters of the pictures are drawn from [Inter](https://github.com/rsms/inter) (OFL-1.1), and their colours are the `magma` map of Matplotlib (CC0).

## What the taste was learnt from

`src/levare/data/taste.npz` holds a few thousand weights: how often people do each thing, and no tune. They were learnt, with the scripts in [tools/learn](tools/learn), from:

| Collection | Licence |
| --- | --- |
| [Nottingham Music Database](https://abc.sourceforge.net/NMD/), by Eric Foxley: 947 folk tunes, traditional | none stated |
| [POP909](https://github.com/music-x-lab/POP909-Dataset), by Ziyu Wang and others: 909 songs | MIT |
| [Weimar Jazz Database](https://jazzomat.hfm-weimar.de/), by the Jazzomat Research Project: 408 solos | ODbL-1.0 |
| [McGill Billboard](https://ddmal.ca/research/The_McGill_Billboard_Project_(Chord_Analysis_Dataset)/) annotations: the chords of 807 songs | CC0-1.0 |

The numbers of `src/levare/breath.py`, how players lean on a line, come from the same solos and from the melodies of POP909.

## Sounds

`levare sounds` prints this list too. The addresses are in [manifest.json](src/levare/data/manifest.json).

| Library | What | Licence | Credit |
| --- | --- | --- | --- |
| `salamander` | Grand piano, 16 velocity layers | CC-BY-3.0 | Salamander Grand Piano by Alexander Holm |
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

CC0 asks for nothing. CC-BY asks for a credit in what you publish: `credits.txt`, beside each piece, writes the ones it needs. Voxengo and EchoThief let you use their spaces in your music, and do not let you pass the files on.

## Formulas

- Equaliser: *Audio EQ Cookbook*, Robert Bristow-Johnson.
- Compressor: *Digital Dynamic Range Compressor Design*, Giannoulis, Massberg and Reiss, 2012.
- Final ritard: *Does music performance allude to locomotion?*, Friberg and Sundberg, 1999.
- Loudness and true peak: ITU-R BS.1770 and EBU R 128.
