# Changelog

The format follows [Keep a Changelog](https://keepachangelog.com/) and the versions follow [SemVer](https://semver.org/).

## Unreleased

## 0.1.1 (2026-12-25)

- The MP3 stays under the true-peak ceiling of the master. The codec used to lift some peaks over it, by up to half a decibel in the example pieces.

## 0.1.0 (2026-12-25)

The first release: music written in code, played by real instruments, mixed, mastered and measured.

- A score in code: sections, chords, voicings, swing, bends, tempo maps and MIDI.
- Players: 15 libraries of recorded instruments through sfizz, Surge XT, and human drum performances. The octave and the attack of each instrument are measured and corrected.
- A desk with sends, buses, ducking, scenes and a master at a loudness under a true-peak ceiling, with effects of its own under MIT.
- `levare check`: measurements and a picture of any mono or stereo file that FFmpeg reads.
- `levare setup`: the players and the sounds, pinned and verified, without administrator rights.
- A Claude Code plugin with the skill, its references and two complete pieces.
