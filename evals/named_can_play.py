"""Every instrument the skill names exists, sounds and is in tune, and the ear takes it for what it
is. Slow the first time only.

uv run python evals/named_can_play.py
"""

import re
import sys
from pathlib import Path

from levare import cast
from levare.audition import chordal, taken_for
from levare.drums import KITS
from levare.engine import Instrument, RenderError, Sfz, Surge, facts

DOC = Path(__file__).parents[1] / "plugin" / "skills" / "levare" / "references" / "sounds.md"
# What they have to be taken for, at the first try or the second.
WHO = {
    "piano": ("salamander",),
    "electric piano": ("jRhodes3d-st.sfz",),
    "guitar": ("EGuitarFSBS-clean bridge 20260807", "emily_clean", "Shinyguitar/Programs/main.sfz",
               "07-black_twang", "EGuitarFSBS-dist1", "SpanishClassicalGuitar"),
    "sax": ("Tenor Saxophone - Vibrato", "Tenor Saxophone - Non-Vibrato"),
    "mallets": ("Vibraphone - Soft Mallets", "Struck Idiophones/Marimba.sfz"),
}  # fmt: skip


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
            tuned = tuned and not chordal(instrument)
            bad = tuned and good < max(1, len(clear) - 1)
            said = f"{good}/{len(clear)} keys in tune" if tuned else "sounds"
            who = next((who for who, names in WHO.items() if instrument.name in names), "")
            if who and cast.ready():
                chances = taken_for(instrument, known["keys"])
                bad = bad or who not in list(chances)[:2]
                said += f", {who} to the ear: {chances[who]:.0%}"
        except RenderError as error:
            bad, said = True, str(error).splitlines()[0]
        failed += bad
        print(f"[{'FAIL' if bad else 'ok':4}] {instrument.name}: {said}")
    return bool(failed)


if __name__ == "__main__":
    sys.exit(main())
