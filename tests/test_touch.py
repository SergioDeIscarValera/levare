"""The strength of a note, in instruments that were levelled layer by layer."""

import mido
import numpy as np
import pytest

from levare import audition, engine, touch
from levare.engine import RATE, Sfz, prompt
from levare.score import Song
from levare.sfz import damped, in_turns, placed, resolved, sections

STRONG = [16, 32, 48, 63, 64, 80, 96, 112, 127]
LAW = touch.LAW * np.log10(np.array(STRONG) / 127)
# The soft layer goes up to its full height, and the loud one begins there again from below.
CLIFF = np.array([-19, -13, -9, -6, -17, -13.5, -10, -7.5, -5.5])


def test_an_instrument_near_the_law_is_let_be():
    some = np.random.default_rng(1).normal(0, 1, (4, len(STRONG)))
    assert touch.lacks(STRONG, LAW + some - 20) == []


def test_a_cliff_between_two_layers_is_filled():
    keys = np.stack([CLIFF - 20, CLIFF - 24, CLIFF - 18, CLIFF - 30])
    keys[1, 0] = -np.inf  # a key without its softest layer
    hand = touch.lacks(STRONG, keys)
    assert [v for v, _ in hand] == STRONG
    assert touch.given(hand, touch.USUAL).mean() == pytest.approx(0, abs=0.1)
    now = CLIFF + touch.given(hand, np.array(STRONG)) - LAW
    assert np.ptp(now[1:]) < 0.2


def test_what_one_key_lacks_and_the_others_do_not_is_let_be():
    keys = np.stack([CLIFF, LAW, 2 * LAW - CLIFF, LAW]) - 20
    assert touch.lacks(STRONG, keys) == []


def test_an_organ_has_no_touch():
    some = np.random.default_rng(1).normal(-20, 0.2, (4, len(STRONG)))
    assert touch.lacks(STRONG, some) == []
    assert touch.lacks(STRONG, some + LAW / 3) != []


def test_the_instrument_that_is_made_says_where_its_sounds_are(tmp_path):
    (tmp_path / "kit").mkdir()
    path = tmp_path / "kit" / "one.sfz"
    path.write_text(
        "<control> default_path=..\\Sounds\\\n<curve> curve_index=21 v000=0 v127=1\n"
        "<global> volume=3 <region> sample=a b.wav hivel=63 key=40\n"
        "<region> sample=pizz_a3_pd.wav lovel=64 key=40\n<region> sample=*sine key=41\n"
    )
    assert touch.strengths(path) == [16, 32, 48, 63, 64, 80, 96, 112, 127]
    assert touch.evened(path, {None: []}, tmp_path) == path
    hand = [(16, -20.0), (63, -6.0), (64, 0.0), (127, -3.0)]
    made = touch.evened(path, {None: hand}, tmp_path / "held")
    assert made == touch.evened(path, {None: hand}, tmp_path / "held")
    text = made.read_text()
    assert f"sample={tmp_path}/Sounds/a b.wav hivel=63" in text
    # The turn that its library forgot.
    assert f"sample={tmp_path}/Sounds/pizz_a3_pd.wav seq_position=4 lovel=64" in text
    assert "sample=*sine" in text
    assert "default_path" not in text
    assert text.count("gain_oncc131=60 gain_curvecc131=22") == 3
    curve = dict(line.split("=") for line in text.splitlines()[1:129])
    assert float(curve["v063"]) == pytest.approx(-0.1)
    assert float(curve["v064"]) == 0
    assert float(curve["v000"]) == pytest.approx(-1 / 3, abs=1e-4)
    assert placed(made)[-2] == "<region> sample=*sine key=41"


