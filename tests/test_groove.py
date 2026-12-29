import numpy as np
import pytest

from levare.engine import RATE
from levare.groove import OTHER, against, alike, groove, least

EIGHTH = 0.2
# Two bars in eighths: a thud, a skin and a click.
TUMBAO = ("x..x..x....x..x.", "......xx......x.", "x.x.x.x.x.x.x.x.")
MARCH = ("x...x...x...x...", "..x...x...x...x.", "xxxxxxxxxxxxxxxx")
WALTZ = ("x.....x.....", "..x.x...x.x.", "x.x.x.x.x.xx")  # two of three beats


def played(loop, bars=16, start=0.0, loud=lambda bar: 1.0):
    out = np.zeros((2, int((bars * 8 * EIGHTH + start + 0.5) * RATE)), np.float32)
    t = np.arange(int(0.12 * RATE)) / RATE
    strokes = [np.sin(2 * np.pi * hz * t) * np.exp(-t * 40) for hz in (55, 250, 6000)]
    for each, stroke in zip(loop, strokes, strict=True):
        for i in range(bars * 8):
            if each[i % len(each)] == "x":
                at = int((start + i * EIGHTH) * RATE)
                out[:, at : at + len(stroke)] += 0.2 * loud(i // 8) * stroke
    return out


def beaten(loop, **how):
    start = how.get("start", 0.0)
    return groove(played(loop, **how), start + np.arange(16 * 8) * EIGHTH)


def test_the_same_rhythm_is_the_same_and_another_is_another():
    one, other = beaten(TUMBAO), beaten(MARCH)
    assert alike(one.loop, one.loop) == (pytest.approx(1), 0)
    assert alike(one.loop, other.loop)[0] < OTHER
    assert one.bpm == pytest.approx(150)
    assert one.again < 0.5


def test_it_does_not_matter_where_a_bar_begins_nor_which_section_is_loud():
    late = tuple(each[3:] + each[:3] for each in TUMBAO)
    near, turn = alike(beaten(late).loop, beaten(TUMBAO).loop)
    assert near > 0.95
    assert turn == 3
    grown = beaten(TUMBAO, loud=lambda bar: 0.1 if bar < 8 else 1.0)
    assert alike(grown.loop, beaten(TUMBAO).loop)[0] > 0.95


def test_it_finds_the_beats_by_itself():
    found = groove(played(TUMBAO, start=0.4))
    assert alike(found.loop, beaten(TUMBAO).loop)[0] > 0.8


def test_the_tempo_of_what_swings_is_that_of_its_beats():
    beats = np.arange(16 * 4) * 2 * EIGHTH
    uneven = np.stack([beats, beats + 2 * EIGHTH * 2 / 3], 1).ravel()
    assert groove(played(TUMBAO), uneven).bpm == pytest.approx(150)


def test_what_never_comes_back_has_no_groove():
    assert groove(played(TUMBAO, bars=4)) is None


def test_both_are_laid_one_over_the_other_to_be_read():
    said = "\n".join(against(beaten(MARCH), beaten(TUMBAO)))
    assert "another rhythm" in said
    assert next(line for line in said.splitlines() if line.startswith("  low")).count("9") >= 2
    assert "another rhythm" not in "\n".join(against(beaten(MARCH), beaten(MARCH)))


def test_a_waltz_is_folded_in_threes_and_is_nothing_like_a_march():
    waltz, march = beaten(WALTZ), beaten(MARCH)
    assert waltz.loop.shape[1] == 12
    assert march.loop.shape[1] == 16
    assert alike(waltz.loop, waltz.loop) == (pytest.approx(1), 0)
    assert alike(march.loop, waltz.loop)[0] < OTHER
    said = against(waltz, march)
    assert "Theirs goes in threes" in "\n".join(said)
    assert said[1].split() == ["1", "&", "2", "&", "3", "&", "4", "&"] * 2


def test_what_never_stops_behind_is_missed():
    bare, audio = beaten(TUMBAO), played(TUMBAO)
    hiss = np.random.default_rng(1).normal(0, 0.01, audio.shape).astype(np.float32)
    behind = groove(audio + hiss, np.arange(16 * 8) * EIGHTH)
    assert "yours falls to nothing in" in "\n".join(against(behind, bare))
    assert "yours leaves no hole in" in "\n".join(against(bare, behind))
    assert "yours falls" not in "\n".join(against(behind, behind))


def test_who_is_kept_for_the_end_is_seen_in_the_tenths():
    grown = beaten(TUMBAO, loud=lambda bar: 0.1 if bar < 8 else 1.0)
    assert grown.grows.shape == (4, 10)
    assert (grown.grows[:, :4] < -15).all()
    assert (grown.grows[:, 6:] > -6).all()
    said = against(grown, beaten(TUMBAO))
    low = said[next(i for i, line in enumerate(said) if line.startswith("shape")) + 1 :][:2]
    assert low[0].split()[1:4] == ["0", "0", "0"]
    assert low[1].split() == ["9"] * 10


def test_who_is_narrow_where_the_other_is_wide_is_told_the_tenth():
    beats, loop = np.arange(16 * 8) * EIGHTH, played(TUMBAO)
    room = np.random.default_rng(3).normal(0, 0.01, loop.shape[1]).astype(np.float32)
    wide = loop + np.stack([room, -room])
    late = wide.copy()
    late[:, : loop.shape[1] // 4] = loop[:, : loop.shape[1] // 4]
    theirs, yours = groove(wide, beats), groove(late, beats)
    said = "\n".join(against(theirs, yours))
    assert "yours is narrow in 1, 2 of 10" in said
    assert "narrow" not in "\n".join(against(theirs, theirs))


def test_whoever_sings_is_taken_out_and_the_sides_stay():
    beats, loop = np.arange(16 * 8) * EIGHTH, played(TUMBAO)
    room = np.random.default_rng(3).normal(0, 0.01, loop.shape[1]).astype(np.float32)
    wide = loop + np.stack([room, -room])
    alone = wide.mean(0, keepdims=True)
    assert groove(alone, beats, wide).sides == pytest.approx(groove(wide, beats).sides, abs=0.1)
    assert (groove(alone, beats).sides < -60).all()


def test_who_knows_the_bar_is_believed():
    """Eight bars over eight chords look as much like threes as like fours."""
    assert groove(played(WALTZ), np.arange(16 * 8) * EIGHTH, bar=4).loop.shape[1] == 16
    assert groove(played(MARCH), np.arange(16 * 8) * EIGHTH, bar=3).loop.shape[1] == 12


def test_eight_bars_are_enough_in_threes_and_in_fours():
    assert (least(4), least(3), least(6), least()) == (64, 48, 48, 64)
    six = played(WALTZ, bars=6)
    assert groove(six, np.arange(48) * EIGHTH, bar=3) is not None
    assert groove(six, np.arange(48) * EIGHTH) is None


def test_another_metre_is_told_and_is_no_fault():
    said = "\n".join(against(beaten(MARCH), beaten(WALTZ)))
    assert "Theirs goes in fours and yours does not: if you chose that" in said
