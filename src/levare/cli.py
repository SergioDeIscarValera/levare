"""Write music in Python, hear it played by real instruments, and measure what came out."""

import argparse
import runpy
import sys
from importlib.metadata import version
from io import TextIOWrapper
from pathlib import Path

from levare import ear, install, sounds
from levare.audition import report
from levare.engine import PATCHES, SOUNDS, Sfz, Surge, find, instruments
from levare.errors import LevareError
from levare.mix import SLOPES
from levare.sfz import inspect, ranges


def main() -> int:
    try:
        return _main()
    except LevareError as error:
        print(f"levare: {error}", file=sys.stderr)
        return 1


def _main() -> int:
    parser = argparse.ArgumentParser(prog="levare", description=__doc__)
    parser.add_argument("--version", action="version", version=f"levare {version('levare')}")
    act = parser.add_subparsers(dest="act", required=True)
    ready = act.add_parser("setup", help="install the players and the sounds, once")
    ready.add_argument("sets", nargs="*", default=["core", "extended"], help="core, extended")
    more = act.add_parser("sounds", help="list the sound libraries, or download some")
    more.add_argument("names", nargs="*", help="libraries or sets")
    play = act.add_parser("run", help="run a song file: play, mix, master, measure and export")
    play.add_argument("song", type=Path)
    look = act.add_parser("find", help="instruments and patches whose path holds every word")
    look.add_argument("words", nargs="*")
    show = act.add_parser("show", help="keys, keyswitches and controls of an SFZ")
    show.add_argument("name")
    hear = act.add_parser("audition", help="play an instrument alone and measure it")
    hear.add_argument("names", nargs="+", help="as `find` says them; a Surge patch is surge:NAME")
    check = act.add_parser("check", help="measure an audio file and draw it")
    check.add_argument("file", type=Path)
    check.add_argument("--genre", default="pop", choices=SLOPES)
    check.add_argument("--picture", type=Path)
    said = parser.parse_args()
    # A long download or render is followed from a log, line by line.
    if isinstance(sys.stdout, TextIOWrapper):
        sys.stdout.reconfigure(line_buffering=True)
    if said.act == "setup":
        return install.main(said.sets)
    if said.act == "sounds":
        if said.names:
            return bool(sounds.fetch_all(said.names))
        print("\n".join(sounds.listing()))
    elif said.act == "run":
        if not said.song.is_file():
            raise LevareError(f"there is no {said.song}")
        # As python does it, so that a song can import what lies beside it.
        sys.path.insert(0, str(said.song.resolve().parent))
        runpy.run_path(str(said.song), run_name="__main__")
    elif said.act == "find":
        for root, suffix, mark in ((SOUNDS, ".sfz", ""), (PATCHES, ".fxp", "surge:")):
            for name in instruments(root, suffix).values():
                if all(word.lower() in name.lower() for word in said.words):
                    print(f"{mark}{name}")
    elif said.act == "show":
        path = find(said.name, SOUNDS, ".sfz")
        facts = inspect(path)
        print(path.relative_to(SOUNDS), f"{facts['regions']} regions")
        print("keys:", ranges(facts["keys"]))
        print("keyswitches:", facts["switches"] or "none")
        print("controls:", facts["controls"] or "none")
    elif said.act == "audition":
        for name in said.names:
            surge = name.removeprefix("surge:")
            print(report(Surge(surge) if surge != name else Sfz(name)))
    else:
        found = ear.measure(said.file, said.genre)
        for finding in found:
            print(f"[{finding.level:4}] {finding.check}: {finding.said}")
        if said.picture:
            print(ear.picture(said.file, said.picture))
        return any(f.level == "fail" for f in found)
    return 0


if __name__ == "__main__":
    sys.exit(main())
