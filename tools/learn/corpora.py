"""Brings music that is free to study into one form, to learn from it. Nothing of it is kept here:
what Levare carries is what was learnt, in `src/levare/data/taste.npz`.

uv run python tools/learn/corpora.py FOLDER

The folder holds what the README of each corpus says how to get:
    nmd/abc/*.abc            the Nottingham Music Database, from abc.sourceforge.net/NMD
    pop909/                  POP909, github.com/music-x-lab/POP909-Dataset (MIT)
    jazz/wjazzd.db           the Weimar Jazz Database, jazzomat.hfm-weimar.de (ODbL 1.0)
    billboard/               the McGill Billboard annotations 2.0, ddmal.ca (CC0)
    guitarset/               GuitarSet, doi.org/10.5281/zenodo.3371780 (CC BY 4.0)
    jsb/                     the chorales of Bach, github.com/czhuang/JSB-Chorales-dataset
and gets `tunes.json` and `changes.json`.
"""

import bisect
import json
import re
import sqlite3
import sys
from collections.abc import Iterator
from fractions import Fraction
from pathlib import Path
from typing import Any

import mido

from levare.score import CHORDS, COUNTED, STEPS

type Tune = dict[str, Any]

SAME = {
    **{"maj": "", "min": "m", "min7": "m7", "sus4(b7)": "7sus4", "maj6": "6", "hdim7": "m7b5"},
    **{"min6": "m6", "minmaj7": "mmaj7", "1": "5", "maj(9)": "add9", "sus4(b7,9)": "7sus4"},
    **{"min9": "m9", "7(#9)": "7#9", "11": "7sus4", "min11": "m11", "maj6(9)": "6"},
    **{"min(9)": "madd9", "aug(b7)": "7", "7(b9)": "7b9", "5(b7)": "5", "sus4(9)": "sus4"},
    **{"min7(11)": "m11", "maj13": "maj9", "min13": "m9", "7(#11)": "7", "maj(11)": "add9"},
    # The jazz one writes a minus for a minor, a j for a major seventh and an o for a diminished.
    **{"-7": "m7", "j7": "maj7", "-": "m", "79b": "7b9", "-6": "m6", "sus7": "7sus4", "o": "dim"},
    **{"sus": "sus4", "+7": "7", "79": "9", "o7": "dim7", "j7911#": "maj7", "7alt": "7#9"},
    **{"79#": "7#9", "sus7913": "7sus4", "7911#": "9", "-79": "m9", "7913": "13"},
    **{"-7911": "m11", "69": "6", "-69": "m6", "+": "aug", "-j7": "mmaj7", "j79": "maj9"},
    **{"sus79": "7sus4", "+79#": "7#9", "79b13b": "7b9", "79#11#": "7#9", "-j7913": "mmaj7"},
}


def step(name: str) -> int:
    return (STEPS[name[0].lower()] + name.count("#") + name.count("+") - name[1:].count("b")) % 12


def quality(said: str) -> str | None:
    said = SAME.get(said.partition("/")[0], said.partition("/")[0])
    return COUNTED.get(said, said) if said in CHORDS else None


def abc(path: Path) -> Iterator[Tune]:
    for text in re.split(r"\n(?=X:)", path.read_text(errors="replace")):
        tune = _abc(text)
        if tune and len(tune["notes"]) > 16 and len(tune["chords"]) > 3:
            yield tune


TOKEN = re.compile(
    r'"([^"]*)"|\((\d)|([_^=]*)([A-Ga-gz])([,\']*)(\d*)(/*)(\d*)([<>]?)|(\|[]:|]?|:\||::)|(\[?[12](?!\d))|(-)'
)


