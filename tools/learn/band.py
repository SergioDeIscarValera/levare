"""Has a band play tunes whose score is known, to have recordings to teach the hearing with and to
measure it: pop songs, folk tunes and jazz solos, each with other instruments, another balance and
in another key.

uv run python tools/learn/band.py CORPORA FOLDER [HOW MANY OF EACH] [WHERE TO START] [ANOTHER TIME]

CORPORA is the folder that `corpora.py` reads and writes. Each tune leaves a recording and, beside
it, what was played: tempo, metre, key, chords and tune, in beats. A letter in the last place has
the same tunes played again by another band, and "house" has them danced: a kick on every beat and
everybody else off it.
"""

import json
import sys
from collections.abc import Iterator
from itertools import islice
from pathlib import Path
from random import Random
from typing import Any

import mido
import numpy as np
import soundfile
from corpora import quality, step

from levare import engine, fx
from levare.drums import Drums, grooves
from levare.engine import RATE, Sfz, Surge, render
from levare.mix import Channel, Desk, Duck, mixdown
from levare.score import CHORDS, Song

type Said = dict[str, Any]
type Notes = list[tuple[float, float, int, float]]  # beat, length, pitch, velocity

BEATS = 96
LEADS = (
    *("SViolinVib.sfz", "FluteSusVib", "Weresax/Programs/Sax.sfz", "emily_clean", "OboeSusVib"),
    *("TrumpetSusVib", "ClarinetSus", "Salamander", "jRhodes3d-st.sfz", "SpanishClassicalGuitar"),
)
SYNTHS = ("FM Is Growing On Me", "Leads/Screamer", "Subtle Lead", "Gameboy")
KEYS = ("Salamander", "jRhodes3d-st.sfz", "SpanishClassicalGuitar", "emily_clean", "organ")
BASSES = ("05-darkblack_pluck", "d_smolken_rubner_bass_pizz", "CelloEnsPizz")
BEAT = {
    4: (
        ("X.....x.X.......", "....X.......X..g", "x.o.x.o.x.o.x.o."),
        ("X...X...X...X...", "....X.......X...", "..x...x...x...x."),
        ("X.......x.x.....", "........X.......", "x...x...x...x..."),
        ("X..x..x.X..x....", "....X.......X...", "xoxoxoxoxoxoxoxo"),
    ),
    3: (
        ("X...........", "....x...x...", "x...x.o.x..."),
        ("X.......x...", "........x...", "x.o.x.o.x.o."),
    ),
}  # fmt: skip
FLOOR = (
    ("X...X...X...X...", "....X.......X...", "..X...X...X...X."),
    ("X...X...X...X...", "....X.......X..o", "x.X.x.X.x.X.x.X."),
    ("X...X...X...X...", "................", "..X..oX...X..oX."),
    ("X...X...X...X..x", "....X.......X...", "xoXoxoXoxoXoxoXo"),
)


def pop(folder: Path) -> Iterator[Said]:
    songs = sorted(p for p in folder.glob("**/POP909/*") if (p / "key_audio.txt").exists())
    Random("pop").shuffle(songs)
    for one in songs:
        rows = np.loadtxt(one / "beat_midi.txt")
        downs = np.flatnonzero(rows[:, 2])
        score = mido.MidiFile(one / f"{one.name}.mid")
        pace = [m.tempo for m in score.tracks[0] if m.type == "set_tempo"]
        keys = (one / "key_audio.txt").read_text().strip().splitlines()
        # Without a change of tempo or of key, so that what is written is what is played.
        if len(pace) != 1 or len(keys) != 1 or len(downs) < 30 or set(np.diff(downs)) != {4}:
            continue
        start, second, times = int(downs[8]), pace[0] / 1e6, rows[:, 0]
        long = float(np.median(np.diff(times)))

        def beat(seconds: float, times: Any = times, start: int = start) -> float:
            return float(np.interp(seconds, times, np.arange(len(times)))) - start

        out: Said = {"name": f"pop{one.name}", "bpm": 60 / long, "meter": 4}
        for track in score.tracks:
            now, on, notes = 0, {}, []
            for message in track:
                now += message.time
                if message.type == "note_on" and message.velocity:
                    on[message.note] = (now, message.velocity)
                elif message.type in ("note_on", "note_off") and message.note in on:
                    begin, hard = on.pop(message.note)
                    ticks = second / score.ticks_per_beat
                    at = beat(begin * ticks)
                    if -0.02 <= at < BEATS:
                        notes.append((max(at, 0), (now - begin) * ticks / long, message.note, hard))
            out[track.name.lower()] = notes
        chords = [r.split("\t") for r in (one / "chord_midi.txt").read_text().splitlines()]
        out["chords"] = [
            (beat(float(a)), beat(float(b)), step(root), quality(kind))
            for a, b, (root, _, kind) in ((a, b, n.partition(":")) for a, b, n in chords)
            if kind
        ]
        tonic, _, mode = keys[0].split("\t")[2].partition(":")
        out["key"] = (step(tonic), int(mode == "min"))
        if out.get("melody") and out.get("piano"):
            yield out


