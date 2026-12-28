"""Makes the sounds of things, rain, a door, a clock, out of recordings that their authors gave to
the public domain in Freesound. They are read from FSD50K, https://zenodo.org/records/4060432, where
people listened to each one and said what it is, and that keeps the licence that each author chose.

uv run python tools/learn/things.py CLIPS OUT, with CLIPS/ID.wav, and FSD50K's clips_info JSON there

A place, as the rain, goes round without a seam. The clips have one channel, so its other side is
the same place some seconds later: two ears in the rain do not hear the same drops.
"""

import json
import re
import sys
from pathlib import Path
from typing import Any, NamedTuple

import numpy as np
import scipy
import soundfile

from levare.loudness import WEIGHTING

type Table = Any


class Clip(NamedTuple):
    """What a key plays: some seconds of a clip, or its stroke number so many."""

    name: str
    number: int
    start: float = 0
    end: float = 0
    stroke: int = -1


KEYS = [60 + 12 * octave + step for octave in range(3) for step in (0, 2, 4, 5, 7, 9, 11)]  # white
SEAM = 2.0  # seconds in which the end of a place goes into its beginning
PEAK = -1.0  # dB
LOUD = {"place": -30.0, "passes": -22.0, "stroke": -18.0}  # dB of the loudest 0.4 s, to the ear
# A stroke is heard to its end, what passes stops with its note, and a place lasts as long as asked.
# The number is a low cut, in Hz: under it there is only the hand that held the recorder.
MADE: dict[str, tuple[str, int, list[Clip]]] = {
    "Rain": ("place", 70, [
        Clip("Drizzle", 50057), Clip("Steady", 50059), Clip("Big Drops", 50061, 2),
        Clip("On a Tent", 416961), Clip("On a Window", 202636), Clip("In a Car", 369492)]),
    "Wind": ("place", 45, [
        Clip("Howling", 113173), Clip("Howling Higher", 113176), Clip("Whistling", 45642),
        Clip("Strong", 344887), Clip("In a Canyon", 135447), Clip("In the Leaves", 371719)]),
    "Sea": ("place", 45, [
        Clip("Beach", 372020), Clip("Rocks", 82270), Clip("Pebbles", 333923)]),
    "Stream": ("place", 80, [
        Clip("Brook", 238506), Clip("Spring", 98454), Clip("Rapids", 349063)]),
    "Fire": ("place", 150, [
        Clip("Fireplace", 378639), Clip("Campfire", 400900), Clip("Flames", 234548)]),
    "Crickets": ("place", 400, [
        Clip("Night", 129678), Clip("Summer", 320061), Clip("Island", 222640)]),
    "Frogs": ("place", 200, [
        Clip("River", 274216), Clip("Pond", 149092), Clip("Spring", 414659)]),
    "Birds": ("place", 500, [
        Clip("Park", 398736), Clip("Starlings", 201725), Clip("Robin", 184870)]),
    "People": ("place", 80, [
        Clip("Small Hall", 260122), Clip("Large Hall", 260123), Clip("Restaurant", 174229)]),
    "City": ("place", 50, [
        Clip("Morning", 212194), Clip("Freeway", 184609), Clip("Street", 335184)]),
    "Record Crackle": ("place", 60, [Clip("Worn", 342431), Clip("Clean", 274125)]),
    "Thunder": ("stroke", 20, [
        Clip("Near Strike", 87963), Clip("Distant", 38246), Clip("Long Roll", 242017),
        Clip("Short Roll", 242018), Clip("In the Rain", 50053)]),
    "Clock": ("stroke", 60, [
        Clip("Small Tick", 94209, stroke=2), Clip("Small Tock", 94209, stroke=3),
        Clip("Old Tick", 191327, stroke=2), Clip("Old Tock", 191327, stroke=3),
        Clip("Wall Tick", 31939, stroke=2), Clip("Wall Tock", 31939, stroke=3)]),
    "Heartbeat": ("stroke", 20, [Clip("Lub", 1, stroke=1), Clip("Dub", 1, stroke=2)]),
    "Church Bells": ("passes", 60, [
        Clip("One Bell", 426217), Clip("Ringing", 159166), Clip("Noon", 393782),
        Clip("Village", 323782)]),
    "Door Creak": ("stroke", 60, [
        Clip("Bedroom", 379748), Clip("Big", 273466), Clip("Studio", 216881), Clip("Hinge", 398919),
        Clip("House", 119534)]),
    "Door Slam": ("stroke", 30, [
        Clip("Heavy", 402465), Clip("Front", 324508), Clip("Front Harder", 324509),
        Clip("Light", 96471)]),
    "Door Knock": ("stroke", 50, [
        Clip("Low", 193838), Clip("Lower", 193844), Clip("Wood", 103998),
        Clip("Insistent", 349288)]),
    "Steps on Wood": ("stroke", 40, [Clip("Boot", 405112, stroke=i) for i in range(6)]),
    "Steps on a Floor": ("stroke", 40, [
        Clip("Sole", i) for i in (32635, 32638, 32639, 32642, 32643, 32644, 32646)]),
    "Steps Outside": ("stroke", 60, [
        Clip("Gravel", 422743), Clip("Gravel", 422747), Clip("Gravel", 422758),
        Clip("Stone", 422756), Clip("Stone", 422762), Clip("Forest", 422739),
        Clip("Forest", 422745)]),
    "Breath": ("stroke", 80, [
        Clip("In", 219176), Clip("Out", 398944), Clip("Gasp", 343878), Clip("Man Gasp", 401333),
        Clip("Sigh", 318082)]),
    "Glass Break": ("stroke", 60, [
        Clip("Mirror", 276938), Clip("Bottle", 401619), Clip("Bottle on the Floor", 378285)]),
    "Whoosh": ("stroke", 30, [
        Clip("Long", 395019), Clip("Low", 402243), Clip("Deep", 367182), Clip("Gentle", 423792),
        Clip("Slow", 398608)]),
    "Wind Chimes": ("passes", 150, [
        Clip("Steel", 235369), Clip("Garden", 118978), Clip("Small", 399538),
        Clip("Bright", 118979)]),
    "Drip": ("stroke", 200, [
        Clip("One", 166951), Clip("Some", 166958), Clip("More", 166955)]),
    "Crow": ("stroke", 200, [Clip("Caw", 54973), Clip("Raven", 389609)]),
    "Telephone": ("passes", 200, [
        Clip("Old Bell", 275053), Clip("Rotary", 79440), Clip("German", 332073)]),
    "Siren Car": ("passes", 150, [
        Clip("Police", 159754), Clip("Wail", 159753), Clip("Short", 70938)]),
    "Typewriter": ("stroke", 60, [
        *(Clip("Key", 406241, stroke=i) for i in range(5)), Clip("Bell and Return", 345955)]),
    "Camera": ("stroke", 100, [
        Clip("Shutter", 394354), Clip("Old Shutter", 151794), Clip("Digital", 261007)]),
    "Needle": ("stroke", 30, [Clip("Drop", 337735), Clip("End of the Record", 431772)]),
    "Train": ("passes", 40, [
        Clip("Near", 141274), Clip("At Speed", 141272), Clip("City", 380686)]),
    "Car": ("passes", 40, [
        Clip("Slow", 237339), Clip("Fast", 241722), Clip("Small", 233465)]),
    "Applause": ("passes", 100, [
        Clip("Jazz Club", 243012), Clip("Concert Hall", 277022), Clip("Few People", 335107),
        Clip("Cheers", 397435)]),
}  # fmt: skip
# And what was taken from somewhere else, with who made it.
OTHERS = {
    1: "Athletearrhythmia, https://commons.wikimedia.org/wiki/File:Athletic_bradycardia_wav.wav"
}
LICENCE = """Public domain, CC0 1.0: https://creativecommons.org/publicdomain/zero/1.0/

Recorded by these people, who gave them to the public domain in Freesound, and gathered in FSD50K
by E. Fonseca, X. Favory, J. Pons, F. Font and X. Serra: https://zenodo.org/records/4060432
The heartbeat comes from Wikimedia Commons.
Cut, cleaned under the lowest thing that sounds, made to go round and put in these SFZ for Levare,
by tools/learn/things.py.

"""
HEAD = """// {name}: things that sound, public domain (CC0 1.0), put together for Levare.
<control>
default_path=../samples/
<global>
"""
PLAYED = {
    "place": "loop_mode=loop_continuous ampeg_attack=0.4 ampeg_release=1.5\n",
    "passes": "loop_mode=no_loop ampeg_release=0.6\n",
    "stroke": "loop_mode=one_shot\n",
}


