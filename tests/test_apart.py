import json
import os
import pickle
import struct
import zipfile
from pathlib import Path

import numpy as np
import pytest
import scipy

from levare import apart, cast, cli, engine, hear
from levare.aside import Task, aside
from levare.engine import RATE
from levare.files import load, save
from levare.tape import whole
from levare.together import Together
from levare.weights import tables, weights

luck = np.random.default_rng(5)


def some(*shape: int) -> np.ndarray:
    return luck.normal(size=shape).astype(np.float32)


# What is in a file of weights.


def test_reads_safetensors(tmp_path: Path) -> None:
    half, whole = some(2, 3).astype(np.float16), some(4)
    said = {
        "a.weight": {"dtype": "F16", "shape": [2, 3], "data_offsets": [0, 12]},
        "b": {"dtype": "F32", "shape": [4], "data_offsets": [12, 28]},
        "__metadata__": {"any": "thing"},
    }
    head = json.dumps(said).encode()
    path = tmp_path / "some.safetensors"
    path.write_bytes(struct.pack("<Q", len(head)) + head + half.tobytes() + whole.tobytes())
    found = tables(path)
    assert sorted(found) == ["a.weight", "b"]
    assert np.array_equal(found["a.weight"], half.astype(np.float32))
    assert np.array_equal(found["b"], whole)


def zipped(path: Path, said: bytes) -> Path:
    with zipfile.ZipFile(path, "w") as bundle:
        bundle.writestr("some/data.pkl", said)
    return path


def test_a_file_of_weights_runs_nothing(tmp_path: Path) -> None:
    class Trap:
        def __reduce__(self) -> tuple[object, tuple[str]]:
            return os.system, (f"touch {tmp_path}/ran",)

    path = zipped(tmp_path / "trap.pt", pickle.dumps({"weight": Trap()}))
    with pytest.raises(pickle.UnpicklingError, match="is no weight"):
        weights(path)
    assert not (tmp_path / "ran").exists()


def test_a_table_stays_inside_its_numbers() -> None:
    from levare.weights import _table

    store = np.arange(6, dtype=np.float32)
    assert _table(store, 0, (2, 3), (3, 1)).tolist() == [[0, 1, 2], [3, 4, 5]]
    for offset, size, stride in ((1, (2, 3), (3, 1)), (0, (7,), (1,)), (0, (2,), (-1,))):
        with pytest.raises(pickle.UnpicklingError):
            _table(store, offset, size, stride)


# The sums of the networks, against the same ones written the slow way.


@pytest.fixture
def known(monkeypatch) -> dict[str, np.ndarray]:
    kept: dict[str, np.ndarray] = {}
    laid = apart._laid
    monkeypatch.setattr(apart, "_known", lambda: {name: laid(one) for name, one in kept.items()})
    monkeypatch.setattr(cast, "_known", lambda: kept)
    return kept


def test_the_curve_is_the_one_of_a_crowd() -> None:
    x = np.linspace(-9, 9, 9001, dtype=np.float32)
    assert np.abs(apart.bent(x.copy()) - x * scipy.special.ndtr(x.astype(float))).max() < 2e-6


def slow(x: np.ndarray, kernel: np.ndarray, bias: np.ndarray, step: int = 1) -> np.ndarray:
    out = [
        sum(scipy.signal.correlate(x[i], one[i], "valid") for i in range(len(x)))[::step] + b
        for one, b in zip(kernel, bias, strict=True)
    ]
    return np.stack(out)


def test_a_convolution_sees_what_is_around(known) -> None:
    known |= {"a.weight": some(6, 3, 8, 1), "a.bias": some(6)}
    x = some(3, 40, 5)
    assert np.allclose(apart._slid(x, "a", 4), slow(x, *known.values(), 4), atol=1e-4)
    known |= {"b.weight": some(4, 3, 3, 3), "b.bias": some(4)}
    wide = slow(np.pad(x, ((0, 0), (1, 1), (1, 1))), known["b.weight"], known["b.bias"])
    assert np.allclose(apart._slid(apart._around(x, -1, 41, 1), "b"), wide, atol=1e-4)


