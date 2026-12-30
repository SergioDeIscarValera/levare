"""What a run says that the run before did not. Whoever works on a piece runs it ten times, and
reads the whole of it each time: what is as it was is said in a line, and is all in `report.txt`."""

import re

ENDS = re.compile(r"\s+-?\d+\.\d LU$")  # the fader of a row, that moves a tenth with everybody
OK = re.compile(r"\[ok  \] ([^:]+): ")
SECTIONS = re.compile(r"\S+ \d+(?:  |$)")  # the names over the digits: `verse 5  chorus 13`
HEARD = "heard "
EACH_TIME = ("[warn]", "[fail]", "[done]", "[ok  ] hold")


def _tables(lines: list[str]) -> dict[int, int]:
    """The rows of digits, each with the line that has the sections over it."""
    out, head = dict[int, int](), -1
    for at, line in enumerate(lines):
        if line.startswith(HEARD) or (line.startswith(" ") and SECTIONS.match(line.lstrip())):
            head = at
        elif not line or line.startswith(("[", "-", ".", " ")):
            head = -1
        elif head >= 0:
            out[at] = head
    return out


def news(before: str, now: str) -> str:
    """The lines of `now` that say something else than those of `before`. What warns is said each
    time, and a row of digits goes with the names over it."""
    old, new = before.splitlines(), now.splitlines()
    was, rows = set(old), {(ENDS.sub("", old[at]), old[head]) for at, head in _tables(old).items()}
    fine = {found[1] for line in old if (found := OK.match(line))}
    tables, out, still, same = _tables(new), list[int](), list[str](), 0
    for at, line in enumerate(new):
        if (found := OK.match(line)) and found[1] in fine and not line.startswith(EACH_TIME):
            still.append(found[1])
        elif at in tables:
            if (ENDS.sub("", line), new[tables[at]]) in rows:
                same += 1
            else:
                out += [tables[at], at]
        elif line and at not in tables.values() and (line not in was or line.startswith(EACH_TIME)):
            out.append(at)
    said = [new[at] for at in sorted(set(out))]
    if still:
        said.append(f"[ok  ] still: {', '.join(still)}")
    if same:
        said.append(f"[same] {same} rows of digits")
    return "\n".join(said)
