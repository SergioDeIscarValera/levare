"""Downloads the sound libraries of the manifest: pinned, hashed and unpacked as data only."""

import fcntl
import hashlib
import json
import os
import shutil
import stat
import time
import zipfile
from collections.abc import Callable, Iterable, Iterator
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import contextmanager
from pathlib import Path
from threading import Lock
from typing import Any

from levare.errors import LevareError

DATA = Path(__file__).parent / "data"
MANIFEST = DATA / "manifest.json"
LOCK = DATA / "lock.json"
ROOT = Path(os.environ.get("LEVARE_HOME", Path.home() / ".local/share/levare"))
HOME = ROOT / "sounds"
WAITS = 2, 10, 30  # seconds before asking again to who did not answer
HANDS = min(8, os.cpu_count() or 1)  # files that are packed at once: each takes its room
FLAC_RATE = 655_350  # the most samples in a second that a FLAC may say
# The pieces of a WAV that say where each turn of a wavetable begins, that a sampler looks for.
WAVETABLES = (b"clm ", b"srge", b"srgo", b"uhWT")
# Of the sets, the one that comes before another: enough to write and play any kind of piece.
BEFORE = {"core": "first"}

type Say = Callable[[str], object]  # where a long job tells how it goes


class SoundError(LevareError):
    pass


class AwayError(LevareError):
    """What is asked for is in libraries that are not here."""

    def __init__(self, names: Iterable[str], what: str = "it") -> None:
        self.names = sorted(set(names))
        said = f"{what} is" if len(self.names) == 1 else "what it plays with is"
        super().__init__(f"{said} in {bring(self.names)}")


def bring(names: list[str]) -> str:
    """How to have libraries that are not here, and what they weigh."""
    size = sum(_json(MANIFEST)[name]["MB"] for name in names)
    many = f"{len(names)} libraries that are" if len(names) > 1 else "a library that is"
    weight = f"{size / 1000:.1f} GB" if size >= 1000 else f"{size} MB"
    return f"{many} not here yet: `levare sounds {' '.join(names)}`, {weight}"


def _json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text()) if path.exists() else {}


def _inside(root: Path, name: str) -> Path:
    target = (root / name).resolve()
    if not target.is_relative_to(root.resolve()):
        raise SoundError(f"{name} would be written outside its library")
    return target


def unzip(archive: Path, root: Path) -> None:
    with zipfile.ZipFile(archive) as bundle:
        for entry in bundle.infolist():
            target = _inside(root, entry.filename)
            if entry.is_dir() or stat.S_ISLNK(entry.external_attr >> 16):
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with bundle.open(entry) as source, target.open("wb") as out:
                shutil.copyfileobj(source, out, 1 << 20)


def un7z(archive: Path, root: Path) -> None:
    import py7zr

    with py7zr.SevenZipFile(archive) as bundle:
        names = bundle.getnames()
        for name in names:
            _inside(root, name)
        bundle.extractall(root)
    for path in root.rglob("*"):
        if path.is_symlink():
            path.unlink()


def download(url: str, target: Path, say: Say) -> str:
    """Brings a file and returns its hash. If the line falls it goes on from where it was."""
    import http.client
    import urllib.error
    import urllib.request

    digest, done, told, waits = hashlib.sha256(), 0, time.monotonic(), iter(WAITS)
    with target.open("wb") as out:
        while True:
            headers = {"User-Agent": "curl/8"} | ({"Range": f"bytes={done}-"} if done else {})
            # The addresses are the ones of the manifest, and a test holds them to https.
            request = urllib.request.Request(url, headers=headers)  # noqa: S310
            try:
                with urllib.request.urlopen(request, timeout=60) as reply:  # noqa: S310
                    if done and reply.status != http.client.PARTIAL_CONTENT:
                        out.seek(0)  # it sends all of it again
                        out.truncate()
                        digest, done = hashlib.sha256(), 0
                    whole = done + int(reply.headers.get("Content-Length") or 0)
                    while block := reply.read(1 << 20):
                        out.write(block)
                        digest.update(block)
                        done += len(block)
                        if time.monotonic() - told > 15:
                            say(f"{done >> 20} MB")
                            told = time.monotonic()
                if done < whole:
                    raise ConnectionError(f"cut at {done >> 20} MB of {whole >> 20}")
                return digest.hexdigest()
            except (OSError, http.client.HTTPException) as error:
                refused = isinstance(error, urllib.error.HTTPError) and error.code < 500
                if refused or (wait := next(waits, None)) is None:
                    raise
                say(f"{error}. Again in {wait} s")
                time.sleep(wait)