def tunes(path: Path, style: str) -> Iterator[Said]:
    """A tune with chords over it and nobody to play them: that is made up here."""
    for i, tune in enumerate(json.loads(path.read_text())):
        size = int(tune["beats"])
        if tune["style"] != style or tune["beats"] not in (3, 4):
            continue
        # A pickup is left out: it starts where the first chord does.
        first = tune["chords"][0][0]
        notes = [
            (a - first, n, p, 84.0) for a, n, p, *_ in tune["notes"] if first <= a < first + BEATS
        ]
        last = max((a + n for a, n, *_ in notes), default=0)
        chords = [(a - first, r, k) for a, r, k in tune["chords"] if a - first < last]
        if last < 32 or len(chords) < 4:
            continue
        ends = [a for a, *_ in chords[1:]] + [last]
        yield {
            "name": f"{style}{i}", "bpm": 0, "meter": size, "melody": notes, "key": tune["key"],
            "chords": [(a, b, r, k) for (a, r, k), b in zip(chords, ends, strict=True)],
        }  # fmt: skip


def accompanied(said: Said, luck: Random) -> Notes:
    """Chords as a hand would play them: held, broken, low and high in turns, or off the beat."""
    out: Notes = []
    how = luck.choice(("held", "broken", "rolling", "turns", "off", "off", "pushed", "charleston"))
    if said["house"]:
        how = luck.choice(("held", "early", "early", "off", "stabs", "stabs"))
    size = said["meter"]
    for a, b, root, kind in said["chords"]:
        steps = CHORDS[kind or ""]
        near = [p for p in range(53, 74) if (p - root) % 12 in {s % 12 for s in steps}][:4]
        long = b - a
        if how in ("held", "early"):
            soon = min(a, 0.5) * (how == "early")
            out += [(a - soon, long, p, 72) for p in near]
        elif how in ("broken", "rolling"):
            step_ = 0.5 if how == "broken" else 0.25
            for i in range(round(long / step_)):
                out.append((a + i * step_, 0.9, near[(0, 2, 1, 3)[i % 4] % len(near)], 70))
        else:
            beats = range(round(long))
            hits: dict[str, list[float]] = {
                "turns": [i for i in beats if (a + i) % size >= 1 or i],
                "off": [i + 0.5 for i in beats],
                "pushed": [0, *(i + 0.5 for i in beats[1:])],
                "charleston": [i + x for i in beats[::size] for x in (0, 1.5)],
                "stabs": [i + x for i in beats[::2] for x in (0.75, 1.5)],
            }
            out += [(a + i, 0.45, p, 70 + 8 * (i == 0)) for i in hits[how] for p in near]
    return out


