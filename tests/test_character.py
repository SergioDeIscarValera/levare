"""What a recording is like: the sums of the network, and what is said of them."""

import json
import re
import struct
from pathlib import Path

import numpy as np
import pytest

from levare import character, cli
from levare.aside import Task, tasks
from levare.engine import RATE
from levare.files import save

RNG = np.random.default_rng(7)


def some(*shape: int) -> np.ndarray:
    return RNG.normal(size=shape).astype(np.float32)


@pytest.fixture
def known(monkeypatch) -> dict[str, np.ndarray]:
    kept: dict[str, np.ndarray] = {}
    monkeypatch.setattr(character, "_known", lambda: kept)
    return kept


def test_the_large_tables_come_in_whole_numbers(monkeypatch, tmp_path: Path) -> None:
    table, step = np.array([[127, -3], [0, 5]], np.int8), np.array([[0.5], [2]], np.float32)
    head = {
        "a": {"dtype": "I8", "shape": [2, 2], "data_offsets": [0, 4]},
        "a.step": {"dtype": "F32", "shape": [2, 1], "data_offsets": [4, 12]},
    }
    said = json.dumps(head).encode()
    path = tmp_path / "some.safetensors"
    path.write_bytes(struct.pack("<Q", len(said)) + said + table.tobytes() + step.tobytes())
    monkeypatch.setattr(character, "FILE", path)
    character._known.cache_clear()
    try:
        found = character._known()
    finally:
        character._known.cache_clear()
    assert list(found) == ["a"]
    assert found["a"].tolist() == [[63.5, -1.5], [0, 10]]


def test_pieces_that_are_heard_together_are_heard_as_if_alone(known) -> None:
    sizes = zip((4, 8, 16, 32), character.HEADS, character.DEPTHS, strict=True)
    known |= {"patch_embed.proj.weight": some(4, 1, 4, 4), "patch_embed.proj.bias": some(4)}
    known |= {
        f"{name}.weight": some(n) / 9 + 1 for name, n in (("patch_embed.norm", 4), ("norm", 32))
    }
    known |= {f"{name}.bias": some(n) for name, n in (("patch_embed.norm", 4), ("norm", 32))}
    known |= {"linear1.weight": some(8, 32), "linear1.bias": some(8)}
    known |= {"linear2.weight": some(8, 8), "linear2.bias": some(8)}
    for stage, (deep, heads, depth) in enumerate(sizes):
        for number in range(depth):
            name = f"layers.{stage}.blocks.{number}"
            for part in ("before", "after"):
                known[f"{name}.layernorm_{part}.weight"] = some(deep) / 9 + 1
                known[f"{name}.layernorm_{part}.bias"] = some(deep) / 9
            for part in ("self.query", "self.key", "self.value", "output.dense"):
                known[f"{name}.attention.{part}.weight"] = some(deep, deep) / deep
                known[f"{name}.attention.{part}.bias"] = some(deep) / 9
            known[f"{name}.attention.self.relative_position_bias_table"] = some(225, heads)
            known[f"{name}.intermediate.dense.weight"] = some(4 * deep, deep) / deep
            known[f"{name}.intermediate.dense.bias"] = some(4 * deep) / 9
            known[f"{name}.output.dense.weight"] = some(deep, 4 * deep) / deep
            known[f"{name}.output.dense.bias"] = some(deep) / 9
        if stage < 3:
            known[f"layers.{stage}.downsample.norm.weight"] = some(4 * deep) / 9 + 1
            known[f"layers.{stage}.downsample.norm.bias"] = some(4 * deep) / 9
            known[f"layers.{stage}.downsample.reduction.weight"] = some(2 * deep, 4 * deep) / deep
    squares = [some(character.SIDE, character.SIDE) for _ in range(3)]
    each = np.concatenate([character.features([square]) for square in squares])
    assert each.shape == (3, 8)
    assert np.abs(each[0] - each[1]).max() > 1e-3
    assert np.allclose(character.features(squares), each, atol=1e-4)


