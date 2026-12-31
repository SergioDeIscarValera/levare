"""Puts in place what Levare plays with: the sfizz sampler, Surge XT and the sound libraries.

Everything is pinned, nothing asks for administrator rights, and what is ready is left alone.
"""

import hashlib
import os
import platform
import shutil
import subprocess
import sys
import tarfile
import tempfile
import zipfile
from concurrent.futures import ThreadPoolExecutor
from importlib.util import find_spec
from pathlib import Path

import numpy as np

from levare import sounds
from levare.aside import fit
from levare.engine import CACHE, SFIZZ, SURGE, Instrument, Sfz, Surge, render
from levare.errors import LevareError
from levare.score import Song
from levare.sounds import ROOT, Say
from levare.system import MAC

# The sampler and what it is made of. Its own build would clone each part whole, with the tests of
# the tests: 800 MB, and by the name of a tag, which can move. This is 35 MB, and by its commit.
PARTS = {
    # The last commit before its loader was rewritten. Run the evals before you move it.
    "sfizz": ("sfztools/sfizz", "85a71de0a7a7751d2948815494adb8ab15e492d4"),
    "absl": ("abseil/abseil-cpp", "2065f4ded0558c6f89fee67c8e5228feb4eb960e"),
    "cxxopts": ("jarro2783/cxxopts", "44380e5a44706ab7347f400698c703eb2a196202"),
    "dr_libs": ("mackron/dr_libs", "e4a7765e598e9e54dc0f520b7e4416359bee80cc"),
    "libaiff": ("sfztools/libaiff", "78864a4a2e769e426be8cfd78ae7f5f72e236c33"),
    "pugixml": ("zeux/pugixml", "ee86beb30e4973f5feffe3ce63bfa4fbadf72f38"),
    "SIMDE": ("simd-everywhere/simde", "71fd833d9666141edcd1d3c109a80e228303d8d7"),
    "WavPack": ("dbry/WavPack", "5803634a030e2a11dba602ba057b89cc34486c67"),
}
# It is made to answer a keyboard in time: it reads the whole of each sample that is touched, never
# lets go of it, and gives a kit of thousands of samples all the room that it could need. There is
# no keyboard here. A sample is read as far as it is played: a fifth of the memory, the same bits.
PATCH = Path(__file__).parent / "data" / "sfizz.patch"
COMPILER = 600 << 20  # bytes that one compiler may take
SFIZZ_OPTIONS = {
    "CMAKE_BUILD_TYPE": "Release",
    "SFIZZ_JACK": "OFF",
    "SFIZZ_SHARED": "OFF",
    "SFIZZ_RENDER": "ON",
    "SFIZZ_UNRANDOMIZE": "OFF",
}
# What the sampler is made from. It is kept beside it, so that an update that changes it is noticed.
RECIPE = hashlib.sha256(repr((PARTS, SFIZZ_OPTIONS, PATCH.read_text())).encode()).hexdigest()
SURGE_XT = "https://github.com/surge-synthesizer"
WHOLE = (
    f"{SURGE_XT}/releases-xt/releases/download/1.3.4/surge-xt-linux-x86_64-1.3.4.tar.gz",
    "fdd578eea384f5ec1b40cd26936b213dc75438a18a787b21227f941d2a680ecd",
)
# The same patches with no plugin, for who takes the plugin from elsewhere.
CONTENT = (
    f"{SURGE_XT}/releases-xt/releases/download/1.3.4/surge-xt-portable-content-1.3.4.tar.gz",
    "7ed24822eab69f73101d8558222979b1bceb4882a780292bb7087309b7b101bd",
)
FOR_A_MAC = (  # of either processor
    f"{SURGE_XT}/releases-xt/releases/download/1.3.4/surge-xt-macos-1.3.4-pluginsonly.zip",
    "37d8d809693adc86587b7bc75a2384fc4e905f259aa9b9a21777749d36fbf8aa",
)
# For ARM its authors have built it since 1.4.2 and not before.
FOR_ARM = (
    f"{SURGE_XT}/surge/releases/download/v1.4.2/surge-xt-linux-aarch64-1.4.2-pluginsonly.tar.gz",
    "07c2ae707364c2560ba8726bd3007e761486f45ffb9e81256ddf94f4261a1603",
)
# The plugin and the patches: the folder that each is in, and where it goes. The rest is the program
# with a window, and what it alone looks at. The plugin comes last: when it is there, all is.
PLUGIN, PATCHES = "lib/vst3/Surge XT.vst3/", "share/surge-xt/patches_"
_PATCHES = (CONTENT, {"Surge Synth Team/SurgeXTData/patches_": PATCHES})
_ON_A_MAC = [_PATCHES, (FOR_A_MAC, {"Surge XT.vst3/": PLUGIN})]
type Archive = tuple[str, str]  # its address and its hash
SURGE_NEEDS: dict[str, list[tuple[Archive, dict[str, str]]]] = {
    "Linux x86_64": [(WHOLE, {PLUGIN: PLUGIN, PATCHES: PATCHES})],
    "Linux aarch64": [_PATCHES, (FOR_ARM, {"Surge XT.vst3/": PLUGIN})],
    "Darwin arm64": _ON_A_MAC,
    "Darwin x86_64": _ON_A_MAC,
}
PROOF = "salamander"  # always there, to play the note that proves the sampler works


