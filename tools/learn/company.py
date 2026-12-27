"""Makes music of which it is known who plays: ten seconds of real arrangements, played by several
libraries, mixed as they come and heard by the network. It is what teaches `cast.py` to name
somebody who does not play alone.

uv run python tools/learn/company.py FOLDER [MANY]

The folder holds `clean_midi`, of the Lakh MIDI Dataset (CC BY 4.0), and `GeneralUser-GS.sf2`, of
S. Christian Collins, that plays the 128 instruments of General MIDI. `tinysoundfont` plays it and
is no dependency of this project: `uv pip install --no-deps tinysoundfont`, for it also asks for
PyAudio, that nothing here needs. Half of the parts are played by the libraries of Levare.

It writes `company-N.npz`, a hundred windows in each and eight mixes of each window: what the
network makes of them, and who is there (1), who is not (0) and who may be (-1).
"""

import io
import random
import sys
import tempfile
from collections.abc import Iterator
from functools import cache
from pathlib import Path
from typing import Any

import mido
import numpy as np
import soundfile
from scipy.signal import butter, fftconvolve, sosfilt

from levare import cast, engine
from levare.aside import aside
from levare.engine import RATE, Sfz, Surge, facts
from levare.errors import LevareError
from levare.sounds import HOME

type Table = Any
type Part = list[tuple[float, float, int, int]]  # from when, how long, key and strength
type Window = dict[tuple[int, int], Part]  # by channel and program

LONG = 10.24  # seconds
SIZE = round(LONG * RATE)
WINDOWS, MIXES, PARTS = 100, 8, 12
DRUMS = 9  # the channel
THERE, FAINT = -15, -32  # dB under the mix: it plays, and nobody could say
MANY = ((1, 2, 3, 4, 5, 6), (0.22, 0.26, 0.2, 0.15, 0.1, 0.07))  # how many play, and how often