def branch(known: dict[str, np.ndarray], name: str, many: int) -> None:
    for i in range(2):
        layer, low = f"{name}.dconv.layers.{i}", 2
        known |= {f"{layer}.0.weight": some(low, many, 3), f"{layer}.0.bias": some(low)}
        known |= {f"{layer}.1.weight": some(low), f"{layer}.1.bias": some(low)}
        known |= {f"{layer}.3.weight": some(2 * many, low, 1), f"{layer}.3.bias": some(2 * many)}
        known |= {f"{layer}.4.weight": some(2 * many), f"{layer}.4.bias": some(2 * many)}
        known[f"{layer}.6.scale"] = some(many)


def test_what_evens_the_numbers_may_be_part_of_the_sum(known, monkeypatch) -> None:
    branch(known, "a", 4)
    x = some(4, 3, 50)

    def even(y: np.ndarray, layer: str) -> np.ndarray:
        y = (y - y.mean()) / np.sqrt(y.var() + 1e-5)
        return y * known[f"{layer}.weight"][:, None] + known[f"{layer}.bias"][:, None]

    slowly = x.copy()
    for i in range(2):
        layer, far = f"a.dconv.layers.{i}", 2**i
        for row in range(3):
            wide = np.pad(slowly[:, row], ((0, 0), (far, far)))
            low = sum(
                known[f"{layer}.0.weight"][:, :, j] @ wide[:, j * far :][:, :50] for j in range(3)
            )
            low = even(low + known[f"{layer}.0.bias"][:, None], f"{layer}.1")
            low = low * scipy.special.ndtr(low)
            high = known[f"{layer}.3.weight"][:, :, 0] @ low + known[f"{layer}.3.bias"][:, None]
            high = even(high, f"{layer}.4")
            gate = scipy.special.expit(high[4:])
            slowly[:, row] += known[f"{layer}.6.scale"][:, None] * high[:4] * gate
    for near in (apart.NEAR, 64):  # all of it at once, and a few looks at a time
        monkeypatch.setattr(apart, "NEAR", near)
        assert np.allclose(apart._echoed(x.copy(), "a"), slowly, atol=1e-3)


@pytest.mark.parametrize("looks", [1, 6])
def test_the_blocks_make_no_difference(known, monkeypatch, looks: int) -> None:
    side = (3, 3) if looks > 1 else (3,)
    branch(known, "up.0", 4)
    branch(known, "down", 4)
    known |= {"up.0.rewrite.weight": some(8, 4, *side), "up.0.rewrite.bias": some(8)}
    known |= {"up.0.conv_tr.weight": some(4, 3, 8), "up.0.conv_tr.bias": some(3)}
    known |= {"down.conv.weight": some(4, 3, 8), "down.conv.bias": some(4)}
    known |= {"down.rewrite.weight": some(8, 4, 1), "down.rewrite.bias": some(8)}
    x, over, wave = some(4, 11, looks), some(4, 11, looks), some(3, 42, looks)
    over = np.resize(over, wave.shape)

    def both(_: str = "") -> tuple[np.ndarray, np.ndarray]:
        up = apart._us.empty(*over.shape)
        apart._us.each(42, 5, lambda a, b: up.__setitem__(np.s_[:, a:b], over[:, a:b]))
        apart._up(x, "up.0", up)
        return up.copy(), apart._down(wave, "down").copy()

    made = []
    for near in (1 << 18, 1):
        monkeypatch.setattr(apart, "NEAR", near)
        made.append(both())
    monkeypatch.setattr(apart, "_us", Together(3, 1 << 20))
    made += [each for _, each in aside(both, "abc", 3)]
    assert made[0][0].shape == (3, 42, looks)
    assert made[0][1].shape == (4, 11, looks)
    for up, down in made[1:]:
        assert np.allclose(made[0][0], up, atol=1e-3)
        assert np.allclose(made[0][1], down, atol=1e-3)


