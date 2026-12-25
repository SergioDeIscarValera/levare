"""Puts in place what Levare plays with: the sfizz sampler, Surge XT and the sound libraries.

Everything is pinned, nothing asks for administrator rights, and what is ready is left alone.
"""

import os
import platform
import shutil
import subprocess
import sys
import tarfile
from importlib.util import find_spec
from pathlib import Path

import numpy as np

from levare import sounds
from levare.engine import CACHE, SFIZZ, SURGE, Instrument, RenderError, Sfz, Surge, render
from levare.errors import LevareError
from levare.score import Song
from levare.sounds import ROOT, Say

SFIZZ_REPOSITORY = "https://github.com/sfztools/sfizz.git"
# The last commit before its loader was rewritten. Run the evals before you move it.
SFIZZ_COMMIT = "85a71de0a7a7751d2948815494adb8ab15e492d4"
SFIZZ_OPTIONS = {
    "CMAKE_BUILD_TYPE": "Release",
    "SFIZZ_JACK": "OFF",
    "SFIZZ_SHARED": "OFF",
    "SFIZZ_RENDER": "ON",
    "SFIZZ_UNRANDOMIZE": "OFF",
}
SURGE_URL = (
    "https://github.com/surge-synthesizer/releases-xt/releases/download/1.3.4/"
    "surge-xt-linux-x86_64-1.3.4.tar.gz"
)
SURGE_SHA = "fdd578eea384f5ec1b40cd26936b213dc75438a18a787b21227f941d2a680ecd"
SURGE_DATA = Path.home() / ".local" / "share" / "surge-xt"
BUILD = CACHE.parent / "build"
PROOF = "salamander"  # always there, to play the note that proves the sampler works


class SetupError(LevareError):
    pass


def missing(asked: tuple[str, ...] = ("git", "c++", "ffmpeg")) -> list[str]:
    return [tool for tool in asked if not shutil.which(tool)]


def _run(*command: str | Path) -> None:
    done = subprocess.run(command, check=False, capture_output=True, text=True)
    if done.returncode:
        said = (done.stderr + done.stdout).strip()[-1500:]
        raise SetupError(f"{' '.join(map(str, command[:4]))}... failed:\n{said}")


def install_sfizz() -> None:
    import cmake
    import ninja

    source, build = BUILD / "sfizz", BUILD / "sfizz" / "build"
    if not source.exists():
        _run("git", "clone", "-q", "--filter=blob:none", SFIZZ_REPOSITORY, source)
    _run("git", "-C", source, "checkout", "-q", SFIZZ_COMMIT)
    submodules = ("submodule", "update", "-q", "--init", "--recursive", "--depth", "1")
    _run("git", "-C", source, *submodules)
    options = [f"-D{name}={value}" for name, value in SFIZZ_OPTIONS.items()]
    make = Path(ninja.BIN_DIR) / "ninja"
    options.append(f"-DCMAKE_MAKE_PROGRAM={make}")
    _run(Path(cmake.CMAKE_BIN_DIR) / "cmake", "-G", "Ninja", "-S", source, "-B", build, *options)
    _run(make, "-C", build, "-j", str(max(1, (os.cpu_count() or 2) // 2)))
    SFIZZ.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(build / "clients" / "sfizz_render", SFIZZ)


def install_surge(say: Say) -> None:
    BUILD.mkdir(parents=True, exist_ok=True)
    archive = BUILD / "surge.tar.gz"
    if (found := sounds.download(SURGE_URL, archive, say)) != SURGE_SHA:
        archive.unlink()
        raise SetupError(f"Surge XT: expected sha256 {SURGE_SHA}, got {found}")
    with tarfile.open(archive) as bundle:
        bundle.extractall(ROOT / "surge", filter="data")
    archive.unlink()


def link_surge_data() -> None:
    """Surge looks for its factory patches and wavetables in one place only."""
    if not SURGE_DATA.exists():
        SURGE_DATA.unlink(missing_ok=True)
        SURGE_DATA.parent.mkdir(parents=True, exist_ok=True)
        SURGE_DATA.symlink_to(ROOT / "surge" / "share" / "surge-xt")


def proof(instrument: Instrument) -> str:
    """Plays one note and says what came out: an engine that is there may still be mute."""
    song = Song("proof", 120)
    song.track("note", instrument).note(0, "A3", 1, 90)
    song.end = 2
    peak = np.abs(render(song, say=lambda _: None, raw=True)["note"]).max()
    return f"plays, peak {20 * np.log10(peak):.0f} dBFS"


def setup(sets: list[str], say: Say = print) -> int:
    if (platform.system(), platform.machine()) != ("Linux", "x86_64"):
        raise SetupError("only Linux on x86_64 is supported for now")
    if lacking := missing():
        raise SetupError(f"install these first, with the system's package manager: {lacking}")
    if not SFIZZ.exists():
        say("[setup] sfizz: building, a few minutes")
        install_sfizz()
    synths = find_spec("pedalboard") is not None
    if synths:
        if not SURGE.exists():
            say("[setup] Surge XT: downloading")
            install_surge(lambda said: say(f"[setup] Surge XT: {said}"))
        link_surge_data()
    failed = sounds.fetch_all([*sets, PROOF])
    checks: dict[str, Instrument] = {"sfizz": Sfz(PROOF)} | (
        {"Surge XT": Surge("Init Saw")} if synths else {}
    )
    for name, instrument in checks.items():
        try:
            say(f"[setup] {name}: {proof(instrument)}")
        except RenderError as error:
            failed.append(name)
            say(f"[setup] {name}: FAILED {error}")
    if not synths:
        say("[setup] no synths: they need the `synths` extra, see the README")
    say(f"[setup] FAILED: {', '.join(failed)}" if failed else f"[setup] ready, in {ROOT}")
    return bool(failed)


def main(sets: list[str]) -> int:
    try:
        return setup(sets)
    except SetupError as error:
        print(f"[setup] {error}", file=sys.stderr)
        return 1