# Of each program of General MIDI, who it is, and who else it could be taken for.
PROGRAMS: dict[int, tuple[str, str]] = {
    **dict.fromkeys(range(4), ("piano", "")),
    **dict.fromkeys((4, 5), ("piano, electric piano", "")),
    **{6: ("harpsichord", "piano"), 7: ("", "harpsichord, piano, electric piano, guitar, synth")},
    **dict.fromkeys(range(8, 14), ("mallets", "")),
    **{14: ("bells", "mallets"), 15: ("", "harpsichord, guitar, mallets, piano, harp")},
    **dict.fromkeys(range(16, 21), ("organ", "")),
    **{21: ("accordion", "organ"), 22: ("harmonica", ""), 23: ("accordion", "organ")},
    **dict.fromkeys((24, 25), ("guitar", "")),
    **dict.fromkeys(range(26, 32), ("guitar, electric guitar", "")),
    **{40: ("strings", ""), 41: ("strings", "cello"), 42: ("cello", "strings")},
    **{43: ("", "cello, strings"), 44: ("strings", ""), 45: ("", "strings, harp, guitar")},
    **{46: ("harp", ""), 47: ("timpani", ""), 48: ("strings", ""), 49: ("strings", "")},
    **dict.fromkeys((50, 51), ("strings", "synth")),
    **dict.fromkeys((52, 53, 54), ("choir", "synth")),
    **{55: ("", "strings, trumpet, trombone, synth"), 56: ("trumpet", ""), 57: ("trombone", "")},
    **{58: ("tuba", "trombone, horn"), 59: ("trumpet", ""), 60: ("horn", "trombone")},
    **{61: ("", "trumpet, trombone, horn, sax")},
    **dict.fromkeys((62, 63), ("synth", "trumpet, trombone")),
    **dict.fromkeys(range(64, 68), ("sax", "")),
    **{68: ("oboe", ""), 69: ("oboe", ""), 70: ("bassoon", ""), 71: ("clarinet", "")},
    **dict.fromkeys(range(72, 80), ("flute", "")),
    **dict.fromkeys(range(80, 104), ("synth", "")),
    **{104: ("sitar", ""), 105: ("banjo", ""), 109: ("bagpipes", ""), 110: ("strings", "")},
    **dict.fromkeys((106, 107, 108), ("", "banjo, guitar, harp, mallets, sitar, mandolin")),
    **{111: ("", "oboe"), 114: ("steelpan", "mallets")},
}  # fmt: skip
# Arrangements are guitar, piano and strings: more than half of the parts go to one of these, all
# of them as often.
SWAPS = (
    (0, 1, 2, 3), (4, 5), (6,), range(8, 14), (14,), range(16, 21), (21, 23), (22,), (24, 25),
    (26, 27, 28), (29, 30), (40, 110), (42,), (46,), (47,), (48, 49, 50), (52, 53, 54), (56, 59),
    (57,), (58,), (60,), range(64, 68), (68, 69), (70,), (71,), (72, 73, 74, 75, 79),
    range(80, 88), range(88, 96), (104,), (105,), (109,), (114,),
)  # fmt: skip
SAMPLED = {
    "harp": ("VSCO-2-CE-1.1.0/Harp", "Concert Harp", "Folk Harp"),
    "harpsichord": (
        *("Harpsichord, English - Normal", "Harpsichord, English - Lute", "Harpsichord, Unk"),
        *("Harpsichord, Flemish - 4'", "Harpsichord, Flemish - 8'", "Harpsichord, Flemish - Full"),
        *("Harpsichord, French", "Harpsichord, Italian"),
    ),
    "timpani": ("Timpani 1 - Hit", "VSCO-2-CE-1.1.0/Timpani.sfz"),
    "bells": ("Tubular Bells 1", "Tubular Bells 2", "VSCO-2-CE-1.1.0/TubularBells"),
    "mallets": (
        *("Xylophone - Hard Mallets", "Xylophone - Medium Mallets", "Balafon - Soft Mallet"),
        *("Vibraphone - Hard Mallets", "Vibraphone - Soft Mallets", "Struck Idiophones/Marimba"),
        *("VSCO-2-CE-1.1.0/Marimba", "VSCO-2-CE-1.1.0/Glockenspiel"),
        "Struck Idiophones/Glockenspiel.sfz",
    ),
    "piano": (
        *("Grand Piano, Kawai.sfz", "Grand Piano, Steinway B", "Upright Piano, Knight"),
        *("Upright Piano, Yamaha", "VSUpright1", "salamander"),
    ),
    "piano, electric piano": ("TX81Z - FM Piano", "jRhodes3d-mono.sfz", "jRhodes3d-st.sfz"),
    "guitar": ("Shinyguitar/Programs/main.sfz", "SpanishClassicalGuitar"),
    "guitar, electric guitar": (
        *("EGuitarFSBS-clean bridge 20260807", "EGuitarFSBS-dist1", "04-green_twang"),
        *("10-combo_twang", "05-green_staccato", "07-black_twang", "08-black_staccato"),
        "emily_clean",
    ),
    "flute": (
        *("FluteSusNV", "FluteSusVib", "FluteExpVib", "PiccoloSus", "Ocarina, Typical - SusVib"),
        *("Baroque Alto Recorder - SusVib", "Baroque Tenor Recorder - Sustain"),
    ),
    "strings": (
        *("SViolinVib.sfz", "ViolaEnsSusVib.sfz", "ViolinEnsSusVib.sfz"),
        *("ViolinEnsTrem", "ViolinEnsSpic"),
    ),
    "cello": ("CelloEnsSusVib.sfz", "CelloEnsSpic"),
    "sax": (
        *("Tenor Saxophone - Vibrato", "Tenor Saxophone - Non-Vibrato", "Saxello - Vibrato"),
        *("Saxello - Non-Vibrato", "Weresax/Programs/Sax.sfz"),
    ),
    "organ": (
        *("Pipe Organ - Quiet.sfz", "Pipe Organ - Loud.sfz", "OrganLoud.sfz", "OrganQuiet.sfz"),
        *("Renaissance Organ - Full", "Renaissance Organ - 4'.sfz", "Renaissance Organ - 8'"),
    ),
    "clarinet": ("ClarinetSus", "ClarinetStac"),
    "oboe": ("OboeSusVib", "OboeSusNV"),
    "bassoon": ("BassoonVib", "BassoonSus"),
    "horn": ("FHornSus", "FHornStac", "FHornMute"),
    "tuba": ("TubaSus", "TubaStac"),
    "trumpet": ("TrumpetSus.sfz", "TrumpetSusVib", "TrumpetStac", "TrumpetHarmonMuteSus"),
    "trombone": ("TromboneSus", "TromboneVib", "TromboneStac"),
    "harmonica": (
        *("Harmonica-Hohner-Special20-C - Normal", "Harmonica-Hohner-Special20-F - Vib"),
        *("Harmonica-Hohner-Super64 - Normal", "Harmonica-Hohner-Super64 - Vib"),
    ),
}
MAYBE = {"cello": "strings", "strings": "cello", "bells": "mallets"}
SYNTHS = ("Leads", "Pads", "Plucks", "Keys", "Synths", "Polysynths", "Chords")
NAMES = sorted(
    {name for yes, maybe in PROGRAMS.values() for name in f"{yes}, {maybe}".split(", ") if name}
)


