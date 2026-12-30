"""`levare-orchestra.zip` and `levare-world.zip`: VSCO 2 CE and VCSL, of Versilian Studios, as
`levare sounds` left them on the disk. The same recordings to the bit, as FLAC, without the ones
that no map plays, and with the maps of VCSL, that live in another commit. GitHub makes the
archives of a repository on the spot and sends them at one or two megabytes a second: 6.6 GB took
fifty minutes, and these are 2.7.

uv run python tools/learn/archives.py orchestra VSCO-2-CE-1.1.0.zip OUT
uv run python tools/learn/archives.py world VCSL-c1ea7bc.zip OUT
"""

import hashlib
import json
import sys
import tempfile
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import quote

from levare.sfz import SAMPLE, placed
from levare.sounds import download, pack, unzip

FROM = {
    "orchestra": ("VSCO-2-CE", "4a4446628df0e1a12aaee58e9f65f8fa7cde51971e961abb1b43083a6d3a8ab7"),
    "world": ("VCSL", "e6a2084faa5eba42911e700fba3fa6d950e462c53e8e7c62500ac6e32663edb1"),
}
MAPS = "dfcf4a4918771eee884b96ad4493de82ef84daf6"
DATE = 2026, 12, 30, 0, 0, 0  # the same files make the same archive
SAID = """{0}, by Versilian Studios, in the public domain (CC0 1.0):
https://github.com/sgossner/{0}
Changed by Levare: each WAV is a FLAC with the same samples and the same name, and what no SFZ
file plays was left out.
"""


def add_maps(root: Path) -> None:
    """The maps of VCSL, one by one: an archive of their commit would bring its samples again."""
    listed = root / "listed.json"
    download(
        f"https://api.github.com/repos/sgossner/VCSL/git/trees/{MAPS}?recursive=1", listed, print
    )
    found = [one for one in json.loads(listed.read_text())["tree"] if one["path"].endswith(".sfz")]
    top = next(path for path in root.iterdir() if path.is_dir())

    def bring(one: dict[str, str]) -> None:
        target = top / one["path"]
        target.parent.mkdir(parents=True, exist_ok=True)
        where = f"https://raw.githubusercontent.com/sgossner/VCSL/{MAPS}/{quote(one['path'])}"
        download(where, target, print)
        text = target.read_bytes()
        # As git names what it keeps, by what it holds.
        name = hashlib.sha1(b"blob %d\0" % len(text) + text, usedforsecurity=False)
        if name.hexdigest() != one["sha"]:
            raise SystemExit(f"{one['path']} is not the one of its commit")

    with ThreadPoolExecutor(8) as pool:
        list(pool.map(bring, found))


def played(root: Path) -> set[Path]:
    """The recordings that some map names."""
    found = set[Path]()
    for path in root.rglob("*.sfz"):
        for line in placed(path):
            found |= {Path(said[1].strip()) for said in SAMPLE.finditer(line)}
    return {path for path in found if path.is_file()}


def bundled(name: str, root: Path, out: Path) -> None:
    """The archive of a library that is packed already."""
    some = played(root)
    kept = [
        path
        for path in sorted(root.rglob("*"))
        if path in some or path.suffix in (".sfz", ".txt") or path.name == "LICENSE"
    ]
    target = out / f"levare-{name}.zip"
    with zipfile.ZipFile(target, "w") as bundle:
        bundle.writestr(zipfile.ZipInfo("LEVARE.txt", DATE), SAID.format(FROM[name][0]))
        for path in kept:
            entry = zipfile.ZipInfo(str(path.relative_to(root)), DATE)
            entry.external_attr = 0o644 << 16
            bundle.writestr(entry, path.read_bytes())
    print(f"{len(some)} recordings, {target.stat().st_size / 1e6:.0f} MB")


def main(name: str, source: Path, out: Path) -> None:
    with source.open("rb") as file:
        if hashlib.file_digest(file, "sha256").hexdigest() != FROM[name][1]:
            raise SystemExit(f"{source} is not the archive that this was made from")
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out) as work:
        root = Path(work).resolve()
        unzip(source, root)
        if name == "world":
            add_maps(root)
        pack(root)
        bundled(name, root, out)


if __name__ == "__main__":
    main(sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3]))
