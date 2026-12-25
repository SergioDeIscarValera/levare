"""From a song file to a finished piece: render, mix, master, measure, export."""

import json
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import soundfile

from levare import ear
from levare.dynamics import Audio
from levare.engine import RATE, Sfz, render
from levare.mix import Desk, mixdown
from levare.score import Song
from levare.sounds import HOME, MANIFEST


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


def _flac(path: Path, audio: Audio) -> None:
    soundfile.write(path, (audio.T * 0.5).clip(-1, 1), RATE)


def export_mp3(master: Path, title: str, ceiling: float) -> Path:
    """The master as an MP3 under the same ceiling: what the codec leaves out moves the peaks."""
    out, gain = master.with_suffix(".mp3"), 0.0
    for _ in range(4):
        command: list[str | Path] = ["ffmpeg", "-v", "error", "-y", "-i", master]
        command += ["-af", f"volume={gain:.2f}dB", "-metadata", f"title={title}"]
        subprocess.run([*command, "-b:a", "320k", out], check=True)
        over = ear.levels(out)["peak"] - ceiling
        if over <= 0:
            break
        gain -= over + 0.05
    return out


def produce(song: Song, desk: Desk, folder: Path | str, lead: str = "", stems: bool = True) -> bool:
    """Writes the piece in the folder and says what it measures. True when nothing failed."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    if odd := set(desk.channels) ^ set(song.tracks):
        raise ValueError(f"a track without a channel, or a channel without a track: {odd}")
    begun = time.monotonic()
    takes = render(song)
    played = time.monotonic()
    mixed = mixdown(song, desk, takes)
    print(f"[mix] played in {played - begun:.0f} s, mixed in {time.monotonic() - played:.0f} s")
    name = "".join(c if c.isalnum() else "-" for c in song.title.lower()).strip("-")
    path = folder / f"{name}.wav"
    soundfile.write(path, mixed.master.T, RATE, subtype="PCM_24")
    export_mp3(path, song.title, desk.master.ceiling)
    if stems:
        (folder / "stems").mkdir(exist_ok=True)
        parts = mixed.stems | {f"return-{name}": audio for name, audio in mixed.returns.items()}
        with ThreadPoolExecutor(6) as pool:
            files = [folder / "stems" / f"{part}.flac" for part in parts]
            list(pool.map(_flac, files, parts.values()))
        (folder / "midi").mkdir(exist_ok=True)
        for part, track in song.tracks.items():
            (folder / "midi" / f"{part}.mid").write_bytes(song.midi(track))
    found = ear.score_findings(song)
    found += ear.measure(path, desk.master.genre, desk.master.lufs, desk.master.ceiling)
    ear.picture(path, folder / f"{name}.png", song)
    for finding in found:
        print(f"[{finding.level:4}] {finding.check}: {finding.said}")
    print(
        "[form]", "  ".join(f"{n} {level}" for n, level in ear.compare_sections(mixed.master, song))
    )
    if lead:
        covers = [f"{n} {share}%" for n, share in ear.masking(mixed.stems, lead)[:5]]
        print(f"[mask] over {lead} in its own bands: {'  '.join(covers)}")
    named = to_credit(song)
    (folder / "credits.txt").write_text("\n".join(named) + "\n" if named else "Nobody to credit.\n")
    print(f"[done] {path} in {time.monotonic() - begun:.0f} s")
    return all(f.level != "fail" for f in found)