def low_end(said: Said, low: int, luck: Random) -> Notes:
    how = "walk" if said["name"].startswith("jazz") and luck.random() < 0.7 else ""
    how = how or luck.choice(("halves", "eighths", "off", "pushed", "long"))
    if said["house"]:
        how = luck.choice(("off", "off", "rolling", "eighths", "long"))
    out: Notes = []
    for a, b, root, kind in said["chords"]:
        base, tones = low + (root - low) % 12, (*CHORDS[kind or ""][:3], 9)
        fifth, long = base + tones[min(2, len(tones) - 2)], b - a
        if how == "walk":
            out += [(a + i, 0.9, base + tones[i % 4], 88) for i in range(round(long))]
        elif how == "eighths":
            out += [(a + i / 2, 0.45, base, 92 - 14 * (i % 2)) for i in range(round(long * 2))]
        elif how == "off":
            out += [(a + i + 0.5, 0.45, base, 90) for i in range(round(long))]
        elif how == "rolling":
            out += [
                (a + i + x, 0.2, base, 88) for i in range(round(long)) for x in (0.25, 0.5, 0.75)
            ]
        elif how == "long":
            out.append((a, long, base, 90))
        else:
            half = said["meter"] / 2 if how == "halves" else 1.5
            for bar in range(max(1, round(long / said["meter"]))):
                at = a + bar * said["meter"]
                out.append((at, half * 0.9, base, 92))
                if at + half < b:
                    out.append((at + half, 0.9, fifth if how == "halves" else base, 84))
    return out


