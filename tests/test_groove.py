import numpy as np
import pytest

from levare.engine import RATE
from levare.groove import LOOP, OTHER, against, alike, groove

EIGHTH = 0.2
# Two bars in eighths: a thud, a skin and a click.
TUMBAO = ("x..x..x....x..x.", "......xx......x.", "x.x.x.x.x.x.x.x.")
MARCH = ("x...x...x...x...", "..x...x...x...x.", "xxxxxxxxxxxxxxxx")


def played(loop, bars=16, start=0.0, loud=lambda bar: 1.0):
    out = np.zeros((2, int((bars * 8 * EIGHTH + start + 0.5) * RATE)), np.float32)
    t = np.arange(int(0.12 * RATE)) / RATE
    strokes = [np.sin(2 * np.pi * hz * t) * np.exp(-t * 40) for hz in (55, 250, 6000)]
    for each, stroke in zip(loop, strokes, strict=True):
        for i in range(bars * 8):
            if each[i % LOOP] == "x":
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


def test_what_never_comes_back_has_no_groove():
    assert groove(played(TUMBAO, bars=4)) is None


def test_both_are_laid_one_over_the_other_to_be_read():
    said = "\n".join(against(beaten(MARCH), beaten(TUMBAO)))
    assert "another rhythm" in said
    assert next(line for line in said.splitlines() if line.startswith("  low")).count("9") >= 2
    assert "another rhythm" not in "\n".join(against(beaten(MARCH), beaten(MARCH)))
