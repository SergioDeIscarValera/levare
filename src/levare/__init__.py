import ctypes
import os
import sys
from contextlib import suppress
from pathlib import Path

# The sums here are small and there are many at once: one thread each. Left alone, the algebra under
# numpy starts one for each core, and they burn all of them while they wait for work.
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("DUCC0_NUM_THREADS", "1")  # the transforms of scipy, the same
# On a Mac the algebra is that of the system, and its threads do not live in a process born of one.
os.environ.setdefault("VECLIB_MAXIMUM_THREADS", "1")


def _quiet() -> None:
    """The same for who loaded numpy before this, when its algebra no longer reads what is above."""
    if sys.platform == "darwin":
        algebra = ctypes.CDLL("/System/Library/Frameworks/Accelerate.framework/Accelerate")
        with suppress(AttributeError):  # born with macOS 15
            algebra.BLASSetThreading(1)
        return
    maps = Path("/proc/self/maps").read_text().splitlines()
    for path in {line.split(maxsplit=5)[-1] for line in maps if "openblas" in line}:
        library = ctypes.CDLL(path)
        for name in ("scipy_openblas", "openblas"):
            for ending in ("64_", ""):
                with suppress(AttributeError):
                    library[f"{name}_set_num_threads{ending}"](
                        int(os.environ["OPENBLAS_NUM_THREADS"])
                    )


if "numpy" in sys.modules:
    with suppress(OSError, ValueError):
        _quiet()
