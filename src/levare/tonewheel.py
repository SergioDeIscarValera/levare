"""The electric organ: 91 toothed wheels on one motor, and nine drawbars that say how much of each
harmonic a key takes from them. There is nothing to record in it, so it is written: an SFZ of sines
with the gears of the real one, that is not quite in tune, whose drawbars move while it plays. The
speaker that turns is `fx.leslie`, and the vibrato that is inside of the organ `fx.scanner`."""

from collections.abc import Sequence
from functools import cache
from math import log2
from pathlib import Path
from typing import TYPE_CHECKING

import mido

from levare.errors import LevareError
from levare.score import Track

if TYPE_CHECKING:
    from levare.engine import Sfz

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
SLOW, READY = 32, 33  # it takes longer to go, and it is there for the next key
FADES = 1.5, 4.5  # what the sampler calls a second and four until it is 60 dB down
CHARGED = 0.03  # seconds that the keys of a chord may take to come down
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


def _sine(key: int, partial: int) -> str:
    cents = 1200 * log2(wheel(taken(key, partial)) / 440) + 6900 - 100 * key
    note = round(cents / 100)
    return f"<region> sample=*sine key={key} transpose={note} tune={cents - 100 * note:.1f}"


@cache
def written() -> str:
    """The instrument. What clicks as a key goes down are nine contacts that close within a few
    milliseconds, each at any point of its wave."""
    notches = (10 ** (-STEP * (8 - at * 8 / 127) / 20) if at else 0 for at in range(128))
    out = [
        "// Written by Levare.\n<control>\n",
        *(f"set_cc{BARS + i}={127 * (i < 3)} label_cc{BARS + i}=Drawbar {i + 1}\n"
          for i in range(9)),
        *(f"label_cc{control}=Percussion {name}\n" for name, (control, _) in PINGS.items()),
        f"label_cc{SLOW}=Percussion slow\nset_cc{READY}=127 label_cc{READY}=Percussion ready\n",
        "<curve> curve_index=20\n", *(f"v{at:03}={much:.5f}\n" for at, much in enumerate(notches)),
        "<global> amp_veltrack=0 oscillator_phase=-1 volume=-20\n",
        "<group> ampeg_attack=0.0006 ampeg_release=0.008 delay_random=0.004\n",
    ]  # fmt: skip
    for key in KEYS:
        for control, partial in enumerate(PARTIALS, BARS):
            out.append(
                f"{_sine(key, partial)} amplitude_oncc{control}=100 amplitude_curvecc{control}=20\n"
            )
    out.append(
        f"<group> locc{READY}=64 ampeg_attack=0.0006 ampeg_sustain=0 ampeg_release=0.008"
        f" ampeg_decay={FADES[0]} ampeg_decay_oncc{SLOW}={FADES[1]}\n"
    )
    for key in KEYS:
        for control, partial in PINGS.values():
            out.append(f"{_sine(key, partial)} amplitude_oncc{control}=200\n")
    return "".join(out)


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


def struck(events: Sequence[tuple[float, mido.Message]]) -> list[tuple[float, mido.Message]]:
    """The percussion sounds once: with the first key after all of them were up, and with those that
    come down with it. A line that is tied has it in its first note and in no other."""
    out, down, since = [], set[int](), None

    def ready(value: int) -> mido.Message:
        return mido.Message("control_change", control=READY, value=value)

    for at, message in events:
        if since is not None and at > since + CHARGED:
            out.append((since + CHARGED, ready(0)))
            since = None
        if message.type == "note_on" and message.velocity:
            if not down:
                out.append((at, ready(127)))
                since = at
            down.add(message.note)
        elif message.type in ("note_on", "note_off"):
            down.discard(message.note)
        out.append((at, message))
    return out
