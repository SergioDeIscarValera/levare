"""The same score, the same sound, to the bit. sfizz repeats itself. Surge XT draws its chances from
the hour of the day, so here that hour is the one that the score says."""

import hashlib
import os
import subprocess
import tempfile
from functools import lru_cache
from pathlib import Path

from levare.system import MAC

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
# A Mac does not take what comes first by its name: it is told which one stands in for which.
CLOCK_ON_A_MAC = """
#include <stdlib.h>
#include <sys/time.h>
#include <time.h>
static long hour(void) {
    const char *said = getenv("LEVARE_HOUR");
    return said ? atol(said) : 0;
}
static int our_clock_gettime(clockid_t which, struct timespec *now) {
    if (which != CLOCK_REALTIME) return clock_gettime(which, now);
    *now = (struct timespec){hour(), 0};
    return 0;
}
static int our_gettimeofday(struct timeval *restrict now, void *restrict zone) {
    if (now) *now = (struct timeval){hour(), 0};
    return 0;
}
static time_t our_time(time_t *now) {
    if (now) *now = hour();
    return hour();
}
#define FOR(theirs, ours) {(const void *)ours, (const void *)theirs}
__attribute__((used, section("__DATA,__interpose"))) static struct { const void *ours, *theirs; }
stand_in[] = {
    FOR(clock_gettime, our_clock_gettime), FOR(gettimeofday, our_gettimeofday), FOR(time, our_time),
};
"""
SOURCE, ENDING, SHARED, FIRST = (
    (CLOCK_ON_A_MAC, "dylib", "-dynamiclib", "DYLD_INSERT_LIBRARIES")
    if MAC
    else (CLOCK, "so", "-shared", "LD_PRELOAD")
)


@lru_cache(maxsize=1)
def clock(folder: Path) -> Path | None:
    """The library that stops the clock, built once. Nothing where there is no compiler: then the
    program plays as well, and never twice the same."""
    made = folder / f"clock-{hashlib.sha256(SOURCE.encode()).hexdigest()[:12]}.{ENDING}"
    if made.is_file():
        return made
    folder.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=folder) as work:
        source, fresh = Path(work) / "clock.c", Path(work) / made.name
        source.write_text(SOURCE)
        # The compiler that `levare setup` asks for.
        command = ["c++", "-x", "c", "-O2", SHARED, "-fPIC", "-o", str(fresh), str(source)]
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
        others = os.environ.get(FIRST)
        around[FIRST] = (":" if MAC else " ").join(filter(None, [str(library), others]))
    return around
