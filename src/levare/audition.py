"""Plays an instrument alone and says what it does: in tune, how fast it speaks, how it answers."""

from dataclasses import dataclass, replace
from typing import Any

import numpy as np
import scipy

from levare import atlas, cast, engine
from levare.breath import breathe
from levare.dsp import Audio
from levare.engine import RATE, Instrument, Sfz, facts, render, unending
from levare.errors import LevareError
from levare.loudness import STEP, WEIGHTING, energies, loudness
from levare.score import NAMES, Song
from levare.sfz import Section, in_turns, inspect, kept, placed, sections, sounding
from levare.touch import (
    SOFT,
    Hand,
    Row,
    added,
    given,
    lacks,
    layers,
    strengths,
    uneven,
    untuned,
    usually,
)

type Table = Any

STRENGTHS = (40, 80, 115)
LATE = -60, 200  # milliseconds that a note is moved by, at most
VOICE = scipy.signal.butter(2, (80, 8000), "bandpass", fs=RATE, output="sos")
WORTH = 0.2  # the chance from which who it could be is worth a word
WITHIN = 2 ** (50 / 1200)  # of the note that was asked for: further than that it is another
TARDY = 40  # milliseconds from the start of a piece to its loudest: from here on it is told
DOWN = 10.0  # seconds that a key is held to know how long it sounds
FINE = 1 << 16  # samples that a line of a spectrum is looked for in
PLACES = 1200 * np.log2(np.maximum(np.arange(FINE // 2 + 1), 0.5) * RATE / FINE)  # in cents
NEARBY = 80  # cents to each side of where a partial should be
# What it plays for the ear to say who it is, in semitones: something short, something held.
PHRASE = (
    (0.5, 0.5, 0),
    (1, 0.5, 3),
    (1.5, 1, 5),
    (2.5, 0.5, 3),
    (3, 0.5, 0),
    (3.5, 2, -2),
    (6, 2, 0),
)


@dataclass
class Heard:
    pitch: int
    cents: float | None  # off the written note; None when no pitch is clear
    onset: float  # milliseconds from the written start to the attack
    loud: tuple[float, ...]  # LUFS at each strength


def fundamental(audio: Audio, asked: float = 0) -> float | None:
    """The pitch in Hz by autocorrelation, or None when the sound has none. With the one that was
    `asked` for, an overtone that is louder than its note does not pass for a wrong one."""
    wave = audio - audio.mean()
    size = len(wave)
    power = np.abs(np.fft.rfft(wave, 2 * size)) ** 2
    own = np.fft.irfft(power)[:size] / (np.arange(size, 0, -1))
    own /= own[0] + 1e-20
    low, high = RATE // 4500, RATE // 27
    inside = own[low:high]
    peaks = np.flatnonzero((inside[1:-1] > inside[:-2]) & (inside[1:-1] >= inside[2:])) + 1
    if not len(peaks) or inside[peaks].max() < 0.4:
        return None
    first = next(p for p in peaks if inside[p] > 0.8 * inside[peaks].max()) + low
    a, b, c = own[first - 1 : first + 2]
    hz = float(RATE / (first + (a - c) / (2 * (a - 2 * b + c) + 1e-20)))
    # A bar of metal has overtones that belong to no note. There the ear takes the one that carries
    # nearly all of the sound.
    tone = np.abs(np.fft.rfft(wave * np.hanning(size), 1 << 18)) ** 2
    top = int(np.argmax(tone))
    strongest, near = top * RATE / (1 << 18), slice(int(top * 0.97), int(top * 1.03) + 1)
    times = strongest / hz
    strange = 0.8 < times < 8 and abs(times - max(1, round(times))) > 0.015 * times
    if strange and tone[near].sum() > 0.8 * tone.sum():
        hz = strongest
    if asked and not _an_octave(1200 * np.log2(hz / asked)):
        # It is there if what sounds comes back at its pace, or if it is one of the loudest lines.
        lag = slice(int(RATE / asked / WITHIN), int(RATE / asked * WITHIN) + 2)
        line = slice(*(int(asked * at * (1 << 18) / RATE) for at in (1 / WITHIN, WITHIN)))
        comes = own[lag].max(initial=0) > 0.9 * inside[peaks].max()
        if (comes and lag.start < peaks[-1] + low) or tone[line].max(initial=0) > tone[top] / 16:
            return float((line.start + int(np.argmax(tone[line]))) * RATE / (1 << 18))
    return hz


def _an_octave(cents: float) -> bool:
    """If it is the same note, whatever its octave, though it may be out of tune."""
    return bool(abs(cents - 1200 * round(cents / 1200)) <= 60)


def compass(instrument: Sfz) -> list[int]:
    """The longest run of keys is the instrument; what lies apart is noises and extras."""
    every = sorted(sounding(instrument.path, instrument.switch))
    runs = np.split(every, np.flatnonzero(np.diff(every) > 1) + 1) if every else []
    return [int(k) for k in max(runs, key=len)] if runs else []


def audition(instrument: Instrument, keys: list[int] | None = None) -> list[Heard]:
    if keys is None:
        range_ = compass(instrument) if isinstance(instrument, Sfz) else []
        range_ = range_ or [36, 52, 68, 84]
        middle = [k for k in range_ if 28 <= k <= 96] or range_
        keys = sorted(
            {int(np.quantile(middle, q, method="nearest")) for q in (0.05, 0.35, 0.65, 0.95)}
        )
    song = Song("audition", 60)
    track = song.track("solo", instrument)
    for index, key in enumerate(keys):
        for turn, strength in enumerate(STRENGTHS):
            track.note((index * 3 + turn) * 4, key, 2.5, strength)
    song.end = len(keys) * 12
    audio = render(song, say=lambda _: None, raw=True)["solo"]
    found = []
    for index, key in enumerate(keys):
        takes = [audio[:, (index * 3 + t) * 4 * RATE :][:, : 4 * RATE] for t in range(3)]
        mono = takes[1].mean(0)
        onset = np.argmax(np.abs(mono) > 0.1 * np.abs(mono).max()) / RATE * 1000
        start = round(onset / 1000 * RATE) + RATE // 12
        hz = fundamental(mono[start : start + RATE // 2], 440 * 2 ** ((key - 69) / 12))
        cents = None if hz is None else 1200 * np.log2(hz / 440) - 100 * (key - 69)
        found.append(Heard(key, cents, onset, tuple(round(loudness(t), 1) for t in takes)))
    return found


def taken_for(instrument: Instrument, keys: list[int]) -> dict[str, float]:
    """Who the ear says that plays, the likeliest first, when the instrument plays a phrase low, in
    the middle and high, softly and with strength."""
    song, places = Song("who", 80), np.quantile(keys, (0.35, 0.5, 0.65)).round().astype(int)
    there = compass(instrument) if isinstance(instrument, Sfz) else []
    track = song.track("solo", instrument)
    for turn, strength in enumerate((60, 95)):
        for index, home in enumerate(places.tolist()):
            for start, length, step in PHRASE:
                key = home + step  # or the last one there is, if the phrase goes past it
                key = min(max(key, there[0]), there[-1]) if there else key
                track.note((turn * 3 + index) * 8 + start, key, length, strength)
    breathe(song, "solo")
    audio = render(song, say=lambda _: None, raw=True)["solo"][:, : round(48 * 0.75 * RATE)]
    chances = cast.players(cast.heard(audio / (2 * np.abs(audio).max() + 1e-9)))
    return dict(sorted(chances.items(), key=lambda one: -one[1]))


def holds(instrument: Instrument, keys: list[int]) -> dict[str, list[Any]]:
    """For each key, how long it sounds while it is down, `DOWN` seconds at most, and whether it
    stays still, as what is blown or bowed, until its recording ends. The rest dies away."""
    song = Song("holds", 60)
    track = song.track("solo", instrument)
    for index, key in enumerate(keys):
        track.note(index * (DOWN + 2), key, DOWN, 80)
    song.end = len(keys) * (DOWN + 2)
    audio = render(song, say=lambda _: None, raw=True)["solo"].mean(0)
    hop = RATE // 100
    lasts, still = [], []
    for index in range(len(keys)):
        take = audio[round(index * (DOWN + 2) * RATE) :][: round(DOWN * RATE)]
        level = np.sqrt((take[: len(take) // hop * hop].reshape(-1, hop) ** 2).mean(1)) + 1e-9
        level = np.sqrt(np.convolve(level**2, np.ones(10) / 10, "same"))
        there = np.flatnonzero(level > level.max() / 31.6)
        end = int(there[-1]) + 1
        lasts.append(round(end / 100, 1))
        # What dies away begins at its loudest and has lost half of its decibels halfway.
        half = level[: end // 2]
        late, early = level[max(0, end - 100) : max(1, end - 60)].mean(), np.median(half)
        # A string that dies within three seconds has no time to look like one, and tells it by
        # where it is loudest and by going down all the way.
        third = end // 3
        falls = level[: 2 * third].argmax() < 15 and level[third] > 1.4 * level[2 * third]
        still.append(bool(
            end > 150 and early > half.max() / 2.2 and late > early / 2.8
            and not (end < 300 and falls)
        ))  # fmt: skip
    return {"lasts": lasts, "still": still}


def hand(instrument: Instrument, keys: list[int]) -> Hand:
    """What the instrument lacks at each strength for a stronger hand to be louder as it should."""
    # A synth answers as somebody designed it, and one key alone does not speak for the others.
    if not isinstance(instrument, Sfz) or len(keys) < 2:
        return []
    strong = strengths(instrument.path)
    return lacks(strong, np.stack(_struck(instrument, dict.fromkeys(keys, strong))))


def speaks(audio: Table) -> float:
    """How many milliseconds a note takes to be nearly as loud as it will be. Nobody waits for its
    breath, nor for the finger on the key."""
    hop = RATE // 500
    wave = scipy.signal.sosfilt(VOICE, audio.mean(0))
    level = (wave[: len(wave) // hop * hop].reshape(-1, hop) ** 2).mean(1)
    level = np.sqrt(np.convolve(level, np.ones(5) / 5, "same"))
    usual = np.percentile(level, 80)
    return float(np.argmax(level > 0.4 * usual) * 2) if usual > 1e-7 else np.nan


def out_of_tune(wave: Table, key: int) -> float:
    """How many cents over its key a note sounds, by where its first eight partials are, the loud
    ones most of all. No number if they do not agree, or if most of the sound is elsewhere. It is
    looked at from where it speaks, as a short one falls while it dies and nobody hears that."""
    hop = RATE // 200
    level = (wave[: len(wave) // hop * hop].reshape(-1, hop) ** 2).mean(1)
    spoken = (int(np.argmax(level > level.max() / 10)) + 2) * hop
    wave = wave[spoken : spoken + round(0.6 * RATE)]
    power = np.abs(np.fft.rfft(wave * np.hanning(len(wave)), FINE)) ** 2
    root, found, weighs = 440 * 2 ** ((key - 69) / 12), [], []
    for hz in (root * many for many in range(1, 9) if root * many < 9000):
        asked, off = 1200 * np.log2(hz), 0.0
        if hz < 110:  # so low that a line is wider than what is looked through: its top
            low, high = np.searchsorted(PLACES, (asked - NEARBY, asked + NEARBY))
            top = low + int(np.argmax(power[low:high]))
            a, b, c = np.log(power[top - 1 : top + 2] + 1e-30)
            bend = a - 2 * b + c
            aside = np.clip((a - c) / (2 * bend), -0.5, 0.5) if bend < 0 else 0
            off = 1200 * np.log2((top + aside) * RATE / FINE / hz)
            line = power[max(0, top - 4) : top + 5]
        else:  # the middle of it, as a vibrato is as wide as that
            for _ in range(3):
                low, high = np.searchsorted(PLACES, (asked + off - NEARBY, asked + off + NEARBY))
                line = power[low:high]
                middle = (line * (PLACES[low:high] - asked)).sum() / (line.sum() + 1e-30)
                off = float(np.clip(middle, -NEARBY, NEARBY))
        found.append(off)
        weighs.append(line.sum())
    cents, weigh = np.array(found), np.array(weighs)
    sure = weigh.sum() > 0.3 * power.sum()
    weigh = np.where(weigh > weigh.max(initial=0) / 100, np.sqrt(weigh), 0)
    if not sure or not weigh.sum():
        return np.nan
    off = float(np.average(cents, weights=weigh))
    return off if np.average(np.abs(cents - off), weights=weigh) < 10 else np.nan


def keys(
    instrument: Instrument, cents: list[float | None], still: bool = False, octave: int = 0
) -> dict[str, list[Row]]:
    """What each key lacks, in each layer, to be as loud as the keys around it and to be in tune,
    in cents, and how much later than the others it speaks, in milliseconds. What stays `still`
    while it is held is no piano, however many keys it has. A key may sound an `octave` under its
    note, as a map of a bass is often written, and over it if that is less than 0."""
    nothing: dict[str, list[Row]] = {"even": [], "late": [], "tune": []}
    # A synth has no recordings, and where no key tells its note each may be another thing.
    if not isinstance(instrument, Sfz) or 2 * cents.count(None) > len(cents):
        return nothing
    every = [key for key in compass(instrument) if 21 <= key <= 108]
    if len(every) < 12:
        return nothing
    text = in_turns("\n".join(placed(instrument.path)) + "\n")
    plain = replace(instrument, name=str(kept(text, engine.CACHE.parent / "held")))
    regions = [one for one in sections(text) if one.header == "region"]
    turns = min(8, max(1, *(one.turns for one in regions)))
    bands, song, each = layers(plain.path, max(2, 16 // turns)), Song("even", 60), 1.5
    struck = {}
    for soft, strong in bands:
        track, hit = song.track(str(soft), plain), (max(soft, SOFT) + strong - 1) // 2
        struck[soft, strong] = _strokes(regions, every, hit)
        for index, (i, _) in enumerate(struck[soft, strong]):
            track.note(index * each, every[i], 1.2, hit)
    song.end, out, late, sharp = max(map(len, struck.values())) * each, list[Row](), [], []
    takes, size = render(song, say=lambda _: None, raw=True), round(each * RATE / STEP)
    for ((soft, strong), hits), name in zip(struck.items(), takes, strict=True):
        tape: Any = takes.tape(name)
        heard = energies(tape)[: len(hits) * size].reshape(-1, size)[:, :12]
        starts = range(0, len(hits) * size * STEP, size * STEP)
        spoke = [speaks(tape[:, at : at + round(0.6 * RATE)]) for at in starts]
        far = [
            out_of_tune(tape[:, at : at + RATE].mean(0), every[i] - octave)
            for (i, _), at in zip(hits, starts, strict=True)
        ]
        takes.paths[name].unlink(missing_ok=True)  # minutes that nobody asks for again
        sounds = heard > heard.mean(1, keepdims=True) / 10
        loud = np.full((max(turn for _, turn in hits) + 1, len(every)), np.nan)
        with np.errstate(divide="ignore", invalid="ignore"):
            level = 10 * np.log10((heard * sounds).sum(1) / sounds.sum(1))
        when, off = loud.copy(), loud.copy()
        for (i, turn), one, ms, own in zip(hits, level, spoke, far, strict=True):
            loud[turn, i], when[turn, i], off[turn, i] = one, ms, own
        late.append(usually(when))
        sharp.append(off)
        lacking = uneven(every, loud).tolist()[: turns + 1 if turns > 1 else 1]
        out += [(soft, strong, turn, every[0], row) for turn, row in enumerate(lacking)]
    # Next to how they speak when they are played as most are.
    usual = np.nanmedian(late[next(i for i, (_, end) in enumerate(bands) if end > STRENGTHS[1])])
    off = np.nan_to_num(np.clip(late - usual, *LATE)).round().astype(int).tolist()
    slow = [(*band, 0, every[0], row) for band, row in zip(bands, off, strict=True)]
    # As many rows for each layer, though one may have less turns than another.
    many = max(map(len, sharp))
    full = [np.pad(o, ((0, many - len(o)), (0, 0)), constant_values=np.nan) for o in sharp]
    cents = untuned(every, np.array(full), still).astype(int).tolist()
    tune = [
        (*band, turn, every[0], row)
        for band, its in zip(bands, cents, strict=True)
        for turn, row in enumerate(its[: turns + 1 if turns > 1 else 1])
    ]
    return {"even": out, "late": slow, "tune": tune if any(any(row[-1]) for row in tune) else []}


def _strokes(regions: list[Section], every: list[int], hit: int) -> list[tuple[int, int]]:
    """Each key by its place, as many times as it has turns at that strength, and which of them it
    is: so the next key begins with the first."""
    out = []
    for i, key in enumerate(every):
        turns = (o.turns for o in regions if o.low <= key <= o.high and o.soft <= hit <= o.strong)
        out += [(i, turn) for turn in range(max(1, *turns, 1))]
    return out


def pieces(kit: Sfz, keys: list[int]) -> dict[str, Hand]:
    """The same for each of some pieces of a kit: they have layers of their own."""
    asked = {key: strengths(kit.path, key=key) for key in keys}
    # No stroke is like another, so each is heard three times.
    loud = zip(asked, _struck(kit, asked, 3), strict=True)
    return {str(key): lacks(asked[key], row[None]) for key, row in loud}


def _struck(instrument: Sfz, asked: dict[int, list[int]], times: int = 1) -> list[Table]:
    """How loud each key is at each of the strengths that are asked of it."""
    song, each = Song("hand", 60), 2.0
    for key, strong in asked.items():
        track = song.track(str(key), instrument)
        # From soft to loud, so that what still rings is under what is struck.
        for index, strength in enumerate(np.repeat(strong, times).tolist()):
            track.note(index * each, key, each / 2, strength)
    takes, size, out = render(song, say=lambda _: None, raw=True), round(each * RATE), []
    for key, strong in asked.items():
        audio = takes[str(key)]
        audio /= np.abs(audio).max()  # some are recorded so low that a meter takes them for silence
        starts = range(0, len(strong) * times * size, size)
        loud = [loudness(audio[:, at : at + round(0.7 * size)]) for at in starts]
        out.append(np.reshape(loud, (len(strong), times)).mean(1))
    return out


def lacking(held: Sfz, struck: Sfz) -> float:
    """How much louder the short notes have to be, in dB, for the loudest eighth of a second of one
    to be that of a long note of the same strength."""
    there = [{key - facts(kind)["octave"] for key in compass(kind)} for kind in (held, struck)]
    if not (keys := sorted(there[0] & there[1])):
        raise LevareError(f"{struck.name} has no note of {held.name}, to play the short ones")
    song, times = Song("beside", 60), []
    for track, long in ((song.track("held", held), 1.0), (song.track("struck", struck), 0.2)):
        times = [
            track.note(2.0 * at, key, long, strength).notes[-1].start
            for at, (key, strength) in enumerate(
                (key, strength)
                for key in np.quantile(keys, (0.2, 0.4, 0.6, 0.8), method="nearest").tolist()
                for strength in (75, 100)
            )
        ]
    takes = render(song, say=lambda _: None)
    many, level = RATE // 8, []
    for name in ("held", "struck"):
        energy = (scipy.signal.sosfilt(WEIGHTING, takes[name]) ** 2).sum(0).cumsum()
        loud = energy[many::480] - energy[:-many:480]
        level.append([loud[int(at * 100) : int(at * 100) + 120].max() for at in times])
    return round(float(np.median(10 * np.log10(np.array(level[0]) / level[1]))), 1)


def strokes(audio: Audio) -> list[int]:
    """The milliseconds where each stroke of a recording is at its loudest: a knock on a door may
    be three. One is another when there is a valley before it, and it is not far under the first."""
    hop = RATE // 200
    mono = np.abs(audio).max(0)
    level = mono[: len(mono) // hop * hop].reshape(-1, hop).max(1)
    under = 20 * np.log10(level / (level.max() + 1e-12) + 1e-6)
    found = list[int]()
    peaks, _ = scipy.signal.find_peaks(np.r_[-120.0, under, -120.0], height=-14, distance=8)
    for peak in (peaks - 1).tolist():
        if found and under[found[-1] : peak].min() > min(under[found[-1]], under[peak]) - 10:
            if under[peak] > under[found[-1]]:
                found[-1] = peak
        else:
            found.append(peak)
    return [5 * peak for peak in found]


def odd(kit: Sfz, attack: float) -> list[str]:
    """The pieces of a kit that do not strike once and at once, to read, beside what the attack of
    all of it makes up for."""
    names, each, out = inspect(kit.path)["pieces"], 3, list[str]()
    song = Song("odd", 60)
    track = song.track("solo", kit)
    for index, key in enumerate(names):
        track.note(index * each, key, 2, 100)
    song.end = len(names) * each
    audio = render(song, say=lambda _: None, raw=True)["solo"]
    for index, (key, name) in enumerate(names.items()):
        found = strokes(audio[:, index * each * RATE :][:, : each * RATE])
        if len(found) > 1:
            times = ", ".join(str(at - found[0]) for at in found)
            said = f"{len(found)} strokes, at {times} ms"
        elif found and (late := round(found[0] - attack)) > TARDY:
            said = f"is at its loudest {late} ms after the beat: `late=-{late}` in its track"
        else:
            continue
        out.append(f"  {NAMES[key % 12]}{key // 12 - 1} ({key}) {name}: {said}")
    return out


def octave_off(cents: list[float | None]) -> int:
    """Semitones to add so that what is written is what sounds. Only when nearly every key tells
    the same: the extremes of a real instrument mislead, and a drum has no octave at all."""
    clear = [c for c in cents if c is not None and abs(c - 1200 * round(c / 1200)) < 30]
    octaves = [round(c / 1200) for c in clear]
    most = max(set(octaves), key=octaves.count, default=0)
    return -12 * most if octaves.count(most) >= max(3, len(cents) - 1) else 0


def chordal(instrument: Instrument) -> bool:
    """Whether each key is a chord, as its SFZ says in its first lines: it has no pitch to hear."""
    said = "// Each key is a chord"
    return isinstance(instrument, Sfz) and said in instrument.path.read_text(errors="replace")[:400]


def learn(instrument: Instrument) -> dict[str, Any]:
    """What a render needs to know of an instrument. The octave counts when every key agrees."""
    heard = audition(instrument)
    if chordal(instrument):
        heard = [replace(one, cents=None) for one in heard]  # its loudest note may not be the root
    octave = octave_off([h.cents for h in heard])
    return {
        "octave": octave,
        "way": 3,  # of listening: what an older one found out of tune is heard again
        # Bowed and blown notes swell: only the part that is lateness is made up for.
        "attack": round(min(60.0, float(np.median([h.onset for h in heard]))), 1),
        "cents": [None if h.cents is None else round(h.cents + 100 * octave) for h in heard],
        "keys": [h.pitch for h in heard],
        "loud": [h.loud for h in heard],
        **holds(instrument, [h.pitch for h in heard]),
    }


def _lasts(seconds: float, still: bool, round_: bool) -> str:
    """How long a note goes on while the key is held."""
    if seconds > DOWN - 0.2:
        return f"holds {DOWN:.0f} s and more"
    if not still:
        return f"dies away in {seconds} s"
    return f"recorded for {seconds} s" + ", then goes round" * round_


def report(instrument: Instrument) -> str:
    found = facts(instrument)
    if "cents" not in found:  # of what Levare made a render asks nothing
        found = learn(instrument) | found
    said = f"{instrument.path.name}: attack {found['attack']} ms, octave moved by {found['octave']}"
    lines = [said + f" (both made up for); LUFS at {STRENGTHS}"]
    more = given(found["hand"], np.array(STRENGTHS))
    if found["hand"]:
        lines.append("  Recorded at uneven strengths: each note is given what it lacked.")
    if most := max((abs(dB) for *_, row in found["even"] for dB in row), default=0):
        lines.append(f"  Keys recorded up to {most:.0f} dB off the ones around them: made up for.")
    if most := max((abs(cents) for *_, row in found["tune"] for cents in row), default=0):
        lines.append(f"  Keys recorded up to {most} cents out of tune: made up for.")
    if (most := max((max(row) - min(row) for *_, row in found["late"]), default=0)) > 20:
        lines.append(f"  Some keys speak {most} ms later than others: they begin sooner.")
    # An instrument that is out of tune is so in one key or by the same in all. One that is struck
    # has overtones that belong to no note, and every key tells another thing.
    clear = [cents for cents in found["cents"] if cents is not None]
    struck = len(clear) > 2 and all(
        sum(abs((one - other + 600) % 1200 - 600) < 50 for other in clear) <= len(clear) / 2
        for one in clear
    )
    round_ = any(found["still"]) and isinstance(instrument, Sfz) and bool(unending(instrument))
    rows = zip(*(found[name] for name in ("keys", "cents", "loud", "lasts", "still")), strict=True)
    for key, cents, loud, lasts, still in rows:
        # One key an octave away from the others is a sound with more overtones than root.
        cents = None if cents is None else cents + round(added(found["tune"], key, STRENGTHS[1]))
        far = 0 if cents is None else round(cents / 1200)
        off = "no clear pitch" if cents is None else f"{cents - 1200 * far:+d} cents"
        if far:
            off += f", heard {abs(far)} octaves {'up' if far > 0 else 'down'}"
        if struck and cents is not None:  # what it sounds, and not how far that is from its key
            near, over = divmod(round(100 * key + cents) + 50, 100)
            off = f"sounds {NAMES[near % 12]}{near // 12 - 1} {over - 50:+d}"
        wrong = cents is not None and abs(cents - 1200 * far) > 25 and not struck
        flag = "  <-- OUT OF TUNE" if wrong else ""
        flag += ", or a thing with no note: tuned=False" if wrong and far else ""
        name = f"{NAMES[key % 12]}{key // 12 - 1} ({key})"
        own = [added(found["even"], key, strength) for strength in STRENGTHS]
        loud = tuple(round(float(level), 1) for level in np.array(loud) + more + own)
        lines.append(f"  key {name:10} {off:15} {loud}  {_lasts(lasts, still, round_)}{flag}")
    if struck:
        lines.append(
            "  Each key has a pitch of its own, as what is struck does. `track.bend((0, -3))` tunes"
            " it three semitones lower: `transpose` only asks for another key."
        )
    if isinstance(instrument, Sfz) and inspect(instrument.path)["pieces"]:
        lines += odd(instrument, found["attack"])
    if cast.ready() and getattr(instrument, "tuned", True):
        chances = taken_for(instrument, found["keys"])
        who = [f"{name} {chance:.0%}" for name, chance in chances.items() if chance > WORTH]
        lines.append(f"  The ear takes it for: {', '.join(who[:3]) or 'nobody that it can name'}")
    if place := atlas.of(instrument):
        lines.append(atlas.table([place]))
    return "\n".join(lines)
