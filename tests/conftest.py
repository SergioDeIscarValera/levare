"""What more than one test needs."""

import stat
import sys
from pathlib import Path

import pytest

from levare import apart, cast, engine, habits, session
from levare.engine import RATE

# A test hears the same with the networks and without them.
apart.FILE = cast.FILE = Path("not here")


@pytest.fixture(scope="session", autouse=True)
def takes(tmp_path_factory: pytest.TempPathFactory) -> None:
    """What is kept in a test is not kept with the takes of whoever runs it."""
    engine.CACHE = tmp_path_factory.mktemp("takes")
    habits.KEPT = tmp_path_factory.mktemp("habits") / "pieces.jsonl"


PLAYER = """#!{python}
import sys, mido, numpy as np, soundfile
said = dict(zip(sys.argv[1::2], sys.argv[2::2]))
rate, now, on, out = {rate}, 0.0, {{}}, np.zeros((2, {rate} * 90))
for message in mido.MidiFile(said["--midi"]):
    now += message.time
    if message.type == "note_on":
        on[message.note] = now, message.velocity
    elif message.type == "note_off" and message.note in on:
        start, velocity = on.pop(message.note)
        t = np.arange(round((now - start) * rate)) / rate
        hz = 440 * 2 ** ((message.note - 69) / 12)
        fade = np.minimum(1, (t[-1] - t) / 0.05)
        at = round(start * rate)
        out[:, at : at + len(t)] += (velocity / 127) ** 2 / 3 * np.sin(2 * np.pi * hz * t) * fade
soundfile.write(said["--wav"], out.T * {gain}, rate, subtype="FLOAT")
"""


@pytest.fixture
def studio(tmp_path, monkeypatch):
    """A studio of one instrument, which is in tune, and of a player that can be made mute."""
    sounds = tmp_path / "sounds"
    (sounds / "salamander").mkdir(parents=True)
    (sounds / "salamander" / "sine.sfz").write_text("<region> sample=a.wav lokey=36 hikey=84\n")
    (sounds / "salamander" / "a.wav").touch()
    for module, name, value in (
        (engine, "ROOT", tmp_path),
        (engine, "SOUNDS", sounds),
        (engine, "CACHE", tmp_path / "takes"),
        (engine, "CATALOGUE", tmp_path / "catalogue.json"),
        (engine, "SFIZZ", tmp_path / "player"),
        (engine, "lacking", list),
        (session, "HOME", sounds),
    ):
        monkeypatch.setattr(module, name, value)

    def player(gain=1):
        path = tmp_path / "player"
        path.write_text(PLAYER.format(python=sys.executable, rate=RATE, gain=gain))
        path.chmod(path.stat().st_mode | stat.S_IXUSR)

    player()
    return player
