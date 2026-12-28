import numpy as np
import pytest
import soundfile

from levare import engine, near
from levare.engine import RATE
from levare.errors import LevareError
from levare.score import Song


def struck(hz, dies=12.0, seconds=0.5):
    t = np.arange(round(seconds * RATE)) / RATE
    return sum(np.sin(2 * np.pi * hz * n * t) / n for n in (1, 2, 3)) * np.exp(-t * dies) * 0.2


@pytest.fixture
def song(tmp_path):
    """A second of nothing and a note."""
    path = tmp_path / "a@song.wav"
    soundfile.write(path, np.concatenate([np.zeros(RATE), struck(220)]), RATE)
    return path


def test_a_stroke_is_a_file_and_a_second(song):
    assert near.said(f"{song}@1") == (song, 1, 1 + near.LONG)
    assert near.said(f"{song}@1.05-1.4") == (song, 1.05, 1.4)
    for wrong in ("nobody.wav@1", f"{song}", f"{song}@1.2.3", f"{song}@soon"):
        assert near.said(wrong) is None


def test_whoever_plays_the_same_is_the_nearest(song, monkeypatch):
    noise = np.random.default_rng(1).normal(size=RATE // 2) * 0.1
    plays = {
        "noise": noise,
        "the same": 0.1 * struck(220),
        "long": struck(220, 1),
        "high": struck(1760),
    }

    def played(names, key, long):
        assert key == 57
        yield from ((name, key, plays[name]) for name in names)

    monkeypatch.setattr(near, "_played", played)
    key, found = near.near((song, 1, 1.25), list(plays))
    assert key == 57
    assert [one.name for one in found][:2] == ["the same", "long"]
    assert found[0].far < 1 < found[1].far
    assert near.table(found).splitlines()[1].split()[1:] == ["A3", "the", "same"]


def test_each_one_plays_it(song, studio):
    key, found = near.near((song, 1, 1.25), ["salamander/sine.sfz"])
    assert (key, found[0].key, found[0].name) == (57, 57, "salamander/sine.sfz")


def test_whoever_is_silent_does_not_stop_the_rest(song, studio, monkeypatch):
    mute = engine.SOUNDS / "salamander" / "mute.sfz"
    mute.write_text("<region> sample=a.wav lokey=36 hikey=84 volume=-99\n")
    play = engine._sfizz

    def deaf(path, midi, wav):
        play(path, midi, wav)
        if path.name == "mute.sfz":
            soundfile.write(wav, np.zeros((RATE, 2)), RATE)

    monkeypatch.setattr(engine, "_sfizz", deaf)
    names = ["salamander/mute.sfz", "salamander/sine.sfz"]
    assert [one.name for one in near.near((song, 1, 1.25), names)[1]] == names[1:]
    assert near.near((song, 1, 1.25), names[:1])[1] == []


def test_it_says_what_it_cannot_listen_to(song):
    with pytest.raises(LevareError, match="nothing sounds"):
        near.near((song, 0, 0.2), ["x"])
    with pytest.raises(LevareError, match="lasts from"):
        near.near((song, 1, 1), ["x"])
    with pytest.raises(LevareError, match="end before it"):
        near.near((song, 0.5, 1.01), ["x"])
    with pytest.raises(LevareError, match="more words"):
        near.near((song, 1, 1.2), ["x"] * 501)


def test_the_synths_that_nobody_knows_are_met_at_once(monkeypatch, tmp_path):
    monkeypatch.setattr(engine, "ROOT", tmp_path)
    monkeypatch.setattr(engine, "PATCHES", tmp_path)
    for name in ("one", "two", "three"):
        (tmp_path / f"{name}.fxp").touch()
    song, met = Song("t", 120), []
    for name in ("one", "two", "three"):
        song.track(name, engine.Surge(name)).note(0, "C3", 1)
    song.track("up", engine.Surge("one", transpose=12)).note(0, "C3", 1)
    song.track("silent", engine.Surge("nobody"))
    monkeypatch.setattr(engine, "facts", lambda kind: met.append(kind.path.stem))
    monkeypatch.setattr(engine, "_known", dict)
    engine._meet(song)
    assert sorted(met) == ["one", "three", "two"]
    monkeypatch.setattr(engine, "_known", lambda: {"one.fxp": {}, "two.fxp": {}})
    met.clear()
    engine._meet(song)
    assert met == []  # one alone waits for its turn
