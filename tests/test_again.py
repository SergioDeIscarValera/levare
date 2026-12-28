import functools
import math
import os
import random
import subprocess
import sys
import time
from collections import OrderedDict
from functools import partial
from pathlib import Path

import numpy as np
import pytest
from scipy.fft import rfft
from scipy.interpolate import PchipInterpolator
from scipy.signal import lfilter

from levare import again, engine, fx
from levare.again import UntoldError, told
from levare.engine import Sfz
from levare.score import Song

RATE = 48000
LEFT: list[float] = []
DEEP = {"much": 2.0}
SHARED = np.random.default_rng(1)
NOISE, CHANCE = np.random, random


@pytest.fixture(autouse=True)
def _somewhere_else(tmp_path, monkeypatch):
    monkeypatch.setattr(engine, "CACHE", tmp_path / "takes")
    monkeypatch.setattr(again, "WORTH", 0)
    LEFT.clear()


def song() -> Song:
    made = Song("t", 120)
    for name in ("bass", "lead"):
        made.track(name, Sfz("any")).note(0, 40, 4)
    made.end = 4
    return made


def sound() -> np.ndarray:
    return np.random.default_rng(0).standard_normal((2, 4800)).astype(np.float32)


def louder(much):
    def effect(audio, song):
        return audio * much

    return effect


def test_what_is_told_apart_and_what_is_not():
    assert told(louder(2)) == told(louder(2))
    assert told(louder(2)) != told(louder(3))
    assert told({"a": [1, 2.0]}) != told({"a": [1, 2]})
    assert told([1, [2]]) != told([[1], 2])
    assert told({"x", "y", "z"}) == told({"z", "y", "x"})
    assert told(np.zeros(3)) != told(np.zeros(3, np.float32))
    assert told(partial_of(3)) != told(partial_of(4))
    assert told(partial(louder, 2)) != told(partial(louder, 3))
    assert told(PchipInterpolator([0, 1], [0, 1])) != told(PchipInterpolator([0, 1], [0, 2]))
    assert told(OrderedDict(a=1)) != told(OrderedDict(a=2))
    assert told(functools.lru_cache(louder(2))) != told(functools.lru_cache(louder(3)))
    assert (
        len({told(one) for one in (np.interp, np.sin, np.clip, rfft, lfilter, len, math.sin)}) == 7
    )
    assert told(fx.low_cut(100)) == told(fx.low_cut(100)) != told(fx.low_cut(200))
    itself: list = []
    itself.append(itself)
    assert told(itself) == told(itself)


def partial_of(number):
    return lambda audio, song: math.sin(number) * lfilter([1], [1, -0.5], audio)


def reads_a_global(audio, song):
    return audio * DEEP["much"]


def calls_another(audio, song):
    return reads_a_global(audio, song)


def test_what_it_reaches_is_part_of_it(monkeypatch):
    before = told(calls_another)
    monkeypatch.setitem(DEEP, "much", 3.0)
    assert told(calls_another) != before


def test_a_file_is_told_by_what_it_holds(tmp_path):
    path = tmp_path / "room.wav"
    before = told(str(path))
    path.write_text("a")
    then = told(str(path))
    path.write_text("ab")
    assert len({before, then, told(str(path)), told(path)}) == 4


def shares_the_noise(audio, song):
    return audio + np.random.standard_normal(audio.shape)


def asks_the_clock(audio, song):
    return audio * time.time()


def opens(audio, song):
    return audio * len(Path("x").read_text())


def loads(audio, song):
    return audio * np.load("x" + "y")


def says(audio, song):
    print("here")
    return audio


def takes_from_elsewhere(audio, song):
    import json

    return audio * json.loads("2")


def calls_it_another_way(audio, song):
    return audio * NOISE.random()


def and_another(audio, song):
    return audio * CHANCE.random()


def imports_the_noise(audio, song):
    from numpy import random

    return audio * random.random()


def writes_over(audio, song):
    global DEEP
    DEEP = {}
    return audio


@pytest.mark.parametrize(
    "effect",
    [shares_the_noise, asks_the_clock, opens, loads, says, takes_from_elsewhere,
     writes_over, imports_the_noise, calls_it_another_way, and_another,
     partial(says), functools.lru_cache(says), [open]],
)  # fmt: skip
def test_what_nobody_can_tell_is_not_told(effect):
    with pytest.raises(UntoldError):
        told(effect)


