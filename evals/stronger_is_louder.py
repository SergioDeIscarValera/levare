"""How far each note is from the loudness that its strength asks for, in the samplers and the kits
that the skill names: as it was recorded, and as it is played. No note may be mute. Half a minute.

uv run python evals/stronger_is_louder.py
"""

import re
import sys
from pathlib import Path

import numpy as np

from levare.drums import ALL
from levare.engine import RATE, Sfz, facts, render
from levare.loudness import loudness
from levare.score import Song
from levare.touch import LAW

DOC = Path(__file__).parents[1] / "plugin" / "skills" / "levare" / "references" / "sounds.md"
PIECES = ("kick", "snare", "sidestick", "tom_low")  # what does not ring into the next stroke
NOTES, EACH = 48, 2
FAR = 3.0  # dB, as the root of the mean square


def named() -> list[Sfz]:
    """The table of the document, and what it names by a word."""
    out = {}
    for name, more in re.findall(r'`Sfz\("([^"]+)"(.*?)\)`', DOC.read_text()):
        controls = tuple((int(a), int(b)) for a, b in re.findall(r"\((\d+), (\d+)\)", more))
        if "tuned" not in more:
            out[name, controls] = Sfz(name, controls=controls)
    return [*out.values(), Sfz("ViolinEnsSusVib"), Sfz("CelloEnsSusVib"), Sfz("FHornSus")]


def off(kind: Sfz, keys: list[int], raw: bool) -> tuple[float, int]:
    """dB off the law, and how many notes are mute."""
    some = np.random.default_rng(5)
    strong, struck = some.integers(30, 128, NOTES), some.choice(keys, NOTES)
    song = Song("law", 60)
    track = song.track("one", kind)
    for i, (key, strength) in enumerate(zip(struck.tolist(), strong.tolist(), strict=True)):
        track.note(i * EACH, key, 1, strength)
    audio = render(song, lambda _: None, raw=raw)["one"]
    audio /= np.abs(audio).max()
    loud = np.array([
        loudness(audio[:, i * EACH * RATE :][:, : round(1.4 * RATE)]) for i in range(NOTES)
    ])  # fmt: skip
    there = np.isfinite(loud)  # not 70 dB under the loudest
    far = np.where(there, loud, 0) - LAW * np.log10(strong / 127)
    for key in keys:
        far[there & (struck == key)] -= np.median(far[there & (struck == key)])
    return float(np.sqrt((far[there] ** 2).mean())), int((~there).sum())


def main() -> int:
    failed = 0
    parts = [(kind, facts(kind)["keys"], facts(kind)["octave"]) for kind in named()]
    parts += [
        (kit, [keys[name] for name in PIECES if name in keys], 0) for kit, keys in ALL.values()
    ]
    for kind, keys, octave in parts:
        before, _ = off(kind, keys, True)
        now, mute = off(kind, [key - octave for key in keys], False)
        bad = now > FAR or mute > 0
        failed += bad
        said = f"{now:.1f} dB off the law, {before:.1f} as it was recorded"
        said += f", {mute} mute" if mute else ""
        print(f"[{'FAIL' if bad else 'ok':4}] {kind.name}{kind.controls or ''}: {said}")
    return bool(failed)


if __name__ == "__main__":
    sys.exit(main())
