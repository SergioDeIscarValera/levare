"""Heavy guitars: what a riff that is written plays."""

import pytest

from levare import audition
from levare.engine import Sfz
from levare.errors import LevareError
from levare.heavy import guitars
from levare.score import Song, pitch


def test_a_riff_is_played_twice_muted_or_open_and_the_bass_goes_with_it() -> None:
    song = Song("riff", 168)
    two = guitars(song, low="D2")
    bass = song.track("bass", Sfz("bass"))
    struck = two.riff(8, "x6 Eb/2 e2 F^/2 -/2 | x2@G G/14", bass)
    quarter = [i / 4 for i in range(6)]
    assert struck == [*(8 + at for at in quarter), 9.5, 10, 10.5, 11, 12, 12.25, 12.5]
    for left, right in (two.muted, two.open):
        assert [n.pitch for n in left.notes] == [n.pitch for n in right.notes]
        assert [n.shift for n in left.notes] != [n.shift for n in right.notes]
    muted, rings = two.muted[0].notes, two.open[0].notes
    assert [n.pitch for n in muted] == [pitch("D2")] * 8 + [pitch("G2")] * 2
    assert [n.pitch for n in rings] == [pitch("Eb2"), pitch("F3"), pitch("G2")]
    assert rings[-1].length > 3
    assert [n.start for n in bass.notes] == struck
    assert bass.notes[0].pitch == pitch("D1")
    # The hand leans on the beat, and no stroke is as hard as the one before.
    assert muted[0].velocity > muted[1].velocity
    assert len({n.velocity for n in muted}) > 3


def test_a_bar_is_said_again_and_one_that_is_not_full_is_refused() -> None:
    song = Song("riff", 168)
    two = guitars(song)
    assert len(two.riff(0, "x16 | % | F/16")) == 33
    with pytest.raises(LevareError, match="a bar of 12 sixteenths"):
        two.riff(0, "x12")
    with pytest.raises(LevareError, match="'z4' is no stroke"):
        two.riff(0, "z4 x12")


def test_each_guitar_has_its_side_and_its_speaker() -> None:
    song = Song("riff", 168)
    channels = guitars(song).channels(heard=8)
    assert set(channels) == set(song.tracks)
    assert {c.pan for c in channels.values()} == {-0.9, 0.9}
    asked = []
    rock = guitars(song).channels(gain=24, amp=lambda gain, bright: asked.append((gain, bright)))
    assert set(rock) == set(song.tracks)
    assert {*asked} == {(24, 0.0), (24, 2.0)}


def test_an_instrument_that_plays_chords_is_not_moved_an_octave(tmp_path, monkeypatch) -> None:
    said = audition.Heard(40, 1200.0, 3.0, (-20.0, -15.0))
    monkeypatch.setattr(audition, "audition", lambda _: [said] * 4)
    monkeypatch.setattr(audition, "holds", lambda *_: {"still": [], "lasts": []})
    monkeypatch.setattr("levare.engine.SOUNDS", tmp_path)
    monkeypatch.setattr("levare.engine.find", lambda *_: tmp_path / "x.sfz")
    for text, octave in (("<region> sample=*sine", -12), ("// Each key is a chord: a fifth", 0)):
        (tmp_path / "x.sfz").write_text(text)
        assert audition.learn(Sfz("x"))["octave"] == octave
