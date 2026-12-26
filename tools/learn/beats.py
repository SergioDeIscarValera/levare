"""Learns to tell a kick, a snare and a hat in a finished recording, from beats made here whose
every stroke is known: any kit, any bass, chords on top and somebody who never repeats, mixed well
and badly, and pressed hard.

uv run python tools/learn/beats.py FOLDER [HOW MANY]
"""

import json
import sys
import zlib
from concurrent.futures import ProcessPoolExecutor
from itertools import pairwise
from pathlib import Path
from typing import Any

import numpy as np
import soundfile
from scipy.optimize import minimize

from levare import engine, loops
from levare.drums import KITS
from levare.engine import RATE, Sfz, Surge, render
from levare.score import Song

type Table = Any

OUT = Path(__file__).parents[2] / "src" / "levare" / "data" / "strokes.npz"
METER, LOOP, TIMES = 4, 2, 4  # beats in a bar, bars in a loop, and how often it is played
KINDS = tuple(loops.STRUCK)
HANDS = 4
DRUMS = {
    "kick": """Cybersoda/Drums/Boomy Kick|Cybersoda/Drums/Classic Kick|Emu/Drums/T8 Kick 1
        Emu/Drums/T8 Kick 2|Emu/Drums/Kick Room 1|Slowboat/Drums/Kick Analog 1
        Slowboat/Drums/Kick Analog 2|Rare Earth/Percussion/Kick Clean|Luna/Drums/Big Kick
        Altenberg/Drums/Linn Kick Tape|TNMG/Drums/Kick - Ampere|Cybersoda/Drums/Old Kick""",
    "snare": """Emu/Drums/T8 Snare|Emu/Drums/T9 Snare|Emu/Drums/Snare Room 1
        Cybersoda/Drums/Short Snare|Cybersoda/Drums/Old Snare|Giana Brotherz/Drums/Snare
        Kinsey Dulcet/Percussion/909ish Snare|Kinsey Dulcet/Percussion/Deep Cut Snare
        Emu/Drums/T8 Clap|Giana Brotherz/Drums/Clap|John Valentine/Percussion/Pop Clap""",
    "hats": """Emu/Drums/Hat Closed|Emu/Drums/Hat|Cybersoda/Drums/Nice Hat|Cybersoda/Drums/Old Hat
        Cybersoda/Drums/Short Hat|Altenberg/Drums/Closed Hat|Giana Brotherz/Drums/Closed Hi-Hat
        Malfunction/Drums/Hi-Hat|Kinsey Dulcet/Percussion/Tasty Hats""",
}
BASSES = (Sfz("05-darkblack_pluck"), Sfz("03-babyblue_all"), Sfz("d_smolken_rubner_bass_pizz"),
          Surge("patches_factory/Basses/Sub 1"), Surge("patches_factory/Basses/Sub 2"),
          Surge("patches_3rdparty/A.Liv/Basses/Bonsai 808"))  # fmt: skip
CHORDS = (Sfz("Salamander"), Sfz("jRhodes3d-st.sfz"), Sfz("Renaissance Organ - 8'"),
          Sfz("emily_clean"),
          Surge("patches_3rdparty/Jacky Ligon/Pads/String Machine 11"))  # fmt: skip
VOICES = (Sfz("Weresax/Programs/Sax.sfz"), Sfz("TrumpetSus.sfz"), Sfz("emily_clean"),
          Surge("patches_factory/Leads/Sine Lead"))  # fmt: skip
# How often something is struck in each sixteenth of a bar.
OFTEN = {
    "slow": ([.95, .05, .2, .25, .15, .05, .3, .3, .3, .15, .5, .1, .1, .05, .25, .15],
             [.0, .04, .04, .1, .95, .05, .05, .2, .04, .15, .05, .05, .95, .05, .1, .2]),
    "half": ([.95, .1, .2, .3, .1, .05, .35, .3, .1, .05, .4, .3, .1, .1, .3, .2],
             [.0, .0, .05, .05, .05, .05, .05, .1, .97, .05, .05, .05, .05, .05, .1, .1]),
    "house": ([1, 0, 0, .05, 1, 0, 0, .05, 1, 0, 0, .05, 1, 0, .1, .1],
              [0, 0, 0, 0, .9, 0, 0, .1, 0, 0, 0, 0, .9, 0, .05, .1]),
}  # fmt: skip


def surge(kind: str) -> list[Surge]:
    names = [n.strip() for n in DRUMS[kind].replace("\n", "|").split("|")]
    return [Surge(f"patches_3rdparty/{name}") for name in names]


