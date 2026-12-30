"""Some bars and some parts of a song, played as if they were all of it."""

import argparse
import sys

import numpy as np
import pytest

from levare import cli, fx, session
from levare.engine import RATE, Sfz
from levare.errors import LevareError
from levare.excerpt import only
from levare.mix import Channel, Desk, Duck, Master
from levare.score import Song


def piece():
    song = Song("A Tune", 120, tempo=[(4, 60), (12, 120)])
    at = song.form(("verse", 2), ("chorus", 2), ("out", 1))
    tune = song.track("tune", Sfz("x")).line(0, "C4:4 | D4:4 | E4:4 | F4:4 | G4:4")
    tune.controls = [(0, 1, 30), (2, 1, 90), (10, 1, 50)]
    tune.bends = [(0, 0.0), (3, -0.5)]
    song.track("low", Sfz("x")).line(0, "C2:4 | D2:4 | E2:4 | F2:4 | G2:4")
    song.track("late", Sfz("x")).note(at["out"], "C5", 1)
    desk = Desk(
        {
            "tune": Channel(heard=8, ride=[(0, -6), (16, 2)]),
            "low": Channel(heard=7),
            "late": Channel(heard=5),
        },
        arc={"verse": -3, "chorus": 0, "out": -6},
        master=Master(-16, genre="folk", fade=(16, 20)),
    )
    return song, desk


def test_a_section_begins_at_nothing_and_keeps_what_had_been_left():
    song, desk = only(*piece(), ["chorus"])
    assert list(song.tracks) == ["tune", "low"]  # and who does not play there is not there
    tune = song.tracks["tune"]
    assert [(n.start, n.pitch) for n in tune.notes] == [(0, 64), (4, 65)]
    assert tune.controls == [(0.0, 1, 90), (2, 1, 50)]
    assert tune.bends == [(0.0, -0.5)]
    assert (song.sections, song.end) == ([("chorus", 0)], 8)
    assert (song.bpm, song.tempo) == (60, [(4, 120)])
    assert desk.arc == {"chorus": 0}
    assert desk.master.fade is None
    assert desk.channels["tune"].ride == [(0.0, -2.0), (8, 2)]
    whole, _ = piece()
    assert whole.tracks["tune"].notes[0].start == 0  # the song is as it was
    assert song.seconds(8) == whole.seconds(16) - whole.seconds(8)


def test_some_bars_and_some_parts():
    song, desk = only(*piece(), ["4", "5"], ["low"])
    assert list(song.tracks) == ["low"]
    assert [n.start for n in song.tracks["low"].notes] == [0, 4]
    assert song.sections == [("chorus", 0), ("out", 4)]
    assert desk.master.fade == (4, 8)
    assert list(session.fitted(song, desk).channels) == ["low"]
    everything, _ = only(*piece(), (), ["tune"])
    assert everything.end == 20
    with pytest.raises(LevareError, match="no part called horn: there are tune, low, late"):
        only(*piece(), (), ["horn"])
    with pytest.raises(LevareError, match="nobody of late plays there"):
        only(*piece(), ["verse"], ["late"])


def test_who_ducks_may_be_left_out_and_so_may_who_is_ducked():
    song, desk = piece()
    desk.ducks = {"tune": Duck("low")}
    assert session.fitted(*only(song, desk)).ducks == {"tune": [Duck("low")]}
    assert session.fitted(*only(song, desk, (), ["low"])).ducks == {}
    assert session.fitted(*only(song, desk, (), ["tune"])).ducks == {}


def test_an_effect_goes_by_the_beats_that_were_written_for_it():
    song, _ = only(*piece(), ["chorus"])
    seen = song.seen
    assert seen.seconds(8) == 0
    assert seen.beat(seen.seconds(13)) == pytest.approx(13)
    assert seen.repeated([2, 8, 15, 16]) == [8, 15]
    tone = np.full((2, 8 * RATE), 0.1, np.float32)
    out = fx.run(tone, [fx.throw((9, 1))], song)
    heard = np.flatnonzero(np.abs(out[0]) > 0.05) / RATE
    assert heard[0] == pytest.approx(1, abs=0.02)  # a second to a beat there
    assert heard[-1] == pytest.approx(2, abs=0.02)
    whole, _ = piece()  # and an echo is as long there as in all of it
    assert np.allclose(fx.run(tone, [fx.tape(1, 0.3)], song), fx.tape(1, 0.3)(tone, whole))
    assert Song("a", 90).seen.bpm == 90


@pytest.mark.parametrize("after", [True, False])
def test_a_run_may_be_of_some_bars(tmp_path, monkeypatch, after):
    asked = []
    monkeypatch.setattr(session, "produce", lambda *a, **k: asked.append((a, k)) or True)
    monkeypatch.setattr(sys, "argv", ["levare"])
    monkeypatch.setattr(sys, "path", [*sys.path])
    (tmp_path / "song.py").write_text(
        "import sys\n"
        "from levare.session import produce\n"
        "from test_excerpt import piece\n"
        "assert sys.argv[1:] == ['--mine']\n"
        "produce(*piece(), 'out/x', lead='tune', cues=True)\n"
    )
    monkeypatch.syspath_prepend(str(cli.Path(__file__).parent))
    wants = ["--only", "chorus", "--parts", "low"]
    more = ["--mine", *wants] if after else ["--mine"]
    said = argparse.Namespace(
        song=tmp_path / "song.py", more=more, only=[] if after else ["chorus"],
        parts=[] if after else ["low"], whole=False, hold=False,
    )  # fmt: skip
    cli._run(said)
    ((song, _, folder, lead), more_) = asked[0]
    assert (list(song.tracks), str(folder), lead, more_) == (["low"], "out/x/only", [], {})
