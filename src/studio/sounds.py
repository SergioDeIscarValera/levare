"""Downloads the sound libraries of the manifest: pinned, hashed and unpacked as data only."""

import argparse
import hashlib
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
MANIFEST = REPO / "sounds" / "manifest.json"
LOCK = REPO / "sounds" / "lock.json"
HOME = Path(os.environ.get("STUDIO_SOUNDS", Path.home() / ".local/share/music-studio/sounds"))


class SoundError(Exception):
    pass


def _json(path: Path) -> dict:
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


def download(url: str, target: Path, say) -> str:
    digest = hashlib.sha256()
    request = urllib.request.Request(url, headers={"User-Agent": "curl/8"})
    with urllib.request.urlopen(request, timeout=60) as reply, target.open("wb") as out:
        done, told = 0, time.monotonic()
        while block := reply.read(1 << 20):
            out.write(block)
            digest.update(block)
            done += len(block)
            if time.monotonic() - told > 15:
                say(f"{done >> 20} MB")
                told = time.monotonic()
    return digest.hexdigest()


def add_maps(folder: Path, maps: dict) -> None:
    """The SFZ files of a library whose maps live in another commit than its samples."""
    mark = folder / ".maps"
    if mark.exists() and mark.read_text() == maps["commit"]:
        return
    root = next(p for p in folder.iterdir() if p.is_dir())
    with tempfile.TemporaryDirectory(dir=HOME) as work:
        for step in (
            ["init", "-q"],
            ["fetch", "-q", "--depth=1", "--filter=blob:none", maps["repository"], maps["commit"]],
            ["remote", "add", "origin", maps["repository"]],
            ["config", "remote.origin.promisor", "true"],
            # Sparse, so that the checkout asks for all the maps at once and for no sample.
            ["sparse-checkout", "set", "--no-cone", "*.sfz"],
            ["checkout", "-q", maps["commit"]],
        ):
            subprocess.run(["git", "-C", work, *step], check=True, capture_output=True)
        for path in Path(work).rglob("*.sfz"):
            target = _inside(root, str(path.relative_to(work)))
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target)
    mark.write_text(maps["commit"])


def fetch(name: str, entry: dict, locked: str | None, say=print) -> str:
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
        shutil.rmtree(folder, ignore_errors=True)
        partial.rename(folder)
        (folder / ".sha256").write_text(found)
        return found
    finally:
        archive.unlink(missing_ok=True)
        shutil.rmtree(partial, ignore_errors=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("names", nargs="*", help="libraries, or a set: core, extended")
    wanted = parser.parse_args().names or ["core"]
    manifest, lock = _json(MANIFEST), _json(LOCK)
    chosen = [n for n, e in manifest.items() if n in wanted or e["set"] in wanted]
    failed, done = [], 0

    def one(name: str) -> str:
        mark = HOME / name / ".sha256"
        found = lock.get(name)
        if not (mark.exists() and mark.read_text() == found):
            say = lambda m: print(f"[sounds] {name}: {m}")
            found = fetch(name, manifest[name], found, say)
        for path, line in manifest[name].get("first_line", {}).items():
            # What the bank file of a commercial player would have defined.
            target = HOME / name / path
            if not (text := target.read_text()).startswith(line):
                target.write_text(f"{line}\n{text}")
        if maps := manifest[name].get("maps"):
            add_maps(HOME / name, maps)
        return found

    with ThreadPoolExecutor(4) as pool:
        for task in as_completed(tasks := {pool.submit(one, name): name for name in chosen}):
            name, done = tasks[task], done + 1
            said = "ready"
            try:
                lock[name] = task.result()
                LOCK.write_text(json.dumps(lock, indent=2, sort_keys=True) + "\n")
            except Exception as error:  # noqa: BLE001 one that fails must not stop the rest
                failed.append(name)
                said = f"FAILED {error}"
            print(f"[sounds] {100 * done // len(chosen)}% {done}/{len(chosen)} {name}: {said}")
    print(f"[sounds] 100% done, failed: {failed or 'none'}", flush=True)
    return bool(failed)


if __name__ == "__main__":
    sys.exit(main())
