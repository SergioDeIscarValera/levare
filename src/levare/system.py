"""What is asked of the system: how much memory is left, and how much this process has held.

Linux writes it down in files and a Mac says it to who asks. Nothing else in here knows on which of
the two it runs, but for the clock that stands still and for the setup.
"""

import os
import re
import subprocess
import sys
from contextlib import suppress
from pathlib import Path

MAC = sys.platform == "darwin"


def free() -> int:
    """The bytes that this process and those that it starts may still take."""
    if MAC:
        return _free_on_a_mac(_said("vm_stat"))
    written = re.findall(r"MemAvailable:\s+(\d+) kB", Path("/proc/meminfo").read_text())
    room = [int(kilobytes) << 10 for kilobytes in written]
    # What a container may take, or whoever started this for it, or "max".
    name = Path("/proc/self/cgroup").read_text().rpartition("::")[2].strip().lstrip("/")
    mine = Path("/sys/fs/cgroup", name)
    for group in (mine, *mine.parents[:-3]):
        given = group / "memory.max"
        if given.exists() and (told := given.read_text().strip()).isdecimal():
            room.append(int(told))
    return min(room, default=0)


def _free_on_a_mac(said: str) -> int:
    page = re.search(r"page size of (\d+) bytes", said)
    pages = re.findall(r"Pages (?:free|inactive|speculative):\s+(\d+)", said)
    return int(page[1]) * sum(map(int, pages)) if page else 0


def _said(*command: str) -> str:
    done = subprocess.run(
        command, stdin=subprocess.DEVNULL, check=True, capture_output=True, text=True
    )
    return done.stdout


def held() -> int:
    """The bytes that this process holds now."""
    if MAC:
        return int(_said("ps", "-o", "rss=", "-p", str(os.getpid()))) << 10
    return _written("VmRSS")


def most_held() -> int:
    """The most that it has held since `count_again`, or since it was born where nobody can ask
    for that: never less than the truth."""
    if MAC:
        import resource

        return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return _written("VmHWM")


def count_again() -> None:
    with suppress(OSError):
        Path("/proc/self/clear_refs").write_text("5")


def _written(what: str) -> int:
    found = re.search(rf"{what}:\s+(\d+) kB", Path("/proc/self/status").read_text())
    return int(found[1]) << 10 if found else 0
