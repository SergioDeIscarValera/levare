import errno
import os
import subprocess
import sys
from functools import partial

import numpy as np
import pytest
import soundfile

from levare import dsp, engine, fx
from levare.aside import HANDS
from levare.dsp import bent, filtered, halves, middle, peaks_between, power, shelf, spectra, tops
from levare.engine import RATE
from levare.errors import LevareError
from levare.loudness import energies, loudness
from levare.mix import Channel, Desk, mixdown
from levare.score import Song
from levare.tape import BLOCK, Flow, Take, Tape, Window, between, flowing, sounds, whole, wound

LONG = 5 * BLOCK + 1234


@pytest.fixture(autouse=True)
def cache(tmp_path, monkeypatch):
    monkeypatch.setattr(engine, "CACHE", tmp_path / "takes")


@pytest.fixture
def part():
    """Two notes with silence around them, over several blocks."""
    audio = np.zeros((2, LONG), np.float32)
    noise = np.random.default_rng(1).normal(0, 0.1, (2, 20000)).astype(np.float32)
    audio[:, 1000:21000] = noise
    audio[:, 3 * BLOCK - 5000 : 3 * BLOCK + 15000] = noise[::-1]
    return audio


def onto(audio):
    tape = Tape(audio.shape)
    tape[..., :] = audio
    return tape


def test_a_tape_is_read_as_the_array_that_was_written(part):
    tape = onto(part)
    assert tape.shape == part.shape
    assert len(tape) == 2
    assert np.array_equal(whole(tape), part)
    for place in (slice(990, 1010), slice(BLOCK - 3, 3 * BLOCK + 7), slice(-480, None)):
        assert np.array_equal(tape[:, place], part[:, place])
        assert np.array_equal(tape[1][place], part[1, place])
    left, right = tape
    assert np.array_equal(whole(right), part[1])
    some = between(tape, 700, 3 * BLOCK)
    assert np.array_equal(some[:, 400:900], part[:, 1100:1600])
    assert np.array_equal(whole(between(left, 700, 2000)), part[0, 700:2000])


def test_a_silence_is_neither_written_nor_taken_for_a_sound(part):
    tape = onto(part)
    assert tape.any()
    assert sounds(tape, (..., slice(0, 10)))  # near a sound, it may be told as one
    assert not sounds(tape, (..., slice(BLOCK, 2 * BLOCK)))
    assert not Tape((2, 100)).any()
    tape[:, 1000:1010] = 0  # and what sounded can be made silent
    assert not tape[:, 1000:1010].any()


def test_what_is_asked_of_a_tape_in_another_way_is_refused(part):
    tape = onto(part)
    with pytest.raises(IndexError, match="by its rows"):
        tape[:, ::2]
    with pytest.raises(IndexError, match="by its rows"):
        tape[10:20]


def test_a_flow_is_heard_once_and_its_silences_too(part):
    flow = Flow(part.shape, flowing(part))
    blocks = list(flow.blocks())
    assert [some is None for _, some in blocks] == [False, True, False, False, True, True]
    assert blocks[-1][0] == slice(5 * BLOCK, LONG)
    with pytest.raises(RuntimeError, match="only once"):
        flow.blocks()
    window = Window(Flow(part.shape, flowing(part)))
    for start in range(0, LONG - 5000, 3000):
        assert np.array_equal(window[..., start : start + 5000], part[:, start : start + 5000])


def test_a_take_is_read_where_the_player_left_it(tmp_path, part):
    path, skip = tmp_path / "take.wav", 700
    soundfile.write(path, part.T, RATE, subtype="FLOAT")
    subprocess.run(["cp", "--sparse=always", path, tmp_path / "holes.wav"], check=True)
    wanted = np.concatenate([part[:, skip:], np.zeros((2, 5000), np.float32)], axis=1)
    for name in ("take.wav", "holes.wav"):
        take = Take(tmp_path / name, skip, wanted.shape[1])
        assert np.array_equal(whole(take), wanted)
        assert np.array_equal(take[:, LONG - 800 : LONG], wanted[:, LONG - 800 : LONG])
        assert np.array_equal(whole(take[1]), wanted[1])
        with pytest.raises(TypeError, match="read and not written"):
            take[:, :10] = 1