def test_what_is_looked_at_can_be_heard_again() -> None:
    sound = scipy.ndimage.gaussian_filter1d(some(2, apart.LONG), 2, axis=1)
    cells = apart._looked(sound)
    for i in range(2):
        hops = [
            apart._sounded(cells[2 * i : 2 * i + 2], a, b) for a, b in ((0, 7), (7, 90), (90, 340))
        ]
        again = np.concatenate(hops)[apart.HOP * 3 // 2 :][: apart.LONG]
        assert np.abs(again - sound[i])[2000:-2000].max() < 1e-4


# All of a recording.


def split(sound: np.ndarray) -> np.ndarray:
    """Whoever takes everything apart in four equal parts."""
    return np.repeat(sound.mean(0, keepdims=True) / 4, 4, 0)


def test_the_pieces_are_joined_without_a_seam(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(engine, "CACHE", tmp_path)
    monkeypatch.setattr(apart, "_known", dict)
    monkeypatch.setattr(apart, "heard", split)
    t = np.arange(20 * RATE) / RATE
    audio = np.stack([np.sin(2 * np.pi * 440 * t), np.sin(2 * np.pi * 660 * t)]).astype("f4") / 3
    told: list[str] = []
    parts = apart.apart(audio, told.append)
    assert told[-1] == "100%"
    whole = parts[:, 0 : audio.shape[1]].sum(0)
    assert np.abs(whole - audio.mean(0))[500:-500].max() < 1e-3
    monkeypatch.setattr(apart, "heard", None)  # what was taken apart once is not again
    again = apart.apart(audio)
    assert np.array_equal(again[:, 0:9999], parts[:, 0:9999])
    two = apart.only(parts, "bass", "rest")
    assert two.shape == (1, audio.shape[1])
    assert np.allclose(two[:, 0:9999], parts[1:3, 0:9999].sum(0))


def test_a_silence_is_not_worth_the_work(monkeypatch) -> None:
    monkeypatch.setattr(apart, "heard", None)
    parts = np.ones((4, 9), np.float32)
    apart._piece(np.zeros((2, RATE), np.float32), 0, parts)
    assert not parts.any()


def test_who_plays_has_a_name_and_a_chance(monkeypatch) -> None:
    names, first, lean, last, bias = cast._learnt()
    assert {"sax", "harp", "electric piano"} <= set(names)
    assert first.shape == (960 + cast.PLAYED.stop - cast.PLAYED.start, len(lean))
    assert last.shape == (len(lean), len(names)) == (len(lean), len(bias))
    monkeypatch.setattr(cast, "_said", lambda _: np.zeros(527, np.float32))
    chances = cast.players(np.zeros((960, 3), np.float32))
    assert all(0 < chance < 1 for chance in chances.values())


def test_each_channel_goes_by_itself(known) -> None:
    known |= {"a.0.weight": some(5, 1, 3, 3), "a.0.bias": some(5)}
    x = some(5, 8, 9)
    each = [slow(np.pad(x[i : i + 1], ((0, 0), (1, 1), (1, 1))), known["a.0.weight"][i : i + 1],
                 known["a.0.bias"][i : i + 1])[0, ::2, ::2] for i in range(5)]  # fmt: skip
    inside = np.pad(x, ((0, 0), (1, 1), (1, 1)))
    assert np.allclose(cast._through(inside, "a", 2), np.stack(each), atol=1e-4)


@pytest.mark.parametrize("gated", [False, True])
@pytest.mark.parametrize("step", [1, 2])
def test_a_few_bands_at_a_time_make_no_difference(known, monkeypatch, step, gated) -> None:
    known |= {"a.0.0.weight": some(6, 4, 1, 1), "a.0.0.bias": some(6)}
    known |= {"a.1.0.weight": some(6, 1, 5, 5), "a.1.0.bias": some(6)}
    known |= {f"a.{2 + gated}.0.weight": some(4, 6, 1, 1), f"a.{2 + gated}.0.bias": some(4)}
    if gated:
        gate = "a.2.conc_se_layers.0"
        known |= {f"{gate}.fc1.weight": some(3, 6), f"{gate}.fc1.bias": some(3)}
        known |= {f"{gate}.fc2.weight": some(6, 3), f"{gate}.fc2.bias": some(6)}
    x = some(4, 13, 10)
    whole = cast._block(x, "a", step, cast._soft)
    assert whole.shape == (4, -(-13 // step), 10 // step)
    monkeypatch.setattr(cast, "NEAR", 1)
    assert np.allclose(cast._block(x, "a", step, cast._soft), whole, atol=1e-4)


def test_the_ear_says_who_sings_and_who_plays(monkeypatch) -> None:
    long, rate = 24 * RATE, 2 * RATE
    t = np.arange(long) / RATE
    click = np.zeros(long, np.float32)
    for at in range(0, long, RATE // 2):
        click[at : at + 2000] = some(2000) * np.exp(-np.arange(2000) / 300) / 8
    chord = sum(np.sin(2 * np.pi * hz * t) for hz in (220, 261.6, 329.6)) / 40
    bass = np.sin(2 * np.pi * 110 * t) / 20
    voice = some(long) / 6 * (t > 8)
    parts = np.stack([click, bass, chord, voice]).astype(np.float32)
    monkeypatch.setattr(apart, "ready", lambda: True)
    monkeypatch.setattr(cast, "ready", lambda: True)
    monkeypatch.setattr(apart, "apart", lambda *_: parts)

    def listening(audio: np.ndarray, wanted: list[int] | None = None) -> Task[np.ndarray]:
        many = len(wanted) if wanted else audio.shape[1] // cast.MOMENT + 1
        return Task([], lambda _: np.zeros((960, many)))

    monkeypatch.setattr(cast, "listening", listening)
    monkeypatch.setattr(cast, "does", lambda _: "raps")
    turns = iter(range(99))
    monkeypatch.setattr(cast, "players", lambda _: {"sax": 0.8 * (next(turns) > 3), "harp": 0.1})
    audio = np.repeat(parts.sum(0, keepdims=True), 2, 0)
    found = hear.hear(Path("some.wav"), audio, one=0.0, bpm=120)
    told = found.told()
    assert found.bars == long // rate
    assert "Somebody raps in bars 5-12" in told
    assert found.plays(1, 12) == "sax 80% in 5-12"
    assert found.plays(1, 4) == "nobody that it can name"
    assert "plays   sax 80%" in told
    assert "harp" not in told
    assert found.rows["voice"][0] == 0 < found.rows["voice"][-1]
    turns = iter(range(999))
    monkeypatch.setattr(cast, "does", lambda _: "")  # it was a flute, taken for a voice
    alone = hear.hear(Path("some.wav"), audio, one=0.0, bpm=120)
    assert "Nobody sings" in alone.told()
    assert not any(alone.rows["voice"])
    assert alone.rows["rest"][-1] == found.rows["voice"][-1]
    quick = hear.hear(Path("some.wav"), audio, one=0.0, bpm=120, whole=True).told()
    assert "Heard whole" in quick
    assert "drums" not in quick
    assert "  plays   sax 80%" in quick
    monkeypatch.setattr(cast, "ready", lambda: False)
    lacking = hear.hear(Path("some.wav"), audio, one=0.0, bpm=120).told()
    assert "levare sounds ears" in lacking
    assert "  plays" not in lacking


def test_the_parts_are_written_down(monkeypatch, tmp_path: Path, capsys) -> None:
    song = tmp_path / "some song.wav"
    save(song, some(2, 2 * RATE) / 9)
    monkeypatch.setattr("sys.argv", ["levare", "apart", str(song)])
    assert cli.main() == 1
    assert "levare sounds ears" in capsys.readouterr().err
    monkeypatch.setattr(apart, "ready", lambda: True)
    monkeypatch.setattr(apart, "apart", lambda audio, *_: split(whole(audio)))
    assert cli.main() == 0
    told = capsys.readouterr().out.splitlines()
    for line, name in zip(told, apart.PARTS, strict=True):
        path, under = line.rsplit("  ", 1)
        assert Path(path) == tmp_path / "some song-parts" / f"{name}.flac"
        assert load(Path(path)).shape == (2, 2 * RATE)
        assert under == "-15 dB"  # a quarter, and of two channels that have nothing in common
    monkeypatch.setattr("sys.argv", ["levare", "apart", str(song), "--to", str(tmp_path / "all")])
    assert cli.main() == 0
    assert (tmp_path / "all" / "some song-parts" / "rest.flac").exists()  # one song, one folder


# And two more of the sums, that take chances of their own.


def test_the_way_back_of_a_layer_is_added_to_what_there_was(known) -> None:
    known |= {"up.0.rewrite.weight": np.zeros((8, 4, 3), "f4"), "up.0.rewrite.bias": some(8)}
    branch(known, "up.0", 4)
    for i in range(2):
        known[f"up.0.dconv.layers.{i}.6.scale"] = np.zeros(4, "f4")
    kernel, bias = some(4, 3, 8), some(3)
    known |= {"up.0.conv_tr.weight": kernel, "up.0.conv_tr.bias": bias}
    gates = known["up.0.rewrite.bias"]
    each = gates[:4] / (1 + np.exp(-gates[4:]))  # every place has the same
    slowly = np.repeat(bias[:, None], 48, 1)
    for place in range(11):
        slowly[:, place * 4 :][:, :8] += np.einsum("m,moi->oi", each, kernel)
    over = some(3, 42, 1)
    out = over.copy()
    apart._up(some(4, 11, 1), "up.0", out)
    assert np.allclose(out[:, :, 0], over[:, :, 0] + apart.bent(slowly)[:, 2:44], atol=1e-4)


def test_each_place_asks_the_others(known, monkeypatch) -> None:
    size, many = 16, 100
    for kind in ("self", "cross"):
        name = f"a.{kind}_attn"
        known |= {f"{name}.in_proj_weight": some(3 * size, size), f"{name}.in_proj_bias": some(48)}
        known |= {f"{name}.out_proj.weight": some(size, size), f"{name}.out_proj.bias": some(size)}
    known |= {"a.linear1.weight": some(64, size), "a.linear1.bias": some(64)}
    known |= {"a.linear2.weight": some(size, 64), "a.linear2.bias": some(size)}
    known |= {f"a.gamma_{i}.scale": some(size) for i in (1, 2)}
    for norm in ("norm1", "norm2", "norm3", "norm_out"):
        known |= {f"a.{norm}.weight": some(size), f"a.{norm}.bias": some(size)}

    def even(y: np.ndarray, norm: str, axis: int | None = -1) -> np.ndarray:
        y = (y - y.mean(axis, keepdims=True)) / np.sqrt(y.var(axis, keepdims=True) + 1e-5)
        return y * known[f"a.{norm}.weight"] + known[f"a.{norm}.bias"]

    def line(y: np.ndarray, name: str) -> np.ndarray:
        return y @ known[f"a.{name}.weight"].T + known[f"a.{name}.bias"]

    x, other = some(many, size), some(70, size)
    for whom, kind, last in ((None, "self", "norm2"), (other, "cross", "norm3")):
        own = even(x, "norm1")
        theirs = own if whom is None else even(whom, "norm2")
        q, k, v = (
            (y @ way.T + side).reshape(len(y), apart.HEADS, -1).transpose(1, 0, 2)
            for y, way, side in zip(
                (own, theirs, theirs),
                np.split(known[f"a.{kind}_attn.in_proj_weight"], 3),
                np.split(known[f"a.{kind}_attn.in_proj_bias"], 3),
                strict=True,
            )
        )
        fit = scipy.special.softmax(q @ k.transpose(0, 2, 1) / np.sqrt(2), axis=2)
        told = line((fit @ v).transpose(1, 0, 2).reshape(many, size), f"{kind}_attn.out_proj")
        slowly = x + known["a.gamma_1.scale"] * told
        more = line(apart.bent(line(even(slowly, last), "linear1")), "linear2")
        slowly = even(slowly + known["a.gamma_2.scale"] * more, "norm_out", None)
        assert np.allclose(apart._thought(x, "a", whom), slowly, atol=1e-3)
        with monkeypatch.context() as here:
            here.setattr(apart, "_us", Together(3, 1 << 20))
            for _, one in aside(lambda _, whom=whom: apart._thought(x, "a", whom), "abc", 3):
                assert np.allclose(one, slowly, atol=1e-3)
