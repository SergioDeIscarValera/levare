"""Plays Surge XT, one take or several, asked for in JSON on stdin:

python -m levare.surge PLUGIN RATE
"""

import io
import json
import os
import sys
from collections import deque
from collections.abc import Iterable
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any

import mido
import numpy as np
import soundfile

JUCE = ".ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+"
SPAN = 1 << 17  # samples that are played at once
BLOCK, FINE = 8192, 64  # those of the host in a turn. Of a wheel it only hears the last in each.
DEFAULTS = '<?xml version="1.0" encoding="UTF-8"?>\n<defaults version="1"></defaults>\n'


def juce64(data: bytes) -> str:
    """The base 64 a JUCE host keeps a plugin state in: its own alphabet, low bits first."""
    out = []
    for index in range((len(data) * 8 + 5) // 6):
        bit = index * 6
        pair = int.from_bytes(data[bit // 8 : bit // 8 + 2], "little")
        out.append(JUCE[pair >> bit % 8 & 63])
    return f"{len(data)}." + "".join(out)


def state(patch: bytes) -> bytes:
    """What the plugin would have saved with this patch loaded."""
    if patch[60:64] != b"sub3":
        raise SystemExit("not a Surge patch")
    body = (
        '<?xml version="1.0" encoding="UTF-8"?> <VST3PluginState><IComponent>'
        f"{juce64(patch[60:])}</IComponent></VST3PluginState>"
    ).encode()
    return b"VC2!" + len(body).to_bytes(4, "little") + body + b"\0"


def private_home(folder: Path) -> Path:
    """A home for Surge alone. In that of a person it leaves a folder among the documents, and reads
    its three thousand patches before the first note; a patch brings all that it needs by itself.
    """
    defaults = folder / "Documents" / "Surge XT" / "SurgeXTUserDefaults.xml"
    if not defaults.exists():
        defaults.parent.mkdir(parents=True, exist_ok=True)
        # Without its settings it asks the disk for them half a million times.
        defaults.write_text(DEFAULTS)
    return folder


def load(plugin: str) -> Any:
    import pedalboard

    # It would write down what each parameter says at each of its thousand steps: three seconds.
    pedalboard.ExternalPlugin._get_parameters = lambda self: {}
    return pedalboard.VST3Plugin(plugin)


def near(name: str, known: Iterable[str]) -> str:
    """The names that say the most of what was asked for, of those of the first half."""
    asked = set(name.split("_"))
    some = [other for other in known if other[:2] != "b_" and other]
    some.sort(key=lambda other: (
        -len(asked & set(other.split("_"))), -SequenceMatcher(None, name, other).ratio()
    ))  # fmt: skip
    return f"Near it: {', '.join(some[:8])}"


def turn(plugin: Any, wanted: list[tuple[str, float]]) -> None:
    from pedalboard._pedalboard import to_python_parameter_name

    known = {to_python_parameter_name(p): p for p in plugin._parameters}
    for name, value in wanted:
        if name not in known:
            raise SystemExit(f"Surge has no parameter {name}. {near(name, known)}")
        known[name].raw_value = value


def play(plugin: Any, job: dict[str, Any], rate: int) -> None:
    plugin.raw_state = state(Path(job["patch"]).read_bytes())
    events, now = deque[tuple[int, Any]](), 0.0
    for message in mido.MidiFile(file=io.BytesIO(bytes.fromhex(job["midi"]))):
        now += message.time
        if not message.is_meta:
            events.append((sample(now, rate), message))
    # The patch lands while the plugin runs, so a short silent pass comes first. It brings its own
    # settings: what is asked for on top goes after them, and lands in a pass too.
    plugin([], duration=0.2, sample_rate=rate)
    if job["set"]:
        turn(plugin, job["set"])
        plugin([], duration=0.05, sample_rate=rate)
    moves = any(message.type in ("pitchwheel", "control_change") for _, message in events)
    size, block = sample(job["length"], rate), FINE if moves else BLOCK
    with soundfile.SoundFile(job["out"], "w", rate, 2, "FLOAT") as out:
        for start in range(0, size, SPAN):
            stop, near = min(start + SPAN, size), []
            while events and events[0][0] < stop:
                at, message = events.popleft()
                near.append(message.copy(time=(at - start + 0.5) / rate))
            # From the middle of a sample to that of another, so that no rounding moves it.
            long = (stop - start + 0.5) / rate
            played = plugin(near, long, rate, buffer_size=block, reset=not start)
            out.write(played.T)


def sample(seconds: float, rate: int) -> int:
    """Where the host puts a moment: it counts in single precision, and so a score that was played
    whole sounds the same in pieces."""
    return int(np.float32(seconds) * np.float32(rate))


if __name__ == "__main__":
    asked = json.load(sys.stdin)
    home = str(private_home(Path(asked["home"])))
    os.environ |= {"HOME": home, "CFFIXED_USER_HOME": home}  # the second is how a Mac asks
    synth = load(sys.argv[1])
    for each in asked.get("jobs", [asked]):
        play(synth, each, int(sys.argv[2]))
