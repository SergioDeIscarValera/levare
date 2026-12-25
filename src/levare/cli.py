"""levare: look for instruments, try them, and measure any audio file."""

import argparse
import sys
from pathlib import Path

from levare import ear
from levare.audition import report
from levare.engine import PATCHES, SOUNDS, Sfz, Surge, find, instruments
from levare.sfz import inspect, ranges


def main() -> int:
    parser = argparse.ArgumentParser(prog="levare", description=__doc__)
    act = parser.add_subparsers(dest="act", required=True)
    look = act.add_parser("find", help="instruments and patches whose path holds every word")
    look.add_argument("words", nargs="*")
    show = act.add_parser("show", help="keys, keyswitches and controls of an SFZ")
    show.add_argument("name")
    hear = act.add_parser("audition", help="play an instrument alone and measure it")
    hear.add_argument("names", nargs="+", help="an SFZ, or a Surge patch as surge:NAME")
    check = act.add_parser("check", help="measure an audio file and draw it")
    check.add_argument("file", type=Path)
    check.add_argument("--genre", default="pop")
    check.add_argument("--picture", type=Path)
    said = parser.parse_args()
    if said.act == "find":
        for root, suffix in ((SOUNDS, ".sfz"), (PATCHES, ".fxp")):
            for name in instruments(root, suffix).values():
                if all(word.lower() in name.lower() for word in said.words):
                    print(name)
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
