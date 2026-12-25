"""Every way that a row of choices can go, all of them at once and none of them written down.

A line of 32 notes with 20 pitches for each is more lines than atoms in the universe. But what a
note costs depends on the two before it and on a little memory, so what is still to come can be
added up from the end, once for each state, and never again. That one sum has several readings:

- with the least of each sum, it is the best line there is, and a proof that no other is better;
- with a sum, it is how many lines there are, exactly;
- with a sum of chances, it draws a line at random as fairly as from a hat that holds them all, and
  says how free each note is.

Costs are in bits: a choice that costs one bit more is half as likely. An infinite one is a law.
"""

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

import numpy as np
from numpy.typing import NDArray

type Table = NDArray[Any]

NEVER = np.inf


@dataclass
class Memory:
    """What has to be remembered of the whole line: a machine that takes a step with each choice.

    `steps[t]` says, for (state, last choice, choice), which state comes next, or -1 if that must
    not be. The axis of the last choice may have a length of one, when it does not matter."""

    states: int
    steps: list[Table]
    ends: Table  # which states may the line end in
    start: int = 0

    def beside(self, other: "Memory") -> "Memory":
        """Two machines as one that remembers both."""
        steps = []
        for mine, its in zip(self.steps, other.steps, strict=True):
            one, two = mine[:, None], its[None, :]
            both = np.where((one < 0) | (two < 0), -1, one * other.states + two)
            steps.append(both.reshape(-1, *both.shape[2:]))
        ends = (self.ends[:, None] & other.ends[None, :]).reshape(-1)
        states = self.states * other.states
        return Memory(states, steps, ends, self.start * other.states + other.start)