def beaten(song: Song, said: Said, luck: Random, end: float) -> None:
    """A drummer: a person who was recorded, or a pattern when none fits."""
    meter, jazz = said["meter"], said["name"].startswith("jazz")
    kit = luck.choice(("vintage", "rock", "jazz"))
    drums = Drums(song, "jazz" if jazz else kit)
    style = "jazz" if jazz else luck.choice(("rock", "funk", "latin", "hiphop", "pop", "soul"))
    pace = said["bpm"]
    known = [
        row for row in grooves(style, pace * 0.8, pace * 1.25)
        if row["time_signature"] == "4-4" and float(row["duration"]) * float(row["bpm"]) / 60 > 32
    ]  # fmt: skip
    if meter == 4 and known and not said["house"] and luck.random() < 0.75:
        row = luck.choice(known)
        loop = min(float(row["duration"]) * float(row["bpm"]) / 60 // 16 * 16, 64)
        at = 0.0
        while at < end:
            drums.groove(row["midi_filename"], at, min(loop, end - at))
            at += loop
        return
    kick, snare, hat = luck.choice(FLOOR if said["house"] else BEAT[meter])
    for bar in range(int(end // meter)):
        if jazz:
            drums.steps(bar * 4, ride="X...x..xX...x..x", hat="....x.......x...")
        else:
            drums.steps(bar * meter, kick=kick, snare=snare, hat=hat)


def play(said: Said, luck: Random, out: Path) -> None:
    jazz, meter = said["name"].startswith("jazz"), said["meter"]
    pace = said["bpm"] or luck.uniform(62, 180 if jazz or meter == 3 else 140)
    move = luck.randint(-4, 4)
    said |= {"bpm": round(pace, 2), "key": ((said["key"][0] + move) % 12, said["key"][1])}
    said["chords"] = [
        (max(a, 0), b, (r + move) % 12, k) for a, b, r, k in said["chords"] if b > 0 and a < BEATS
    ]
    for part in ("melody", "piano", "bridge"):
        said[part] = [(a, n, p + move, v) for a, n, p, v in said.get(part, [])]
    end = max(a + n for a, n, *_ in said["melody"])
    # Not everybody plays all the time: each one rests in some of the blocks of four bars.
    block = 4 * meter
    rests = {
        part: {b for b in range(BEATS // block + 1) if luck.random() < 0.15}
        for part in ("lead", "keys", "strings", "bass", "drums")
    }
    rests["keys"] -= rests["bass"]
    if luck.random() < 0.4:
        rests["lead"].add(0)

    def playing(part: str, notes: Notes) -> Notes:
        return [n for n in notes if int(n[0] // block) not in rests[part]]

    song = Song(said["name"], said["bpm"], "C major")
    sound = luck.choice((*LEADS, *SYNTHS))
    lead = song.track("lead", Surge(sound) if sound in SYNTHS else Sfz(sound))
    said["melody"] = playing("lead", said["melody"])
    for shift in (0, 12, -12, 24, -24):
        lead.notes.clear()
        for start, long, pitch, hard in said["melody"]:
            lead.note(start, pitch + shift, long, hard)
        if not engine.unplayable(lead, 0):
            break
    said["melody"] = [(a, n, p + shift, v) for a, n, p, v in said["melody"]]
    kind = luck.choice(KEYS)
    keys = song.track("keys", Surge("Organs/Leslied Organ") if kind == "organ" else Sfz(kind))
    written = said["piano"] if luck.random() < 0.6 else []
    for start, long, pitch, hard in playing("keys", written or accompanied(said, luck)):
        if 40 <= pitch <= 86:
            keys.note(start, pitch, long, hard)
    behind = [n for n in playing("strings", said["bridge"]) if 55 <= n[2] <= 86]
    if behind:
        strings = song.track("strings", Sfz("ViolinEnsSusVib"))
        for start, long, pitch, hard in behind:
            strings.note(start, pitch, long, hard)
    if luck.random() < 0.85:
        low_kind = luck.choice(BASSES)
        bass = song.track("bass", Sfz(low_kind))
        low = 36 if "Cello" in low_kind else 28
        for start, long, pitch, hard in playing("bass", low_end(said, low, luck)):
            bass.note(start, pitch, long, hard)
    if said["house"] or luck.random() < 0.75:
        beaten(song, said, luck, end)
        for name, track in song.tracks.items():
            if name not in ("lead", "keys", "strings", "bass"):
                quiet = rests["drums"]
                track.notes[:] = [n for n in track.notes if int(n.start // block) not in quiet]
    swing = 1.6 if jazz else luck.choice((1.0, 1.0, 1.0, 1.0, 1.5))
    for track in song.tracks.values():
        track.swing = swing
    song.tracks = {name: track for name, track in song.tracks.items() if track.notes}
    usual = {"lead": -6.0, "keys": -10.0, "strings": -14.0, "bass": -10.0}
    wet = luck.uniform(-24, -10)
    desk = Desk(
        {
            name: Channel(
                usual.get(name, -11.0) + luck.uniform(-3, 3),
                0.0 if name in ("lead", "bass", "kick", "snare") else luck.uniform(-0.6, 0.6),
                sends={} if name in ("bass", "kick") else {"hall": wet},
            )
            for name in song.tracks
        },
        returns={"hall": [fx.space("Musikvereinsaal", 25, 250, 8000)]},
        ducks={n: Duck("kick", 4) for n in ("bass", "keys") if said["house"] and n in song.tracks},
    )
    master = mixdown(song, desk, render(song, lambda *_: None), lambda *_: None).master
    said["seconds"] = [round(song.seconds(b), 4) for b in range(BEATS + 1)]
    soundfile.write(out.with_suffix(".flac"), np.asarray(master).T, RATE, subtype="PCM_16")
    said = {k: v for k, v in said.items() if k not in ("piano", "bridge")}
    out.with_suffix(".json").write_text(json.dumps(said))


def main(corpora: Path, out: Path, many: int, start: int, again: str) -> None:
    out.mkdir(parents=True, exist_ok=True)
    engine.CACHE, engine.CACHE_BYTES = out / "takes", 1 << 28
    folk = list(tunes(corpora / "tunes.json", "folk"))
    jazz = list(tunes(corpora / "tunes.json", "jazz"))
    Random("folk").shuffle(folk)
    Random("jazz").shuffle(jazz)
    for each, part in (
        (pop(corpora / "pop909"), 1.0),
        ([t for t in folk if t["meter"] == 4], 0.5),
        ([t for t in folk if t["meter"] == 3], 0.5),
        (jazz, 0.7),
    ):
        for said in islice(each, round(start * part), round((start + many) * part)):
            said["name"] += again
            said["house"] = again == "house"
            if said["house"]:
                if said["meter"] != 4 or said["name"].startswith("jazz"):
                    continue
                said["bpm"] = Random(said["name"]).uniform(110, 134)
            if (out / f"{said['name']}.json").exists():
                continue
            try:
                play(said, Random(said["name"]), out / said["name"])
                print(said["name"], said["bpm"], said["meter"], said["key"], flush=True)
            except Exception as error:  # a note that this instrument has not
                print("not", said["name"], str(error)[:160], flush=True)


if __name__ == "__main__":
    many, start, again = (*sys.argv[3:], *("52", "0", "")[len(sys.argv) - 3 :])
    main(Path(sys.argv[1]), Path(sys.argv[2]), int(many), int(start), again)