def test_each_piece_of_a_kit_has_a_curve_and_the_ones_that_nobody_strikes_are_not_there(tmp_path):
    path = tmp_path / "kit.sfz"
    path.write_text(
        "<group> key=36 <region> sample=kick.wav <group> lokey=40 hikey=42\n"
        "<region> sample=hat.wav hivel=90 <region> sample=open.wav lovel=91 <region>\n"
        "sample=bell.wav lokey=43 hikey=43\n"
    )
    assert touch.strengths(path, key=41) == [16, 32, 48, 64, 80, 90, 91, 96, 112, 127]
    assert touch.strengths(path, key=36) == [16, 32, 48, 64, 80, 96, 112, 127]
    assert touch.evened(path, {36: [], 41: []}, tmp_path) == path
    text = touch.evened(path, {36: [], 41: [(90, -9.0), (91, 0.0)]}, tmp_path / "held").read_text()
    kick, hat, open_ = (text.split(f"{name}.wav")[1] for name in ("kick", "hat", "open"))
    assert "bell.wav" not in text
    assert kick.split("<")[0].split()[-1] == "gain_curvecc131=20"
    assert all(one.split("<")[0].split()[-1] == "gain_curvecc131=21" for one in (hat, open_))


def test_a_key_is_as_loud_as_those_around_it():
    keys = list(range(48, 84))
    slope = np.linspace(-30, -18, len(keys))  # it is louder up there, and so it stays
    zones = np.repeat([0, 5, -4, 0, 3, -5, 2, 0, -3, 4, 0, 1], 3)
    takes = np.stack([slope + zones + 1, slope + zones - 1])
    takes[:, 7], takes[1, 20] = -80, np.nan  # a noise among the notes, and a key with one turn
    usual, first, second = touch.uneven(keys, takes)
    even = np.delete(slope + zones + usual, [7, 20])
    assert np.abs(np.diff(even)).max() < 2 < np.abs(np.diff(slope + zones)).max()
    assert (even - np.delete(slope, [7, 20])).std() < 1
    assert usual[7] == first[7] == second[7] == second[20] == 0
    others = np.delete(np.arange(len(keys)), [7, 20])
    assert (second - first)[others] == pytest.approx(2, abs=0.11)
    assert not touch.uneven(keys[:2], takes[:, :2]).any()


def test_each_recording_is_given_what_its_keys_lack_in_its_layer_and_its_turn(tmp_path):
    path = tmp_path / "two.sfz"
    path.write_text(
        "<group> seq_length=2 lokey=40 hikey=41\n"
        "<region> sample=soft.wav hivel=80 seq_position=1\n"
        "<region> sample=again.wav hivel=80 seq_position=2\n<region> sample=loud.wav lovel=81\n"
        "<group> lokey=42 hikey=43 <region> sample=all.wav\n"
        "<region> sample=melts.wav xfin_lovel=70 xfin_hivel=92 key=44\n"
    )
    assert touch.layers(path, 8) == [(0, 81), (81, 128)]
    assert touch.layers(path, 1) == [(0, 128)]
    rows = [
        (0, 81, 0, 40, [0.0, 0.0, 3.0, 3.0]),
        (0, 81, 1, 40, [-6.0, 6.0, 0.0, 0.0]),
        (0, 81, 2, 40, [1.0, 1.0, 0.0, 0.0]),
        (81, 128, 0, 40, [2.0, 2.0, -2.0, -2.0]),
    ]
    assert touch.added(rows, 42, 60) == 3
    assert touch.added(rows, 43, 81) == -2
    assert touch.added(rows, 44, 60) == 0
    text = touch.evened(path, {None: []}, tmp_path / "held", rows).read_text()
    lines, curves = text.splitlines(), {}
    for at, line in enumerate(lines):
        if line.startswith("<curve>"):
            curves[line.split("=")[1]] = dict(one.split("=") for one in lines[at + 1 : at + 129])
    given = {}
    for one in sections(text):
        if one.header == "region":
            curve = curves[one.body.split("gain_curvecc133=")[1].split()[0]]
            name = one.body.split(".wav")[0].split("/")[-1]
            given[name, one.soft] = one.strong, round(60 * float(curve[f"v{one.low:03}"]), 2)
    assert given == {
        ("soft", 0): (80, -6),
        ("again", 0): (80, 1),
        ("loud", 81): (127, 2),
        ("all", 0): (80, 3),  # one recording for what others have two: each part has its own
        ("all", 81): (127, -2),
        ("melts", 81): (127, 0),
    }
    assert touch.evened(path, {None: []}, tmp_path, [(0, 128, 0, 40, [0.0])]) == path


