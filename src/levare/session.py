"""From a song file to a finished piece: render, mix, master, measure, export."""

import json
import subprocess
import time
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
from typing import Any

import numpy as np
import soundfile

from levare import atlas, balance, ear, feel, files, square
from levare.dsp import Audio
from levare.engine import (
    RATE,
    Sfz,
    facts,
    outlasting,
    render,
    unanswered,
    unending,
    unplayable,
)
from levare.errors import LevareError
from levare.film import Film, dressed, nearest
from levare.hear import followed
from levare.midi import whole
from levare.mix import Desk, mixdown
from levare.picture import picture
from levare.score import NAMES, Song
from levare.sounds import HOME, MANIFEST
from levare.tape import BLOCK, Tape


def to_credit(song: Song) -> list[str]:
    """Who has to be named when the piece is published, by the licences of its samples."""
    manifest = json.loads(MANIFEST.read_text())
    used = {
        str(t.instrument.path.relative_to(HOME)).split("/")[0]
        for t in song.tracks.values()
        if isinstance(t.instrument, Sfz)
    }
    used |= song.sources
    return sorted(
        f"{manifest[n]['credit']} ({manifest[n]['licence']})"
        for n in used
        if "credit" in manifest.get(n, {})
    )


class Stems:
    """Writes each part when the desk lets go of it. Where the piece ends is not known until it is
    mastered, so what comes after its last note waits on a tape."""

    def __init__(self, folder: Path, sure: int) -> None:
        folder.mkdir(exist_ok=True)
        self.folder, self.sure = folder, sure
        self.open: dict[str, tuple[soundfile.SoundFile, Audio]] = {}

    def take(self, name: str, audio: Audio) -> None:
        file = soundfile.SoundFile(self.folder / f"{name}.flac", "w", RATE, 2, "PCM_16")
        _write(file, audio, 0, self.sure)
        rest: Any = Tape((2, max(0, audio.shape[1] - self.sure)))
        for at in range(0, rest.shape[1], BLOCK):
            rest[:, at : at + BLOCK] = audio[:, self.sure + at : self.sure + at + BLOCK]
        self.open[name] = file, rest

    def close(self, end: int) -> None:
        for name, (file, rest) in self.open.items():
            _write(file, rest, 0, end - self.sure)
            file.close()
            if end < self.sure:
                path = self.folder / f"{name}.flac"
                whole, _ = soundfile.read(path, frames=end, dtype="int16")
                soundfile.write(path, whole, RATE)


def _write(file: soundfile.SoundFile, audio: Audio, start: int, stop: int) -> None:
    for at in range(start, min(stop, audio.shape[1]), BLOCK):
        file.write(_halved(audio[:, at : min(at + BLOCK, stop)]))


def _halved(audio: Audio) -> Audio:
    """In 16 bits and at half its height: a part alone may be louder than the master that held it
    down."""
    if not audio.any():
        return np.zeros(audio.shape[::-1], np.int16)
    return np.rint(audio.clip(-2, 2) * (32767 / 2)).astype(np.int16).T


def export_mp3(master: Path, title: str, ceiling: float) -> Path:
    """The master as an MP3 under the same ceiling: what the codec leaves out moves the peaks."""
    out, gain = master.with_suffix(".mp3"), 0.0
    for _ in range(4):
        command: list[str | Path] = ["ffmpeg", "-v", "error", "-y", "-i", master]
        command += ["-af", f"volume={gain:.2f}dB", "-metadata", f"title={title}"]
        subprocess.run([*command, "-b:a", "320k", out], check=True)
        over = files.levels(out)["peak"] - ceiling
        if over <= 0:
            break
        gain -= over + 0.05
    return out


SEEN = 0.07  # seconds: further from a cut than this, what begins is not with it


