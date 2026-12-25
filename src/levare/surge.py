"""Plays Surge XT, one take or several, asked for in JSON on stdin:

python -m levare.surge PLUGIN RATE
"""

import io
import json
import os
import sys
from pathlib import Path
from typing import Any

import mido
import soundfile

JUCE = ".ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+"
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


def turn(plugin: Any, wanted: list[tuple[str, float]]) -> None:
    from pedalboard._pedalboard import to_python_parameter_name

    known = {to_python_parameter_name(p): p for p in plugin._parameters}
    for name, value in wanted:
        if name not in known:
            near = [p for p in known if p and name.split("_")[-1] in p][:12]
            raise SystemExit(f"Surge has no parameter {name}; near it: {near}")
        known[name].raw_value = value


def play(plugin: Any, job: dict[str, Any], rate: int) -> None:
    plugin.raw_state = state(Path(job["patch"]).read_bytes())
    if job["set"]:
        turn(plugin, job["set"])
    messages, now = [], 0.0
    for message in mido.MidiFile(file=io.BytesIO(bytes.fromhex(job["midi"]))):
        now += message.time
        if not message.is_meta:
            messages.append(message.copy(time=now))
    # The patch lands while the plugin runs, so a short silent pass comes first.
    plugin([], duration=0.2, sample_rate=rate)
    audio = plugin(messages, duration=job["length"], sample_rate=rate)
    soundfile.write(job["out"], audio.T, rate, subtype="FLOAT")


if __name__ == "__main__":
    asked = json.load(sys.stdin)
    os.environ["HOME"] = str(private_home(Path(asked["home"])))
    synth = load(sys.argv[1])
    for each in asked.get("jobs", [asked]):
        play(synth, each, int(sys.argv[2]))
