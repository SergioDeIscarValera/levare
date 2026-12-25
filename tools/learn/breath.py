"""Learns how players lean on the notes of a line, and prints the rows of `STYLES`, `ENDS` and
`SWINGS` in `src/levare/breath.py`. The features are the ones that file works out: each column is
the same line played by a style with a single number in it.

uv run python tools/learn/breath.py CORPORA

CORPORA is the folder that `corpora.py` reads, with `pop909/` and `jazz/wjazzd.db`.
"""

import itertools
import sqlite3
import sys
from collections.abc import Iterator
from dataclasses import fields
from pathlib import Path
from typing import Any

import mido
import numpy as np

from levare.breath import Style, closing, leaned

LEANS = ("high", "long", "grow", "arch", "first", "last", "peak", "valley")
UNSEEN = 5  # one player or song in so many is kept for the exam


def alone(name: str) -> Style:
    """A style with 1 in one place."""
    names = [f.name for f in fields(Style) if f.name != "late"]
    values: Any = [float(each in (name, "wide")) for each in names]
    return Style(*values)


def around(values: Any) -> Any:
    reach = np.ones(25)
    return values - np.convolve(values, reach, "same") / np.convolve(
        np.ones(len(values)), reach, "same"
    )


def jazz(path: Path) -> Iterator[dict[str, Any]]:
    base = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    solos = base.execute("select melid, performer, avgtempo, rhythmfeel from solo_info").fetchall()
    for solo, player, bpm, feel in solos:
        rows = base.execute(
            "select onset, pitch, duration, beatdur, loud_med, tatum, division, bar, beat"
            " from melody where melid = ? order by onset",
            (solo,),
        ).fetchall()
        notes = np.array([[float(v or 0) for v in row] for row in rows])
        if len(notes) < 40 or (notes[:, 3] <= 0).any() or (notes[:, 4] <= 0).mean() > 0.2:
            continue
        at, pitch, long, beat, loud, tatum, division, bar, count = notes.T
        told = base.execute("select bar, beat, onset from beats where melid = ?", (solo,))
        band = {(int(b), int(c)): when for b, c, when in told}
        under = [band.get((int(b), int(c)), np.nan) for b, c in zip(bar, count, strict=True)]
        place = (at - np.array(under, float)) / beat
        known = np.isfinite(place)
        ends = np.zeros(len(notes), bool)
        for (last,) in base.execute(
            "select end from sections where melid = ? and type = 'PHRASE'", (solo,)
        ):
            ends[min(int(last), len(notes) - 1)] = True
        yield {
            "who": player,
            "starts": np.append(0, np.cumsum(np.diff(at) / beat[:-1])),
            "lengths": long / beat,
            "pitches": pitch,
            "loud": around(loud),
            "fit": (loud > 0) & (np.abs(around(loud)) < 15),
            "ends": ends,
            "bpm": bpm,
            "swing": feel == "SWING",
            "place": place,
            "on": known & (tatum == 1),
            "off": known & (tatum == 2) & (division == 2),
        }


def song(folder: Path) -> Iterator[dict[str, Any]]:
    for path in sorted(folder.rglob("POP909/*/???.mid")):
        file = mido.MidiFile(path)
        for track in (t for t in file.tracks if t.name == "MELODY"):
            now, on, found = 0, {}, []
            for message in track:
                now += message.time
                if message.type == "note_on" and message.velocity:
                    on[message.note] = (now, message.velocity)
                elif message.type in ("note_on", "note_off") and message.note in on:
                    began, hard = on.pop(message.note)
                    found.append((began, now - began, message.note, hard))
            at, long, pitch, hard = np.array(sorted(found), float).T
            if len(at) < 50:
                continue
            loud = around(40 * np.log10(hard))
            yield {
                "who": path.stem,
                "starts": at / file.ticks_per_beat,
                "lengths": long / file.ticks_per_beat,
                "pitches": pitch,
                "loud": loud,
                "fit": np.abs(loud) < 15,
            }


