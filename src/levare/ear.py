"""Listens with numbers and a picture: what can be wrong in a piece without anybody hearing it."""

from collections import defaultdict
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import scipy

from levare import atlas
from levare.aim import CENTRES, Aim, of_genre, off, slope, spread
from levare.balance import SIZE
from levare.dsp import ENDED, Audio, filtered, sounding
from levare.engine import RATE, Sfz, pitched
from levare.files import levels, taped
from levare.guitarist import unheld
from levare.loudness import (
    HELD,
    LOOK,
    energies,
    gated,
    leaves,
    left,
    lines,
    loudness,
    moved,
    moves,
    strikes,
    whistle,
    whistles,
)  # fmt: skip
from levare.score import NAMES, Song, Track, ranged
from levare.tape import flowing

FLAM = 0.035  # seconds: from here on two notes are not one
AT_ONCE = 0.05  # beats: a key struck again so soon is the same stroke, written twice
TWICE = 4  # strokes in a row of which nothing is written once: a line over itself
RUB = 0.7  # seconds that two notes a semitone apart may sound together before it is said
ALONE = 8.0  # times what the wave around it does: a jump of a part, where the mix has one
OF_EFFECTS = "in no part as it was played"
STRUCK = 2.0  # times louder in three thousandths: it is no click, but something that strikes
FAINT = 15.0  # LU under its section: a bar that somebody plays and nobody will hear
KEPT = (-16.0, -13.0)  # LUFS of seven that a person approved beside a published one
RANGE = 4.0  # LU: two pieces that breathe more or less the same differ by less
WIDER = 5.0  # dB: and two that are as wide, by less than this
ALIKE = 3.5  # dB by band, on the whole: of a hundred pairs of songs, four are nearer than this
# Hertz, where a listener hears body and air, and how many dB a piece may be from the one that it is
# made after. Of the six that a person approved so, one was farther, and most of the eight that
# they turned down. Two published ones of a style are farther half of the times: no fault by itself.
ENDS = {"lows": (45, 130), "highs": (6000, 12000)}
END = 4.5
FAR = 80  # recordings of a hundred: what is off its genre more than so many of them is far
STILL = 1.8  # dB: five of a hundred songs move less than this from one beat to the next
CARPET = 15  # of a hundred recordings of its genre: who moves less than that has no holes
# Of what a published piece moves, and of how far its strokes stand out. Of ten pieces that a
# person turned down beside one, eight have less of one or of the other, and of eight approved one.
NEARLY = 2 / 3
BURIED = 4.5  # dB that the strokes stand out: seven of 144 published pieces have less
HINT = ". Others of its style have no more: a hint"
CUT = 1.5  # seconds: a piece that leaves in less sounds cut, as three songs of ten do
SOON = 5.0  # seconds that a whole band needs, at least, when nobody left before the others
BAND = 5  # parts: among fewer, each one that leaves is heard, and it is no crowd that stops
STAY = 0.8  # of those that play at most: with so many in the last bars nobody has left
SHORT = 20.0  # seconds: under this it is a jingle or a cue, and may stop as it likes
LEANS = 2.0  # dB of one side over the other: of seven records, the one that leans most has 1.2
ANSWERS = 5  # of the digit `touch`, from 0 to 9: half of the instruments change more than this
SHRILL = 0.4  # of what is heard, in one high line: eight of a hundred published pieces have more
THIN = -20.0  # dB under the centre: sides that nobody misses
WIDTHS = {
    "body": (CENTRES >= 150) & (CENTRES < 1000),
    "presence": (CENTRES >= 1000) & (CENTRES < 5000),
    "air": CENTRES >= 5000,
}


@dataclass
class Finding:
    level: str  # fail, warn or ok
    check: str
    said: str


