# Setup

No administrator rights, no account, no graphics card. There are two ways, and `levare` is the same in both.

## In a container: Windows, or a system that lacks something

With Docker or Podman there, put the script [`levare`](https://raw.githubusercontent.com/SergioDeIscarValera/levare/main/container/levare) in a folder of the PATH and make it executable. On Windows put [`levare.cmd`](https://raw.githubusercontent.com/SergioDeIscarValera/levare/main/container/levare.cmd) beside it, for its own consoles. Then `levare setup`.

- It sees the folder that it is called from, and the folder of each file that is named on the command line. A sample or a film that only the score names has to be in the first. On Windows only that one is seen: copy there what you need, call files by their path from there, and write `/` between folders.
- A score has no network. `setup` and `sounds` do.
- The sounds and the takes are in the volume `levare`. `docker volume rm levare` deletes all of it.
- `docker pull ghcr.io/sergiodeiscarvalera/levare` brings a new version. `LEVARE_IMAGE` names another, as `ghcr.io/sergiodeiscarvalera/levare:v0.54.0`.

## On Linux or macOS, on Intel or ARM

With [uv](https://docs.astral.sh/uv/), git, a C++ compiler and ffmpeg. On a Mac: `xcode-select --install` and `brew install uv ffmpeg`, and on Intel `uv tool install --python 3.13`, the last one that the host of the synth is built for there.

```bash
uv tool install "levare[synths] @ git+https://github.com/SergioDeIscarValera/levare"
levare setup
```

## What `levare setup` does

It builds the sfizz sampler, brings Surge XT and the sound libraries, and plays one note on each to prove they work. It says what is missing and stops before it touches anything. Run it again after a cut: what is ready stays.

**It does not have to end for you to begin.** Run it in the background and read what it says. After some 1.3 GB, three minutes on a fast line, it says `[setup] begin`: there is a drum kit, a bass, pianos, guitars, solo strings and all the synths, and a piece can be written and played. The rest, 7 GB more, comes meanwhile, and what is most used first.

- `levare find` and `levare show` know all the instruments from the start, and say which are not here yet. So does a score that plays with one, all of them at once: `levare sounds soloists` brings that library before its turn, while `setup` goes on.
- `levare setup first` ends there, for a small disk or a slow line: 1.3 GB to bring and 2 GB on the disk with Levare itself. Each library that you name comes when you need it. `levare setup core` leaves out the saxes, the instruments of the world and the ears: 5.6 GB.
- `levare sounds ears` brings the networks that `levare hear`, `levare apart` and `levare check --like` use, 170 MB.
- Without the `[synths]` extra there is no Surge XT, and `Surge(...)` tracks are refused. The sampled instruments do not need it.
- Outside a container, `LEVARE_HOME` moves the players and the sounds, by default in `~/.local/share/levare`. `LEVARE_WORKERS` is how many parts play at once, 5 by default.
- Takes are kept in `~/.cache/levare`, up to 3 GB and to a quarter of what the disk has free, and the loops of long notes of what was played in the last month. It can be deleted at any time.