def dress(folder: Path, entry: dict[str, Any]) -> None:
    """What a library lacks as it was published."""
    for path, line in entry.get("first_line", {}).items():
        # What the bank file of a commercial player would have defined.
        target = folder / path
        if not (text := target.read_text()).startswith(line):
            target.write_text(f"{line}\n{text}")


def pack(folder: Path) -> int:
    """Every WAV of whole numbers in a folder as a FLAC, to the bit, and says how many bytes that
    leaves free. It keeps its name, that the maps say: who opens it looks at what it holds."""
    paths = [path for path in folder.rglob("*") if path.suffix.lower() == ".wav"]
    with ThreadPoolExecutor(HANDS) as pool:
        return sum(pool.map(_packed, paths))


def _packed(path: Path) -> int:
    import soundfile

    try:
        said = soundfile.info(path)
    except soundfile.LibsndfileError:
        return 0  # what macOS leaves beside a file has its name and no sound
    if said.format not in ("WAV", "WAVEX") or said.subtype not in ("PCM_16", "PCM_24"):
        return 0
    if not said.frames or said.channels > 8 or said.samplerate > FLAC_RATE:
        return 0  # what a FLAC does not hold
    if any(_chunk(path, name) for name in WAVETABLES):
        return 0
    was, fresh = path.stat(), path.with_name(f"{path.name}.packing")
    try:
        return _pack(path, fresh, was, said.subtype)
    finally:
        fresh.unlink(missing_ok=True)


def _pack(path: Path, fresh: Path, was: os.stat_result, subtype: str) -> int:
    import numpy as np
    import soundfile

    wave, rate = soundfile.read(path, dtype="int32", always_2d=True)
    soundfile.write(fresh, wave, rate, subtype, format="FLAC")
    if loops := _chunk(path, b"smpl"):
        # Where a FLAC keeps what is not sound: after its first block, that is always there.
        whole, block = fresh.read_bytes(), b"riff" + loops
        mark = bytes([whole[4] & 0x80 | 2]) + len(block).to_bytes(3, "big")
        fresh.write_bytes(
            b"fLaC" + bytes([whole[4] & 0x7F]) + whole[5:42] + mark + block + whole[42:]
        )
    if not np.array_equal(soundfile.read(fresh, dtype="int32", always_2d=True)[0], wave):
        raise SoundError(f"{path} did not come out of its FLAC as it went in")
    # It is the same recording: what was learnt of it is still true.
    os.utime(fresh, ns=(was.st_atime_ns, was.st_mtime_ns))
    fresh.replace(path)
    return was.st_size - path.stat().st_size


def _chunk(path: Path, wanted: bytes) -> bytes:
    """One of the pieces that a WAV is made of, with its name and its size, or nothing."""
    with path.open("rb") as file:
        file.seek(12)
        while len(head := file.read(8)) == 8:
            size = int.from_bytes(head[4:], "little")
            if head[:4] == wanted:
                return head + file.read(size)
            file.seek(size + size % 2, 1)
    return b""


def fetch(name: str, entry: dict[str, Any], locked: str | None, say: Say = print) -> str:
    """Leaves the library in its folder and returns its hash. A hash that moved is refused."""
    folder = HOME / name
    partial = HOME / f".{name}.partial"
    shutil.rmtree(partial, ignore_errors=True)
    partial.mkdir(parents=True)
    archive = HOME / f".{name}.download"
    try:
        found = download(entry["url"], archive, say)
        if locked and found != locked:
            raise SoundError(f"{name}: expected sha256 {locked}, got {found}")
        if entry["kind"] == "file":
            shutil.move(archive, partial / entry["url"].rsplit("/", 1)[1])
        else:
            {"zip": unzip, "7z": un7z}[entry["kind"]](archive, partial)
        for path in partial.rglob("*"):
            path.chmod(0o755 if path.is_dir() else 0o644)
        dress(partial, entry)
        (partial / ".sha256").write_text(found)
        # Whole and at once: a piece may be looking for what is in it.
        shutil.rmtree(folder, ignore_errors=True)
        partial.rename(folder)
        return found
    finally:
        archive.unlink(missing_ok=True)
        shutil.rmtree(partial, ignore_errors=True)