def short_term(audio: Audio) -> tuple[Audio, Audio]:
    """The loudness of the three seconds around each half second."""
    steps = energies(audio)
    starts = np.arange(0, max(1, len(steps) - 30), 5)
    return starts / 10 + 1.5, np.array([gated(steps[start : start + 30]) for start in starts])


def _sides(audio: Audio) -> tuple[float, float, float, float]:
    """How alike both speakers are, what is lost when they are one, in dB, how far the sides are
    over the centre in the bass, and how far the left is over the right."""
    low = filtered(scipy.signal.butter(4, 110, "low", fs=RATE, output="sos"), audio)
    sums, both, deep = np.zeros(2), np.zeros((2, 2)), np.zeros((2, 2))
    for (_, some), (_, bass) in zip(flowing(audio), flowing(low), strict=True):
        if some is not None:
            fine = some.astype(np.float64)
            sums, both = sums + fine.sum(1), both + fine @ fine.T
        if bass is not None:
            fine = bass.astype(np.float64)
            deep += fine @ fine.T
    apart = both - np.outer(sums, sums) / audio.shape[1]
    with np.errstate(invalid="ignore"):
        match = apart[0, 1] / np.sqrt(apart[0, 0] * apart[1, 1])
    lost = _over(np.trace(both) / 2, both.sum() / 4)
    side = _over(np.trace(deep) / 4 - deep[0, 1] / 2, deep.sum() / 4)
    return float(match), lost, side, _over(both[0, 0], both[1, 1])


def _clock(at: float) -> str:
    return f"{int(at // 60)}:{at % 60:06.3f}"


def _over(one: float, other: float) -> float:
    """Of two energies, in dB."""
    return float(10 * np.log10((one + 1e-12) / (other + 1e-12)))


def _leaning(lean: float, stems: Mapping[str, Any]) -> str:
    """The parts that make most of it, and how much each one leans, with its `pan` and all."""
    more = {}
    for name, stem in stems.items():
        whole = stem.take if hasattr(stem, "cues") else stem
        some = [block for _, block in flowing(whole) if block is not None]
        sides = [(block.astype(np.float64) ** 2).sum(1) for block in some]
        left, right = np.sum(sides, 0) if sides else (0.0, 0.0)
        more[name] = ((left - right) * np.sign(lean), _over(left, right))
    most = max((much for much, _ in more.values()), default=0)
    whose = [name for name, (much, _) in more.items() if 0 < most / 3 <= much]
    told = [f"{name} by {abs(more[name][1]):.1f} dB" for name in whose]
    way = "more" if lean > 0 else "less"
    return (
        f": {', '.join(told)}. A `pan` with {way} in it turns them, and 1 is all to the right"
        if whose
        else ""
    )