def beat(name: str, luck: np.random.Generator) -> tuple[Song, dict[str, Table]]:
    """A loop, with what plays over it, and where each piece of the kit is struck."""
    style = str(luck.choice(list(OFTEN)))
    bpm = luck.uniform(62, 100) if style != "house" else luck.uniform(110, 150)
    song = Song(name, float(bpm))
    many = METER * 4 * LOOP
    late = float(luck.choice([0, 0, 0.12, 0.25, 0.33])) / 4  # of a beat, for the weak sixteenths
    kick, snare = (np.tile(row, LOOP) for row in OFTEN[style])
    every = int(luck.choice([1, 2, 2, 4]))
    hats = np.where(np.arange(many) % every == 0, 0.95, luck.choice([0, 0, 0.12]))
    if style == "house" and luck.random() < 0.5:
        hats = np.where(np.arange(many) % 4 == 2, 1.0, 0.1)
    if luck.random() < 0.12:
        hats = np.zeros(many)
    real = list(KITS.values())
    where = {}
    bare = int(name) % 5 == 4  # one in five has no kit, and nothing in it is a stroke
    for kind, often in zip(KINDS, (kick, snare, hats), strict=True):
        there = luck.random(many) < often
        sung = np.where(there, luck.integers(70, 120, many), 0)
        # What falls between the strong places is softer, and a ghost is a ghost.
        weak = {"kick": np.arange(many) % 4 != 0, "snare": often < 0.5}.get(kind, sung < 0)
        sung = np.where(there & weak, luck.integers(45, 95, many), sung)
        where[kind] = sung
        if bare:
            where[kind] = 0 * sung
            continue
        if not there.any():
            continue
        machine = luck.random() < 0.5
        sound, keys = (None, {}) if machine else real[luck.integers(len(real))]
        played = luck.choice(np.array(surge(kind), object)) if machine else sound
        piece = {"kick": "kick", "hats": "hat"}.get(kind) or str(
            luck.choice(["snare", "snare", "rimshot", "sidestick"])
        )
        lag = float(luck.choice([0, 0, 0.02])) if kind == "snare" else 0
        track = song.track(kind, played)
        for turn in range(TIMES):
            for i in np.flatnonzero(there).tolist():
                at = turn * LOOP * METER + i / 4 + late * (i % 2) + lag
                hard = int(np.clip(sung[i] + luck.integers(-6, 7), 1, 127))
                track.note(float(at), 60 if machine else keys[piece], 0.2, hard)
    song.end = TIMES * LOOP * METER
    root = int(luck.integers(28, 40))
    if luck.random() < 0.85 or bare:
        bass = song.track("bass", BASSES[luck.integers(len(BASSES))])
        starts = np.flatnonzero(luck.random(many) < np.where(np.arange(many) % 4 == 0, 0.6, 0.15))
        starts = np.unique(np.r_[0, starts])
        for turn in range(TIMES):
            for i, (a, b) in enumerate(pairwise([*starts.tolist(), many])):
                key = root + [0, 0, 7, 3, 5, -2][hash_(name, i) % 6]
                long = max(0.2, (b - a) / 4 * (0.95 if hash_(name, i, 1) % 3 else 0.5))
                bass.note(turn * LOOP * METER + a / 4, max(key, 28), long, 90)
    if luck.random() < 0.85 or bare:
        chords = song.track("chords", CHORDS[luck.integers(len(CHORDS))])
        hits = [0.0, METER] if luck.random() < 0.5 else [0, 1.5, 3, 4, 5.5, 6.5]
        for turn in range(TIMES):
            for i, (on, off) in enumerate(pairwise([*hits, LOOP * METER])):
                for step in (0, 3, 7, 10):
                    key = root + 24 + step + 5 * (i % 2)
                    chords.note(turn * LOOP * METER + on, key, off - on, 75)
    if luck.random() < 0.6:
        voice, now = song.track("voice", VOICES[luck.integers(len(VOICES))]), 1.0
        while now < song.end - 1:
            long = float(luck.choice([0.25, 0.25, 0.5, 0.5, 1]))
            if luck.random() < 0.8:
                key = root + 36 + int(luck.choice([0, 2, 3, 5, 7, 10]))
                voice.note(now, key - 12 * (key > 80), long * 0.95, int(luck.integers(60, 110)))
            now += long
    return song, where


def hash_(*said: Any) -> int:
    return zlib.crc32(json.dumps(said, default=int).encode())


