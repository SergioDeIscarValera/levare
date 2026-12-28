"""The electric organ: 91 toothed wheels on one motor, and nine drawbars that say how much of each
harmonic a key takes from them. There is nothing to record in it, so it is played here: the wheels
never stop, and a key closes nine contacts. Two keys that take the same wheel take the same wave,
which no sampler does. Its speaker is `fx.leslie`, and the vibrato that it has inside `fx.scanner`.
"""

import io
import zlib
from collections.abc import Iterator
from functools import cache
from pathlib import Path
from typing import TYPE_CHECKING, Any

import mido

from levare.errors import LevareError
from levare.score import Track

if TYPE_CHECKING:  # to name an instrument takes no arithmetic, and numpy is slow to load
    from levare.engine import Sfz

type Table = Any

# From C to B, the gears between the motor, that turns 20 times a second, and the wheels.
GEARS = ((85, 104), (71, 82), (67, 73), (35, 36), (69, 67), (12, 11), (37, 32), (49, 40), (48, 37),
         (11, 8), (67, 46), (54, 35))  # fmt: skip
WHEELS = 91
PARTIALS = (-12, 7, 0, 12, 19, 24, 28, 31, 36)  # semitones of each drawbar, 16' to 1'
KEYS = range(36, 97)
FIRST = 13  # the wheel of the lowest key, and the lowest one that a manual has
BARS = 20  # the control of the first drawbar, and the others after it
STEP = 3.0  # dB from one notch of a drawbar to the next
PINGS = {"second": (30, 12), "third": (31, 19)}  # the control of each percussion, and its harmonic
SLOW = 32  # the control that lets it ring for longer
FADES = 1.0, 4.0  # seconds that it takes to be 60 dB down, and with that
PING = 2.0  # how strong it is, against a bar that is all out
CLICK = 0.004  # seconds from the first of the nine contacts of a key to the last
CLOSES, SLIDES = 24, 240  # samples that a contact takes, and a bar that is moved
ALOUD = 0.05  # a bar that is all out
QUIET = 1e-7
BLOCK = 2048
VERSION = 1  # of how it sounds: another one, and what was played is played again
NAME = "Tonewheel Organ"
FILE = f"tonewheel-hammond-b3/{NAME}.sfz"  # `levare find` goes by the path


def wheel(number: int) -> float:
    """The Hz of a wheel, from 1. The last seven have 192 teeth, on the gears of a fourth over."""
    octave, note = divmod(number - 1, 12)
    teeth = 2 ** (octave + 1)
    if octave == 7:
        teeth, note = 192, note + 5
    driving, driven = GEARS[note]
    return 20 * teeth * driving / driven


def taken(key: int, partial: int) -> int:
    """The wheel that a drawbar takes for a key: an octave nearer where there is none."""
    number = FIRST + key - KEYS[0] + partial
    while number > WHEELS:
        number -= 12
    while number < FIRST:
        number += 12
    return number


@cache
def written() -> str:
    """What the rest of Levare reads of it, as of any other: its keys and its controls."""
    names = {BARS + i: f"Drawbar {i + 1}" for i in range(9)} | {SLOW: "Percussion slow"}
    names |= {control: f"Percussion {name}" for name, (control, _) in PINGS.items()}
    labels = "".join(f"label_cc{control}={name}\n" for control, name in sorted(names.items()))
    starts = "".join(f"set_cc{BARS + i}=127\n" for i in range(3))
    moved = " ".join(f"amplitude_oncc{control}=100" for control in sorted(names))
    return (
        f"// Levare plays it by itself, {VERSION}: this says what it has.\n"
        f"<control>\n{labels}{starts}"
        f"<region> sample=*sine lokey={KEYS[0]} hikey={KEYS[-1]} amp_veltrack=0 {moved}\n"
    )


def put(sounds: Path) -> None:
    """Leaves the instrument among the ones that were downloaded, if it is not there as it is."""
    path = sounds / FILE
    if not sounds.is_dir() or (path.exists() and path.read_text() == written()):
        return
    path.parent.mkdir(exist_ok=True)
    fresh = path.with_suffix(".fresh")
    fresh.write_text(written())
    fresh.replace(path)


def organ(bars: str = "888000000", percussion: str = "") -> "Sfz":
    """The electric organ with its drawbars where they are said, from 16' to 1' and from 0 to 8, and
    with the ping of a `percussion`: "third", "second", "third slow", "third soft"."""
    from levare.engine import Sfz

    return Sfz(NAME, controls=(*_drawn(bars), *_pinging(percussion)))


def draw(track: Track, *hands: tuple[float, str], over: float = 0) -> Track:
    """The hand of an organist on the drawbars: at each beat, what they are to be, `(32,
    "888800008")`. They stay there. With `over`, each change takes that many beats."""
    was = dict(track.instrument.controls) if hasattr(track.instrument, "controls") else {}
    for beat, bars in sorted(hands):
        for control, value in _drawn(bars):
            if over and was.get(control, 0) != value:
                track.control(control, (beat, was.get(control, 0)), (beat + over, value))
            elif not over:
                track.control(control, (beat, value))
            was[control] = value
    return track


def _drawn(bars: str) -> list[tuple[int, int]]:
    """The controls of nine drawbars that are written as an organist does: "888000000"."""
    said = bars.replace(" ", "")
    if len(said) != 9 or not set(said) <= set("012345678"):
        raise LevareError(f'{bars!r} is no registration: nine digits from 0 to 8, "888000000"')
    return [(BARS + i, round(int(digit) * 127 / 8)) for i, digit in enumerate(said)]


