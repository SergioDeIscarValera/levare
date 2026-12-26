"""Rhythms for a tune, as people sing them."""

from fractions import Fraction

import pytest

from levare.clay import mould
from levare.errors import LevareError
from levare.rhythm import rhythm
from levare.score import Song, lasts


def bars(text: str, beats: int = 4) -> list[list[tuple[Fraction, Fraction]]]:
    """Where the notes of each bar begin, and all that the words last."""
    out: dict[int, list[tuple[Fraction, Fraction]]] = {}
    at = Fraction(0)
    for word in text.replace("|", " ").split():
        name, _, rest = word.partition(":")
        long = Fraction(rest)
        if name == "_":
            out.setdefault(int(at // beats), []).append((at % beats, long))
        at += long
    return [out.get(bar, []) for bar in range(int(at // beats))]


@pytest.mark.parametrize(("style", "beats"), [("pop", 4), ("folk", 4), ("folk", 3), ("jazz", 4)])
def test_the_same_letter_is_the_same_rhythm_and_the_bars_are_full(style: str, beats: int) -> None:
    for seed in range(4):
        text = rhythm("abab abac", style, beats=beats, seed=seed)
        found = bars(text, beats)
        assert len(found) == 8
        begins = [[at for at, _ in bar] for bar in found]
        assert begins[0] == begins[2] == begins[4] == begins[6]
        assert begins[1] == begins[3] == begins[5]


def test_a_phrase_ends_with_a_breath() -> None:
    for seed in range(8):
        text = rhythm("abcd efgh", seed=seed)
        spans, at = [], Fraction(0)
        for word in text.replace("|", " ").split():
            name, _, rest = word.partition(":")
            spans += [(at, name)] if name == "_" else []
            at += Fraction(rest)
        waits = [(a, b - a) for (a, _), (b, _) in zip(spans, [*spans[1:], (at, "")], strict=True)]
        assert any(long >= Fraction(3, 2) and a + long >= 12 and a < 16 for a, long in waits)


def test_a_digit_asks_for_more_notes() -> None:
    def many(busy: int) -> int:
        return sum(rhythm(busy=busy, seed=seed).count("_") for seed in range(8))

    assert many(1) < many(5) < many(9)


def test_silent_bars_and_the_same_seed() -> None:
    for seed in range(6):
        some = bars(rhythm("ab-c", seed=seed))
        assert some[2] == []
        assert all(at + long <= 4 for at, long in some[1])
    assert rhythm(seed=5) == rhythm(seed=5) != rhythm(seed=6)


def test_mould_sings_it_and_a_track_plays_it() -> None:
    tune = mould(
        rhythm("abac", "jazz", seed=2), "Dm7 | G7 | Cmaj7 | A7", "C major", "jazz",
        low="A3", high="A5",
    )  # fmt: skip
    song = Song("x", 120)
    song.track("t", None).line(0, tune)
    assert len(song.tracks["t"].notes) == len(tune.pitches)


def test_a_word_may_last_a_third() -> None:
    assert lasts("1/3") == pytest.approx(1 / 3)
    assert lasts("2/3!") == pytest.approx(2 / 3)
    assert (lasts(""), lasts("~"), lasts(".5?"), lasts("3")) == (1, 1, 0.5, 3)


@pytest.mark.parametrize("wrong", ["", "a1", "-- --"])
def test_a_form_that_is_none(wrong: str) -> None:
    with pytest.raises(LevareError):
        rhythm(wrong)
    with pytest.raises(LevareError, match="no rhythm of style 'funk'"):
        rhythm(style="funk")
    with pytest.raises(LevareError, match="pop has no rhythm of 3 beats"):
        rhythm(beats=3)
