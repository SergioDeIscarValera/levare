"""Plays Surge XT takes from a JSON list on stdin: python -m levare.surge PLUGIN RATE"""

import io
import json
import sys
from pathlib import Path
from typing import Any

import mido
import soundfile

JUCE = ".ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+"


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


def play(plugin: Any, job: dict[str, Any], rate: int) -> None:
    plugin.raw_state = state(Path(job["patch"]).read_bytes())
    for name, value in job["set"]:
        if name not in plugin.parameters:
            near = [p for p in plugin.parameters if name.split("_")[-1] in p][:12]
            raise SystemExit(f"Surge has no parameter {name}; near it: {near}")
        plugin.parameters[name].raw_value = value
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
    import pedalboard

    surge = pedalboard.load_plugin(sys.argv[1])
    for each in json.load(sys.stdin):
        play(surge, each, int(sys.argv[2]))