def measure(
    path: Path,
    to: Aim | None = None,
    lufs: float | None = None,
    ceiling: float = -1.0,
    audio: Audio | None = None,
    lowest: float = 0,
    who: Callable[..., str] | None = None,
    takes: Mapping[str, Any] | None = None,
    stems: Mapping[str, Any] | None = None,
    fills: Callable[[float], str] | None = None,
    pops: bool = False,
    struck: bool = False,
) -> list[Finding]:
    """Against a genre, pop when nobody says, or against another file. `audio` is what the file
    holds, for who has it at hand. Nothing is missed under the `lowest` note, in hertz, `who` says
    which parts live between two frequencies, `fills` why it moves no more than so much, in `takes`
    is each of them as it was played, and in `stems` as its effects left it. With `pops` some effect
    has the dust of a record, and its jumps are no fault. What is `struck` has a snare or claps."""
    audio = taped(path) if audio is None else audio
    to = to or of_genre("pop")
    out = []

    def say(ok: Any, check: str, said: str, bad: str = "fail") -> None:
        out.append(Finding("ok" if ok else bad, check, said))

    level = levels(path)
    if lufs is not None:
        say(abs(level["lufs"] - lufs) <= 1, "loudness", f"{level['lufs']} LUFS, asked {lufs:g}")
    elif to.levels:
        its = to.levels["lufs"]
        low, high = KEPT
        kept = low <= level["lufs"] <= high and level["lufs"] < its
        said = f"{level['lufs']} LUFS; {to.name} has {its}"
        said += f", and those that people approved {low:g} to {high:g}" if kept else ""
        say(kept or abs(level["lufs"] - its) <= 2, "loudness", said, "warn")
    say(level["peak"] <= ceiling + 0.05, "true peak", f"{level['peak']} dBTP, ceiling {ceiling}")
    punch, lra = level["peak"] - level["lufs"], level["lra"]
    peaks, roams, right = "", ", and under 3 it is flat", lra >= 3
    if to.levels:
        peaks = f"; {to.name} has {to.levels['peak'] - to.levels['lufs']:.1f}"
        roams = f", and {to.name} has {to.levels['lra']}"
        right = abs(lra - to.levels["lra"]) <= RANGE
    said = f"peak to loudness {punch:.1f} dB, and under 8 it is squashed{peaks}"
    say(punch >= 8, "punch", said, "warn")
    say(right, "dynamics", f"loudness range {lra} LU{roams}", "warn")
    much, its = moves(audio), to.levels["moves"] if to.levels else 0.0
    over = moved(much, to.moves) if to.moves else moved(much)
    also = f"recordings of {to.name}" if to.moves else "songs"
    also += f"; {to.name} has {its:.1f}{_others(to, 'moves')}" if its else ""
    stirs = much > max(STILL, NEARLY * its) and (not to.moves or over >= CARPET)
    also += fills(much) if fills and not stirs else ""
    still = its and much < NEARLY * its
    also += HINT if still and much >= _least(to, "moves") else ""
    say(stirs, "moves",
        f"{much:.1f} dB from its quiet moments to its loud ones, more than {over:.0f} of a"
        f" hundred {also}", "warn")  # fmt: skip
    its = to.levels.get("strikes", 0.0) if to.levels else 0.0
    if its or struck:
        stand = strikes(audio)
        buried = stand < (NEARLY * its or BURIED)
        why = ". The drums are under who holds: they go in front, and strings, horns and keys down"
        if who:
            why += f". Between two strokes {who(2000, 5000, True)} sounds most there"
        why += HINT if its and stand >= _least(to, "strikes") else ""
        other = f"{to.name} has {its:.1f}{_others(to, 'strikes')}" if its else (
            f"half of the published ones have from 8 to 14, and few less than {BURIED}"
        )  # fmt: skip
        say(not buried, "strokes",
            f"{stand:.1f} dB over what goes on around them, where the snare and the claps are;"
            f" {other}{why if buried else ''}",
            "warn")  # fmt: skip
    power, sides = spread(audio)
    tilt, (gap, far) = slope(power), off(power, to, lowest)
    right, told = abs(tilt - to.slope) <= 1.5, f"{to.name} is {to.slope:.1f}"
    near, place = far <= ALIKE, "" if far > ALIKE else ", as near as few songs are to another"
    if to.usual:
        (low, high), tenths = to.usual
        right |= low <= tilt <= high
        told += f", and most of it from {low:.1f} to {high:.1f}"
        over = float(np.interp(far, tenths, np.linspace(0, 100, len(tenths))))
        near = over <= FAR
        place = f", nearer than {100 - over:.0f} of a hundred recordings of it"
    say(right, "tone", f"{tilt:.1f} dB/octave, {told}", "warn")
    most = [
        f"{low:.0f}{f' to {high:.0f}' if high > low else ''} Hz {much:+.0f} dB"
        + (f" ({who(low, high)})" if who else "")
        for low, high, much in _runs(CENTRES, gap, 7 if to.sides is None else 4)
    ]
    also = f". Most of all {', '.join(most)}" if most else ""
    if to.sides is not None:
        some = {name: float(gap[(low < CENTRES) & (high > CENTRES)].mean())
                for name, (low, high) in ENDS.items()}  # fmt: skip
        if off_ := [
            f"{abs(much):.0f} dB {'over' if much > 0 else 'under'} it in the {end}"
            for end, much in some.items()
            if abs(much) > END
        ]:
            near, place = False, f", and yours is {' and '.join(off_)}"
    say(near, "bands", f"{far:.1f} dB from {to.name} on the whole{place}{also}", "warn")
    if to.sides is not None:
        pairs = {name: [float(np.median(its[part])) for its in (sides, to.sides)]
                 for name, part in WIDTHS.items()}  # fmt: skip
        told = ", ".join(f"{name} {a:.0f} against {b:.0f}" for name, (a, b) in pairs.items())
        far = max(abs(max(a, THIN) - max(b, THIN)) for a, b in pairs.values())
        say(far < WIDER, "width", f"sides over the centre in dB, {to.name} second: {told}", "warn")
    share, at, hz = whistle(audio)
    said = f"in its worst third of a second one line has {share:.0%} of what is heard"
    if share > SHRILL:
        whose = _whistling(at, stems or {})
        said += f", at {_clock(at)} and {hz:.0f} Hz{whose}, more than in {whistles(share):.0f} of a"
        said += (
            " hundred published pieces: it whistles. Another octave, another player, or a narrow"
            f" cut, for a wide one hardly touches it: `fx.bell({hz:.0f}, -12, 7)`"
        )
    say(share <= SHRILL, "shrill", said, "warn")
    match, lost, side, lean = _sides(audio)
    say(match > 0.1, "phase", f"stereo correlation {match:.2f}", "warn")
    say(lost < 3, "mono", f"a phone speaker loses {lost:.1f} dB", "warn")
    whose = _leaning(lean, stems or {}) if abs(lean) >= LEANS else ""
    which = "left" if lean > 0 else "right"
    said = f"the {which} is {abs(lean):.1f} dB over the other side{whose}"
    say(abs(lean) < LEANS, "centre", said, "warn")
    say(side < -12, "bass", f"sides {side:.0f} dB under the centre below 110 Hz", "warn")
    if abs(audio[:, -480:]).max() >= ENDED:
        say(False, "ending", "the file ends before its tail dies out")
    elif audio.shape[1] < SHORT * RATE:
        say(True, "ending", "the tail dies out before the file ends")
    else:
        long = leaves(audio)
        said = f"gone {long:.1f} s after it was last full, sooner than {100 - left(long):.0f} of a"
        cut = (
            ": cut short. If nobody asked for that, strike the last chord as loud as what came"
            " before and let it ring, or fade"
        )
        say(long >= CUT, "ending", f"{said} hundred songs{cut if long < CUT else ''}", "warn")
    clicks = _blamed(_clicks(audio), takes or {}, stems or {})
    places = ", ".join(f"{_clock(at)}{whose}" for at, whose in clicks[:5])
    also = f", at {places}{' and later' if len(clicks) > 5 else ''}" if clicks else ""
    if clicks and not takes:
        also += ". Something struck in a loud band begins so too: `levare run` tells them apart"
    dusty = pops and clicks and all(OF_EFFECTS in whose for _, whose in clicks)
    if dusty:
        also = " are the pops of `vinyl`. If they stand out of what you want, take it down: -28 is"
        also += " what a person approved"
    say(not clicks, "clicks", f"{len(clicks)} jumps in the wave{also}",
        "fail" if takes and not dusty else "warn")  # fmt: skip
    return out


