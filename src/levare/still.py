"""The same score, the same sound, to the bit. sfizz repeats itself. Surge XT draws its chances from
the hour of the day, so here that hour is the one that the score says."""

import hashlib
import os
import subprocess
import tempfile
from functools import lru_cache
from pathlib import Path

CLOCK = """
#define _GNU_SOURCE
#include <stdlib.h>
#include <sys/syscall.h>
#include <sys/time.h>
#include <time.h>
#include <unistd.h>
/* Only the hour of the day stands still. What measures how long something takes goes on. */
static long hour(void) {
    const char *said = getenv("LEVARE_HOUR");
    return said ? atol(said) : 0;
}
int clock_gettime(clockid_t which, struct timespec *now) {
    if (which != CLOCK_REALTIME) return syscall(SYS_clock_gettime, which, now);
    *now = (struct timespec){hour(), 0};
    return 0;
}
int gettimeofday(struct timeval *restrict now, void *restrict zone) {
    *now = (struct timeval){hour(), 0};
    return 0;
}
time_t time(time_t *now) {
    if (now) *now = hour();
    return hour();
}
"""


@lru_cache(maxsize=1)
def clock(folder: Path) -> Path | None:
    """The library that stops the clock, built once. Nothing where there is no compiler: then the
    program plays as well, and never twice the same."""
    made = folder / f"clock-{hashlib.sha256(CLOCK.encode()).hexdigest()[:12]}.so"
    if made.is_file():
        return made
    folder.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=folder) as work:
        source, fresh = Path(work) / "clock.c", Path(work) / "clock.so"
        source.write_text(CLOCK)
        # The compiler that `levare setup` asks for.
        command = ["c++", "-x", "c", "-O2", "-shared", "-fPIC", "-o", str(fresh), str(source)]
        try:
            subprocess.run(command, stdin=subprocess.DEVNULL, check=True, capture_output=True)
        except (OSError, subprocess.CalledProcessError):
            return None
        fresh.replace(made)
    return made


def stopped(folder: Path, score: bytes) -> dict[str, str]:
    """The environment of a program for which it is always the hour of that score. Two parts that
    play alike do not get the same chances, or they would sound as one."""
    hour = int.from_bytes(hashlib.sha256(score).digest()[:4]) >> 1
    around = {**os.environ, "LEVARE_HOUR": str(hour)}
    if library := clock(folder):
        around["LD_PRELOAD"] = " ".join(filter(None, [str(library), os.environ.get("LD_PRELOAD")]))
    return around
