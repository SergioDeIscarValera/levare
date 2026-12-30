"""The master as an MP3 under the same ceiling: what the codec leaves out moves the peaks.

How far, nobody knows before it is coded, so it is coded again, softer, until no peak goes over. Two
masters of three need it. But the peaks are read while they come out, and one that is over says
already that there will be another turn, and how soft at least. So that one begins there and then,
and starts afresh if a higher peak comes: most come before the half."""

import re
import subprocess
import tempfile
import time
from pathlib import Path
from shutil import move

from levare.files import measured, meter

TURNS = 4  # at most
SPARE = 0.05  # dB under the ceiling
LOOK = 0.02  # seconds between two looks at the peaks
CALM = 0.3  # seconds with none higher, for the next turn to be worth beginning


class _Turn:
    """The master on its way through the codec, at a gain, to a file and to a meter."""

    def __init__(self, master: Path, title: str, gain: float, folder: Path) -> None:
        self.gain, self.out = gain, folder / f"{abs(gain):.2f}.mp3"
        self.said, self.read, self.top = self.out.with_suffix(".txt"), 0, -99.0
        self.since = 0.0
        command: list[str | Path] = ["ffmpeg", "-v", "error", "-y", "-i", master.absolute()]
        command += ["-af", f"volume={gain:.2f}dB", "-metadata", f"title={title}", "-map", "0:a"]
        command += ["-c:a", "libmp3lame", "-b:a", "320k", "-f", "tee"]
        command += [f"{self.out.name}|[f=mp3]pipe:1"]
        with self.said.open("w") as said:
            coder = subprocess.Popen(
                command, stdin=subprocess.DEVNULL, cwd=folder, stdout=subprocess.PIPE
            )
            self.both = coder, subprocess.Popen(meter("-"), stdin=coder.stdout, stderr=said)
        assert coder.stdout  # it is of the meter now
        coder.stdout.close()

    def ended(self) -> bool:
        return self.both[1].poll() is not None

    def loudest(self) -> float:
        """The highest peak so far, to a tenth of a decibel, or the one of all of it."""
        if self.ended():
            for one in self.both:
                if one.wait():
                    raise subprocess.CalledProcessError(one.returncode, one.args)
            return measured(self.said.read_text())["peak"]
        with self.said.open() as said:
            said.seek(self.read)
            lines = said.read().rpartition("\n")[0]
        self.read += len(lines.encode())
        for found in re.findall(r"TPK:([^d\n]*)dBFS", lines):
            if (top := max(map(float, found.split()))) > self.top:
                self.top, self.since = top, time.monotonic()
        return self.top

    def settled(self) -> bool:
        return self.ended() or time.monotonic() - self.since > CALM

    def stop(self) -> None:
        for one in self.both:
            one.kill()
            one.wait()


def export_mp3(master: Path, title: str, ceiling: float) -> float:
    """Leaves it beside the master, and says at which gain, in dB, all of it had to go."""
    out, left = master.with_suffix(".mp3"), TURNS
    with tempfile.TemporaryDirectory() as room:
        turns = [_Turn(master, title, 0.0, Path(room))]  # each after the one that asked for it
        try:
            while True:
                ended = turns[0].ended()
                for place in range(left - 1):
                    over = turns[place].loudest() - ceiling
                    softer = turns[place].gain - (over + SPARE) if over > 0 else None
                    if softer != (turns[place + 1].gain if turns[place + 1 :] else None):
                        while len(turns) > place + 1:
                            turns.pop().stop()
                        if softer is not None and turns[place].settled():
                            turns.append(_Turn(master, title, softer, Path(room)))
                    if len(turns) == place + 1:
                        break
                if not ended:
                    time.sleep(LOOK)
                elif len(turns) == 1:
                    break
                else:
                    del turns[0]
                    left -= 1
            move(turns[0].out, out)
            gain = turns[0].gain
        finally:
            for turn in turns:
                turn.stop()
    return gain
