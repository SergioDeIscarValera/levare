"""Draws the pictures of the README from a finished piece, so that what they show was played.

levare run plugin/skills/levare/examples/thirty_minutes_away.py
uv run --with fonttools --with brotli python tools/art/draw.py out/thirty-minutes-away

GitHub takes the picture of a link as a PNG only: photograph social-preview.svg, which is left in
the folder of the piece, with a browser at 1280 by 640.
"""

import base64
import importlib.util
import io
import re
import sys
from html import escape, unescape
from pathlib import Path
from types import ModuleType

import numpy as np
import soundfile
from fontTools import subset  # type: ignore[import-untyped]
from fontTools.ttLib import TTFont  # type: ignore[import-untyped]

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs" / "readme"
PIECE = ROOT / "plugin" / "skills" / "levare" / "examples" / "thirty_minutes_away.py"
INK, CARD, EDGE, FAINT = "#0c0b09", "#151411", "#2b2924", "#6f6a60"
GOLD, RED, CREAM, DIM = "#f1c32d", "#c2152f", "#efe7d6", "#a49e91"
MINUS = "\N{MINUS SIGN}"
FACES = {"Slab": "slab", "Sans": "sans", "Mono": "mono"}
STYLE = f"""text{{font-variant-ligatures:none}}
.slab{{font-family:Slab,Georgia,serif}}
.sans{{font:500 19px Sans,system-ui,sans-serif;fill:{DIM}}}
.mono{{font:500 14px Mono,ui-monospace,monospace;fill:{DIM}}}
.box{{transform-box:fill-box;transform-origin:center}}"""
STILL = "@media (prefers-reduced-motion:reduce){*{animation:none!important}}"
GRAIN = (
    '<defs><filter id="grain"><feTurbulence type="fractalNoise" baseFrequency=".9" '
    'numOctaves="2" seed="7"/><feColorMatrix values="0 0 0 0 1 0 0 0 0 1 0 0 0 0 1 0 0 0 .5 0"/>'
    "</filter></defs>"
)


def metronome(x: float, y: float, scale: float) -> str:
    """The mark, on a grid of 32: the eyes of the wolf in the window, his bow tie under it."""
    return f"""<g transform="translate({x} {y}) scale({scale})"><g id="mark" class="box">
<path fill="{GOLD}" d="M12.4 3h7.2a1.6 1.6 0 0 1 1.56 1.24L26.9 28.6A2 2 0 0 1 24.95 31H7.05A2 2 \
0 0 1 5.1 28.6L10.84 4.24A1.6 1.6 0 0 1 12.4 3z"/>
<path fill="{INK}" d="M12.7 5.4h6.6L22.9 20.4H9.1zM9.2 28.4h13.6v.9H9.2z"/>
<g id="arm"><path stroke="{INK}" stroke-width="2.2" stroke-linecap="round" d="M16 20.4V1.6"/>
<path stroke="{CREAM}" stroke-width="1.1" stroke-linecap="round" d="M16 20.4V1.6"/>
<path fill="{CREAM}" stroke="{INK}" stroke-width=".55" d="M14 5h4l-.7 3.6h-2.6z"/></g>
<path fill="{GOLD}" d="M9.1 20.4h13.8l.5 2.2H8.6z"/>
<path id="eyes" fill="{RED}" d="M10.8 13.4 15.2 15.4l-.9 1.4-3.2-1.3zM21.2 13.4 16.8 15.4l.9 1.4 \
3.2-1.3z"/>
<path fill="{RED}" d="M10.2 22.5 15 23.9v1.5l-4.8 1.4zM21.8 22.5 17 23.9v1.5l4.8 1.4z"/>
<rect x="14.7" y="23.5" width="2.6" height="2.3" rx=".5" fill="{RED}"/></g></g>"""


def title(x: float, y: float, text: str, size: int, shadow: int) -> str:
    said = f'class="slab" font-size="{size}"'
    return (
        f'<text {said} x="{x + shadow}" y="{y + shadow}" fill="{RED}">{text}</text>'
        f'<text {said} x="{x}" y="{y}" fill="{GOLD}">{text}</text>'
    )


