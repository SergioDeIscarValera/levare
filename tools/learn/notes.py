"""Teaches `levare.notes` to tell a note that was played from one that only rings: an overtone, a
string that goes on while another begins, the echo of a hall.

uv run python tools/learn/notes.py play CORPORA FOLDER [HOW MANY] [WHERE TO START]
uv run python tools/learn/notes.py guitars AUDIO CORPORA FOLDER
uv run python tools/learn/notes.py hear FOLDER
uv run python tools/learn/notes.py learn FOLDER

`play` has the instruments of Levare play passages of pop songs and tunes whose notes are known,
alone or two and three at once, dry or in a hall. `guitars` brings recordings of six people, of
GuitarSet: https://zenodo.org/records/3371780, CC BY 4.0. `hear` keeps what the network makes of
each, and `learn` weighs its signs. One instrument in five never teaches, nor two of those people:
they say how good it is.
"""

import json
import sys
from itertools import islice
from pathlib import Path
from random import Random
from typing import Any

import numpy as np
import soundfile
from band import Notes, accompanied, low_end, pop

from levare import engine, fx, notes
from levare.aside import aside
from levare.engine import RATE, Sfz, Surge, render
from levare.files import load
from levare.mix import Channel, Desk, mixdown
from levare.score import Song

type Table = Any
type Said = dict[str, Any]

BEATS = 32
CELLS, TURNS, BATCH, PACE, KEEP = 24, 30, 256, 0.003, 1e-4  # of the layer that is learnt
TOGETHER = 0.05  # seconds between a note and what is heard of it
MANY = {  # who plays chords, and from where to where
    "Salamander": (28, 100),
    "jRhodes3d-st.sfz": (33, 92),
    "SpanishClassicalGuitar": (40, 80),
    "emily_clean": (40, 80),
    "Shinyguitar/Programs/main.sfz": (40, 80),
    "07-black_twang": (40, 84),
    "EGuitarFSBS-clean bridge 20260807": (40, 82),
    "Harp": (36, 90),
    "Struck Idiophones/Marimba.sfz": (48, 90),
    "Vibraphone - Soft Mallets": (53, 88),
    "ViolinEnsSusVib": (55, 90),
    "CelloEnsSusVib": (36, 74),
    "surge:Organs/Leslied Organ": (36, 90),
    "surge:Polysynths/": (40, 86),
    "surge:Pads/": (40, 84),
    "surge:Plucks/": (40, 90),
    "surge:Keys/": (36, 90),
}
ONE = {  # who plays a tune
    "Tenor Saxophone - Vibrato": (46, 77),
    "Weresax/Programs/Sax.sfz": (46, 80),
    "FluteSusVib": (60, 90),
    "ClarinetSus": (52, 84),
    "TrumpetSusVib": (55, 82),
    "OboeSusVib": (60, 86),
    "SViolinVib.sfz": (56, 90),
    "emily_clean": (43, 80),
    "FHornSus": (43, 72),
    "surge:Leads/": (48, 90),
    "jRhodes3d-st.sfz": (45, 90),
}
LOW = {  # and who the bass, from where up
    "05-darkblack_pluck": 35,
    "03-babyblue_all": 28,
    "d_smolken_rubner_bass_pizz": 28,
    "CelloEnsPizz": 36,
    "surge:Basses/": 28,
}
HALLS = ("Musikvereinsaal", "Masonic Lodge", "Nice Drum Room", "St Nicolaes Church")


def instrument(name: str, luck: Random) -> Sfz | Surge:
    """The one with that name, or any patch of a folder of the synth."""
    if not name.startswith("surge:"):
        return Sfz(name)
    folder = name.removeprefix("surge:")
    if not folder.endswith("/"):
        return Surge(folder)
    there = sorted(n for n in engine.instruments(engine.PATCHES, ".fxp").values() if folder in n)
    return Surge(luck.choice(there))


def within(some: Notes, low: int, high: int) -> Notes:
    """Those notes, each brought by octaves to where the instrument has them."""
    out = {}
    for start, long, pitch, hard in some:
        while pitch < low:
            pitch += 12
        while pitch > high:
            pitch -= 12
        if start < BEATS and pitch >= low:
            out[start, pitch] = (start, min(long, BEATS - start), pitch, hard)
    return list(out.values())