def strength(lines: list[dict[str, Any]]) -> None:
    columns = [
        [leaned(t["starts"], t["lengths"], t["pitches"], alone(name)) for name in LEANS]
        for t in lines
    ]
    fit = np.concatenate([t["fit"] for t in lines])
    asked = np.concatenate([np.array(c).T for c in columns])[fit]
    asked = np.c_[asked, np.ones(len(asked))]
    heard = np.concatenate([t["loud"] for t in lines])[fit]
    names = sorted({t["who"] for t in lines})
    who = np.concatenate([np.full(len(t["fit"]), names.index(t["who"])) for t in lines])[fit]
    seen = who % UNSEEN != 0
    weights = np.linalg.lstsq(asked[seen], heard[seen], rcond=None)[0]
    left = heard - asked @ weights
    told = 1 - (left[~seen] ** 2).mean() / heard[~seen].var()
    wide = heard.std() / (asked @ weights).std()
    print("  ", {n: round(float(w), 2) for n, w in zip(LEANS, weights, strict=False)})
    print(f"   {len(heard)} notes. Of the strength of unseen players it tells {100 * told:.0f} %.")
    print(f"   They move {heard.std():.1f} dB, {wide:.1f} times what it tells.")


def joins(lines: list[dict[str, Any]]) -> None:
    shares: dict[str, list[Any]] = {"step": [], "leap": [], "again": []}
    for tune in lines:
        wait = np.diff(tune["starts"])
        far = np.abs(np.diff(tune["pitches"]))
        share = tune["lengths"][:-1] / np.maximum(wait, 1e-3)
        fit = (share > 0.4) & (share <= 1.2) & (wait < 1.5)
        for name, which in (
            ("step", (far > 0) & (far < 3)),
            ("leap", far > 2),
            ("again", far == 0),
        ):
            shares[name].append(np.minimum(share[fit & which], 1))
    held = {name: float(np.concatenate(all_).mean()) for name, all_ in shares.items()}
    print("   held:", {name: round(value / held["step"], 2) for name, value in held.items()})


def ends(lines: list[dict[str, Any]], joined: bool) -> None:
    """With the rests that there were, or with each note held until the next."""
    right = guessed = there = 0
    for tune in lines:
        lengths = np.diff(tune["starts"], append=1e9) if joined else tune["lengths"]
        guess = closing(tune["starts"], lengths, tune["pitches"])[:-1]
        truth = tune["ends"][:-1]
        right += int((guess & truth).sum())
        guessed += int(guess.sum())
        there += int(truth.sum())
    found, sure = 100 * right / there, 100 * right / guessed
    how = "with no rests" if joined else "with their rests"
    print(f"   ends of phrases {how}: finds {found:.0f} %, and {sure:.0f} % of its own are right")


def times(lines: list[dict[str, Any]]) -> None:
    """Against the beat of the band: how late the notes on it fall, and where the ones off it."""
    edges = (60, 100, 140, 180, 220, 400)
    for low, high in itertools.pairwise(edges):
        some = [t for t in lines if t["swing"] and low <= t["bpm"] < high]
        late = np.concatenate([1000 * (t["place"] * 60 / t["bpm"])[t["on"]] for t in some])
        off = float(np.median(np.concatenate([t["place"][t["off"]] for t in some])))
        late = np.median(late[np.abs(late) < 120])
        print(f"   {low} to {high} bpm: {late:.0f} ms late, a swing of {off / (1 - off):.2f}")


if __name__ == "__main__":
    corpora = Path(sys.argv[1])
    print("jazz")
    solos = list(jazz(corpora / "jazz" / "wjazzd.db"))
    strength(solos)
    joins(solos)
    ends(solos, joined=False)
    ends(solos, joined=True)
    times(solos)
    print("song")
    melodies = list(song(corpora / "pop909"))
    strength(melodies)
    joins(melodies)
