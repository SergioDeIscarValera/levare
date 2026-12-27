"""One image to read a piece by: waveform, loudness, spectrogram, form and tone."""

from itertools import batched, pairwise
from pathlib import Path

import numpy as np

from levare.aim import Aim, bands, of_genre
from levare.dsp import Audio, middle, spectra, tops
from levare.ear import WINDOW, short_term
from levare.engine import RATE
from levare.files import taped
from levare.score import Song
from levare.sheet import INK, Colour, Plot, Sheet, even_steps, heat
from levare.tape import wound

LEFT, WIDE = 56, 1128
WAVE, MARK, ITS_OWN = (195, 195, 195), (37, 125, 224), (181, 23, 158)
GENRES: dict[str, Colour] = {
    "electronic": (37, 125, 224),
    "rock": (244, 114, 48),
    "jazz": (0, 184, 148),
}


def _squeezed(values: Audio, wide: int, how: np.ufunc = np.add) -> Audio:
    """The last axis in `wide` columns: the mean of what falls in each one, or its highest."""
    count = values.shape[-1]
    starts = np.arange(wide) * count // wide
    out = how.reduceat(values, starts, axis=-1)
    return out / np.maximum(1, np.diff(starts, append=count)) if how is np.add else out


def _heard(mono: Audio, pitches: Audio) -> tuple[Audio, Audio]:
    """What sounds in each window: at some pitches, and in each of the twelve notes."""
    freqs = np.fft.rfftfreq(WINDOW, 1 / RATE)
    rows = np.searchsorted(freqs, pitches)
    inside = np.flatnonzero((freqs > 80) & (freqs < 4000))
    notes = np.zeros((len(inside), 12), np.float32)
    notes[np.arange(len(inside)), np.round(12 * np.log2(freqs[inside] / 440)).astype(int) % 12] = 1
    at_pitch, in_notes = [], []
    for some in batched(spectra(mono, WINDOW, around=True), 8):
        level = np.concatenate([np.abs(few) * (2 / WINDOW) for few in some])
        at_pitch.append(level[:, rows])
        in_notes.append(level[:, inside] @ notes)
    return np.concatenate(at_pitch).T, np.concatenate(in_notes).T


def _sections(song: Song | None, plots: list[Plot]) -> None:
    if not song:
        return
    first, starts = plots[0], [(name, song.seconds(beat)) for name, beat in song.sections]
    for (name, at), (_, after) in pairwise([*starts, ("", first.across[1])]):
        for plot in plots:
            plot.upright(at, MARK)
        room = float(first.x(after) - first.x(at)) - 8
        while name and first.sheet.width(name) > room:
            name = name[:-1]
        first.sheet.text(float(first.x(at)) + 5, first.top + 9, name, INK)


def _form(plot: Plot, notes: Audio) -> None:
    """How much each two seconds have the notes of each other."""
    hop = max(1, round(2 * RATE / WINDOW))
    chroma = notes[:, : notes.shape[1] // hop * hop].reshape(12, -1, hop).mean(2)
    chroma /= np.linalg.norm(chroma, axis=0) + 1e-9
    if count := chroma.shape[1]:
        cells = np.arange(plot.wide) * count // plot.wide
        alike = (chroma.T @ chroma)[np.ix_(cells[::-1], cells)]
        plot.fill(heat(2 * alike - 1))


def _tone(
    sheet: Sheet, audio: Audio, to: Aim | None, left: int, top: int, wide: int, high: int
) -> None:
    centres, found = bands(audio)
    if to and to.sides is not None:
        what, inks, against = to.name, {"the other": MARK}, {"the other": to.curve}
    else:
        own = {to.name: ITS_OWN} if to and to.name not in GENRES else {}
        what, inks = "genres", GENRES | own
        against = {genre: of_genre(genre).curve for genre in inks}
    curves = {"this piece": found} | against
    curves = {name: curve - curve.mean() for name, curve in curves.items()}
    # A silent file has no tone, and would push the genres out of sight.
    low = max(-60, min(curve.min() for curve in curves.values()))
    top_ = min(40, max(curve.max() for curve in curves.values()))
    pitch = np.log10(centres)
    plot = Plot(sheet, left, top, wide, high, (pitch[0], pitch[-1]), (low - 2, top_ + 2))
    plot.name(f"spectrum against {what}, dB")
    plot.beside(even_steps(*plot.up, 7), lines=True)
    ticks = {"50": 50, "100": 100, "200": 200, "500": 500, "1k": 1e3, "2k": 2e3, "5k": 5e3}
    ticks |= {"10k Hz": 1e4}
    plot.below(np.log10(list(ticks.values())), list(ticks))
    for index, (name, curve) in reversed(list(enumerate(curves.items()))):
        colour, dash = (inks[name], 4) if name in inks else (INK, 0)
        plot.line(pitch, curve, colour, 2 if dash else 3, dash)
        key = Plot(sheet, left + wide - 120, top + 12 + 20 * index, 26, 14, (0, 1), (0, 1))
        key.line(np.array([0, 1]), np.array([0.5, 0.5]), colour, 2 if dash else 3, dash)
        sheet.text(key.left + 34, key.top + 7, name)


def picture(
    path: Path,
    out: Path,
    song: Song | None = None,
    audio: Audio | None = None,
    to: Aim | None = None,
) -> Path:
    """`audio` is what the file holds, for who has it at hand, and `to` what it is to be like."""
    audio = taped(path) if audio is None else audio
    sheet = Sheet(1200, 800)
    span, mono = (0.0, audio.shape[1] / RATE), wound(middle(audio))
    wave = Plot(sheet, LEFT, 28, WIDE, 96, span, (-1, 1))
    loud = Plot(sheet, LEFT, 150, WIDE, 72, span, (-36, 0))
    pitch = Plot(sheet, LEFT, 250, WIDE, 236, span, (float(np.log10(30)), float(np.log10(16000))))
    form = Plot(sheet, LEFT, 530, 236, 236, span, span)

    wave.name("waveform")
    peaks = _squeezed(tops(mono, max(1, len(mono) // (4 * WIDE))), WIDE, np.maximum)
    wave.between(wave.y(peaks) - 0.5, wave.y(-peaks) + 0.5, WAVE)
    loud.name("loudness of the three seconds around, LUFS")
    loud.beside([-30, -20, -10], lines=True)
    times, levels = short_term(audio)
    loud.line(times, np.maximum(levels, -36), INK)
    pitch.name("spectrogram, over the seconds")
    pitch.beside([2, 3, 4], ["100 Hz", "1 kHz", "10 kHz"])
    power, notes = _heard(mono, np.geomspace(16000, 30, pitch.high))
    pitch.fill(heat((20 * np.log10(_squeezed(power, WIDE) + 1e-7) + 100) / 75))
    _sections(song, [wave, loud, pitch])
    form.name("form: stripes are returns")
    _form(form, notes)
    form.beside(even_steps(*span, 6))
    for plot, many in ((pitch, 12), (form, 6)):
        plot.below(even_steps(*span, many))
    _tone(sheet, audio, to, 350, 530, 834, 236)
    sheet.save(out)
    return out