def windows(path: Path) -> Iterator[Window]:
    """Up to three stretches of an arrangement where two or more play besides the drums and bass."""
    dice, now, programs = random.Random(str(path)), 0.0, [0] * 16
    begun: dict[tuple[int, int], tuple[float, int, int]] = {}
    notes = []
    for message in mido.MidiFile(path, clip=True):
        now += message.time
        if message.type == "program_change":
            programs[message.channel] = message.program
        elif message.type in ("note_on", "note_off"):
            at = message.channel, message.note
            if message.type == "note_on" and message.velocity:
                begun[at] = now, message.velocity, programs[message.channel]
            elif at in begun:
                start, strength, program = begun.pop(at)
                notes.append((start, now, message.note, strength, message.channel, program))
    last = max((start for start, *_ in notes), default=0.0)
    for _ in range(3 if last > 30 else 0):
        begin, found = dice.uniform(5, last - LONG), dict[tuple[int, int], Part]()
        for start, stop, key, strength, channel, program in notes:
            if start < begin + LONG - 0.3 and stop > begin + 0.05:
                here = max(start, begin)
                length = max(0.05, min(stop, begin + LONG) - here)
                found.setdefault((channel, program), []).append(
                    (here - begin, length, key, strength)
                )
        found = {who: part for who, part in found.items() if len(part) >= 3}
        if len(parts(found)) > 1:
            yield found


def parts(window: Window) -> list[Part]:
    return [part for who, part in window.items() if who[0] != DRUMS and not 32 <= who[1] < 40]


def level(audio: Table) -> float:
    return float(10 * np.log10((audio**2).mean() + 1e-12))


class GeneralMidi:
    """The 128 instruments, that one file plays."""

    def __init__(self, path: Path) -> None:
        import tinysoundfont

        self.synth = tinysoundfont.Synth(samplerate=RATE, gain=-6)
        self.font = self.synth.sfload(str(path))

    def __call__(self, part: Part, program: int, drums: bool = False) -> Table:
        synth, channel = self.synth, DRUMS if drums else 0
        synth.sounds_off()
        bank = 128 if drums else 0
        synth.program_select(channel, self.font, bank, 0 if drums else program, drums)
        turns = [(start, 1, key, strength) for start, _, key, strength in part]
        turns += [(start + length, 0, key, 0) for start, length, key, _ in part]
        out, at = [], 0
        for when, on, key, strength in [*sorted(turns), (LONG, 0, 0, 0)]:
            here = min(round(when * RATE), SIZE)
            if here > at:
                out.append(np.frombuffer(synth.generate(here - at), np.float32).copy())
                at = here
            if on:
                synth.noteon(channel, key, strength)
            else:
                synth.noteoff(channel, key)
        return np.concatenate(out).reshape(-1, 2).mean(1)


