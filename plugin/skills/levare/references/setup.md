# Setup

Linux on x86_64, with [uv](https://docs.astral.sh/uv/), git, a C++ compiler and ffmpeg. No administrator rights, no account, no graphics card.

```bash
uv tool install "levare[synths] @ git+https://github.com/SergioDeIscarValera/levare"
levare setup
```

`levare setup` builds the sfizz sampler, downloads Surge XT and the sound libraries, and plays one note on each to prove they work. It says what is missing and stops before it touches anything. Run it again after a cut: what is ready stays.

- `levare setup core` leaves out the saxes, the instruments of the world and the ears: 5 GB in place of 7. Leave as much again free while it installs.
- `levare sounds ears` brings the networks that `levare hear`, `levare apart` and `levare check --like` use, 170 MB, to whoever installed Levare before 0.32.
- `levare setup salamander` brings one library, the piano, to try it: under 1 GB.
- Without the `[synths]` extra there is no Surge XT, and `Surge(...)` tracks are refused. The sampled instruments do not need it.
- `LEVARE_HOME` moves the players and the sounds, by default in `~/.local/share/levare`. `LEVARE_WORKERS` is how many parts play at once, 5 by default.
- Takes, and the loops of long notes, are kept in `~/.cache/levare`, up to 3 GB. It can be deleted at any time.
