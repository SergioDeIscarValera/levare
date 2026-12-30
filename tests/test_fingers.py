"""A key that is struck again, where there is one recording for each."""

import re

import numpy as np
import pytest
import soundfile

from levare import fingers

RATE = 44_100


def note(folder, key, loud=0.3, cents=0.0, late=0.0):
    t = np.arange(RATE) / RATE
    hz = 440 * 2 ** ((key - 69 + cents / 100) / 12)
    wave = loud * np.exp(-3 * t) * sum(np.sin(2 * np.pi * hz * k * t) / k for k in (1, 2, 3))
    wave = np.r_[np.zeros(round(late * RATE)), wave]
    soundfile.write(folder / f"{key}.wav", wave, RATE)


@pytest.fixture
def guitar(tmp_path):
    for key in range(60, 65):
        note(tmp_path, key)
    note(tmp_path, 62, loud=0.075, cents=20, late=0.02)
    regions = "".join(f"<region> key={key} sample={key}.wav\n" for key in range(60, 65))
    path = tmp_path / "guitar.sfz"
    path.write_text(f"<global> ampeg_release=1\n{regions}")
    return path


def regions(path, key):
    """What each region of a key says, the last word of each opcode."""
    out = []
    for said in path.read_text().split("<region>")[1:]:
        found = dict(re.findall(r"(\w+)=(\S+)", said))
        if found["lokey"] == str(key):
            out.append(found | {"sample": found["sample"].rsplit("/", 1)[-1]})
    return sorted(out, key=lambda one: int(one.get("seq_position", 0)))


def test_the_keys_beside_it_take_turns_with_the_one_that_is_struck(guitar, tmp_path):
    made = fingers.fingered(guitar, 3, tmp_path / "held")
    assert [one["sample"] for one in regions(made, 61)] == ["61.wav", "62.wav", "60.wav"]
    assert [one["sample"] for one in regions(made, 60)] == ["60.wav", "61.wav", "62.wav"]
    assert {one["seq_length"] for one in regions(made, 61)} == {"3"}
    assert made.read_text().startswith("<global> ampeg_release=1")
    assert fingers.fingered(guitar, 3, tmp_path / "held") == made
    assert fingers.fingered(guitar, 1, tmp_path / "held") == guitar


def test_a_recording_is_as_loud_as_tuned_and_as_early_as_the_one_it_stands_in_for(guitar, tmp_path):
    own, above, _ = regions(fingers.fingered(guitar, 3, tmp_path / "held"), 61)
    assert "volume" not in own
    assert float(above["volume"]) == pytest.approx(12, abs=0.3)
    assert int(above["tune"]) == pytest.approx(-20, abs=2)
    assert int(above["offset"]) == pytest.approx(0.02 * RATE, abs=0.002 * RATE)


def test_two_players_in_unison_do_not_begin_with_the_same_recording(guitar, tmp_path):
    first = [
        regions(fingers.fingered(guitar, 3, tmp_path / "held", player), 61)[0]["sample"]
        for player in range(3)
    ]
    assert sorted(first) == ["60.wav", "61.wav", "62.wav"]
    one = [(0.0, 60), (1.0, 62), (2.0, 64)]
    other = [(0.01, 60), (1.0, 57), (2.2, 64)]
    assert fingers.twins(one, other) == 1


def test_the_same_recording_again_is_counted_while_it_is_remembered(guitar):
    notes = [(0.0, 60, 90), (0.2, 60, 90), (0.4, 60, 90), (3.0, 60, 90), (3.2, 61, 90)]
    assert fingers.repeated(notes, guitar) == 2


def test_a_piano_of_many_strengths_does_not_give_itself_away(guitar):
    notes = [(0.2 * step, 60, 90) for step in range(5)]
    for many, told in ((4, 4), (16, 0)):
        wide = 128 // many
        guitar.write_text(
            "".join(
                f"<region> key=60 sample=60.wav lovel={soft} hivel={soft + wide - 1}\n"
                for soft in range(0, 128, wide)
            )
        )
        fingers.alone.cache_clear()
        assert fingers.repeated(notes, guitar) == told


def test_what_has_takes_of_its_own_is_left_alone(guitar, tmp_path):
    guitar.write_text(guitar.read_text().replace("key=60", "key=60 seq_length=2 seq_position=1", 1))
    assert not fingers.alone(guitar)
    assert fingers.fingered(guitar, 3, tmp_path / "held") == guitar