def sampled(part: Part, name: str, synth: bool) -> Table:
    """The same part by an instrument of Levare, in the octave where it has more of its keys."""
    kind = Surge(name) if synth else Sfz(name)
    low, *_, high = [36, 84] if synth else sorted(facts(kind)["keys"])
    keys = np.array([key for _, _, key, _ in part])

    def off(by: int) -> float:
        out = ((keys + by < low - 1) | (keys + by > high + 1)).sum()
        return out * 100 + abs(by) + 30 * (abs(np.median(keys) + by - (low + high) / 2) > 18)

    by = min(range(-48, 60, 12), key=off)
    turns = [(start, 1, key + by, strength) for start, _, key, strength in part]
    turns += [(start + length, 0, key + by, 0) for start, length, key, _ in part]
    track, at = mido.MidiTrack(), 0
    for when, on, key, strength in sorted(turns):
        if 0 < key < 127:
            tick = round(when * 960)
            what = "note_on" if on else "note_off"
            track.append(mido.Message(what, note=key, velocity=strength, time=tick - at))
            at = tick
    file, kept = mido.MidiFile(ticks_per_beat=480, tracks=[track]), io.BytesIO()
    file.save(file=kept)
    with tempfile.TemporaryDirectory() as folder:
        out = Path(folder) / "part.wav"
        if isinstance(kind, Surge):
            engine._surge(kind, kept.getvalue(), LONG, out)
        else:
            engine._sfizz(kind.path, kept.getvalue(), out)
        audio, _ = soundfile.read(out, dtype="float32", always_2d=True)
    return np.pad(audio.mean(1)[:SIZE], (0, max(0, SIZE - len(audio))))


@cache
def _patches() -> list[Path]:
    return [p for p in (HOME.parent / "surge").rglob("*.fxp") if set(SYNTHS) & set(p.parts)]


def played(window: Window, general: GeneralMidi, dice: Any) -> list[tuple[str, str, Table]]:
    """The parts of a window, some of them more than once, each by whoever it falls to."""
    patches = _patches()
    some, out = parts(window), []
    for number in range(PARTS):
        part = some[number % len(some)]
        try:
            if number % 3 == 2:
                swap = SWAPS[dice.integers(len(SWAPS))]
                own = list(window)[number % len(window)][1]
                program = own if dice.random() < 0.4 else int(dice.choice(list(swap)))
                if program not in PROGRAMS:
                    continue
                who, maybe = PROGRAMS[program]
                audio = general(part, program)
            elif dice.random() < 0.15:
                who, maybe = "synth", ""
                patch = patches[dice.integers(len(patches))]
                audio = sampled(part, "/".join(patch.with_suffix("").parts[-3:]), True)
            else:
                who = str(dice.choice(list(SAMPLED)))
                maybe = MAYBE.get(who, "")
                audio = sampled(part, str(dice.choice(SAMPLED[who])), False)
        except LevareError as error:
            print(f"  left out: {str(error).splitlines()[0]}")
            continue
        if level(audio) > -70:
            out.append((who, maybe, audio * 10 ** (-level(audio) / 20)))
    return out


