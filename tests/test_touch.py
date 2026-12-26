"""The strength of a note, in instruments that were levelled layer by layer."""

import numpy as np
import pytest

from levare import touch
from levare.sfz import damped, placed, resolved, sections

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