def play(said: dict[str, Any], luck: Random, out: Path) -> None:
    move = luck.randint(-5, 6)
    chords = [(a, b, (r + move) % 12, k) for a, b, r, k in said["chords"] if b > 0 and a < BEATS]
    said |= {"chords": [(max(a, 0), min(b, BEATS), r, k) for a, b, r, k in chords], "house": False}
    song = Song(said["name"], said["bpm"], "C major")
    band = luck.choice(("many", "many", "one", "low", "many+one", "many+low", "many+one+many"))
    names, desk = [], {}
    for i, part in enumerate(band.split("+")):
        if part == "low":
            name = luck.choice(list(LOW))
            some = low_end(said, LOW[name], luck)
        else:
            name = luck.choice(list(MANY if part == "many" else ONE))
            low, high = (MANY if part == "many" else ONE)[name]
            written = said["piano"] if luck.random() < 0.7 else accompanied(said, luck)
            some = [
                (a, n, p + move, v) for a, n, p, v in said["melody" if part == "one" else "piano"]
            ]
            some = some if part == "one" or written is said["piano"] else written
            some = within(some, low, high)
        track = song.track(f"{part}{i}", instrument(name, luck))
        names.append(track.instrument.name if isinstance(track.instrument, Surge) else name)
        for start, long, pitch, hard in some:
            track.note(start, pitch, long, min(127, max(20, hard + luck.randint(-12, 12))))
        desk[track.name] = Channel(
            luck.uniform(-9, -3), luck.uniform(-0.5, 0.5), sends={"hall": luck.uniform(-30, -8)}
        )
    returns = {"hall": [fx.space(luck.choice(HALLS), 25, 250, 8000)]}
    master = mixdown(
        song, Desk(desk, returns=returns), render(song, lambda *_: None), lambda *_: None
    ).master
    played = [
        (song.seconds(n.start), song.seconds(n.start + n.length), n.pitch, n.velocity)
        for track in song.tracks.values() for n in track.notes
    ]  # fmt: skip
    soundfile.write(out.with_suffix(".flac"), np.asarray(master).T, RATE, subtype="PCM_16")
    out.with_suffix(".json").write_text(
        json.dumps({"who": names, "band": band, "notes": sorted(played)})
    )


def lesson(corpora: Path, out: Path, many: int, start: int) -> None:
    out.mkdir(parents=True, exist_ok=True)
    engine.CACHE, engine.CACHE_BYTES = out / "takes", 1 << 28
    for i, said in enumerate(islice(pop(corpora / "pop909"), start, start + many), start):
        for turn in "abc":
            name = out / f"{i:03d}{turn}"
            if name.with_suffix(".json").exists():
                continue
            try:
                play(dict(said), Random(name.name), name)
            except Exception as error:  # a note that this instrument has not
                print("not", name.name, str(error)[:160], flush=True)


def guitars(audio: Path, corpora: Path, out: Path) -> None:
    """GuitarSet, that people played: one recording in five, as `play` leaves its own."""
    for path in sorted(corpora.glob("guitarset/**/*.jams"))[::5]:
        said = json.loads(path.read_text())["annotations"]
        some = [n for a in said if a["namespace"] == "note_midi" for n in a["data"]]
        rows = [(n["time"], n["time"] + n["duration"], round(n["value"]), 90) for n in some]
        found = next(audio.glob(f"**/{path.stem}_mic.wav"))
        kept = out / f"guitar {path.stem}"
        soundfile.write(kept.with_suffix(".flac"), load(found).T, RATE, subtype="PCM_16")
        kept.with_suffix(".json").write_text(json.dumps({"who": [path.stem[:2]], "notes": rows}))


def hear(out: Path) -> None:
    """What the network makes of each recording, and which of its notes were played."""
    left = [path for path in sorted(out.glob("*.json")) if not path.with_suffix(".npz").exists()]
    for _ in aside(lambda name: heard(out / name), [path.stem for path in left], 4):
        pass


def heard(path: Path) -> None:
    power = notes.looks(load(path.with_suffix(".flac")).mean(0))
    held, begun = notes.heard(power)
    at = notes.candidates(begun)
    said = json.loads(path.with_suffix(".json").read_text())
    rows, there = notes.signs(held, begun, power, at), np.zeros(len(at), bool)
    real = {(round(a, 3), p) for a, _, p, _ in said["notes"]}
    for second, pitch in real:
        off = np.abs(at[:, 0] * notes.HOP / RATE - second)
        off[at[:, 1] != pitch - notes.FIRST] = 1
        if len(off) and off.min() < TOGETHER:
            there[off.argmin()] = True
    rows = rows.astype(np.float32)
    np.savez(path.with_suffix(".npz"), rows=rows, there=there, real=len(real), who=said["who"])