class SetupError(LevareError):
    pass


def missing() -> list[str]:
    """Of what the system has to bring. To build takes tools that to play does not."""
    asked = ("ffmpeg",) if sampler_is_ready() else ("git", "c++", "ffmpeg")
    return [tool for tool in asked if not shutil.which(tool)]


def _run(*command: str | Path) -> None:
    done = subprocess.run(
        command, stdin=subprocess.DEVNULL, check=False, capture_output=True, text=True
    )
    if done.returncode:
        said = (done.stderr + done.stdout).strip()[-1500:]
        raise SetupError(f"{' '.join(map(str, command[:4]))}... failed:\n{said}")


def _bring(name: str, folder: Path) -> None:
    repository, commit = PARTS[name]
    git = ("git", "-C", folder / name)
    _run("git", "init", "-q", folder / name)
    _run(*git, "fetch", "-q", "--depth=1", f"https://github.com/{repository}.git", commit)
    _run(*git, "checkout", "-q", "FETCH_HEAD")


def install_sfizz(say: Say) -> None:
    import cmake
    import ninja

    say("downloading its source")
    # Half a gigabyte that nobody needs once it is done, so it goes with its folder.
    with _workshop() as work:
        folder = Path(work)
        with ThreadPoolExecutor(len(PARTS)) as pool:
            list(pool.map(lambda name: _bring(name, folder), PARTS))
        _run("git", "-C", folder / "sfizz", "apply", "--whitespace=nowarn", PATCH)
        make, hands = Path(ninja.BIN_DIR) / "ninja", fit(COMPILER, os.cpu_count() or 1)
        say(f"building with {hands} compilers at once")
        options = {**SFIZZ_OPTIONS, "CMAKE_MAKE_PROGRAM": make}
        options |= {f"CPM_{name}_SOURCE": folder / name for name in PARTS if name != "sfizz"}
        said = [f"-D{name}={value}" for name, value in options.items()]
        build = folder / "build"
        configure = (Path(cmake.CMAKE_BIN_DIR) / "cmake", "-G", "Ninja", "-S", folder / "sfizz")
        _run(*configure, "-B", build, *said)
        _run(make, "-C", build, "-j", str(hands), "sfizz_render")
        SFIZZ.parent.mkdir(parents=True, exist_ok=True)
        # Whole and at once: another piece may be playing with the one that was there.
        fresh = SFIZZ.with_suffix(".new")
        shutil.copy2(build / "clients" / "sfizz_render", fresh)
        fresh.replace(SFIZZ)
        _recipe().write_text(RECIPE)