@dataclass
class Lattice:
    """`alone[t]` is the cost of each choice at step t, `pairs[t]` of (last, this) and `triples[t]`
    of (before, last, this). A None costs nothing."""

    alone: list[Table]
    pairs: list[Table | None] = field(default_factory=list)
    triples: list[Table | None] = field(default_factory=list)
    memory: Memory | None = None

    def __post_init__(self) -> None:
        self.pairs = self.pairs or [None] * len(self.alone)
        self.triples = self.triples or [None] * len(self.alone)
        if self.memory is None:
            still = [np.zeros((1, 1, len(costs)), int) for costs in self.alone]
            self.memory = Memory(1, still, np.ones(1, bool))

    def __len__(self) -> int:
        return len(self.alone)

    def _here(self, t: int) -> Table:
        """What a choice costs, apart from the one before the last: (last, this)."""
        pair = self.pairs[t] if t else None
        return self.alone[t][None, :] if pair is None else self.alone[t][None, :] + pair

    def _next(self, t: int) -> tuple[Table, Table]:
        assert self.memory
        step = self.memory.steps[t]
        return np.maximum(step, 0), step < 0

    # From the end to the start. `to_come[t][memory, last, this]` is what follows step t.

    def least(self) -> list[Table]:
        """The least that the rest can cost."""
        assert self.memory
        rest = np.where(self.memory.ends, 0.0, NEVER)[:, None, None]
        rest = np.broadcast_to(rest, (self.memory.states, 1, len(self.alone[-1])))
        to_come = [rest]
        for t in range(len(self) - 1, 0, -1):
            cost = self._ahead(t, rest) + self._here(t)[None]
            triple = self.triples[t]
            if triple is None or t < 2:
                rest = cost.min(2)[:, None, :]
            else:
                rest = np.stack([(cost_ + triple).min(2) for cost_ in cost])
            to_come.append(rest)
        return to_come[::-1]

    def _ahead(self, t: int, rest: Table, dead: float = NEVER) -> Table:
        """What follows step t for (memory before it, last, this)."""
        state, never = self._next(t)
        lasts = len(self.alone[t - 1]) if t else 1
        state, never = np.broadcast_arrays(state, never)
        shape = (state.shape[0], lasts, state.shape[2])
        state, never = np.broadcast_to(state, shape), np.broadcast_to(never, shape)
        last = np.arange(lasts)[None, :, None] if rest.shape[1] > 1 else 0
        out = rest[state, last, np.arange(shape[2])[None, None, :]]
        return np.where(never, dead, out)

    def sums(self, heat: float | None = 1.0) -> tuple[list[Table], float]:
        """The sum of the chances of all that can follow, and the base 2 logarithm of the whole.
        With no heat at all each line that is allowed counts as one: the whole is how many."""
        assert self.memory
        rest = self.memory.ends.astype(float)[:, None, None]
        rest = np.broadcast_to(rest, (self.memory.states, 1, len(self.alone[-1])))
        to_come, scale = [rest], 0.0
        for t in range(len(self) - 1, 0, -1):
            part = self._ahead(t, rest, 0.0) * _chance(self._here(t), heat)[None]
            triple = self.triples[t]
            if triple is None or t < 2:
                rest = part.sum(2)[:, None, :]
            else:
                rest = np.einsum("mkx,jkx->mjk", part, _chance(triple, heat))
            top = float(rest.max())
            if top <= 0:
                return [], -np.inf
            rest, scale = rest / top, scale + float(np.log2(top))
            to_come.append(rest)
        first = self._first(rest, heat).sum()
        return to_come[::-1], scale + float(np.log2(first)) if first > 0 else -np.inf

    def _first(self, rest: Table, heat: float | None) -> Table:
        assert self.memory
        ahead = self._ahead(0, rest, 0.0)[self.memory.start]
        return (ahead * _chance(self._here(0), heat))[0]

    def count(self) -> float:
        """The base 2 logarithm of how many lines there are. Minus infinity when there is none."""
        return self.sums(None)[1]

    def best(self) -> tuple[list[int], float]:
        """The line that costs least, and what it costs: infinite when there is none."""
        to_come = self.least()
        path, whole = self._walk(to_come, lambda cost: int(np.argmin(cost)))
        return path, whole

    def draw(self, heat: float = 1.0, many: int = 1, seed: int = 0) -> list[list[int]]:
        """Lines at random, each as often as its chance. More heat, more surprise."""
        to_come, whole = self.sums(heat)
        if not np.isfinite(whole):
            return []
        dice = np.random.default_rng(seed)
        with np.errstate(divide="ignore"):
            ahead = [-np.log2(rest) * heat for rest in to_come]

        def pick(cost: Table) -> int:
            chance = np.exp2(-(cost - cost.min()) / heat)
            return int(dice.choice(len(chance), p=chance / chance.sum()))

        return [self._walk(ahead, pick)[0] for _ in range(many)]

    def _walk(self, to_come: list[Table], pick: Any) -> tuple[list[int], float]:
        assert self.memory
        state, path, whole = self.memory.start, list[int](), 0.0
        for t in range(len(self)):
            last = path[-1] if path else 0
            here = self._here(t)
            cost = here[last if len(here) > 1 else 0].copy()
            triple = self.triples[t]
            if triple is not None and t > 1:
                cost = cost + triple[path[-2], last]
            ahead, never = self._next(t)
            row = last if ahead.shape[1] > 1 else 0
            rest = to_come[t]
            after = rest[ahead[state, row], last if rest.shape[1] > 1 else 0, np.arange(len(cost))]
            full = np.where(never[state, row], NEVER, cost + after)
            if not np.isfinite(full).any():
                return path, NEVER
            choice = pick(full)
            path.append(choice)
            whole += float(cost[choice])
            state = int(ahead[state, row, choice])
        return path, whole

    def cost(self, path: Sequence[int]) -> float:
        """What a line costs, by looking it up: infinite when it may not be."""
        assert self.memory
        whole, state = 0.0, self.memory.start
        for t, x in enumerate(path):
            pair, triple, step = self.pairs[t], self.triples[t], self.memory.steps[t]
            whole += float(self.alone[t][x])
            whole += float(pair[path[t - 1], x]) if pair is not None and t else 0
            if triple is not None and t > 1:
                whole += float(triple[path[t - 2], path[t - 1], x])
            state = step[state, path[t - 1] if step.shape[1] > 1 else 0, x]
            if state < 0:
                return NEVER
        return whole if self.memory.ends[state] else NEVER

    def odds(self, heat: float = 1.0) -> list[Table]:
        """The chance of each choice at each step, over all the lines that there are."""
        assert self.memory
        to_come, whole = self.sums(heat)
        if not np.isfinite(whole):
            return []
        states = self.memory.states
        past = np.zeros((states, 1, len(self.alone[0])))
        state, never = self._next(0)
        begin = self.memory.start
        for x, chance in enumerate(_chance(self._here(0), heat)[0]):
            if not never[begin, 0, x]:
                past[state[begin, 0, x], 0, x] += chance
        out = [_even((past * to_come[0]).sum((0, 1)))]
        for t in range(1, len(self)):
            triple = self.triples[t]
            if triple is None or t < 2:
                flow = past.sum(1)[:, :, None] * np.ones(len(self.alone[t]))
            else:
                flow = np.einsum("mjk,jkx->mkx", past, _chance(triple, heat))
            flow = flow * _chance(self._here(t), heat)[None]
            state, never = self._next(t)
            state = np.broadcast_to(state, flow.shape)
            flow = np.where(never, 0.0, flow)
            past = np.zeros(flow.shape)
            for m in range(states):
                past += np.where(
                    state[m][None] == np.arange(states)[:, None, None], flow[m][None], 0
                )
            past /= past.max() or 1.0
            out.append(_even((past * to_come[t]).sum((0, 1))))
        return out


def _chance(cost: Table, heat: float | None) -> Table:
    return np.isfinite(cost).astype(float) if heat is None else np.exp2(-cost / heat)


def _even(chance: Table) -> Table:
    return np.asarray(chance / chance.sum())