def weighed(rows: Table, there: Table) -> dict[str, Table]:
    """A layer of a few cells and the weights of each, that make what was played the likeliest."""
    luck = np.random.default_rng(0)
    mean, spread = rows.mean(0), rows.std(0) + 1e-6
    rows = (rows - mean) / spread
    w = {
        "real_in": luck.normal(0, rows.shape[1] ** -0.5, (rows.shape[1], CELLS)),
        "real_in_bias": np.zeros(CELLS),
        "real_out": luck.normal(0, CELLS**-0.5, CELLS),
        "real_out_bias": np.array(np.log(there.mean() / (1 - there.mean()))),
    }
    first, second = ({k: np.zeros_like(v) for k, v in w.items()} for _ in range(2))
    steps, count = TURNS * len(rows) // BATCH, 0
    for _ in range(TURNS):
        order = luck.permutation(len(rows))
        for some in np.array_split(order, len(rows) // BATCH):
            x, y, count = rows[some], there[some], count + 1
            seen = np.maximum(x @ w["real_in"] + w["real_in_bias"], 0)
            off = 1 / (1 + np.exp(-(seen @ w["real_out"] + w["real_out_bias"]))) - y
            back = off[:, None] * w["real_out"] * (seen > 0)
            slope = {
                "real_in": x.T @ back, "real_in_bias": back.sum(0),
                "real_out": seen.T @ off, "real_out_bias": off.sum(),
            }  # fmt: skip
            pace = PACE * (1 - count / (steps + 1)) / (1 - 0.9**count)
            for name, one in slope.items():
                one = one / len(some) + KEEP * w[name] * (w[name].ndim > 0)
                first[name] = 0.9 * first[name] + 0.1 * one
                second[name] = 0.999 * second[name] + 0.001 * one**2
                w[name] = w[name] - pace * first[name] / (
                    np.sqrt(second[name] / (1 - 0.999**count)) + 1e-8
                )
    w["real_in_bias"] = w["real_in_bias"] - (mean / spread) @ w["real_in"]
    w["real_in"] = w["real_in"] / spread[:, None]
    return {name: one.astype(np.float32) for name, one in w.items()}


def judged(some: list[Said], w: dict[str, Table]) -> str:
    """How many of the notes that it writes were played, and how many of those it writes."""
    good = wrote = real = 0
    for one in some:
        seen = np.maximum(one["rows"] @ w["real_in"] + w["real_in_bias"], 0)
        here = seen @ w["real_out"] + w["real_out_bias"] >= np.log(notes.REAL / (1 - notes.REAL))
        good += (here & one["there"]).sum()
        wrote += here.sum()
        real += one["real"]
    return (
        f"right {good / wrote:.0%}, found {good / real:.0%}, both {2 * good / (wrote + real):.1%}"
    )


def learn(out: Path) -> None:
    each = {path.stem: dict(np.load(path)) for path in sorted(out.glob("*.npz"))}
    names = sorted({str(who).split("/")[-1] for one in each.values() for who in one["who"]})
    Random("kept").shuffle(names)
    apart = {*[n for n in names if not n.isdigit()][: len(names) // 5], "04", "05"}
    judge = {k: v for k, v in each.items() if any(str(w).split("/")[-1] in apart for w in v["who"])}
    teach = [one for name, one in each.items() if name not in judge]
    w = weighed(*(np.concatenate([one[what] for one in teach]) for what in ("rows", "there")))
    print(f"{len(teach)} recordings teach: {judged(teach, w)}")
    guitar = {k: v for k, v in judge.items() if k.startswith("guitar")}
    ours = {k: v for k, v in judge.items() if k not in guitar}
    for said, some in {
        "one alone": [v for v in ours.values() if len(v["who"]) == 1],
        "two and three": [v for v in ours.values() if len(v["who"]) > 1],
        "a guitarist, chords": [v for k, v in guitar.items() if "comp" in k],
        "a guitarist, a solo": [v for k, v in guitar.items() if "solo" in k],
    }.items():
        print(f"{len(some)} that it never heard, {said}: {judged(some, w)}")
    w = weighed(*(np.concatenate([v[what] for v in each.values()]) for what in ("rows", "there")))
    np.savez_compressed(notes.DATA, **dict(np.load(notes.DATA)) | w)


def main(act: str, *said: str) -> None:
    if act == "play":
        many, start = (int(n) for n in (*said[2:], *("40", "0")[len(said) - 2 :]))
        lesson(Path(said[0]), Path(said[1]), many, start)
    elif act == "guitars":
        guitars(*map(Path, said))
    elif act == "hear":
        hear(Path(said[0]))
    else:
        learn(Path(said[0]))


if __name__ == "__main__":
    main(*sys.argv[1:])
