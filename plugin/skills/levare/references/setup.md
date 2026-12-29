# Setup

No administrator rights, no account, no graphics card. There are two ways, and `levare` is the same in both.

## In a container: Windows, macOS, or a Linux that lacks something

With Docker or Podman there, put the script [`levare`](https://raw.githubusercontent.com/SergioDeIscarValera/levare/main/container/levare) in a folder of the PATH and make it executable. On Windows put [`levare.cmd`](https://raw.githubusercontent.com/SergioDeIscarValera/levare/main/container/levare.cmd) beside it, for its own consoles. Then `levare setup`.

- It sees the folder that it is called from, and the folder of each file that is named on the command line. A sample or a film that only the score names has to be in the first. On Windows only that one is seen: copy there what you need, call files by their path from there, and write `/` between folders.
- A score has no network. `setup` and `sounds` do.
- The sounds and the takes are in the volume `levare`. `docker volume rm levare` deletes all of it.
- `docker pull ghcr.io/sergiodeiscarvalera/levare` brings a new version. `LEVARE_IMAGE` names another, as `ghcr.io/sergiodeiscarvalera/levare:v0.54.0`.

## On Linux, on x86_64 or ARM

With [uv](https://docs.astral.sh/uv/), git, a C++ compiler and ffmpeg.

```bash
uv tool install "levare[synths] @ git+https://github.com/SergioDeIscarValera/levare"
levare setup
```

## What `levare setup` does

It builds the sfizz sampler, downloads Surge XT and the sound libraries, and plays one note on each to prove they work. It says what is missing and stops before it touches anything. Run it again after a cut: what is ready stays.

- `levare setup core` leaves out the saxes, the instruments of the world and the ears: 5 GB in place of 8. Leave as much again free while it installs.
- `levare sounds ears` brings the networks that `levare hear`, `levare apart` and `levare check --like` use, 170 MB, to whoever installed Levare before 0.31.
- `levare setup salamander` brings one library, the piano, to try it: under 1 GB.
- Without the `[synths]` extra there is no Surge XT, and `Surge(...)` tracks are refused. The sampled instruments do not need it.
- Outside a container, `LEVARE_HOME` moves the players and the sounds, by default in `~/.local/share/levare`. `LEVARE_WORKERS` is how many parts play at once, 5 by default.
- Takes, and the loops of long notes, are kept in `~/.cache/levare`, up to 3 GB. It can be deleted at any time.
