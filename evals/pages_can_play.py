"""The groove of every style page is played by what the page names: no note is out of reach, no
instrument is missing and every strength is known. It asks and records nothing.

uv run python evals/pages_can_play.py
"""

import re
import sys
from pathlib import Path
from typing import Any

from levare.engine import RenderError, asked, unanswered

PAGES = Path(__file__).parents[1] / "plugin/skills/levare/references/styles"


def main() -> int:
    failed = 0
    for page in sorted(PAGES.glob("*.md")):
        said = dict[str, Any]()
        try:
            for code in re.findall(r"```python\n(.*?)```", page.read_text(), re.S):
                exec(code, said)  # noqa: S102 - our own pages
            song = said["song"]
            asked(song)
            lost = [u for track in song.tracks.values() if (u := unanswered(track))]
            bad, what = bool(lost), "; ".join(lost) or f"{len(song.tracks)} tracks"
        except (RenderError, ValueError, KeyError, TypeError) as error:
            bad, what = True, f"{type(error).__name__}: {str(error).splitlines()[0]}"
        failed += bad
        print(f"[{'FAIL' if bad else 'ok':4}] {page.stem}: {what}")
    return bool(failed)


if __name__ == "__main__":
    sys.exit(main())