def worn(mix: Table, dice: Any) -> Table:
    """What happens to music between who plays and who hears: a room, a filter, too much level."""

    def through(kind: str, hz: float, audio: Table) -> Table:
        return sosfilt(butter(2, hz, kind, fs=RATE, output="sos"), audio)

    if dice.random() < 0.6:
        size = int(dice.uniform(0.2, 2.5) * RATE)
        room = dice.standard_normal(size) * 10 ** (-3 * np.arange(size) / size)
        wet = fftconvolve(mix, through("low", dice.uniform(2000, 9000), room))[:SIZE]
        mix = mix + wet * 10 ** ((level(mix) - level(wet) + dice.uniform(-22, -4)) / 20)
    if dice.random() < 0.35:
        mix = through("low", dice.uniform(2500, 14000), mix)
    if dice.random() < 0.35:
        mix = through("high", dice.uniform(60, 350), mix)
    if dice.random() < 0.2:
        mix = np.tanh(mix / np.abs(mix).max() * dice.uniform(1.5, 6))
    return mix


def mixed(
    window: Window, there: list[tuple[str, str, Table]], general: GeneralMidi, dice: Any
) -> tuple[Table, Table]:
    """Some of the parts at the levels that fall to them, and who is in them."""
    many = int(dice.choice(MANY[0], p=MANY[1]))
    order = dice.permutation(len(there))[:many]
    some = [
        (who, maybe, audio * 10 ** (-dice.uniform(0, 16) / 20))
        for who, maybe, audio in (there[i] for i in order)
    ]
    mix = np.sum([audio for _, _, audio in some], 0)
    whole, said = level(mix), np.zeros(len(NAMES), np.int8)
    loudest = dict[str, float]()
    for who, _, audio in some:
        loudest[who] = max(level(audio) - whole, loudest.get(who, -99))
    for who, maybe, _ in some:
        unsure = f"{maybe}, {who}" if FAINT < loudest[who] <= THERE else maybe
        for name in filter(None, unsure.split(", ")):
            said[NAMES.index(name)] = said[NAMES.index(name)] or -1
    for who, far in loudest.items():
        if far > THERE:
            said[[NAMES.index(name) for name in who.split(", ") if name]] = 1
    # What stays of the drums and the bass when they are taken out, or all of them.
    for drums, often in ((True, 0.3), (False, 0.25)):
        those = [
            (part, program)
            for (channel, program), part in window.items()
            if (channel == DRUMS if drums else channel != DRUMS and 32 <= program < 40)
        ]
        if those and dice.random() < often:
            audio = general(*those[0], drums)
            if level(audio) > -70:
                mix = mix + audio * 10 ** ((whole + dice.uniform(-18, 2) - level(audio)) / 20)
    return worn(mix, dice), said


def main(folder: Path, many: int) -> None:
    files = sorted((folder / "clean_midi").rglob("*.mid"))
    random.Random(1).shuffle(files)
    cast._known()
    _patches()

    def batch(number: str) -> tuple[Table, Table]:
        dice, general = np.random.default_rng(int(number)), GeneralMidi(font)
        rows, said = [], []
        for path in files[int(number) :: many]:
            try:
                found = list(windows(path))
            except (OSError, ValueError, EOFError, KeyError, IndexError):
                continue  # many of these files are broken
            for window in found:
                there = played(window, general, dice)
                for _ in range(MIXES if there else 0):
                    audio, who = mixed(window, there, general, dice)
                    mono = np.pad(audio / np.abs(audio).max(), (0, cast.SIZE)).astype(np.float32)
                    rows.append(cast.features(cast.seen(mono)).mean(1))
                    said.append(who)
            if len(rows) >= WINDOWS * MIXES:
                break
        return np.stack(rows), np.stack(said)

    font = folder / "GeneralUser-GS.sf2"
    for number, (rows, said) in aside(batch, map(str, range(many)), 6):
        kept = {"rows": rows.astype(np.float16), "said": said, "names": np.array(NAMES)}
        np.savez_compressed(folder / f"company-{number}.npz", **kept)
        print(f"{number}: {len(rows)} mixes, {int((said > 0).sum())} names")


if __name__ == "__main__":
    main(Path(sys.argv[1]), int(sys.argv[2]) if len(sys.argv) > 2 else 12)
