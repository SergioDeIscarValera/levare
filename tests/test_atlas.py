from pathlib import Path

import numpy as np
import pytest
import soundfile

from levare import atlas, ear
from levare.atlas import HELD, TRAITS, WHOLE, traits
from levare.cli import main
from levare.engine import RATE, Sfz
from levare.errors import LevareError
from levare.score import Song

T = np.arange(int(WHOLE * RATE)) / RATE
HZ = 440 * 2 ** ((60 - 69) / 12)


def key_down(rise: float = 0.005, fall: float = 0.05) -> np.ndarray:
    """A note that is held and let go."""
    return np.minimum(1, T / rise) * np.where(T < HELD, 1, np.exp(-(T - HELD) / fall))


def measured(wave: np.ndarray, other: np.ndarray | None = None) -> dict[str, float]:
    audio = 0.2 * np.stack([wave, wave if other is None else other]).astype(np.float32)
    return dict(zip(TRAITS, traits([(60, 100, audio)]), strict=False))


def strings(times: tuple[float, ...]) -> np.ndarray:
    return np.sum([np.sin(2 * np.pi * HZ * k * T) / k for k in times], axis=0)


PLAIN = strings((1, 2, 3, 4)) * key_down()


@pytest.mark.parametrize(
    ("trait", "wave"),
    [
        ("bright", strings(tuple(range(1, 30))) * key_down()),
        ("noise", PLAIN + 0.3 * np.random.default_rng(1).normal(size=len(T)) * key_down()),
        ("bell", strings((1, 2.76, 5.4, 8.93)) * key_down()),
        ("rough", PLAIN * (1 + 0.8 * np.sin(2 * np.pi * 45 * T))),
        ("moves", PLAIN * (1 + 0.7 * np.sin(2 * np.pi * 3 * T))),
        ("tail", strings((1, 2, 3, 4)) * key_down(fall=0.6)),
    ],
)
def test_each_trait_hears_what_it_is_named_after(trait, wave):
    assert measured(wave)[trait] > measured(PLAIN)[trait] + 0.03


def test_a_slow_note_a_plucked_one_and_a_wide_one():
    slow = measured(strings((1, 2, 3, 4)) * key_down(rise=0.4))
    plucked = measured(PLAIN * np.exp(-3 * T))
    wide = measured(PLAIN, strings((1, 2, 3, 4)) * np.roll(key_down(), 1000)[::1] * -1)
    plain = measured(PLAIN)
    assert slow["quick"] < plain["quick"]
    assert plucked["held"] < plain["held"] - 20
    assert wide["wide"] > 0.9 > 0.01 > plain["wide"]


def test_a_stronger_hand_is_told_from_the_same_one():
    soft, loud = (np.stack([PLAIN, PLAIN]) * level for level in (0.02, 0.3))
    touch = list(TRAITS).index("touch")
    assert traits([(60, 50, soft), (60, 110, loud)])[touch] > 20
    assert traits([(60, 50, loud), (60, 110, loud)])[touch] == 0


def test_every_word_is_made_of_traits():
    assert all(trait in TRAITS for made in atlas.WORDS.values() for trait in made)


def test_a_search_puts_first_what_sounds_as_it_was_asked():
    found = atlas.search(["pads"], "dark slow wide")
    assert all("pads" in place.name.lower() for place in found)
    names = list(TRAITS)
    for trait, side in (("bright", -1), ("quick", -1), ("wide", 1)):
        column = [place.digits[names.index(trait)] * side for place in found]
        assert np.mean(column[:10]) > np.mean(column[-10:]) + 3


def test_a_word_that_says_nothing_of_a_sound_is_refused():
    with pytest.raises(LevareError, match="no word for a sound: 'purplish'"):
        atlas.search([], "dark purplish")


def test_the_nearest_to_a_piano_are_struck_and_not_blown():
    piano = next(p.name for p in atlas.places() if "Salamander Grand" in p.name)
    near = atlas.like(piano, [])
    assert piano not in [place.name for place in near]
    held = list(TRAITS).index("held")
    own = next(p for p in atlas.places() if p.name == piano).digits[held]
    assert abs(np.mean([place.digits[held] for place in near[:20]]) - own) < 2


def test_a_note_in_a_file_finds_what_sounds_like_it(tmp_path: Path, monkeypatch, capsys):
    soundfile.write(tmp_path / "note.wav", 0.2 * np.stack([PLAIN, PLAIN]).T, RATE)
    monkeypatch.setattr("levare.sounds.lacking", list)
    monkeypatch.setattr("sys.argv", ["levare", "find", "--like", str(tmp_path / "note.wav")])
    assert main() == 0
    head, *rows = capsys.readouterr().out.splitlines()
    assert head.split() == list(TRAITS)
    assert len(rows) == 20
    noise = [int(row.split()[list(TRAITS).index("noise")]) for row in rows]
    assert np.mean(noise) < 5


def test_a_name_that_is_not_there_says_so():
    with pytest.raises(LevareError, match="is no file, and names 0 instruments"):
        atlas.like("Kazoo of the Moon", [])


def test_the_cast_of_a_piece_has_the_names_of_its_tracks(monkeypatch):
    piano = next(place for place in atlas.places() if "Salamander Grand" in place.name)
    where = Path("here/piano.sfz")
    monkeypatch.setattr(
        atlas, "instruments", lambda _, suffix: {where: piano.name} if suffix == ".sfz" else {}
    )
    monkeypatch.setattr(Sfz, "path", where)
    song = Song("t", 120)
    song.track("hands", Sfz("piano"))
    song.track("kick", Sfz("kit", tuned=False))
    song.track("nobody", None)
    assert [(p.name, p.digits) for p in atlas.cast(song)] == [("hands", piano.digits)]


def test_only_who_would_sound_another_way_is_told_that_it_plays_with_one_strength(monkeypatch):
    touch = list(TRAITS).index("touch")
    known = {place.digits[touch]: place.name for place in atlas.places()}
    where = {Path(f"here/{digit}.sfz"): known[digit] for digit in (0, 9)}
    monkeypatch.setattr(atlas, "instruments", lambda _, kind: where if kind == ".sfz" else {})
    monkeypatch.setattr(Sfz, "path", property(lambda self: Path(f"here/{self.name}.sfz")))

    def said(instrument: object, strengths: tuple[int, ...]) -> list[str]:
        song = Song("t", 120)
        part = song.track("who", instrument)
        for beat in range(20):
            part.note(beat, 60, 1, strengths[beat % len(strengths)])
        return [found.said for found in ear.score_findings(song) if found.check == "touch"]

    (found,) = said(Sfz("9"), (90, 70, 80))
    assert found.endswith(": who 3")
    assert not said(Sfz("9"), (90, 70, 80, 60))
    assert not said(Sfz("0"), (90,))  # an organ
    assert said(Sfz("kit", tuned=False), (90,))
    assert not said(Sfz("kit", tuned=False), (90, 70))  # a beat with an accent
    assert not said("a sampler of one's own", (90,))
