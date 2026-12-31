"""Makes four snares and some people who clap out of Frankensnare, that Karoryfer Samples gave to
the public domain: https://github.com/sfzinstruments/karoryfer.frankensnare, commit 9151c2d.

    uv run python tools/learn/snares.py FRANKENSNARE OUT

Each stroke has a file for the microphone over the skin, one for the wires under it and one for the
pair over the drummer, whose sound comes some 2 ms later. Here they are one file: that pair is
brought up to the others, and each is turned to the side on which it gives the drum its body.
"""

import re
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

import numpy as np
import soundfile
from brushes import answers, ended, loud

type Table = Any

# What each key plays: a folder, and what the files of that stroke begin with.
SNARES = {
    "Aluminium": {38: ("14a_basic", "sn"), 40: ("14a_rimshot", "sr"), 37: ("14a_basic", "ss")},
    "Maple": {38: ("14p_basic", "sn"), 41: ("14p_muted", "sm"), 37: ("14p_basic", "ss")},
    "Piccolo": {38: ("12_basic", "sn"), 37: ("12_basic", "ss")},
    "Deep": {38: ("16_basic", "sn"), 37: ("16_basic", "ss")},
}
MIX = {"top": 1.0, "btm": 1.3, "oh": 0.9}
SIDE = -8.0  # dB of the hardest side stick to the ear, against the hardest stroke
BODY = (120, 450)  # Hz
CROWD = """<group> seq_length=5 pan=-45 delay_random=0.012 pitch_random=40
{person1}<group> seq_length=4 pan=50 delay_random=0.016 pitch_random=40
{person2}<group> seq_length=3 pan=10 delay_random=0.014 pitch_random=40
{person3}<group> seq_length=5 volume=-3 delay=0.004 delay_random=0.008 pitch_random=30
{stack}<group> seq_length=5 volume=-4 pan=-85 delay=0.006 delay_random=0.018 tune=-130 pitch_random=40
{person1_again}<group> seq_length=4 volume=-4 pan=85 delay=0.005 delay_random=0.018 tune=-110 pitch_random=40
{person2_again}"""  # noqa: E501
HEAD = """// {name}. Frankensnare, by Karoryfer Samples, public domain (CC0 1.0),
// put together for Levare.
<control>
default_path=../samples/
<global>
loop_mode=one_shot
pitch_keytrack=0
"""
LICENCE = """Public domain, CC0 1.0: https://creativecommons.org/publicdomain/zero/1.0/

Frankensnare, recorded by Karoryfer Samples:
https://github.com/sfzinstruments/karoryfer.frankensnare
The microphones were mixed and the strokes chosen for Levare, by tools/learn/snares.py.
"""


def strokes(folder: Path, kind: str) -> tuple[dict[int, list[Table]], int]:
    """The strokes of each strength, with all the microphones in one."""
    found, rate = defaultdict[int, list[list[Table]]](list), 0
    for path in sorted((folder / "top").glob(f"{kind}_*.flac")):
        waves = []
        for name, gain in MIX.items():
            wave, rate = soundfile.read(folder / name / path.name, always_2d=True)
            waves.append(gain * wave * np.ones(2))
        found[int(re.findall(r"_vl(\d+)_", path.name)[0])].append(waves)
    hard = found[max(found)]
    late = round(np.median([begins(over) - begins(top) for top, _, over in hard]))

    def one(waves: list[Table], under: int, far: int) -> Table:
        top, wires, over = waves[0], waves[1], waves[2][late:]
        many = min(map(len, (top, wires, over)))
        return top[:many] + under * wires[:many] + far * over[:many]

    sides = [(under, far) for under in (1, -1) for far in (1, -1)]
    best = max(sides, key=lambda s: sum(body(one(waves, *s), rate) for waves in hard))
    return {v: [ended(one(w, *best), rate) for w in rows] for v, rows in found.items()}, rate


def begins(wave: Table) -> int:
    level = np.abs(wave).max(1)
    return int(np.argmax(level > level.max() / 10))


def body(wave: Table, rate: int) -> float:
    many = round(0.1 * rate)
    lines = np.fft.rfftfreq(many, 1 / rate)
    sound = np.abs(np.fft.rfft(wave[:many].sum(1))) ** 2
    return float(sound[(lines > BODY[0]) & (lines < BODY[1])].sum())


def write(path: Path, wave: Table, rate: int) -> float:
    """As loud as it can be, so that 16 bits are enough. Says how many dB it was turned up."""
    gain = 0.89 / np.abs(wave).max()
    soundfile.write(path, wave * gain, rate, "PCM_16")
    return float(20 * np.log10(gain))


def snare(name: str, keys: dict[int, tuple[str, str]], root: Path, out: Path) -> str:
    said, volumes = [HEAD.format(name=f"The snare called {name.lower()}")], dict[str, float]()
    for key, (folder, kind) in keys.items():
        found, rate = strokes(root / folder, kind)
        for at, layer in enumerate(sorted(found), 1):
            low, high = (round(127 * n / len(found)) for n in (at - 1, at))
            low += 1
            turns = found[layer]
            said.append(
                f"<group> key={key} lovel={low} hivel={high} {answers(low, high)}"
                f" seq_length={len(turns)}\n"
            )
            for turn, wave in enumerate(turns, 1):
                called = f"{name}_{key}_vl{at}_rr{turn}.flac"
                # As loud as a stroke like that is in the other kits.
                wanted = 40 * np.log10(high / 127) + (SIDE if key == 37 else 0)
                before = loud(wave, rate)
                volumes[called] = wanted - before - write(out / "samples" / called, wave, rate)
                said.append(f"<region> seq_position={turn} sample={called}\n")
    text = "".join(said)
    for called, volume in volumes.items():
        volume -= max(volumes.values())
        text = text.replace(f" sample={called}\n", f" volume={volume:.2f} sample={called}\n")
    return text


def people(folder: Path, out: Path) -> str:
    """Three persons, twice, and some who clap at once. The two channels of a person are out of step
    with each other, so that each is in one place, with the louder of them."""
    turns = defaultdict[str, list[str]](list)
    for path in sorted(folder.glob("*.flac")):
        wave, rate = soundfile.read(path, always_2d=True)
        who = path.name.split("_")[1]
        if who != "stack":
            wave = wave[:, [int((wave**2).sum(0).argmax())]]
        called = f"Clap_{who}_rr{len(turns[who]) + 1}.flac"
        soundfile.write(out / "samples" / called, ended(wave, rate), rate, "PCM_16")
        turns[who].append(called)

    def rows(who: str, first: int = 0) -> str:
        many = len(turns[who])
        places = [(n + first) % many + 1 for n in range(many)]
        lines = zip(places, turns[who], strict=True)
        return "".join(f"<region> seq_position={at} sample={called}\n" for at, called in lines)

    again = {f"{who}_again": rows(who, 2) for who in ("person1", "person2")}
    head = HEAD.format(name="Some people who clap") + "key=39\n"
    return head + CROWD.format(**{who: rows(who) for who in turns}, **again)


def main(kit: Path, out: Path) -> None:
    root = kit / "Samples"
    (out / "samples").mkdir(parents=True, exist_ok=True)
    (out / "Programs").mkdir(exist_ok=True)
    for name, keys in SNARES.items():
        (out / "Programs" / f"{name} Snare.sfz").write_text(snare(name, keys, root, out))
    (out / "Programs" / "People Clap.sfz").write_text(people(root / "xtra_claps", out))
    (out / "LICENCE.txt").write_text(LICENCE)


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