def test_what_melts_into_the_next_recording_keeps_its_ends(tmp_path):
    path = tmp_path / "melts.sfz"
    path.write_text(
        "<region> sample=a.wav key=40 xfin_lovel=21 xfin_hivel=52 xfout_lovel=90 xfout_hivel=110\n"
    )
    rows = [(0, 64, 0, 40, [1.0]), (64, 128, 0, 40, [2.0])]
    text = touch.evened(path, {None: []}, tmp_path / "held", rows).read_text()
    regions = [one.body for one in sections(text) if one.header == "region"]
    soft, strong = (body.split("gain_curvecc133")[1] for body in regions)
    # Cut at the middle, nothing would sound where it comes in, nor where it leaves.
    assert "hivel=63" in soft
    assert "lovel" not in soft
    assert "lovel=64" in strong
    assert "hivel" not in strong


def test_a_key_that_speaks_late_begins_sooner():
    song = Song("late", 60)
    flute = song.track("flute", Sfz("any"))
    flute.note(1, 60, 1, 80)
    flute.note(2, 62, 1, 80)
    flute.note(3, 62, 1, 110)  # struck again, and this one speaks later
    flute.bend((2.5, -2.0), (2.99, -1.0), (3.5, 0.0))
    before = song.events(flute)
    rows = [(0, 101, 0, 60, [100, 0, -20]), (101, 128, 0, 60, [0, 0, 80])]
    after = prompt(before, rows)
    notes = [(round(at, 2), m.type[5:], m.note) for at, m in after if m.type != "pitchwheel"]
    assert notes == [
        *((0.9, "on", 60), (2.02, "off", 60), (2.02, "on", 62)),
        *((2.92, "off", 62), (2.92, "on", 62), (4, "off", 62)),
    ]
    wheel = [[(at, m.pitch) for at, m in one if m.type == "pitchwheel"] for one in (before, after)]
    assert [pitch for _, pitch in wheel[1]] == [pitch for _, pitch in wheel[0]]
    assert wheel[0][-1][0] - wheel[1][-1][0] == pytest.approx(0.08)
    assert wheel[1][0][0] - wheel[0][0][0] == pytest.approx(0.02)
    run = [(at / 10, mido.Message("note_on", note=60, velocity=80)) for at in (10, 12, 14)]
    assert [round(at, 2) for at, _ in prompt(run, [(0, 128, 0, 60, [200])])] == [0.8, 1.1, 1.3]
    assert prompt(before, []) is before
    assert prompt(before, [(0, 128, 0, 60, [0, 0])]) is before


def test_a_note_speaks_when_it_is_nearly_as_loud_as_it_will_be():
    t = np.arange(round(0.6 * RATE)) / RATE
    wave = np.sin(2 * np.pi * 440 * t)
    swells = np.clip(t / 0.3, 0, 1) * wave
    breath = 0.05 * wave * (t < 0.2) + wave * (t >= 0.2)
    assert audition.speaks(np.stack([wave, wave])) < 8
    assert audition.speaks(np.stack([swells, swells])) == pytest.approx(120, abs=8)
    assert audition.speaks(np.stack([breath, breath])) == pytest.approx(200, abs=8)
    assert np.isnan(audition.speaks(np.zeros((2, len(t)))))


