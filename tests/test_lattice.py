"""The lattice against the plain way: write down every line there is, and look."""

import itertools

import numpy as np
import pytest

from levare.lattice import Lattice, Memory

SIZES = (3, 4, 2, 4, 3)


def any_lattice(seed, triples=True, memory=True):
    """Costs at random, a fifth of them forbidden, and a machine that counts one of the choices."""
    dice = np.random.default_rng(seed)

    def costs(*shape):
        return np.where(dice.random(shape) < 0.2 / len(shape), np.inf, dice.random(shape) * 4)

    alone = [costs(size) for size in SIZES]
    pairs = [None] + [costs(a, b) for a, b in itertools.pairwise(SIZES)]
    threes = [None, None] + [costs(*SIZES[i : i + 3]) for i in range(len(SIZES) - 2)]
    if not triples:
        threes = [None] * len(SIZES)
        pairs[2] = None
    if not memory:
        return Lattice(alone, pairs, threes)
    # No more than two zeros, one at least, and never one after another.
    steps = []
    for t, size in enumerate(SIZES):
        table = np.repeat(np.arange(3)[:, None, None], SIZES[t - 1] if t else 1, 1)
        table = np.repeat(table, size, 2)
        table[:, :, 0] = np.array([1, 2, -1])[:, None]
        if t:
            table[:, 0, 0] = -1
        steps.append(table)
    twice = Memory(2, [np.array([[[0] * s], [[1] * s]]) for s in SIZES], np.array([True, False]))
    return Lattice(
        alone, pairs, threes, Memory(3, steps, np.array([False, True, True])).beside(twice)
    )


def every_line(lattice):
    """Each line that is allowed, with its cost, by the definition and with no cleverness."""
    for line in itertools.product(*map(range, SIZES)):
        cost, state = 0.0, lattice.memory.start
        for t, x in enumerate(line):
            cost += lattice.alone[t][x]
            if t and lattice.pairs[t] is not None:
                cost += lattice.pairs[t][line[t - 1], x]
            if t > 1 and lattice.triples[t] is not None:
                cost += lattice.triples[t][line[t - 2], line[t - 1], x]
            step = lattice.memory.steps[t]
            state = step[state, line[t - 1] if step.shape[1] > 1 else 0, x]
            if state < 0:
                break
        if state >= 0 and lattice.memory.ends[state] and np.isfinite(cost):
            yield line, cost


@pytest.mark.parametrize("triples", [True, False])
@pytest.mark.parametrize("memory", [True, False])
@pytest.mark.parametrize("seed", range(12))
def test_it_knows_every_line_without_writing_any_down(seed, triples, memory):
    lattice = any_lattice(seed, triples, memory)
    lines = dict(every_line(lattice))
    path, cost = lattice.best()
    if not lines:
        assert cost == np.inf
        assert lattice.count() == -np.inf
        assert lattice.draw() == lattice.odds() == []
        return
    assert cost == pytest.approx(min(lines.values()))
    assert lines[tuple(path)] == pytest.approx(cost) == lattice.cost(path)
    assert 2 ** lattice.count() == pytest.approx(len(lines))
    chance = {line: 2 ** -(cost / 1.7) for line, cost in lines.items()}
    whole = sum(chance.values())
    assert 2 ** lattice.sums(1.7)[1] == pytest.approx(whole)
    for t, odds in enumerate(lattice.odds(1.7)):
        plain = np.zeros(SIZES[t])
        for line, part in chance.items():
            plain[line[t]] += part / whole
        assert odds == pytest.approx(plain)


def test_a_draw_is_fair():
    lattice = any_lattice(3)
    lines = dict(every_line(lattice))
    drawn = [tuple(line) for line in lattice.draw(2.0, 4000, seed=5)]
    whole = sum(2 ** -(cost / 2) for cost in lines.values())
    for line, cost in lines.items():
        share = 2 ** -(cost / 2) / whole
        spread = np.sqrt(share * (1 - share) / 4000)
        assert abs(drawn.count(line) / 4000 - share) < 5 * spread + 1e-9
    assert set(drawn) <= set(lines)