def _least(to: Aim, what: str) -> float:
    return min((to.others or {}).get(what, (np.inf,)))


def _others(to: Aim, what: str) -> str:
    """And what more pieces of its style have, for one alone may be the odd one."""
    some = (to.others or {}).get(what)
    return f", and {len(some)} more of its style {min(some):.1f} to {max(some):.1f}" if some else ""


def _runs(centres: Audio, gap: Audio, most: float) -> list[tuple[float, float, float]]:
    """The bands that are farthest from where they should be, those that lie together as one: from
    where, to where and by how much at most."""
    out: list[tuple[float, float, float]] = []
    last = -9
    for i, (hertz, much) in enumerate(zip(centres.tolist(), gap.tolist(), strict=True)):
        if abs(much) <= most:
            continue
        if i == last + 1 and out[-1][2] * much > 0:
            out[-1] = (out[-1][0], hertz, max(out[-1][2], much, key=abs))
        else:
            out.append((hertz, hertz, much))
        last = i
    return out


def _whistling(at: float, stems: Mapping[str, Any]) -> str:
    """The part that has most in one high line at a second, if they are at hand."""
    begin, most = round(at * RATE), dict[str, float]()
    for name, stem in stems.items():
        _, each = lines(np.asarray(stem[:, begin : begin + HELD * LOOK]))
        most[name] = float(each.mean(0).max()) if len(each) else 0.0
    return f" ({max(most, key=lambda name: most[name])})" if any(most.values()) else ""


