# Contributing

```bash
uv sync --extra synths
uv run ruff check . && uv run ruff format --check . && uv run mypy
uv run pytest                 # needs ffmpeg, and no sounds
uv run levare setup           # only to play
```

## Branches

- `main`: released versions. The skill installs from here.
- `develop`: integration. Pull requests target it.
- `feature/<topic>` and `bugfix/<topic>`: one change, branched from `develop`.

## Commits

- [Conventional Commits](https://www.conventionalcommits.org/) in one line, 72 characters at most after the prefix. CI rejects anything else.
- One concern in each, and each one passes the tests on its own.

## Pull requests

One behaviour each, merged with a merge commit once CI is green. The body says what changed and how it was checked. When it changes how music sounds, render both examples before and after, and give the numbers of `levare check`.

## Code

- Typed, and `mypy` strict. The least code that solves it. A comment only for what the code cannot say.
- Nothing under `src/levare` imports a GPL library. See [the decisions](docs/architecture.md#decisions).
- An effect is a function that returns a function of `(audio, song)`. Test what it does at a frequency or a level, not how.
- A fault that somebody hears becomes a check in `ear.py` with a test, or a rule in [craft.md](plugin/skills/levare/references/craft.md) when it is a matter of judgement.
- No audio in the repository.

## A library of sounds

It enters if its licence allows commercial music and its address is fixed: a release or a commit. Add it to [manifest.json](src/levare/data/manifest.json) with its licence and its credit, run `levare sounds NAME` from the checkout to write its hash in `lock.json`, `levare audition` what it brings, and add its row to [sounds.md](plugin/skills/levare/references/sounds.md) and to [THIRD_PARTY.md](THIRD_PARTY.md).