def _watched(film: Film | None, song: Song) -> list[ear.Finding]:
    """What the music does not see of the film."""
    if not film or not film.beats:
        return []
    far = nearest(film, song)
    out = []
    if quiet := [n for n in film.beats if far[n] > SEEN]:
        places = ", ".join(f"{n} on beat {film.beats[n]:g}" for n in quiet)
        out.append(ear.Finding("warn", "film", f"nothing begins with {places}"))
    else:
        worst = 1000 * max(far[n] for n in film.beats)
        said = f"something begins with each of the {len(film.beats)} on a beat, {worst:.0f} ms away"
        out.append(ear.Finding("ok", "film", f"{said} at most"))
    if loose := [n for n in film.cuts if n not in film.beats]:
        places = ", ".join(f"{n} at beat {film.beat(film.cuts[n].second):.2f}"
                           + (", and something begins there" if far[n] <= SEEN else "")
                           for n in loose)  # fmt: skip
        out.append(ear.Finding("ok", "film", f"on no beat: {places}"))
    return out


def _too_long(song: Song) -> list[ear.Finding]:
    """The notes that go on for longer than their recording does, where it could not be looped."""
    out = []
    for name, track in song.tracks.items():
        kind, long = track.instrument, outlasting(song, track)
        if long and isinstance(kind, Sfz) and not unending(kind):
            pitch, (asked, lasts) = max(long.items(), key=lambda said: said[1])
            said = f"{name} holds {NAMES[pitch % 12]}{pitch // 12 - 1} for {asked:.1f} s, and its"
            said += f" recording is good for {lasts:.1f}. Play it again before that"
            out.append(ear.Finding("warn", "long", said))
    return out


def _unanswered(song: Song) -> list[ear.Finding]:
    """The curves that nobody hears."""
    out = []
    for name, track in song.tracks.items():
        if said := unanswered(track):
            hint = ". `fx.swell` in its channel makes a held note grow" if track.controls else ""
            out.append(ear.Finding("warn", "controls", f"{name}: {said}{hint}"))
    return out


def _lowest(song: Song) -> float:
    """The frequency where the lowest part lives, but for its few deepest notes: under it there is
    nothing to miss."""
    lows = [
        float(np.percentile([note.pitch for note in track.notes], 10))
        for track in song.tracks.values()
        if track.notes and getattr(track.instrument, "tuned", True)
    ]
    return float(440 * 2 ** ((min(lows, default=0) - 69) / 12))


def _say(found: list[ear.Finding]) -> None:
    for finding in found:
        print(f"[{finding.level:4}] {finding.check}: {finding.said}")


def read(
    song: Song,
    desk: Desk,
    folder: Path | str,
    lead: str | Sequence[str] = (),
    stems: bool = True,
    film: Film | None = None,
) -> bool:
    """What `produce` can say without playing anything: `levare feel` puts it in its place."""
    desk, found = fitted(song, desk), [*ear.score_findings(song), *_watched(film, song)]
    found += [*_too_long(song), *_unanswered(song)]
    for name, track in song.tracks.items():
        if isinstance(track.instrument, Sfz):
            shift = track.instrument.transpose + facts(track.instrument)["octave"]
            if missing := unplayable(track, shift):
                found.append(ear.Finding("fail", "range", f"{name}: {missing}"))
    _say(found)
    print(feel.told(song, feel.strips(song, lead, desk=desk)))
    if some := atlas.cast(song):
        print(f"\n{atlas.table(some)}")
    if signs := square.told(song):
        print(f"\n{signs}")
    return all(f.level != "fail" for f in found)


def fitted(song: Song, desk: Desk) -> Desk:
    """The desk for what plays. A channel that nobody plays in does no harm; a part without one
    does, and it may be one that nobody wrote: a drummer hits what is there."""
    if left := [name for name in song.tracks if name not in desk.channels]:
        spare = [name for name in desk.channels if name not in song.tracks]
        also = f" The desk has {', '.join(spare)}, that nobody plays." if spare else ""
        raise LevareError(
            f"{', '.join(left)} without a channel in the desk: give one to each. A human drummer"
            f' brings the pieces that you do not name, and "-" keeps one silent.{also}'
        )
    if wrong := desk.wrong(song):
        raise LevareError(wrong)
    _ = desk.master.aim  # a genre or a file that is not there
    plays = {name: channel for name, channel in desk.channels.items() if name in song.tracks}
    ducks = {n: duck for n, duck in desk.ducks.items() if n in plays and duck.by in plays}
    return replace(desk, channels=plays, ducks=ducks)


