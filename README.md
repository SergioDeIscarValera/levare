# Music studio

Writes, plays, mixes, masters and measures music from code, for free and on the processor of one machine. An agent uses it through the skill in [skill/](skill/SKILL.md); a person can use it as any Python library.

- **Composed**: a score in Python, played by sampled instruments (sfizz) and synths (Surge XT), mixed and mastered (pedalboard), and checked by its own ear.
- **Sung**: lyrics and a description, by ACE-Step 1.5, ranked by the words that come through.

```bash
./setup.sh                                   # once: about 20 GB, no sudo
.venv/bin/python examples/thirty_minutes_away.py
.venv/bin/levare audition salamander
.venv/bin/levare check some.wav --genre rock --picture some.png
```

## Checks

```bash
.venv/bin/ruff check . && .venv/bin/pytest -q tests    # gate: seconds, no sounds needed
.venv/bin/python evals/written_is_heard.py             # the reference piece, note by note
```

## Where it breaks

- **It cannot judge taste.** The checks catch faults. Nobody but a listener can say that a piece is good.
- **Memory.** Run heavy work in `systemd-run --user --scope -p MemoryMax=5G`. A song of 2 min with 20 parts takes about 3 GB; ACE-Step up to 5.
- **ACE-Step** gives a finished mix, not stems, and drops lines when the time is short. Its seed does not repeat a take.
- **Slow attacks** are corrected up to 60 ms. A bowed note slower than that still speaks late: write it earlier with `late=-30`.
- **sfizz** is pinned to a commit before its loader was rewritten. Run the eval before moving it.

## Licences

The code calls sfizz (BSD), and pedalboard and Surge XT (GPL-3): keep it a tool of the machine, not a part of something shipped under another licence. Each library of sounds has its licence and its credit in [sounds/manifest.json](sounds/manifest.json). All allow commercial music; EchoThief and Voxengo do not allow passing the files on. `credits.txt`, beside each piece, names who has to be named.