def level(wave: Table, rate: int, size: float = 0.005) -> Table:
    """dB of every five milliseconds."""
    step = round(size * rate)
    rows = wave[: len(wave) // step * step].reshape(-1, step)
    return 10 * np.log10((rows**2).mean(1) + 1e-12)


def loud(wave: Table, rate: int) -> float:
    """dB of its loudest 0.4 seconds, as the ear weighs them."""
    wave = scipy.signal.resample_poly(wave, 160, 147) if rate == 44_100 else wave
    power = scipy.signal.sosfilt(WEIGHTING, wave) ** 2
    size = min(len(power), 19_200)
    mean = np.diff(np.concatenate([[0], np.cumsum(power)])[::1][[0, -1]]) / size
    if len(power) > size:
        total = np.concatenate([[0], np.cumsum(power)])
        mean = (total[size:] - total[:-size]).max() / size
    return float(10 * np.log10(np.max(mean) + 1e-12))


def strokes(wave: Table, rate: int) -> list[tuple[int, int]]:
    """Where each thing that is struck begins and ends, in a clip that has several."""
    seen = level(wave, rate)
    floor, top = np.percentile(seen, 20), seen.max()
    up = seen > floor + 0.55 * (top - floor)
    begins = [int(i) for i in np.flatnonzero(up) if not up[max(0, i - 24) : i].any()]
    ends = [*begins[1:], len(seen)]
    step = round(0.005 * rate)
    return [(max(0, a - 2) * step, (b - 4) * step) for a, b in zip(begins, ends, strict=True)]


def trimmed(wave: Table, rate: int) -> Table:
    """Without the silence before it, nor what is left when it has died away."""
    seen = level(wave, rate)
    floor, top = np.percentile(seen, 5), seen.max()
    there = np.flatnonzero(seen > max(top - 55, min(floor + 6, top - 20)))
    step = round(0.005 * rate)
    wave = wave[max(0, there[0] * step - round(0.01 * rate)) : (there[-1] + 1) * step + rate // 10]
    out = min(len(wave) // 3, round(0.5 * rate))
    wave[: round(0.003 * rate)] *= np.linspace(0, 1, round(0.003 * rate))
    wave[-out:] *= np.cos(np.linspace(0, np.pi / 2, out)) ** 2
    return wave


def around(wave: Table, rate: int) -> Table:
    """A place that goes round with no seam, and its other side, that is half a turn later."""
    edge = round(0.25 * rate)
    wave = wave[edge:-edge]
    seam = min(round(SEAM * rate), len(wave) // 4)
    to = np.sin(np.linspace(0, np.pi / 2, seam))
    wave[:seam] = wave[:seam] * to + wave[-seam:] * to[::-1]
    wave = wave[:-seam]
    return np.stack([wave, np.roll(wave, len(wave) // 2)], 1)


def made(clip: Clip, kind: str, low: int, clips: Path) -> tuple[Table, int]:
    wave, rate = soundfile.read(clips / f"{clip.number}.wav")
    if wave.ndim > 1:
        wave = wave.mean(1)
    wave = scipy.signal.sosfiltfilt(
        scipy.signal.butter(2, low, "high", fs=rate, output="sos"), wave
    )
    wave = wave[round(clip.start * rate) : round(clip.end * rate) or None]
    if clip.stroke >= 0:
        first, last = strokes(wave, rate)[clip.stroke]
        wave = wave[first:last]
    wave = around(wave, rate) if kind == "place" else trimmed(wave, rate)[:, None]
    gain = 10 ** ((LOUD[kind] - loud(wave.mean(1) if kind == "place" else wave[:, 0], rate)) / 20)
    return wave * min(gain, 10 ** (PEAK / 20) / np.abs(wave).max()), rate


def written(path: Path, wave: Table, rate: int) -> None:
    """In FLAC, or in Vorbis what is long and has no edge: a seventh of the size, and the loop still
    ends in the sample where it did."""
    if path.suffix == ".flac":
        soundfile.write(path, wave, rate, "PCM_16")
        return
    with soundfile.SoundFile(
        path, "w", rate, wave.shape[1], "VORBIS", compression_level=0.3
    ) as file:
        for at in range(0, len(wave), rate):
            file.write(wave[at : at + rate])


def main(clips: Path, out: Path) -> None:
    said: dict[str, Any] = {}
    for whose in clips.glob("*_clips_info_FSD50K.json"):
        said |= json.loads(whose.read_text())
    (out / "samples").mkdir(parents=True, exist_ok=True)
    (out / "Programs").mkdir(exist_ok=True)
    credit = {}
    for name, (kind, low, some) in MADE.items():
        text = HEAD.format(name=name) + PLAYED[kind]
        for key, (turn, clip) in zip(KEYS, enumerate(some, 1), strict=False):
            if not (who := OTHERS.get(clip.number)):
                about = said[str(clip.number)]
                if "publicdomain/zero" not in about["license"]:
                    raise ValueError(f"{clip.number} is not in the public domain")
                who = f"{about['uploader']}, https://freesound.org/s/{clip.number}/"
            credit[clip.number] = who
            wave, rate = made(clip, kind, low, clips)
            file = re.sub(r"\W+", "_", f"{name} {clip.name}_{turn}")
            file += ".flac" if kind == "stroke" else ".ogg"
            written(out / "samples" / file, wave, rate)
            ring = f" loop_start=0 loop_end={len(wave) - 1}" if kind == "place" else ""
            text += f"<region> sample={file} key={key} pitch_keycenter={key}{ring}\n"
        (out / "Programs" / f"{name}.sfz").write_text(text)
    people = sorted(set(credit.values()), key=str.lower)
    (out / "LICENCE.txt").write_text(LICENCE + "\n".join(people) + "\n")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