BENDS = {
    **{"cut": fx.low_cut(90), "bell": fx.bell(800, 4), "compress": fx.compress(-20, 4)},
    **{"saturate": fx.saturate(6), "leaning": fx.saturate(6, bias=0.5)},
    **{"tremolo": fx.tremolo(), "echo": fx.echo()},
    **{"width": fx.width(1.4, 120), "double": fx.double(), "chorus": fx.chorus()},
    **{"space": fx.space("spring"), "sweep": fx.sweep((0, 400), (8, 4000))},
    **{"swell": fx.swell((0, -12), (8, 0)), "sampler": fx.sampler(), "vinyl": fx.vinyl()},
    **{"ring": fx.ring(strings=(45, 52, 57), seconds=0.3), "tape": fx.tape(0.5, 0.9)},
    **{"throw": fx.throw((1, 0.5), (3, 1)), "brake": fx.brake((2, 1), (7, 1))},
    **{"wah": fx.wah(), "foot": fx.wah((0, 0), (4, 1)), "touch": fx.wah(touch=True)},
    **{"damp": fx.damp(), "air": fx.air()},
}


@pytest.mark.parametrize("name", BENDS)
def test_an_effect_does_the_same_to_a_tape_and_to_an_array(part, name):
    song, effect = Song("t", 120), BENDS[name]
    one, other = effect(part, song), effect(onto(part), song)
    assert isinstance(one, np.ndarray)
    assert not isinstance(other, np.ndarray)
    assert np.array_equal(one, whole(other))


def test_what_is_measured_of_a_tape_is_what_is_measured_of_an_array(part):
    tape, sos = onto(part), shelf(200, 6, 1)
    for measure in (power, loudness, energies, peaks_between, lambda a: tops(a, 64),
                    lambda a: whole(middle(a)), lambda a: whole(halves(a)),
                    lambda a: whole(filtered(sos, a)),
                    lambda a: np.concatenate(list(spectra(a, 4096, around=True)), axis=-2),
                    lambda a: np.concatenate(list(spectra(middle(a), 2048))),
                    ):  # fmt: skip
        assert np.array_equal(measure(part), measure(tape))


def test_a_long_tape_shared_out_is_what_one_alone_makes_of_it(part, monkeypatch):
    asked = (partial(bent, curve=np.tanh), peaks_between, energies)
    alone = [whole(work(onto(part))) for work in asked]
    monkeypatch.setattr(dsp, "LONG", 0)
    workers = {*dsp.shared(onto(part), lambda _: os.getpid(), BLOCK)}
    assert (len(workers) > 1) == (HANDS > 1)
    for work, one in zip(asked, alone, strict=True):
        assert np.array_equal(whole(work(onto(part))), one)


def test_an_effect_of_somebody_else_gets_an_array(part):
    kinds = []

    def mine(audio, song):
        kinds.append(type(audio))
        return audio * 0.5

    class Takes(dict):
        size = LONG

        def tape(self, name):
            return onto(self[name])

    song = Song("t", 120)
    song.track("a", engine.Sfz("sine")).note(0, "A3", 1, 90)
    mixdown(
        song, Desk({"a": Channel(0, fx=[fx.bell(200, 3), mine])}), Takes(a=part), lambda *_: None
    )
    assert kinds == [np.ndarray]


def test_a_disk_that_takes_less_is_asked_again_and_a_full_one_is_told(monkeypatch, tmp_path):
    monkeypatch.setattr(engine, "CACHE", tmp_path)
    wave, put = np.arange(1, 1001, dtype=np.float32), os.pwrite
    monkeypatch.setattr(os, "pwrite", lambda file, data, at: put(file, data[:300], at))
    tape = Tape((1, 1000))
    tape[0, :] = wave
    assert np.array_equal(tape[0, :], wave)

    def full(*_):
        raise OSError(errno.ENOSPC, "No space left on device")

    monkeypatch.setattr(os, "pwrite", full)
    with pytest.raises(LevareError, match=r"cannot take more audio \(No space left"):
        tape[0, :] = wave


def test_a_tape_closes_its_file(tmp_path):
    code = (
        "import os, numpy as np; from levare import engine; from levare.tape import Tape\n"
        f"engine.CACHE = __import__('pathlib').Path({str(tmp_path)!r})\n"
        "tape = Tape((2, 10)); before = len(os.listdir('/proc/self/fd')); row = tape[1]; del tape\n"
        "assert len(os.listdir('/proc/self/fd')) == before; row[:5]; del row\n"
        "assert len(os.listdir('/proc/self/fd')) == before - 1"
    )
    subprocess.run([sys.executable, "-W", "error", "-c", code], check=True)
    assert wound(np.zeros(3)).shape == (3,)