def _clicks(audio: Audio) -> list[float]:
    """The seconds with lone jumps far above what the wave around them does: a cut sample, a dropped
    buffer. One jump moves some samples, and is told once. Where it grows much louder at once it is
    something struck: a kick through a distortion starts with a jump, and has to."""
    found: list[float] = []
    for here in sounding(audio):
        begin = max(0, here.start - 480)
        jump = np.abs(np.diff(audio[:, begin : here.stop + 482].mean(0), n=2))
        high = np.flatnonzero(jump[: here.stop - begin] > 0.15)
        high = high[high >= here.start - begin]
        if not len(high):
            continue
        so_far = np.concatenate([[0.0], np.cumsum(jump.astype(np.float64) ** 2)])
        around = so_far[np.minimum(high + 481, len(jump))] - so_far[np.maximum(high - 480, 0)]
        for at in begin + high[jump[high] > 15 * (np.sqrt(around / 961) + 1e-4)]:
            before, after = (np.sqrt((side**2).mean()) if side.size else 0.0
                             for side in (audio[:, max(0, at - 148) : max(0, at - 48)],
                                          audio[:, at + 6 : at + 150]))  # fmt: skip
            struck = after > STRUCK * before
            if not struck and (not found or at / RATE > found[-1] + 0.005):
                found.append(int(at) / RATE)
    return found


def _jumping(at: float, parts: Mapping[str, Any]) -> dict[str, bool]:
    """The parts whose wave jumps at a second, and if that is how something struck begins."""
    begin, out = max(0, round(at * RATE) - 960), {}
    for name, part in parts.items():
        wave = part[:, begin : begin + 1920].mean(0)
        jump = np.abs(np.diff(wave, n=2))
        near = max(0, round(at * RATE) - begin - 8)
        top = near + int(jump[near : near + 16].argmax()) if len(jump) > near else 0
        if not len(jump) or jump[top] < ALONE * (np.sqrt((jump**2).mean()) + 1e-4):
            continue
        before, after = (np.sqrt((side**2).mean()) if side.size else 0.0
                         for side in (wave[max(0, top - 148) : max(0, top - 48)],
                                      wave[top + 6 : top + 150]))  # fmt: skip
        out[name] = bool(after > STRUCK * before)
    return out


def _blamed(
    clicks: list[float], takes: Mapping[str, Any], stems: Mapping[str, Any]
) -> list[tuple[float, str]]:
    """The same with the parts that jump there by themselves, but for the ones that are how a clap
    or a shaker begins: in the middle of a loud band nobody would know them for something struck.
    A jump that nobody played is of whoever has it once the effects are done."""
    out = []
    for at in clicks:
        whose = _jumping(at, takes)
        if any(whose.values()):
            continue
        said = " and ".join(whose)
        if not whose:
            after = " and ".join(_jumping(at, stems)) or "a bus or the master"
            said = f"{OF_EFFECTS}: the effects of {after} made it"
        out.append((at, f" ({said})" if takes else ""))
    return out