def test_a_line_is_nearly_a_line_when_it_is_wider() -> None:
    places, much = character._wider()
    line = np.arange(character.LOOKS, dtype=float)
    wide = (line[places] * much[:, :, 0]).sum(1)
    assert np.allclose(much.sum(1), 1, atol=1e-6)
    assert np.allclose(wide[2:-2], np.linspace(0, character.LOOKS - 1, 1024)[2:-2], atol=0.06)
    assert wide[0] == 0  # the first and the last are where they were
    assert wide[-1] == character.LOOKS - 1


def test_a_pane_goes_back_where_it_was() -> None:
    x = some(16, 16, 3)
    panes = character._panes(x)
    assert np.array_equal(panes[1], x[:8, 8:].reshape(64, 3))
    assert np.array_equal(character._whole(panes, 16), x)


@pytest.mark.parametrize("turned", [False, True])
def test_each_place_asks_the_ones_near_it(known, turned: bool) -> None:
    heads, deep, side = 2, 4, 16
    for part in ("self.query", "self.key", "self.value", "output.dense"):
        known |= {f"a.{part}.weight": some(deep, deep), f"a.{part}.bias": some(deep)}
    known["a.self.relative_position_bias_table"] = some(225, heads)
    x, half = some(side, side, deep), 4 if turned else 0

    def of(part: str, place: tuple[int, int]) -> np.ndarray:
        made = known[f"a.{part}.weight"] @ x[place] + known[f"a.{part}.bias"]
        return made.reshape(heads, -1)

    def room(place: tuple[int, int]) -> tuple[int, ...]:
        """The pane of a place, if they begin half a pane before the edge."""
        return tuple((at - half) // 8 for at in place)

    every = list(np.ndindex(side, side))
    slowly = np.zeros_like(x)
    for one in every:
        near = [other for other in every if room(other) == room(one)]
        score = np.array([
            (of("self.query", one) * of("self.key", other)).sum(1) / np.sqrt(deep // heads)
            + known["a.self.relative_position_bias_table"][
                (one[0] - other[0] + 7) * 15 + one[1] - other[1] + 7
            ]
            for other in near
        ])  # fmt: skip
        score = np.exp(score) / np.exp(score).sum(0)
        told = sum(s[:, None] * of("self.value", o) for s, o in zip(score, near, strict=True))
        out = known["a.output.dense.weight"] @ np.ravel(told) + known["a.output.dense.bias"]
        slowly[one] = out
    assert np.allclose(character._asked(x, "a", heads, turned), slowly, atol=1e-4)


def test_how_loud_it_is_says_nothing(monkeypatch) -> None:
    monkeypatch.setattr(character, "_known", dict)
    monkeypatch.setattr(character, "seen", lambda mono: mono)
    monkeypatch.setattr(character, "features", lambda some: np.stack(some)[:, :512])
    audio = some(2, 21 * RATE) / 9
    loud, soft = character.heard(audio), character.heard(audio / 4)
    assert loud.shape == (2, 512)
    assert np.allclose(loud, soft, atol=1e-5)
    assert len(character.heard(some(2, 300 * RATE) / 9)) == character.MANY
    audio[:, 11 * RATE :] /= 100  # what dies away has no say
    assert len(character.heard(audio)) == 1
    assert not character.heard(np.zeros((2, RATE), np.float32)).any()


def test_what_nobody_hears_changes_nothing(known, monkeypatch) -> None:
    ones, none = np.ones(character.BANDS, np.float32), np.zeros(character.BANDS, np.float32)
    known |= {"batch_norm.weight": ones, "batch_norm.running_var": ones}
    known |= {"batch_norm.bias": none, "batch_norm.running_mean": none}
    t = np.arange(character.PIECE) / RATE
    tone = (np.sin(2 * np.pi * 440 * t) / 5).astype(np.float32)
    hiss = some(character.PIECE) * 10 ** (-90 / 20)
    alone, under = character.seen(tone), character.seen(tone + hiss)
    assert alone.shape == (character.SIDE, character.SIDE)
    assert np.abs(alone - under).max() < 1  # dB
    assert np.ptp(alone) > 40
    monkeypatch.setattr(character, "AIR", 1e-10)
    assert np.abs(character.seen(tone) - character.seen(tone + hiss)).max() > 10


def test_what_is_short_goes_round(monkeypatch) -> None:
    monkeypatch.setattr(character, "_known", dict)
    monkeypatch.setattr(character, "seen", lambda mono: mono)
    monkeypatch.setattr(character, "features", np.stack)
    (made,) = character.heard(some(2, 4 * RATE) / 9)
    assert len(made) == character.PIECE
    assert np.array_equal(made[: 4 * RATE], made[4 * RATE : 8 * RATE])


def test_each_section_is_heard_in_its_middle(monkeypatch) -> None:
    monkeypatch.setattr(character, "_known", dict)
    monkeypatch.setattr(character, "seen", lambda mono: mono)
    monkeypatch.setattr(character, "features", np.stack)
    audio = np.tile(np.arange(60 * RATE, dtype=np.float32) / RATE + 1, (2, 1)) / 100
    (made,) = tasks([character.passing(audio, [(0, 30), (30, 34), (34, 99), (59.9, 60)])])
    seconds = made / made[0, 0] * 11 - 1  # the first one begins ten seconds after the start
    assert seconds[:, 0] == pytest.approx([10, 30, 42, 59], abs=0.01)
    assert seconds[1, 4 * RATE] == pytest.approx(30, abs=0.01)  # what is short goes round


def test_a_character_is_said_in_words() -> None:
    read = character._read()
    many = int(read["many"])
    words = read["words"].tolist()
    assert len(words) == len(read["table"]) == read["steps"].shape[1]
    raw = read["table"][words.index("raw")].astype(np.float32)
    calm = read["table"][words.index("calm")].astype(np.float32)
    middle = read["middle"]
    one, other = ((middle + 3 * (word - middle)) for word in (raw, calm))
    at = character.places(one)
    assert at["raw"] > 99 > 50 > at["calm"]
    assert all(0 <= place <= 100 for place in at.values())
    most, least, others = character.told(one)[1:]
    assert "raw 100" in most
    assert "calm" not in most
    assert "raw" not in least
    assert sorted(re.findall(r"([a-z-]+) \d", most + least + others)) == sorted(words)
    assert many < len(words)  # some are asked for and are no character
    said = character.against(one, other)
    assert "raw 100 (" in said[1]
    assert "raw 100 (" in said[2]
    assert "calm" in said[3]
    same = character.against(one, one)
    assert "nothing" in same[2]
    assert "nothing" in same[3]
    assert "1.00, more than 100 of" in same[4]


def test_a_check_compares_them(monkeypatch, tmp_path: Path, capsys) -> None:
    theirs, ours = tmp_path / "theirs.wav", tmp_path / "ours.wav"
    save(theirs, some(2, 8 * RATE) / 9)
    save(ours, some(2, 8 * RATE) / 9)
    monkeypatch.setattr("sys.argv", ["levare", "check", str(ours), "--like", str(theirs)])
    monkeypatch.setattr(character, "ready", lambda: False)
    cli.main()
    assert "levare sounds ears" in capsys.readouterr().out
    monkeypatch.setattr(character, "ready", lambda: True)

    def listening(_: np.ndarray) -> Task[np.ndarray]:
        return Task([], lambda _: character._read()["middle"] + some(512) / 50)

    monkeypatch.setattr(character, "listening", listening)
    cli.main()
    assert "yours lacks" in capsys.readouterr().out
