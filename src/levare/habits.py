"""What the last pieces made on this machine have in common. Whoever writes a piece does not know
the ones before, and picks each time the first of each list: somebody who heard five of them told
Levare from a published piece by its sounds and its form, and not because it was worse."""

import json
from collections import Counter
from collections.abc import Iterable
from contextlib import suppress
from dataclasses import asdict, dataclass

import numpy as np

from levare.engine import PATCHES, SOUNDS, Sfz, Surge
from levare.errors import LevareError
from levare.score import Song
from levare.sounds import ROOT

KEPT = ROOT / "pieces.jsonl"
MANY = 40  # pieces that are kept
LAST = 8  # and that somebody who listens has in their ear
SHORT = 60  # seconds under which it is a base or a sting, and no piece
OFTEN = 3  # of the last ones that have a sound, for it to be a habit
NEAR = 2  # beats a minute that nobody tells apart


@dataclass(frozen=True)
class Piece:
    title: str
    bpm: float
    key: str
    lift: int  # semitones from where it begins to where it ends
    sounds: tuple[str, ...]


def _called(instrument: object) -> str:
    """An instrument as `find` says it, without its folders. A kit is one, whatever it plays."""
    from levare.drums import KITS

    if kits := [name for name, (sound, _) in KITS.items() if sound == instrument]:
        return f'Drums "{kits[0]}"'
    with suppress(LevareError):
        if isinstance(instrument, Sfz) and not instrument.pressed:
            return instrument.path.relative_to(SOUNDS).stem
        if isinstance(instrument, Surge):
            return f"surge:{instrument.path.relative_to(PATCHES).stem}"
    return ""


def lift(song: Song) -> int:
    """How many semitones higher or lower than it began a piece ends, by the notes that it has in
    its first half and in its last quarter, before the last chord."""
    notes = [
        note
        for track in song.tracks.values()
        if getattr(track.instrument, "tuned", True)
        for note in track.notes
    ]
    if not notes:
        return 0
    end = max(note.start for note in notes)

    def held(low: float, high: float) -> np.ndarray:
        out = np.zeros(12)
        for note in notes:
            if low * end <= note.start < high * end:
                out[note.pitch % 12] += note.length
        return out - out.mean()

    first, last = held(0.1, 0.45), held(0.8, 0.95)
    size = float(np.sqrt((first @ first) * (last @ last)))
    if not size:
        return 0
    alike = [float(np.roll(first, turn) @ last) / size for turn in range(12)]
    best = int(np.argmax(alike))
    best = best if best <= 6 else best - 12
    # A fourth or a fifth away is a part on another chord as often as another key.
    if abs(best) >= 5 or alike[best] < 0.8 or alike[best] - alike[0] < 0.15:
        return 0
    return best


def of(song: Song) -> Piece:
    sounds = {_called(track.instrument) for track in song.tracks.values() if track.notes}
    return Piece(song.title, song.bpm, song.key, lift(song), tuple(sorted(sounds - {""})))


def kept() -> list[Piece]:
    """The pieces made here, the last one at the end."""
    out = []
    with suppress(OSError):
        for line in KEPT.read_text().splitlines():
            with suppress(ValueError, TypeError, KeyError):
                said = json.loads(line)
                out.append(Piece(**said | {"sounds": tuple(said["sounds"])}))
    return out


def keep(piece: Piece) -> None:
    """Writes a piece down, in the place of the one of that title that there was."""
    others = [one for one in kept() if one.title != piece.title]
    every = [*others[1 - MANY :], piece]
    fresh = KEPT.with_suffix(".new")
    with suppress(OSError):  # a folder that nobody may write in is no reason to lose a render
        KEPT.parent.mkdir(parents=True, exist_ok=True)
        fresh.write_text("".join(f"{json.dumps(asdict(one))}\n" for one in every))
        fresh.replace(KEPT)


def _often(pieces: Iterable[Piece]) -> list[tuple[str, int]]:
    many = Counter(sound for piece in pieces for sound in piece.sounds)
    return [(sound, times) for sound, times in many.most_common() if times >= OFTEN]


def told() -> str:
    """The last pieces, and what comes back in them."""
    last = kept()[-LAST:]
    if not last:
        return "No piece was made here yet: nothing to repeat."
    wide = max(len(piece.title) for piece in last)
    out = [f"The last {len(last)} made here, the newest first:"]
    out += [
        f"  {piece.title:{wide}}  {piece.bpm:.0f} bpm  {piece.key or '?'}"
        + (f", and {piece.lift:+d} semitones at the end" if piece.lift else "")
        for piece in reversed(last)
    ]
    if often := _often(last):
        out.append("What comes back in them, and who hears them knows by now:")
        out += [f"  {sound}  in {times}" for sound, times in often]
    else:
        out.append(f"No sound was in {OFTEN} of them.")
    return "\n".join(out)


def again(piece: Piece) -> str:
    """What a piece has that was in the ones before it, if it is much."""
    last = [one for one in kept() if one.title != piece.title][-LAST:]
    if len(last) < OFTEN:
        return ""
    said = [f"{sound} (in {times})" for sound, times in _often(last) if sound in piece.sounds]
    if len(said) * 3 < len(piece.sounds):
        said = []
    more = []
    if (same := sum(abs(one.bpm - piece.bpm) <= NEAR for one in last)) >= OFTEN:
        more.append(f"{piece.bpm:.0f} bpm is, within {NEAR}, that of {same}")
    if piece.lift and (same := sum(one.lift == piece.lift for one in last)) >= OFTEN:
        more.append(f"{same} went {piece.lift:+d} semitones at the end as well")
    if said:
        many = f"{len(said)} of its {len(piece.sounds)} sounds"
        more.insert(0, f"{many} come back: {', '.join(said)}")
    if not more:
        return ""
    return f"of the last {len(last)} pieces made here, {'; '.join(more)}"