# LU of each part over the others, and how far that goes either way.
LEVEL = {"kick": (0, 5), "snare": (0, 5), "hats": (-10, 6), "bass": (-1, 5), "chords": (-4, 6),
         "voice": (-1, 6)}  # fmt: skip


def mixed(song: Song, luck: np.random.Generator) -> Table:
    from levare.loudness import loudness

    takes = render(song, say=lambda _: None)
    size = round(song.seconds(song.end) * RATE)
    out = np.zeros((2, size), np.float32)
    for name in takes:
        take = np.asarray(takes[name])[:, :size]
        level, wide = LEVEL[name]
        out += take * 10 ** ((level + luck.uniform(-wide, wide) - 20 - loudness(take)) / 20)
    power = np.fft.rfft(out)
    tilt = luck.uniform(-3, 2) * np.log2(np.maximum(np.fft.rfftfreq(size, 1 / RATE), 20) / 1000) / 2
    out = np.fft.irfft(power * 10 ** (tilt / 20), size).astype(np.float32)
    out /= np.quantile(np.abs(out), 0.999)
    push = luck.uniform(0.5, 3)
    return np.tanh(out * push) / np.tanh(push) * 0.9


def one(asked: tuple[Path, int]) -> None:
    folder, seed = asked
    path = folder / f"{seed:03d}.flac"
    if path.with_suffix(".json").exists():
        return
    engine.CACHE = folder / f"takes{seed % HANDS}"
    luck = np.random.default_rng(seed)
    song, where = beat(path.stem, luck)
    soundfile.write(path, mixed(song, luck).T, RATE, "PCM_16")
    starts = [song.seconds(at) for at in range(int(song.end) + 1)]
    said = {"beats": starts, "where": {k: row.tolist() for k, row in where.items()}}
    path.with_suffix(".json").write_text(json.dumps(said))


def make(folder: Path, many: int) -> None:
    with ProcessPoolExecutor(HANDS) as hands:
        list(hands.map(one, [(folder, seed) for seed in range(many)]))


def signs(path: Path) -> tuple[Table, Table]:
    """What the loops see in each sixteenth of a beat, and what was struck there."""
    said, luck = json.loads(path.read_text()), np.random.default_rng(1)
    audio = soundfile.read(path.with_suffix(".flac"), dtype="float32")[0].T
    beats = np.array(said["beats"])
    beats = beats + luck.uniform(-0.006, 0.006, len(beats))  # nobody finds them to the hair
    grid = loops.places(beats, TIMES * LOOP, METER, 0.5)
    found = loops.signs(loops.levels(audio), grid, float(np.diff(beats).mean()), LOOP)
    return found, np.array([said["where"][kind] for kind in KINDS]).T > 0


def rows(folder: Path) -> list[tuple[Table, Table]]:
    with ProcessPoolExecutor(HANDS) as hands:
        return list(hands.map(signs, sorted(folder.glob("*.json"))))


def learn(found: list[tuple[Table, Table]], pull: float = 1e-3) -> Table:
    signs = np.concatenate([a for a, _ in found])
    right = np.concatenate([b for _, b in found]).astype(float)
    spread = signs.std(0)
    spread[spread < 1e-3] = 1
    signs = signs / spread

    def fitted(asked: Table) -> Table:
        def cost(weights: Table) -> tuple[float, Table]:
            score = signs @ weights
            off = 1 / (1 + np.exp(-score)) - asked
            loss = (np.logaddexp(0, score) - asked * score).mean() + pull * weights @ weights
            return loss, off @ signs / len(signs) + 2 * pull * weights

        return minimize(cost, np.zeros(signs.shape[1]), jac=True, method="L-BFGS-B").x / spread

    return np.stack([fitted(row) for row in right.T], 1)


def exam(weights: Table, found: list[tuple[Table, Table]]) -> str:
    out = []
    for i, kind in enumerate(KINDS):
        said = np.concatenate([a @ weights[:, i] > loops.LIKELY for a, _ in found])
        true = np.concatenate([b[:, i] for _, b in found])
        both = (said & true).sum()
        out.append(f"{kind}: {both / true.sum():.0%} of them, {both / said.sum():.0%} right")
    return "; ".join(out)


def main() -> None:
    folder, many = Path(sys.argv[1]), int(sys.argv[2]) if len(sys.argv) > 2 else 0
    folder.mkdir(parents=True, exist_ok=True)
    make(folder, many)
    found = rows(folder)
    half = len(found) * 3 // 4
    print("on beats it never heard:", exam(learn(found[:half]), found[half:]))
    np.savez_compressed(OUT, weights=learn(found).astype(np.float32))


if __name__ == "__main__":
    main()