def text(x: float, y: float, said: str, cls: str = "mono", **more: str) -> str:
    extra = "".join(f' {k.replace("_", "-")}="{v}"' for k, v in more.items())
    return f'<text class="{cls}" x="{x:g}" y="{y:g}"{extra}>{escape(said)}</text>'


def card(
    wide: int,
    high: int,
    name: str,
    told: str,
    css: str,
    body: str,
    grain: bool = False,
    rx: int = 24,
) -> str:
    noise = f'<rect width="{wide}" height="{high}" filter="url(#grain)" opacity=".07"/>'
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {wide} {high}" width="{wide}" \
height="{high}" role="img" aria-labelledby="t d">
<title id="t">{escape(name)}</title><desc id="d">{escape(told)}</desc>
<style>/*fonts*/
{STYLE}
{css}
{STILL}</style>
{GRAIN if grain else ""}
<rect width="{wide}" height="{high}" rx="{rx}" fill="{INK}"/>
{body}
{noise if grain else ""}
<rect x="1" y="1" width="{wide - 2}" height="{high - 2}" rx="{rx}" fill="none" stroke="{EDGE}" \
stroke-width="2"/>
</svg>
"""


def inlined(svg: str) -> str:
    """GitHub serves an SVG as an image, which loads nothing: the fonts go in, cut to size."""
    drawn = "".join(re.findall(r"<text\b[^>]*>(.*?)</text>", svg, flags=re.DOTALL))
    letters = unescape(re.sub(r"<[^>]+>", "", drawn)) + " "
    rules = []
    for family, name in FACES.items():
        font = TTFont(Path(__file__).parent / "fonts" / f"{name}.woff2", recalcTimestamp=False)
        cut = subset.Subsetter(subset.Options(hinting=False, layout_features=["kern"]))
        cut.populate(text=letters)
        cut.subset(font)
        font.flavor = "woff2"
        data = io.BytesIO()
        font.save(data)
        code = base64.b64encode(data.getvalue()).decode()
        rules.append(
            f"@font-face{{font-family:{family};font-weight:100 900;"
            f"src:url(data:font/woff2;base64,{code}) format('woff2')}}"
        )
    return svg.replace("/*fonts*/", "\n".join(rules))


def bars(audio: np.ndarray, count: int, x: float, y: float, wide: float, high: float) -> str:
    """The level of a sound as `count` strokes around a line."""
    parts = np.array_split(audio, count)
    level = np.array([np.sqrt(np.mean(part**2)) for part in parts])
    level = (level / (level.max() + 1e-12)) ** 0.7
    step = wide / count
    return "".join(
        f"M{x + (i + 0.5) * step:.1f} {y - h:.1f}v{2 * h:.1f}"
        for i, h in enumerate(high * level)
        if h > 0.6
    )


def hero(audio: np.ndarray, bar: float) -> str:
    said = "levare run song.py"
    typed, steps = (len(said) + 2) * 20.4, len(said) + 2
    css = f"""#mark{{animation:arrive .6s cubic-bezier(.2,.8,.2,1) both}}