def test_every_key_is_heard_in_each_of_its_turns(monkeypatch, tmp_path):
    """Twelve keys of two recordings that take turns, one 6 dB under the other and 15 cents over
    its note, and the fifth key speaks a tenth of a second late."""
    path = tmp_path / "horn.sfz"
    path.write_text(
        "<group> lokey=60 hikey=71 seq_length=2\n"
        "<region> sample=a.wav seq_position=1\n<region> sample=b.wav seq_position=2\n"
    )
    struck = []

    class Heard(dict):
        def __init__(self, audio):
            super().__init__({"0": audio})
            self.paths = {"0": tmp_path / "take.wav"}

        def tape(self, name):
            return self[name]

    def render(song, **_):
        (track,) = song.tracks.values()
        struck.extend(track.notes)
        out = np.zeros((2, round(song.end * RATE)))
        for turn, note in enumerate(track.notes):
            wait = 0.1 if note.pitch == 64 else 0.0
            t = np.arange(round((note.length - wait) * RATE)) / RATE
            at = round((note.start + wait) * RATE)
            hz = 440 * 2 ** ((note.pitch - 69 + 0.15 * (turn % 2)) / 12)
            out[:, at : at + len(t)] = np.sin(2 * np.pi * hz * t) / 10 / (1 + turn % 2)
        return Heard(out)

    monkeypatch.setattr(audition, "render", render)
    monkeypatch.setattr(engine, "CACHE", tmp_path / "takes")
    found = audition.keys(Sfz(str(path)), [0, 1, None, 2])
    assert [note.pitch for note in struck[:4]] == [60, 60, 61, 61]
    ((soft, strong, turn, first, usual), one, other) = found["even"]
    assert (soft, strong, turn, first) == (0, 128, 0, 60)
    assert np.abs(usual).max() < 1
    assert np.subtract(other[-1], one[-1]) == pytest.approx(6, abs=0.3)
    ((*_, late),) = found["late"]
    assert late == pytest.approx([100 if key == 64 else 0 for key in range(60, 72)], abs=6)
    assert [row[2] for row in found["tune"]] == [0, 1, 2]
    assert found["tune"][1][-1] == [0] * 12
    assert found["tune"][2][-1] == pytest.approx([-11] * 12, abs=1)
    nothing = {"even": [], "late": [], "tune": []}
    assert audition.keys(Sfz(str(path)), [None, None, 2]) == nothing


def test_how_far_from_its_note_a_sound_is():
    t = np.arange(RATE) / RATE

    def string(hz, partials=6, sharp=0.0, **_):
        """Its overtones a little wide, as those of a real one."""
        return sum(
            np.sin(2 * np.pi * hz * 2 ** (sharp / 1200) * n * (1 + 2e-5 * n * n) * t) / n
            for n in range(1, partials + 1)
        ) * np.exp(-2 * t)

    noise = np.random.default_rng(1).normal(0, 1, len(t))
    for key in (31, 45, 69, 90):
        hz = 440 * 2 ** ((key - 69) / 12)
        for sharp in (-23, 0, 14):
            heard = audition.out_of_tune(string(hz, sharp=sharp) + noise * 1e-3, key)
            assert heard == pytest.approx(sharp, abs=1.5)
    turns = 0.4 / 12 * np.log(2) * 440 / 5.5 * np.sin(2 * np.pi * 5.5 * t)  # 40 cents to each side
    assert audition.out_of_tune(np.sin(2 * np.pi * 440 * t + turns), 69) == pytest.approx(0, abs=2)
    bell = sum(np.sin(2 * np.pi * 440 * many * t) for many in (1, 1.52, 2.07, 2.95))
    assert np.isnan(audition.out_of_tune(bell, 69))
    assert np.isnan(audition.out_of_tune(noise, 69))


