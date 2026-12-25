"""Draws the banner of the README around the real waveform of a piece.

uv run python tools/hero.py out/thirty-minutes-away/thirty-minutes-away.wav > docs/readme/hero.svg
"""

import sys

import numpy as np
import soundfile

WIDE, HIGH, BARS, LEFT, FLOOR = 1200, 440, 220, 60, 352
GOLD, RED, PAPER, INK = "#f2c230", "#c8102e", "#f4efe4", "#111111"
# The beat of a conductor in four: down, in, out, and up. The last stroke is the levare.
BEATS = "M 965 62 C 962 130 960 190 962 236 C 958 206 905 190 868 214"
BEATS += " C 910 236 1010 236 1062 206"
LEVARE = "M 1062 206 C 1040 236 985 232 978 180 C 972 134 968 98 965 62"


def main() -> None:
    audio, _ = soundfile.read(sys.argv[1], always_2d=True)
    parts = np.array_split(audio.mean(1), BARS)
    heights = np.array([np.sqrt(np.mean(part**2)) for part in parts])
    heights = 4 + 62 * (heights / heights.max()) ** 0.8
    step = (WIDE - 2 * LEFT) / BARS
    bars = "".join(
        f"M{LEFT + i * step + step / 2:.1f} {FLOOR - h:.1f}v{2 * h:.1f}"
        for i, h in enumerate(heights)
    )
    print(
        f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDE} {HIGH}" role="img">
<title>Levare: the gesture of a conductor before the first note, over a real waveform</title>
<style>
text {{ font-family: Georgia, "Times New Roman", serif; fill: {PAPER}; }}
.bars {{ stroke-width: {step * 0.55:.1f}; stroke-linecap: round; }}
.played {{ clip-path: inset(0 100% 0 0); animation: play 24s linear infinite; }}
.tip {{ offset-path: path("{BEATS} {LEVARE.replace("M 1062 206 ", "")}"); offset-rotate: 0deg;
  animation: beat 3s cubic-bezier(.45,0,.55,1) infinite; }}
@keyframes play {{ to {{ clip-path: inset(0 0 0 0); }} }}
@keyframes beat {{ from {{ offset-distance: 0%; }} to {{ offset-distance: 100%; }} }}
@media (prefers-reduced-motion: reduce) {{
  .tip {{ animation: none; offset-distance: 100%; }}
  .played {{ animation: none; clip-path: inset(0 45% 0 0); }}
}}
</style>
<rect width="{WIDE}" height="{HIGH}" rx="18" fill="{INK}"/>
<text x="{LEFT}" y="150" font-size="112" font-weight="bold">Levare</text>
<text x="{LEFT + 4}" y="198" font-size="25" fill-opacity=".78">Music written in Python, played by real</text>
<text x="{LEFT + 4}" y="230" font-size="25" fill-opacity=".78">instruments, mixed, mastered and measured.</text>
<g fill="none" stroke-linecap="round">
<path d="{BEATS}" stroke="{PAPER}" stroke-opacity=".32" stroke-width="3"/>
<path d="{LEVARE}" stroke="{RED}" stroke-width="5"/>
<path class="bars" d="{bars}" stroke="{PAPER}" stroke-opacity=".22"/>
<path class="bars played" d="{bars}" stroke="{GOLD}"/>
</g>
<circle class="tip" r="9" fill="{GOLD}"/>
</svg>"""
    )


if __name__ == "__main__":
    main()
