"""Counts how alike the grooves of published pieces are: what `groove.ALIKE` says. A folder with
recordings of many styles is all that it takes; it was that of Kevin MacLeod's, incompetech.com.

uv run python tools/learn/groove.py FOLDER
"""

import itertools
import sys
from pathlib import Path

import numpy as np

from levare.aside import aside
from levare.files import load
from levare.groove import Groove, alike, groove


def one(path: str) -> Groove | None:
    return groove(load(Path(path)))


def main(folder: Path) -> None:
    kinds = (".mp3", ".wav", ".ogg")
    files = sorted(str(path) for path in folder.iterdir() if path.suffix in kinds)
    found = [each for _, each in aside(one, files) if each]
    near = [alike(a.loop, b.loop)[0] for a, b in itertools.combinations(found, 2)]
    tenths = np.quantile(near, np.linspace(0, 1, 11))
    print(f"ALIKE = ({', '.join(f'{x:.2f}' for x in tenths)})  # {len(near)} pairs of {len(found)}")
    print("over 0.6:", f"{np.mean(np.array(near) > 0.6):.1%}")
    print("comes back:", np.quantile([each.again for each in found], (0.1, 0.5, 0.9)).round(1))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