def _abc(text: str) -> Tune | None:
    """One key, one metre: the first part of the tune, up to where either changes."""
    if not (key := re.search(r"^K:\s*([A-G][#b]?)(m(?:in)?)?\s*$", text, re.M)):
        return None
    metre = re.findall(r"^M:\s*(\d+)/(\d+)", text, re.M)
    unit = re.search(r"^L:\s*1/(\d+)", text, re.M)
    if not metre or len(set(metre)) > 1:
        return None
    above, below = map(int, metre[-1])
    body = text[key.end() :]
    body = re.split(r"^K:", body, flags=re.M)[0]
    body = re.sub(r"^[A-Zw]:.*$|%.*$", "", body, flags=re.M)
    size = Fraction(4, int(unit[1])) if unit else Fraction(1, 2)
    tonic, minor = step(key[1]), bool(key[2])
    fifths = (7 * (tonic + (3 if minor else 0))) % 12
    fifths -= 12 if fifths > 6 else 0
    signed = {}
    for letter in "fcgdaeb"[: max(0, fifths)]:
        signed[letter] = 1
    for letter in "beadgcf"[: max(0, -fifths)]:
        signed[letter] = -1
    notes: list[list[Any]] = []
    chords: list[list[Any]] = []
    at, bar_marks = Fraction(0), {}
    triplet, pace, tied = 0, Fraction(1), False
    for found in TOKEN.finditer(body):
        name, group, marks, letter, octave, over, slashes, under, broken, bar, ending, tie = (
            found.groups()
        )
        if name is not None:
            said = re.fullmatch(r"([A-Ga-g][#b+]?)(.*?)(/.*)?", name)
            if said and (kind := quality(said[2])) is not None and name[0].isupper():
                chords.append([float(at), step(said[1]), kind])
        elif group:
            triplet = int(group)
        elif letter:
            long = size * (int(over) if over else 1)
            if slashes:
                long /= int(under) if under else 2 ** len(slashes)
            if triplet:
                long, triplet = long * Fraction(2, 3), triplet - 1
            long, pace = long * pace, Fraction(1)
            if broken:
                half = Fraction(1, 2) if broken == "<" else Fraction(3, 2)
                long, pace = long * half, 2 - half
            if letter != "z":
                low = letter.lower()
                if marks:
                    bar_marks[low] = marks.count("^") - marks.count("_")
                pitch = 60 + STEPS[low] + 12 * letter.islower()
                pitch += 12 * (octave.count("'") - octave.count(","))
                pitch += bar_marks.get(low, signed.get(low, 0))
                if tied and notes and notes[-1][2] == pitch:
                    notes[-1][1] += float(long)
                else:
                    notes.append([float(at), float(long), pitch])
            tied = False
            at += long
        elif bar:
            bar_marks = {}
            # A pickup is a short bar: the first bar line sets where the bars start.
        elif ending and "2" in ending:
            break  # the second ending would follow the first as if it were played
        elif tie:
            tied = True
    beats = above * 4 / below
    first = re.search(r"\|", body)
    pickup = 0.0
    if first:
        early = _length(body[: first.start()], size)
        pickup = float(early) if early < beats else 0.0
    move = (beats - pickup) % beats
    return {
        "style": "folk",
        "key": [tonic, int(minor)],
        "beats": beats,
        "pulse": 1.5 if below == 8 and above % 3 == 0 else 1,
        "notes": [[a + move, long, pitch] for a, long, pitch in notes],
        "chords": [[a + move, root, kind] for a, root, kind in chords],
    }


def _length(body: str, size: Fraction) -> Fraction:
    total, triplet = Fraction(0), 0
    for found in TOKEN.finditer(body):
        if found[2]:
            triplet = int(found[2])
        elif found[4]:
            long = size * (int(found[6]) if found[6] else 1)
            if found[7]:
                long /= int(found[8]) if found[8] else 2 ** len(found[7])
            total += long * Fraction(2, 3) if triplet else long
            triplet = max(0, triplet - 1)
    return total


def pop(folder: Path) -> Iterator[Tune]:
    """The stretches of a song in one key and one metre: its beats come from a recording."""
    keys = [line.split() for line in (folder / "key_audio.txt").read_text().splitlines()]
    beats = [line.split() for line in (folder / "beat_midi.txt").read_text().splitlines()]
    times = [float(b[0]) for b in beats]
    downs = [i for i, b in enumerate(beats) if float(b[2]) == 1]
    file = mido.MidiFile(folder / f"{folder.name}.mid")
    lead = next((t for t in file.tracks if t.name == "MELODY"), None)
    if lead is None or len(downs) < 9:
        return
    tempi = sorted(
        (at, m.tempo) for t in file.tracks for at, m in _timed(t) if m.type == "set_tempo"
    )

    def second(tick: int) -> float:
        done, last, tempo = 0.0, 0, 500_000
        for at, new in tempi:
            if at >= tick:
                break
            done += float(mido.tick2second(at - last, file.ticks_per_beat, tempo))
            last, tempo = at, new
        return done + float(mido.tick2second(tick - last, file.ticks_per_beat, tempo))

    def beat(at: float) -> float:
        i = min(max(bisect.bisect_right(times, at) - 1, 0), len(times) - 2)
        return i + (at - times[i]) / (times[i + 1] - times[i])

    played, on = [], {}
    for at, message in _timed(lead):
        if message.type == "note_on" and message.velocity:
            on[message.note] = at
        elif message.type in ("note_off", "note_on") and message.note in on:
            start, end = beat(second(on.pop(message.note))), beat(second(at))
            start = round(start * 4) / 4
            played.append([start, max(0.25, round((end - start) * 4) / 4), message.note])
    played = _one_at_a_time(played)
    chords: list[tuple[float, int, str]] = []
    for line in (folder / "chord_midi.txt").read_text().splitlines():
        start_, _, name = line.split()
        root, _, said = name.partition(":")
        if name != "N" and (kind := quality(said)) is not None:
            chords.append((float(round(beat(float(start_)))), step(root), kind))
    first = 0
    while first < len(downs) - 8:
        size, last = downs[first + 1] - downs[first], first + 1
        while last + 1 < len(downs) and downs[last + 1] - downs[last] == size:
            last += 1
        for start_, end_, name in keys:
            low = max(downs[first], beat(float(start_)))
            low += (downs[first] - low) % size
            high = min(downs[last], beat(float(end_)))
            if size not in (3, 4) or high - low < 32:
                continue
            root, _, mode = name.partition(":")
            yield {
                "style": "pop",
                "key": [step(root), int(mode == "min")],
                "beats": size,
                "notes": [[a - low, d, p] for a, d, p in played if low <= a < high],
                "chords": [[a - low, r, q] for a, r, q in chords if low <= a < high],
            }
        first = last