#arm{{transform-origin:16px 22px;transform:rotate(20deg);animation:swing {2 * bar:.3f}s \
cubic-bezier(.45,0,.55,1) infinite}}
#eyes{{animation:glint 9s 2.9s infinite}}
#kicker{{font-size:21px;letter-spacing:7px;animation:rise .5s .25s ease-out both}}
#title{{animation:slam .32s .35s cubic-bezier(.3,1.6,.5,1) both}}
#rule{{transform-box:fill-box;transform-origin:left;animation:grow .5s .8s ease-out both}}
#line{{font-size:34px;fill:{CREAM}}}
#cover{{transform:translateX({typed:.0f}px);animation:type 1.3s 1s steps({steps},end) both}}
#cursor{{transform:translateX({typed:.0f}px);animation:type 1.3s 1s steps({steps},end) both,\
blink 1s 2.3s steps(1) infinite}}
#sub{{font-size:26px;animation:rise .6s 2.5s ease-out both}}
#played{{animation:play 24s -5s linear infinite}}
@keyframes arrive{{from{{opacity:0;transform:scale(.86)}}}}
@keyframes swing{{50%{{transform:rotate(-20deg)}}}}
@keyframes glint{{0%,8%{{fill:{RED}}}2%,5%{{fill:{GOLD}}}}}
@keyframes rise{{from{{opacity:0;transform:translateY(10px)}}}}
@keyframes slam{{from{{opacity:0;transform:scale(1.35)}}}}
@keyframes grow{{from{{transform:scaleX(0)}}}}
@keyframes type{{from{{transform:translateX(0)}}}}
@keyframes blink{{50%{{opacity:0}}}}
@keyframes play{{from{{clip-path:inset(0 100% 0 0)}}to{{clip-path:inset(0 0 0 0)}}}}"""
    wave = bars(audio, 200, 60, 452, 1160, 40)
    body = f"""{metronome(88, 78, 9)}
{text(420, 88, "MUSIC, WRITTEN IN CODE", id="kicker")}
<g id="title" class="box">{title(416, 214, "LEVARE", 132, 9)}</g>
<rect id="rule" x="418" y="244" width="110" height="6" fill="{RED}"/>
<text id="line" class="mono" x="416" y="308"><tspan fill="{RED}">$</tspan> {said}</text>
<rect id="cover" x="416" y="274" width="{typed + 40:.0f}" height="46" fill="{INK}"/>
<rect id="cursor" x="416" y="278" width="19" height="38" fill="{GOLD}"/>
{text(416, 364, "Played by real instruments, mixed, mastered and measured.", "sans", id="sub")}
<g fill="none" stroke-width="3.2" stroke-linecap="round"><path d="{wave}" stroke="{EDGE}"/>
<path id="played" d="{wave}" stroke="{GOLD}"/></g>"""
    told = (
        "A gold metronome with the eyes of a wolf and a red bow tie keeps the time. The command "
        "levare run song.py types itself out, over the waveform of a piece made with it."
    )
    name = "Levare: music written in code, played by real instruments, mixed, mastered, measured."
    return card(1280, 520, name, told, css, body, grain=True)


CAST = {
    "lead": ("lead guitar", "EGuitarFSBS"), "harmony": ("second guitar", "Black guitar"),
    "chop": ("rhythm guitar", "Emily guitar"), "baritone": ("baritone", "Emily guitar"),
    "bass": ("bass", "Black bass"), "upright": ("upright bass", "D. Smolken"),
    "organ": ("organ", "Surge XT"), "rhodes": ("Rhodes", "jRhodes3d"),
    "sax": ("tenor sax", "Weresax"), "trumpets": ("trumpets", "VSCO 2"),
    "trombones": ("trombones", "VSCO 2"), "strings": ("violins", "VSCO 2"),
    "shiver": ("tremolo", "VSCO 2"), "timpani": ("timpani", "VSCO 2"),
    "kick": ("kick", "MuldjordKit"), "snare": ("snare", "Virtuosity"),
    "toms": ("toms", "Virtuosity"), "hats": ("hats", "Virtuosity"),
    "cymbals": ("cymbals", "Virtuosity"),
}  # fmt: skip


def session(stems: dict[str, np.ndarray], piece: ModuleType, seconds: float) -> str:
    left, wide, top, row = 372, 776, 204, 34
    end = top + row * len(CAST)
    song = piece.song
    body: list[str] = []
    starts = [song.seconds(beat) for _, beat in song.sections] + [seconds]
    for i, (name, _) in enumerate(song.sections):
        x = left + wide * starts[i] / seconds
        body.append(f'<path d="M{x:.1f} {top - 14}V{end}" stroke="{EDGE}" stroke-width="2"/>')
        body.append(text(x + 5, top - 14, name, style="font-size:12px"))
    lanes = {GOLD: "", CREAM: ""}
    for i, (part, (name, player)) in enumerate(CAST.items()):
        y = top + (i + 0.5) * row
        body.append(
            f'<rect x="48" y="{y - row / 2 + 2:g}" width="1184" height="{row - 4}" rx="7" '
            f'fill="{CARD}"/>'
        )
        body.append(text(64, y + 6, name, style=f"fill:{GOLD};font-size:16px"))
        body.append(text(232, y + 5, player))
        level = f"{piece.desk.channels[part].level:g}".replace("-", MINUS)
        body.append(text(1216, y + 5, level, text_anchor="end"))
        colour = GOLD if i % 2 == 0 else CREAM
        lanes[colour] += bars(stems[part], 260, left, y, wide, row * 0.4)
    # The lines of the sections go over the lanes.
    body.sort(key=lambda piece_: piece_.startswith("<path"))
    waves = "".join(f'<path d="{d}" stroke="{colour}"/>' for colour, d in lanes.items())
    strokes = 'fill="none" stroke-width="1.9" stroke-linecap="round"'
    foot = f"2:01 · 19 PARTS · {MINUS}12.5 LUFS · {MINUS}1.5 dBTP · 11 S FROM NOTHING ON 16 THREADS"
    css = f"""#played{{animation:play 30s -9s linear infinite}}
