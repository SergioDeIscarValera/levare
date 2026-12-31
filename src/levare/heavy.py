"""Heavy guitars: riffs of chords of a fifth, muted by the palm of the hand or let ring, played
twice, once to each side. Two people that play the same are wide; a copy moved to a side is not."""

import re
from collections.abc import Callable
from dataclasses import dataclass

from levare import fx
from levare.balance import Wish
from levare.engine import Sfz
from levare.errors import LevareError
from levare.mix import Channel
from levare.score import Song, Track, loose, pitch

SIXTEENTH = 0.25
WORD = re.compile(r"([xe])(\d+)(?:@([A-G][b#]?\^?))?|([A-G][b#]?\^?|-)/(\d+)")
BRIGHT = {"L": 0.0, "R": 2.0}  # no two amplifiers are set the same


@dataclass(frozen=True)
class Guitars:
    """Two guitars, with a track for what each of them mutes and another for what it lets ring."""

    muted: tuple[Track, Track]
    open: tuple[Track, Track]
    low: int  # the open string, that a word with no name plays

    def riff(
        self, beat: float, text: str, bass: Track | None = None, velocity: float = 100
    ) -> list[float]:
        """Bars of sixteenths. `x4` is four muted ones on the open string and `e2` two muted
        eighths, `x2@G` two on G, `F/3` a chord that rings for three, `F^/3` an octave up and `-/2`
        a rest; `%` is the bar before, again. The `bass` does the same an octave under. It returns
        the beats where the hand comes down, that are those of the kick."""
        struck, before = [], ""
        for bar, said in enumerate(b for b in text.split("|") if b.strip()):
            before = before if said.strip() == "%" else said
            at = 0
            for word in before.split():
                found = WORD.fullmatch(word)
                if not found:
                    raise LevareError(
                        f"{word!r} is no stroke: x4 or e2 muted, x2@G on another chord, F/3 to "
                        "ring, -/2 to rest"
                    )
                hand, many, where, name, long = found.groups()
                step = {"x": 1, "e": 2, None: int(long or 0)}[hand]
                for _ in range(int(many or 1)):
                    if name != "-":
                        now = beat + bar * 4 + at * SIXTEENTH
                        key = self._root(where or name) if where or name else self.low
                        self._strike(now, key, step * SIXTEENTH, bool(hand), velocity, at, bass)
                        struck.append(now)
                    at += step
            if at != 16:
                raise LevareError(f"a bar of {at} sixteenths and not of 16: {before.strip()}")
        return struck

    def channels(
        self,
        heard: Wish = 7,
        gain: float = 45,
        room: float = -22,
        amp: Callable[..., fx.Effect] = fx.high_gain,
    ) -> dict[str, Channel]:
        """Their place in the mix, for the `channels` of a `Desk`: hard to each side, each through
        an amplifier of its own, with a little of the return that is called `room`. For a rock
        and not a metal, `gain=24, amp=fx.crunch`."""
        return {
            track.name: Channel(
                heard=heard,
                pan=-0.9 if side == "L" else 0.9,
                fx=[amp(gain, bright=BRIGHT[side])],
                sends={"room": room},
            )
            for pair in (self.muted, self.open)
            for side, track in zip("LR", pair, strict=True)
        }

    def _root(self, name: str) -> int:
        step = pitch(name.rstrip("^") + "2")
        return self.low + (step - self.low) % 12 + 12 * name.endswith("^")

    def _strike(
        self,
        beat: float,
        key: int,
        long: float,
        mute: bool,
        velocity: float,
        at: int,
        bass: Track | None,
    ) -> None:
        # The hand goes down on the beat and up between two: it leans on the first.
        hard = velocity + (6 if at % 4 == 0 else 0 if at % 2 == 0 else -5) + (0 if mute else 6)
        for i, track in enumerate(self.muted if mute else self.open):
            much = hard + loose(f"{track.name}{beat}", 4)
            track.note(beat, key, long * 0.95, much, shift=loose(f"{i}{beat}{key}", 30) / 10)
        if bass:
            bass.note(beat, key - 12, long * (0.85 if mute else 0.95), hard - 4)


def guitars(song: Song, low: str | int = "E2", name: str = "guitar") -> Guitars:
    """Two guitars tuned down to `low`, from B1, a guitar of seven strings, to E2, the usual one."""

    def pair(what: str) -> tuple[Track, Track]:
        left, right = (
            song.track(f"{name} {what} {side}", Sfz(f"Heavy {what.title()} {side}"))
            for side in "LR"
        )
        return left, right

    return Guitars(pair("muted"), pair("open"), pitch(low))