def _timed(track: Any) -> Iterator[tuple[int, Any]]:
    at = 0
    for message in track:
        at += message.time
        yield at, message


def _one_at_a_time(notes: list[list[Any]]) -> list[list[Any]]:
    notes = sorted(notes)
    out: list[list[Any]] = []
    for note in notes:
        if out and note[0] <= out[-1][0]:
            continue
        if out:
            out[-1][1] = min(out[-1][1], note[0] - out[-1][0])
        out.append(list(note))
    return out


def jazz(path: Path) -> Iterator[Tune]:
    base = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    for solo, key, metre in base.execute("select melid, key, signature from solo_info"):
        found = re.fullmatch(r"([A-G][b#]?)-(maj|min|dor|mix|blues)", key or "")
        if not found or metre != "4/4":
            continue
        chords, notes = [], []
        for bar, beat, name in base.execute(
            "select bar, beat, chord from beats where melid=? and chord!='' order by onset", (solo,)
        ):
            said = re.fullmatch(r"([A-G][b#]?)(.*)", name)
            if said and (kind := quality(said[2])) is not None and bar >= 0:
                chords.append([bar * 4.0 + beat - 1, step(said[1]), kind])
        for bar, beat, tatum, division, high, long, pace, loud in base.execute(
            "select bar, beat, tatum, division, pitch, duration, beatdur, loud_med"
            " from melody where melid=? order by onset",
            (solo,),
        ):
            if bar >= 0:
                at = bar * 4 + beat - 1 + (tatum - 1) / division
                notes.append([at, max(0.1, long / pace), int(high), loud])
        yield {
            "style": "jazz",
            "key": [step(found[1]), int(found[2] in ("min", "dor"))],
            "beats": 4,
            "notes": _one_at_a_time(notes),
            "chords": chords,
        }


def changes(folder: Path) -> Iterator[Tune]:
    """The chords of a song by its bars, each section said once in a row."""
    for path in sorted(folder.rglob("salami_chords.txt")):
        text = path.read_text()
        tonic, metre = re.search(r"# tonic: (\S+)", text), re.search(r"# metre: (\d+)/(\d+)", text)
        if not tonic or not metre or len(re.findall("# tonic", text)) > 1:
            continue
        beats, phrases = int(metre[1]), []
        for line in text.splitlines():
            bars = re.findall(r"(?<=\|)([^|]+)(?=\|)", line)
            phrase: list[list[Any]] = []
            for index, bar in enumerate(bars):
                names = bar.split()
                for place, name in enumerate(names):
                    root, _, said = name.partition(":")
                    if said and (kind := quality(said)) is not None:
                        phrase.append(
                            [index * beats + place * beats / len(names), step(root), kind]
                        )
            if len(phrase) > 1:
                phrases.append({"bars": len(bars), "chords": phrase})
        yield {"tonic": step(tonic[1]), "beats": beats, "phrases": phrases}


def main(folder: Path) -> None:
    tunes = [tune for path in sorted((folder / "nmd" / "abc").glob("*.abc")) for tune in abc(path)]
    for place in sorted(folder.glob("pop909/**/POP909/[0-9]*")):
        if place.is_dir():
            tunes += [tune for tune in pop(place) if len(tune["notes"]) > 16]
    tunes += jazz(folder / "jazz" / "wjazzd.db")
    songs = list(changes(folder / "billboard"))
    (folder / "tunes.json").write_text(json.dumps(tunes))
    (folder / "changes.json").write_text(json.dumps(songs))
    for style in ("folk", "pop", "jazz"):
        mine = [t for t in tunes if t["style"] == style]
        print(style, len(mine), "tunes,", sum(len(t["notes"]) for t in mine), "notes")
    print("billboard", len(songs), "songs,", sum(len(s["phrases"]) for s in songs), "phrases")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