def produce(
    song: Song,
    desk: Desk,
    folder: Path | str,
    lead: str | Sequence[str] = (),
    stems: bool = True,
    film: Film | None = None,
) -> bool:
    """Writes the piece in the folder and says what it measures. True when nothing failed. With a
    film, that film with the music on it too."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    desk = fitted(song, desk)
    begun = time.monotonic()
    takes = render(song)
    played = time.monotonic()
    last = max(note.start for track in song.tracks.values() for note in track.notes)
    shelf = Stems(folder / "stems", round(song.seconds(last) * RATE)) if stems else None
    heard: dict[str, Audio] = {}
    stirs: dict[str, Audio] = {}

    def taker(part: str, audio: Audio) -> None:
        if shelf:
            shelf.take(part, audio)
        if part in desk.channels:
            stirs[part] = balance.excites(audio)
        if lead and part in desk.channels:
            heard[part] = ear.presence(audio)

    mixed = mixdown(song, desk, takes, taker)
    how, master = desk.master, mixed.master
    print(f"[mix] played in {played - begun:.0f} s, mixed in {time.monotonic() - played:.0f} s")
    name = "".join(c if c.isalnum() else "-" for c in song.title.lower()).strip("-")
    path = folder / f"{name}.wav"
    files.save(path, master, "PCM_24")
    with ThreadPoolExecutor(3) as pool:
        waiting = [
            pool.submit(export_mp3, path, song.title, how.ceiling),
            pool.submit(picture, path, folder / f"{name}.png", song, master, how.aim),
        ]
        measured = pool.submit(
            ear.measure, path, how.aim, how.loud, how.ceiling, master, _lowest(song),
            lambda low, high: balance.living(stirs, low, high),
        )  # fmt: skip
        if film:
            waiting.append(
                pool.submit(dressed, film, master, path, max(how.loud, -16), how.ceiling)
            )
        if shelf:
            shelf.close(master.shape[1])
            (folder / "midi").mkdir(exist_ok=True)
            # A part that is no longer in the piece would be taken for one that is.
            for old in [*(folder / "stems").glob("*.flac"), *(folder / "midi").glob("*.mid")]:
                if old.stem.removeprefix("return-") not in {*desk.channels, *desk.returns}:
                    old.unlink()
            for part, track in song.tracks.items():
                (folder / "midi" / f"{part}.mid").write_bytes(song.midi(track))
            (folder / f"{name}.mid").write_bytes(whole(song))
        rows = feel.strips(song, lead, master)
        if tune := [note for part in feel.leads(lead) for note in song.tracks[part].notes]:
            rows["clear"] = followed(song, tune, master)
        done = [work.result() for work in waiting]
        found = [*ear.score_findings(song), *_watched(film, song), *_too_long(song)]
        found += [*_unanswered(song), *measured.result()]
    wrong = balance.complaints(song, stirs, mixed.balance)
    found += [ear.Finding("warn", "balance", said) for said in wrong]
    _say(found)
    if film:
        print(f"[film] {done[-1]}")
    print(feel.told(song, rows))
    print("\n" + balance.told(song, stirs, mixed.balance), end="\n\n")
    print("[form]", "  ".join(f"{n} {level}" for n, level in ear.compare_sections(master, song)))
    for part in feel.leads(lead):
        covers = [f"{n} {share}%" for n, share in ear.masking(heard, part)[:5]]
        print(f"[mask] over {part} in its own bands: {'  '.join(covers)}")
    named = to_credit(song)
    (folder / "credits.txt").write_text("\n".join(named) + "\n" if named else "Nobody to credit.\n")
    minutes, seconds = divmod(round(master.shape[1] / RATE), 60)
    spent = time.monotonic() - begun
    print(f"[done] {path}, {minutes}:{seconds:02d} long, in {spent:.0f} s")
    return all(f.level != "fail" for f in found)
