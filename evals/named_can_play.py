"""Every instrument the skill names exists, sounds and is in tune. Slow the first time only.

uv run python evals/named_can_play.py
"""

import re
import sys
from pathlib import Path

from levare.drums import KITS
from levare.engine import Instrument, RenderError, Sfz, Surge, facts

DOC = Path(__file__).parents[1] / "plugin" / "skills" / "levare" / "references" / "sounds.md"


def main() -> int:
    text = DOC.read_text()
    named: list[Instrument] = [
        Sfz(n, tuned=not loose)
        for n, loose in re.findall(r'Sfz\("([^".]+(?:\.sfz)?)"(, tuned=False)?', text)
    ]
    named += [Surge(n) for n in re.findall(r'Surge\("([^".]+)"', text)]
    named += [sound for sound, _ in KITS.values()]
    failed = 0
    for instrument in named:
        try:
            known = facts(instrument)
            clear = [c for c in known["cents"] if c is not None]
            good = sum(abs((c + 600) % 1200 - 600) <= 30 for c in clear)
            tuned = getattr(instrument, "tuned", True) and isinstance(instrument, Sfz)
            bad = tuned and good < max(1, len(clear) - 1)
            said = f"{good}/{len(clear)} keys in tune" if tuned else "sounds"
        except RenderError as error:
            bad, said = True, str(error).splitlines()[0]
        failed += bad
        print(f"[{'FAIL' if bad else 'ok':4}] {instrument.name}: {said}")
    return bool(failed)


if __name__ == "__main__":
    sys.exit(main())