def test_a_key_is_brought_near_its_note_and_no_further():
    keys = range(60, 84)
    whole = np.full((1, 1, 24), 16.0)
    whole[..., 5], whole[..., 6], whole[..., 9] = -25, np.nan, 3
    (((usual, turn),)) = touch.untuned(keys, whole)
    assert list(usual) == list(turn)
    assert usual[0] == -12  # an orchestra that tunes high
    assert usual[5] == 21
    assert usual[6] == 21  # as the one beside it, that may be the same recording
    assert usual[9] == 0
    whole[..., :12] = np.nan
    assert not touch.untuned(keys, whole).any()  # half of it has no note: it was meant so


def test_a_piano_is_wide_on_purpose():
    keys = np.arange(21, 109)
    wide = np.where(keys < 52, 0.25 * (keys - 52), 0.6 * np.clip(keys - 72, 0, None))
    assert not touch.untuned(keys, wide[None, None]).any()
    organ = touch.untuned(keys, wide[None, None], still=True)
    assert np.abs(wide + organ[0, 0])[keys <= touch.TOP].max() < touch.CLOSE + 2


def test_a_recording_has_one_tuning_wherever_it_is_played(tmp_path):
    path = tmp_path / "horn.sfz"
    path.write_text(
        "<region> sample=a.wav lokey=40 hikey=41 xfout_lovel=60 xfout_hivel=70\n"
        "<region> sample=b.wav lokey=40 hikey=41 xfin_lovel=60 xfin_hivel=70\n"
    )
    even = [(0, 65, 0, 40, [1.0, 0.0]), (65, 128, 0, 40, [2.0, 0.0])]
    tune = [(0, 65, 0, 40, [-12, 0]), (65, 128, 0, 40, [20, 0])]
    text = touch.evened(path, {None: []}, tmp_path / "held", even, tune).read_text()
    curves = {
        one.body.split()[0].split("=")[1]: one.body
        for one in sections(text)
        if one.header == "curve"
    }
    for one in (one for one in sections(text) if one.header == "region"):
        cents = {"a.wav": -0.12, "b.wav": 0.2}[one.said["sample"].rpartition("/")[2]]
        assert f"v040={cents:.5f}" in curves[one.said["pitch_curvecc133"]]
        assert one.said["pitch_oncc133"] == "100"
    plain = touch.evened(path, {None: []}, tmp_path / "held", even)
    assert "pitch" not in plain.read_text()
    assert plain == touch.evened(path, {None: []}, tmp_path / "held", even, [(0, 128, 0, 40, [0])])
    assert touch.evened(path, {None: []}, tmp_path / "held", (), tune[:1]) != path


def test_who_drew_lots_takes_turns():
    text = (
        "<region> sample=a.wav hirand=0.333\n<region> sample=b.wav lorand=0.333 hirand=0.666\n"
        "<region> sample=c.wav lorand=0.666\n<region> sample=d.wav\n"
    )
    said = [(one.turn, one.turns) for one in sections(in_turns(text))]
    assert said == [(1, 3), (2, 3), (3, 3), (0, 0)]
    assert "seq_length=3 seq_position=2" in in_turns(text)
    assert in_turns("<region> sample=a.wav seq_length=2") == "<region> sample=a.wav seq_length=2"


def test_a_hand_on_an_instrument_stops_all_of_it(tmp_path):
    """A vibraphone that rings for fifteen seconds, and a gong that nothing stops."""
    path = tmp_path / "bells.sfz"
    path.write_text(
        "<group> ampeg_release=15 ampeg_attack=0.004\n<region> sample=a.wav key=60\n"
        "<group>\n<region> sample=b.wav key=61 loop_mode=one_shot\n"
    )
    made = damped(path, 0.3, tmp_path / "held")
    text = "\n".join(resolved(made))
    assert next(header for header, *_ in sections(text)) == "global"
    assert text.count("ampeg_release=") == 1
    assert "ampeg_release=0.3" in text
    assert "one_shot" not in text
    assert "ampeg_attack=0.004" in text
    assert f"sample={tmp_path / 'b.wav'}" in text
    assert damped(path, 0.3, tmp_path / "held") == made
    assert damped(path, 0.5, tmp_path / "held") != made