def compare_sections(audio: Audio, song: Song) -> list[tuple[str, float]]:
    ends = [start for _, start in song.sections[1:]] + [song.end] * bool(song.sections)
    found = []
    for (name, start), end in zip(song.sections, ends, strict=True):
        a, b = (round(song.seconds(x) * RATE) for x in (start, end))
        found.append((name, round(loudness(audio[:, a:b]), 1)))
    return found


def faint(audio: Audio, song: Song) -> list[Finding]:
    """The bars where somebody comes in and that are nearly lost: what a fader found for a section
    that is loud somewhere else leaves of the bars where few play."""
    steps, bars = energies(audio), int(np.ceil(song.end / song.beats_per_bar))
    begins = {int(n.start // song.beats_per_bar) for t in song.tracks.values() for n in t.notes}
    edges = [round(10 * song.seconds(bar * song.beats_per_bar)) for bar in range(bars + 1)]
    sections = song.sections or [(song.title, 0)]
    starts = [round(start / song.beats_per_bar) for _, start in sections]
    out = []
    for (name, _), a, b in zip(sections, starts, [*starts[1:], bars], strict=True):
        whole = gated(steps[edges[a] : edges[b]])
        lost = dict[int, float]()
        for bar in range(a, b):
            some = steps[edges[bar] : edges[bar + 1]]
            if bar in begins and len(some):
                under = whole + 0.691 - 10 * np.log10(float(some.mean()) + 1e-12)
                if under > FAINT:
                    lost[bar + 1] = under
        if lost:
            most = max(lost.values())
            said = f"{name}, bars {ranged(list(lost))}: {most:.0f} LU under the rest of it."
            said += (
                " Faders and `arc` go by the loud bars: in a section of their own they come up, and"
            )
            said += " with them whoever is there and is not `still`"
            out.append(Finding("warn", "faint", said))
    return out


def goodbye(audio: Audio, song: Song) -> list[Finding]:
    """A band that plays on, all of it, to the bar before the last one, and is gone soon after: the
    last chord rings, and it still sounds as if the bars had run out."""
    long, last = song.beats_per_bar, -1
    who = [set[str]() for _ in range(int(np.ceil(song.end / long)) + 1)]
    for name, track in song.tracks.items():
        for note in track.notes:
            if note.start < song.end:
                first, end = int(note.start // long), note.start + note.length - 0.05
                last = max(last, first)
                for bar in range(first, max(first, int(end // long)) + 1):
                    who[min(bar, len(who) - 1)].add(name)
    many = [len(some) for some in who]
    if last < 4 or max(many) < BAND or np.mean(many[last - 4 : last]) < STAY * max(many):
        return []
    takes = leaves(audio)
    if not CUT <= takes < SOON or audio.shape[1] < SHORT * RATE:
        return []
    said = f"{many[last - 1]} parts, of {max(many)} at most, play on to bar {last}, and all is gone"
    also = f"{takes:.1f} s after the last full moment. Send them home one by one, some bars before"
    return [Finding("warn", "goodbye", f"{said} {also}")]


WINDOW = SIZE  # samples: the one of the balance, so that one look serves both
THIRDS = 200 * 2 ** (np.arange(0, 16) / 3)


EDGES = np.searchsorted(np.fft.rfftfreq(WINDOW, 1 / RATE), THIRDS)


def presence(rows: Audio) -> Audio:
    """The energy of a part by thirds of an octave where melodies live, from the spectra of its
    windows. (windows, thirds)"""
    energy = np.abs(rows[:, EDGES[0] : EDGES[-1]] * (2 / WINDOW)) ** 2
    return np.add.reduceat(energy, EDGES[:-1] - EDGES[0], axis=1)


def masking(parts: dict[str, Audio], lead: str) -> list[tuple[str, float]]:
    """Who covers the lead, by the presence of each part: how much of what the lead plays has the
    other over it, in the bands of the lead."""
    own = parts[lead]
    on = own.sum(0) > np.percentile(own.sum(0), 95) * 0.02
    own = own[:, on]
    main = own > own.max(0) * 0.25
    found = []
    for name, part in parts.items():
        if name != lead:
            over = part[:, on][main] > own[main]
            found.append((name, float(over.mean())))
    # By what it is and not by what is said: two that round to the same are not equal.
    return [(name, round(100 * share)) for name, share in sorted(found, key=lambda f: -f[1])]


def _called(song: Song, pitch: int, start: float, bar: int) -> str:
    """The name of a note in a bar, and where it comes from if it was struck in another before."""
    began = int((start + 0.05) // song.beats_per_bar) + 1
    held = f" held from bar {began}" if began < bar else ""
    return f"{NAMES[pitch % 12]}{pitch // 12 - 1}{held}"


def _rubs(song: Song, tonal: dict[str, Track]) -> list[str]:
    """Two parts a semitone apart for long, wherever in the bar it begins. Not when one of them has
    both notes, since that is the colour of its chord, nor when the one that came last is early for
    the chord that follows: the others play it right after, and nobody the note that it rubbed."""
    every = sorted(
        (n.start, n.start + n.length, n.pitch, name)
        for name, t in tonal.items()
        for n in t.sounding
    )

    def sounds(when: float) -> set[tuple[int, str]]:
        return {(pitch, name) for a, b, pitch, name in every if a <= when < b}

    out = []
    for i, (begun, end, x, one) in enumerate(every):
        for start, stop, y, other in every[i + 1 :]:
            if start >= end:
                break
            if one == other or abs(x - y) != 1:
                continue
            until = min(end, stop)
            long = song.seconds(until) - song.seconds(start)
            if long < RUB:
                continue
            now, then = sounds(start + 0.02), sounds(until + 0.25)
            coloured = any({(x, name), (y, name)} <= now for name in (one, other))
            early = any((p - y) % 12 == 0 and name != other for p, name in then) and not any(
                (p - x) % 12 == 0 for p, _ in then
            )
            if not coloured and not early:
                bar = int(start // song.beats_per_bar) + 1
                names = [_called(song, p, at, bar) for p, at in ((x, begun), (y, start))]
                out.append(f"bar {bar} {one} {names[0]} / {other} {names[1]}, {long:.1f} s")
    return out


def _flams(song: Song) -> list[str]:
    """What is written on the same beat and does not fall together: one part swings, and somebody
    forgot to tell the other."""
    straight = {n: t for n, t in song.tracks.items() if t.swing == 1 and t.notes}
    out = []
    for name, track in song.tracks.items():
        if track.swing < 1.2:
            continue
        mine = {round(note.start, 2) for note in track.notes}
        late = {beat: abs(song.seconds(track.swung(beat)) - song.seconds(beat)) for beat in mine}
        with_ = []
        for other, its in straight.items():
            shared = [beat for beat in {round(n.start, 2) for n in its.notes} if beat in mine]
            apart = [late[beat] for beat in shared if late[beat] > FLAM]
            if len(apart) >= 4 and len(apart) > len(shared) / 8:
                with_.append(other)
        if with_:
            out.append(
                f"{name} swings and {', '.join(with_)} do not: what they play together off the "
                f"beat falls {1000 * max(late.values()):.0f} ms apart. Give them its "
                f"swing={track.swing:g}"
            )
    return out


def _twice(song: Song, tonal: dict[str, Track]) -> list[str]:
    """The parts where a whole line was written over itself. One key twice in a chord is nothing:
    a ukulele has two strings for it."""
    out = []
    for name, track in tonal.items():
        strokes = defaultdict(list)
        for note in track.notes:
            strokes[round(note.start / AT_ONCE)].append(note.pitch)
        run = 0
        for at, keys in sorted(strokes.items()):
            run = run + 1 if len(keys) >= 2 * len(set(keys)) else 0
            if run == TWICE:
                bar = int(at * AT_ONCE // song.beats_per_bar) + 1
                out.append(f"{name} strikes each key twice at once by bar {bar}")
                break
    return out


def _crooked(song: Song) -> list[str]:
    """The parts whose own bar lines are not where the bars of the piece are: some note before them
    is longer or shorter than was thought, and all that follows it is out of its place."""
    out, size = [], song.beats_per_bar
    for name, track in song.tracks.items():
        off = [beat for beat in track.lines if abs(beat / size - round(beat / size)) > 0.01]
        if off:
            bar, beat = divmod(off[0], size)
            many = f", and {len(off) - 1} more" if len(off) > 1 else ""
            out.append(f"{name} draws a `|` in bar {bar + 1:.0f} after {beat:g} of its {size} beats"
                       f"{many}: count what is before it")  # fmt: skip
    return out


def _stiff(song: Song) -> list[str]:
    """Who plays all of it with two or three strengths, on an instrument that sounds another way
    with each. Not an organ, a machine or a record, that are like that, nor the drums of who made
    a beat with an accent: only those of a kit with none."""
    few = {
        name: many
        for name, track in song.tracks.items()
        if len(track.notes) > 16 and (many := len({note.velocity for note in track.notes})) < 4
    }
    who = Song(song.title, song.bpm, tracks={name: song.tracks[name] for name in few})
    touch = list(atlas.TRAITS).index("touch")
    stiff = {place.name for place in atlas.cast(who) if place.digits[touch] >= ANSWERS}
    for name, track in who.tracks.items():
        kind = track.instrument
        if few[name] == 1 and isinstance(kind, Sfz) and not kind.tuned and not kind.pressed:
            stiff.add(name)
    return [f"{name} {many}" for name, many in few.items() if name in stiff]


def score_findings(song: Song) -> list[Finding]:
    """What the written notes give away: clashes, machine dynamics, a form that never returns."""
    out = []
    tonal = {
        n: t for n, t in song.tracks.items()
        if not any(w in n for w in ("kick", "snare", "hats", "toms", "cymbals", "perc"))
        and pitched(t)
    }  # fmt: skip
    clashes = []
    for bar in range(int(song.end // song.beats_per_bar)):
        beat = bar * song.beats_per_bar
        sounding = [
            (name, n.pitch, _called(song, n.pitch, n.start, bar + 1))
            for name, t in tonal.items()
            for n in t.sounding
            if n.start <= beat + 0.05 < n.start + n.length
        ]
        for i, (a, x, one) in enumerate(sounding):
            for b, y, other in sounding[i + 1 :]:
                if a != b and abs(x - y) == 1:
                    clashes.append(f"bar {bar + 1} {a} {one} / {b} {other}")
    out.append(
        Finding(
            "warn" if clashes else "ok", "clashes", f"semitones on the one: {clashes[:8] or 'none'}"
        )
    )
    if rubbed := _rubs(song, tonal):
        out.append(Finding("warn", "rubs", f"semitones that are held: {'; '.join(rubbed[:6])}"))
    out += [Finding("warn", "flam", said) for said in _flams(song)]
    out += [Finding("warn", "hands", said) for said in unheld(song)]
    out += [Finding("warn", "bars", said) for said in _crooked(song)]
    if twice := _twice(song, tonal):
        said = "One cuts the other short: a line was written again, or `harmony` wrote it, that has"
        out.append(Finding("warn", "twice", f"{'; '.join(twice)}. {said} the tune in its first"))
    if stiff := _stiff(song):
        out.append(
            Finding("warn", "touch", f"few strengths, where a hand has many: {', '.join(stiff)}")
        )
    return out