def begins_its_noise(audio, song):
    first = np.random.default_rng(3).standard_normal(audio.shape)
    much = random.Random(4).random()  # noqa: S311
    return audio + first * much * np.random.default_rng(5).random(1)


def test_a_noise_that_begins_in_it_is_told():
    assert told(begins_its_noise)


def test_the_second_time_it_is_not_made(monkeypatch):
    audio, one = sound(), song()
    first = again.again(begins_its_noise, audio, one)
    assert first.dtype == np.float32
    assert len(list(engine.CACHE.glob("*.wav"))) == 1
    kept = next(engine.CACHE.glob("*.wav"))
    again.write(kept, first * 0)  # to know that it is this what comes back
    assert not again.again(begins_its_noise, audio, one).any()
    assert again.again(begins_its_noise, audio * 2, one).any()
    one.bpm = 121
    assert again.again(begins_its_noise, audio, one).any()


def test_what_comes_back_is_what_was_made():
    audio, one = sound(), song()
    first, then = (again.again(partial_of(3), audio, one) for _ in range(2))
    assert np.array_equal(first, then)
    assert then.flags.c_contiguous


def test_the_clock_of_a_song_is_the_same_in_another_process():
    made = """
from levare.again import _clock
from levare.score import Song
print(_clock(Song("t", 120, sources={"one", "two", "three", "four", "five"})))
"""
    said = {
        subprocess.run(
            [sys.executable, "-c", made],
            env={**os.environ, "PYTHONHASHSEED": str(seed)},
            capture_output=True,
            text=True,
            check=True,
        ).stdout
        for seed in range(3)
    }
    assert len(said) == 1


def asks_for_the_bass(audio, song):
    return audio * song.tracks["bass"].notes[0].pitch


def test_only_the_tracks_that_it_asks_for_count():
    audio, one = sound(), song()
    again.again(asks_for_the_bass, audio, one)
    one.tracks["lead"].note(4, 50, 1)
    again.again(asks_for_the_bass, audio, one)
    assert len(list(engine.CACHE.glob("*.wav"))) == 1
    one.tracks["bass"].notes[0].pitch = 41
    assert np.array_equal(again.again(asks_for_the_bass, audio, one), audio * 41)
    one.tracks["bass"].notes[0].pitch = 40
    assert np.array_equal(again.again(asks_for_the_bass, audio, one), audio * 40)


def counts_them(audio, song):
    return audio * len(song.tracks)


def test_one_that_goes_through_all_of_them_hears_of_a_new_one():
    audio, one = sound(), song()
    assert np.array_equal(again.again(counts_them, audio, one), audio * 2)
    one.track("more", Sfz("any"))
    assert np.array_equal(again.again(counts_them, audio, one), audio * 3)


def leaves_something(audio, song):
    LEFT.append(float(abs(audio).max()))
    return audio


def finds_it(audio, song):
    return audio * len(LEFT)


def goes_on(audio, song):
    LEFT.append(0)
    return audio + SHARED.standard_normal(audio.shape)


def moves_a_note(audio, song):
    song.tracks["bass"].notes[0].pitch += 1
    return audio


@pytest.mark.parametrize("effect", [leaves_something, goes_on, moves_a_note])
def test_one_that_leaves_something_is_done_each_time(effect):
    audio, one = sound(), song()
    for _ in range(3):
        again.again(effect, audio, one)
    assert (len(LEFT) or one.tracks["bass"].notes[0].pitch - 40) == 3
    assert not list(engine.CACHE.glob("*"))
    assert not again.at_once([effect])


def test_they_go_together_once_all_are_known_to_leave_nothing(monkeypatch):
    audio, one = sound(), song()
    assert again.at_once([]) == 2
    assert not again.at_once([louder(2)])
    again.again(louder(2), audio, one)
    assert again.at_once([louder(2)]) == 2
    assert not again.at_once([louder(2), louder(3)])
    assert not again.at_once([louder(2), asks_the_clock])
    monkeypatch.setattr(again, "fit", lambda each, most: 1)
    assert again.at_once([louder(2)]) == 1


def test_what_is_made_at_once_is_not_kept(monkeypatch):
    monkeypatch.setattr(again, "WORTH", 60)
    again.again(louder(2), sound(), song())
    assert not list(engine.CACHE.glob("*.wav"))
    assert again.at_once([louder(2)])