#needle{{animation:needle 30s -9s linear infinite}}
@keyframes play{{from{{clip-path:inset(-20px 100% -20px 0)}}to{{clip-path:inset(-20px 0 -20px 0)}}}}
@keyframes needle{{to{{transform:translateX({wide}px)}}}}"""
    # An invisible box as wide as the lanes: the clip opens at the speed of the needle.
    whole = f'<path d="M{left} {top}h{wide}v{end - top}h-{wide}z" stroke="none"/>'
    drawn = f"""{title(48, 82, "THE SESSION", 46, 4)}
{text(48, 120, "Thirty Minutes Away, surf noir: each part as it was played and mixed.", "sans")}
{text(1216, 120, "LEVEL, LU", text_anchor="end", letter_spacing="1")}
{"".join(body)}
<g {strokes} opacity=".24">{waves}</g><g id="played" {strokes}>{whole}{waves}</g>
<path id="needle" d="M{left} {top - 8}V{end + 4}" stroke="{RED}" stroke-width="3"/>
{text(48, end + 44, foot, letter_spacing="1.5")}
<rect x="1172" y="{end + 36}" width="60" height="5" fill="{RED}"/>"""
    told = (
        "The nineteen parts of Thirty Minutes Away as lanes, from the lead guitar to the cymbals, "
        "each with the instrument that played it, its waveform and its level on the desk. "
        "2:01, -12.5 LUFS, -1.5 dBTP, 11 seconds from nothing on 16 threads."
    )
    return card(1280, end + 76, "The session", told, css, drawn)


def works() -> str:
    def box(x: int, y: int, wide: int, name: str, tag: str, detail: str, lit: bool = False) -> str:
        return (
            f'<rect x="{x}" y="{y}" width="{wide}" height="100" rx="12" fill="{CARD}" '
            f'stroke="{GOLD if lit else EDGE}" stroke-width="2"/>'
            + text(x + 20, y + 38, name, "mono name")
            + text(x + wide - 18, y + 37, tag, "mono tag", text_anchor="end")
            + text(x + 20, y + 74, detail, "sans detail")
        )

    flows = [
        ("M288 226H328", GOLD), ("M600 226H640", GOLD), ("M920 226H960", GOLD),
        ("M330 346V310Q330 296 344 296H420Q434 296 434 282V276", FAINT),
        ("M610 346V310Q610 296 624 296H720Q734 296 734 282V276", GOLD),
        ("M906 346V310Q906 296 892 296H832Q818 296 818 282V276", GOLD),
        ("M1124 276V346", GOLD), ("M1124 446V500", GOLD),
        ("M484 550H178Q164 550 164 536V276", RED),
    ]  # fmt: skip
    css = f""".name{{font-size:21px;font-weight:700;fill:{GOLD}}}