@contextmanager
def _alone(name: str, say: Say) -> Iterator[None]:
    """One at a time brings a library: who needs it while `levare setup` goes on may ask for it."""
    HOME.mkdir(parents=True, exist_ok=True)
    with (HOME / f".{name}.lock").open("w") as held:
        try:
            fcntl.flock(held, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            say("it is on its way already")
            fcntl.flock(held, fcntl.LOCK_EX)
        yield


def coming(name: str) -> bool:
    """Whether somebody is bringing it now."""
    lock = HOME / f".{name}.lock"
    if not lock.exists():
        return False
    with lock.open() as held:
        try:
            fcntl.flock(held, fcntl.LOCK_SH | fcntl.LOCK_NB)
        except BlockingIOError:
            return True
    return False


def lacking() -> list[str]:
    """The libraries that are not here."""
    return [name for name in _json(MANIFEST) if not (HOME / name / ".sha256").exists()]


def stale(names: Iterable[str], home: Path) -> list[str]:
    """Those that were brought by another Levare, and that this one has changed since."""
    marks = {name: home / name / ".sha256" for name in names}
    return [n for n, mark in marks.items() if mark.exists() and mark.read_text() not in _good(n)]


def _good(name: str) -> tuple[str | None, str | None]:
    """The archives that leave the library of now: that one, and the one before if all that changed
    is how it was packed."""
    return _json(LOCK).get(name), _json(MANIFEST).get(name, {}).get("was")


def listing() -> list[str]:
    manifest = _json(MANIFEST)
    here = {name: "here" for name in manifest if (HOME / name / ".sha256").exists()}
    here |= dict.fromkeys(stale(manifest, HOME), "old")
    return [
        f"{here.get(name, 'no'):5}{name:24}{entry['what']} ({entry['licence']})"
        for name, entry in manifest.items()
    ]


def chosen(wanted: Iterable[str]) -> list[str]:
    """The libraries of some sets, or some by their name, from the one to bring first."""
    manifest = _json(MANIFEST)
    if odd := set(wanted) - set(manifest) - {e["set"] for e in manifest.values()}:
        raise SystemExit(f"no such library or set: {sorted(odd)}; there are {sorted(manifest)}")
    asked = {*wanted, *(BEFORE[name] for name in wanted if name in BEFORE)}
    return [n for n, e in manifest.items() if n in asked or e["set"] in asked]


def fetch_all(wanted: Iterable[str]) -> list[str]:
    """Brings the libraries or sets named, four at a time, and returns the ones that failed."""
    manifest, lock, names = _json(MANIFEST), _json(LOCK), chosen(wanted)
    failed, done, packing = [], 0, Lock()

    def one(name: str) -> str:
        def say(what: str) -> None:
            print(f"[sounds] {name}: {what}", flush=True)

        with _alone(name, say):
            mark = HOME / name / ".sha256"
            if mark.exists() and mark.read_text() in _good(name):
                dress(HOME / name, manifest[name])
                found = str(lock[name])
            else:
                found = fetch(name, manifest[name], lock.get(name), say)
            packed = HOME / name / ".packed"
            with packing:
                if not packed.exists():
                    if freed := pack(HOME / name) >> 20:
                        say(f"packed, {freed} MB less for the same bits")
                    packed.touch()
        return found

    with ThreadPoolExecutor(4) as pool:
        for task in as_completed(tasks := {pool.submit(one, name): name for name in names}):
            name, done = tasks[task], done + 1
            said = "ready"
            try:
                if (found := task.result()) != lock.get(name):
                    lock[name] = found
                    LOCK.write_text(json.dumps(lock, indent=2, sort_keys=True) + "\n")
            except Exception as error:
                failed.append(name)
                said = f"FAILED {error}"
            print(f"[sounds] {100 * done // len(names)}% {done}/{len(names)} {name}: {said}",
                  flush=True)  # fmt: skip
    return failed