def _pinging(percussion: str) -> list[tuple[int, int]]:
    """The controls of a percussion: "third", "second slow", or none."""
    words = percussion.split()
    if odd := set(words) - {*PINGS, "slow", "fast", "soft"}:
        raise LevareError(f"{sorted(odd)[0]!r} is no percussion: second or third, slow, soft")
    much = 64 if "soft" in words else 127
    return [
        *((control, much * (name in words)) for name, (control, _) in PINGS.items()),
        (SLOW, 127 * ("slow" in words)),
    ]


def play(midi: bytes, rate: int) -> Table:
    """The wave of a score, on both sides. Each wheel is a sine that began long ago, and what
    changes is how much of it goes through: most of the time nothing does, and a block is one
    product of matrices."""
    import numpy as np

    song = mido.MidiFile(file=io.BytesIO(midi))
    turns = 2 * np.pi * np.array([wheel(n) for n in range(1, WHEELS + 1)]) / rate
    since = np.random.default_rng(0).uniform(0, 2 * np.pi, WHEELS)  # nobody lines them up
    along = np.outer(turns, np.arange(BLOCK))
    cosines, sines = np.cos(along).astype(np.float32), np.sin(along).astype(np.float32)
    moves = list(_moves(song, rate))
    size = max((at for at, *_ in moves), default=0) + rate
    out = np.zeros(size + BLOCK, np.float32)
    open_, pinging = np.zeros(WHEELS), np.zeros(WHEELS)
    ping, fade, index = 0.0, 1.0, 0
    for start in range(0, size, BLOCK):
        if np.abs(open_).max() < QUIET and np.abs(pinging).max() < QUIET:
            open_[:], pinging[:] = 0, 0  # and not what is left of adding and taking away
            if index == len(moves) or moves[index][0] >= start + BLOCK:
                continue
        now = since + turns * start
        sine, cosine = np.sin(now), np.cos(now)
        wave = (open_ * sine) @ cosines + (open_ * cosine) @ sines
        pinged = (pinging * sine) @ cosines + (pinging * cosine) @ sines
        shape = ping * fade ** np.arange(BLOCK) if ping else np.zeros(BLOCK)
        while index < len(moves) and moves[index][0] < start + BLOCK:
            at, what, number, much, over = moves[index]
            index += 1
            # What begins at the end of a block is done when the next one begins.
            here = min(at - start, BLOCK - over)
            if what == "strike":
                ping, fade = 1.0, 10 ** (-3 / (much * rate))
                shape[here:] = fade ** np.arange(BLOCK - here)
                continue
            some = sine[number] * cosines[number, here:] + cosine[number] * sines[number, here:]
            some *= much * np.minimum(1, np.arange(1, BLOCK - here + 1) / over)
            if what == "ping":
                pinging[number] += much
                pinged[here:] += some
            else:
                open_[number] += much
                wave[here:] += some
        out[start : start + BLOCK] = wave + pinged * shape
        ping = float(shape[-1] * fade) if shape[-1] > 1e-5 else 0.0
    return np.stack([out[:size]] * 2, 1)


def _moves(song: mido.MidiFile, rate: int) -> Iterator[tuple[int, str, int, float, int]]:
    """What the hands do to the wheels, in order: at which sample, whether it is a contact, one of
    the percussion, or the blow that charges it, on which wheel, how much, and for how long."""
    import numpy as np

    controls = dict.fromkeys(range(128), 0) | dict.fromkeys(range(BARS, BARS + 3), 127)
    bars = [_notch(controls[BARS + bar]) for bar in range(9)]
    down = dict[int, list[int]]()  # the keys that are, and the wheel of each of their contacts
    found = list[tuple[int, str, int, float, int]]()
    now = 0.0
    for message in song:
        now += message.time
        at = round(now * rate)
        if message.type == "control_change":
            controls[message.control] = message.value
            bar = message.control - BARS
            if 0 <= bar < 9:
                much = _notch(message.value)
                for wheels in down.values():
                    found.append((at, "open", wheels[bar], much - bars[bar], SLIDES))
                bars[bar] = much
            continue
        if message.type not in ("note_on", "note_off") or message.note not in KEYS:
            continue
        key, pressed = message.note, message.type == "note_on" and message.velocity > 0
        if pressed == (key in down):
            continue
        # No key is worn as another, and each closes its nine contacts in an order of its own.
        order = np.random.default_rng(zlib.crc32(bytes([key, pressed]))).permutation(9)
        late = (order * CLICK / 8 * rate).round().astype(int)
        if pressed:
            if not down:
                found.append((at, "strike", 0, FADES[controls[SLOW] > 63], CLOSES))
            down[key] = [taken(key, partial) - 1 for partial in PARTIALS]
        sign, wheels = 1 if pressed else -1, down[key]
        for bar in range(9):
            found.append((at + int(late[bar]), "open", wheels[bar], sign * bars[bar], CLOSES))
        for control, partial in PINGS.values():
            much = sign * PING * ALOUD * controls[control] / 127
            found.append((at, "ping", taken(key, partial) - 1, much, CLOSES))
        if not pressed:
            del down[key]
    yield from sorted((move for move in found if move[3]), key=lambda move: move[0])


def _notch(value: float) -> float:
    return ALOUD * 10 ** (-STEP * (8 - value * 8 / 127) / 20) if value else 0.0