def _recipe() -> Path:
    return SFIZZ.with_suffix(".recipe")


def sampler_is_ready() -> bool:
    return SFIZZ.exists() and _recipe().exists() and _recipe().read_text() == RECIPE


def install_surge(say: Say) -> None:
    say("downloading")
    with _workshop() as work:
        archive = Path(work) / "surge"
        for (url, sha), needs in SURGE_NEEDS[_machine()]:
            if (found := sounds.download(url, archive, say)) != sha:
                raise SetupError(f"Surge XT: expected sha256 {sha}, got {found}")
            _unpack(archive, needs, ROOT / "surge")


def _machine() -> str:
    return f"{platform.system()} {platform.machine()}"


def _unpack(archive: Path, needs: dict[str, str], where: Path) -> None:
    """Takes out of an archive the folders that are needed, and puts each in its place."""

    def place(name: str) -> str | None:
        name = name.removeprefix("./")
        return next(
            (to + name.removeprefix(own) for own, to in needs.items() if name.startswith(own)), None
        )

    if zipfile.is_zipfile(archive):
        with zipfile.ZipFile(archive) as zipped:
            for one in zipped.infolist():
                if to := place(one.filename):
                    one.filename = to
                    zipped.extract(one, where)
        return
    with tarfile.open(archive) as bundle:
        needed = [some.replace(name=to) for some in bundle if (to := place(some.name))]
        bundle.extractall(where, needed, filter="data")


def _workshop() -> tempfile.TemporaryDirectory[str]:
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    return tempfile.TemporaryDirectory(dir=CACHE.parent)


def proof(instrument: Instrument) -> str:
    """Plays one note and says what came out: an engine that is there may still be mute."""
    song = Song("proof", 120)
    song.track("note", instrument).note(0, "A3", 1, 90)
    song.end = 2
    peak = np.abs(render(song, say=lambda _: None, raw=True)["note"]).max()
    return f"plays, peak {20 * np.log10(peak):.0f} dBFS"


def _said(what: str) -> None:
    print(what, flush=True)  # whoever waits for a line of it may read a file


def setup(sets: list[str], say: Say = _said) -> int:
    if _machine() not in SURGE_NEEDS:
        raise SetupError(
            f"{_machine()} is not one of {', '.join(SURGE_NEEDS)}: anywhere else, the container of"
            " the README"
        )
    if lacking := missing():
        how = "`brew install ffmpeg` and `xcode-select --install`" if MAC else "its package manager"
        raise SetupError(f"install these first, with {how}: {lacking}")
    synths = find_spec("pedalboard") is not None
    every = sounds.chosen([*sets, PROOF])
    # What is enough to begin with comes while the sampler is built, and the rest when a note has
    # sounded: a computer that cannot play says so before it brings all of them.
    first = [name for name in every if name == PROOF or name in sounds.chosen(["first"])]
    with ThreadPoolExecutor(3) as pool:
        going = []
        if not sampler_is_ready():
            going.append(pool.submit(install_sfizz, lambda said: say(f"[setup] sfizz: {said}")))
        if synths and not SURGE.exists():
            going.append(pool.submit(install_surge, lambda said: say(f"[setup] Surge XT: {said}")))
        coming = pool.submit(sounds.fetch_all, first)
    for work in going:
        work.result()
    failed = coming.result()
    checks: dict[str, Instrument] = {"sfizz": Sfz(PROOF)} | (
        {"Surge XT": Surge("Init Saw")} if synths else {}
    )
    for name, instrument in checks.items():
        try:
            say(f"[setup] {name}: {proof(instrument)}")
        except LevareError as error:
            failed.append(name)
            say(f"[setup] {name}: FAILED {error}")
    rest = [name for name in every if name not in first]
    if not failed:
        said = "a piece can be written and played now" + ", while the rest comes" * bool(rest)
        say(f"[setup] begin: {said}")
    if rest:
        failed += sounds.fetch_all(rest)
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
