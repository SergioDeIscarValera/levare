"""An hour of the day that is always the one of the score."""

import subprocess
import sys

from levare import still

ASK = "import time; a = time.monotonic(); time.sleep(.01); print(time.time(), time.monotonic() > a)"


def asked(around: dict[str, str]) -> str:
    command = [sys.executable, "-c", ASK]
    return subprocess.run(command, env=around, capture_output=True, text=True, check=True).stdout


def test_the_hour_is_that_of_the_score_and_time_goes_on(tmp_path):
    one, other = (still.stopped(tmp_path / "bin", score) for score in (b"one", b"other"))
    assert asked(one) == asked(one) == f"{one['LEVARE_HOUR']}.0 True\n"
    assert one["LEVARE_HOUR"] != other["LEVARE_HOUR"]
    assert len([*(tmp_path / "bin").iterdir()]) == 1


def test_without_a_compiler_it_plays_as_well(tmp_path, monkeypatch):
    monkeypatch.setenv("PATH", str(tmp_path))
    monkeypatch.delenv("LD_PRELOAD", raising=False)
    still.clock.cache_clear()
    around = still.stopped(tmp_path / "none", b"one")
    still.clock.cache_clear()
    assert "LD_PRELOAD" not in around