.tag{{font-size:13px;letter-spacing:1px}}
.detail{{font-size:16px;fill:{CREAM}}}
.flow{{fill:none;stroke-width:3;stroke-dasharray:2 9;stroke-linecap:round;\
animation:flow 1s linear infinite}}
@keyframes flow{{to{{stroke-dashoffset:-11}}}}"""
    lines = "".join(f'<path class="flow" stroke="{colour}" d="{d}"/>' for d, colour in flows)
    heard = "loudness, true peak, tone, phase, clicks, and clashes by bar"
    lead = "The agent decides. The code plays, counts and measures: the same score, the same piece."
    body = f"""{title(48, 82, "HOW IT WORKS", 46, 4)}
{text(48, 120, lead, "sans")}
{lines}
{box(48, 176, 240, "your agent", "SKILL", "taste, form, melody", True)}
{box(328, 176, 272, "score", "CODE", "notes, chords, sections")}
{box(640, 176, 280, "engine", "CACHED", "a take for each part")}
{box(960, 176, 272, "desk", "MIT", "sends, buses, master")}
{box(212, 346, 236, "grooves", "HUMAN", "1,150 performances")}
{box(484, 346, 252, "sfizz", "SAMPLES", "15 libraries, tuned")}
{box(772, 346, 252, "Surge XT", "SYNTH", "3,000 patches")}
{box(1048, 346, 184, "files", "", "WAV MP3 MIDI")}
{box(484, 500, 748, "ear", "", heard, True)}
{text(184, 580, "FINDINGS, AND A PICTURE", "mono tag")}
<rect x="1172" y="633" width="60" height="5" fill="{RED}"/>"""
    told = (
        "Your agent writes the score as code, with human drum performances if it wants them. "
        "The engine turns each part into a take: sfizz plays samples and Surge XT plays synths. "
        "The desk mixes and masters them into files. The ear measures the result and sends its "
        "findings and a picture back to the agent."
    )
    return card(1280, 664, "How it works", told, css, body)


def social() -> str:
    """What a link to the repository shows. No animation: it is photographed into a PNG."""
    chips, x = "", 500.0
    for said in ("CLAUDE CODE SKILL", "CLI", "OFFLINE", "MIT"):
        wide = len(said) * 13.4 + 36
        chips += (
            f'<rect x="{x:g}" y="478" width="{wide:.0f}" height="42" rx="21" fill="none" '
            f'stroke="{EDGE}" stroke-width="2"/>'
            + text(x + wide / 2, 505, said, "mono chip", text_anchor="middle")
        )
        x += wide + 14
    css = f""".chip{{font-size:19px;fill:{GOLD};letter-spacing:2px}}
#arm{{transform-origin:16px 22px;transform:rotate(20deg)}}"""
    body = f"""{metronome(76, 122, 12)}
{text(504, 118, "MUSIC, WRITTEN IN CODE", style="font-size:22px;letter-spacing:8px")}
{title(500, 268, "LEVARE", 150, 10)}
<rect x="502" y="300" width="120" height="7" fill="{RED}"/>
{text(500, 366, "Written by you or your agent, played by real", "sans", style="font-size:29px")}
{text(500, 406, "instruments, mixed, mastered and measured.", "sans", style="font-size:29px")}
{chips}
{text(86, 606, "github.com/SergioDeIscarValera/levare", style="font-size:20px")}"""
    return card(1280, 640, "Levare", "", css, body, grain=True, rx=0)


def main() -> None:
    folder = Path(sys.argv[1])
    spec = importlib.util.spec_from_file_location("piece", PIECE)
    assert spec
    assert spec.loader
    piece = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(piece)
    stems = {name: soundfile.read(folder / "stems" / f"{name}.flac")[0].mean(1) for name in CAST}
    audio, rate = soundfile.read(folder / f"{folder.name}.wav")
    bar = piece.song.seconds(piece.song.beats_per_bar)
    drawn = {
        "hero": hero(audio.mean(1), bar),
        "session": session(stems, piece, len(audio) / rate),
        "works": works(),
    }
    for name, svg in drawn.items():
        (OUT / f"{name}.svg").write_text(inlined(svg))
    (folder / "social-preview.svg").write_text(inlined(social()))


if __name__ == "__main__":
    main()
