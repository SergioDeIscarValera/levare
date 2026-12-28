"""A bend is written in semitones, and is as many in any instrument."""

import io
import itertools
from pathlib import Path

import mido
import numpy as np
import pytest

from levare import midi, surge, wheel
from levare.score import Song
from levare.sfz import sections

PATCH = "".join(
    f'<{half}_pbrange_{way} type="0" value="{{0}}" extend_range="{{1}}" />'
    for half in "ab"
    for way in ("up", "dn")
)


def reach(path: Path) -> list[tuple[str, str]]:
    """What each region of a file does with the wheel, wherever it was said."""
    said: dict[str, dict[str, str]] = {}
    order, out = ["global", "master", "group", "region"], []
    for header, body, *_ in sections(path.read_text()):
        if header not in order:
            continue
        for level in order[order.index(header) :]:
            said[level] = {}
        said[header] = dict(word.split("=") for word in body.split() if word.startswith("bend_"))
        if header == "region":
            own = {k: v for level in order for k, v in said.get(level, {}).items()}
            out.append((own.get("bend_up", "200"), own.get("bend_down", "-200")))
    return out


@pytest.mark.parametrize(
    ("text", "was"),
    [
        ("<region> sample=*sine key=60\n", ("200", "-200")),
        ("<global> bend_up=500 bend_down=-500\n<region> sample=*sine key=60\n", ("500", "-500")),
        ("<group> key=60\n<region> sample=*sine bend_up=300 bend_down=300\n", ("300", "300")),
        ("<global> volume=1\n<region> sample=*sine\n<global>\n<region> sample=*sine key=60\n",
         ("200", "-200")),
    ],
)  # fmt: skip
def test_a_sampler_is_told_how_far_the_wheel_goes(tmp_path, text, was) -> None:
    path = tmp_path / "a.sfz"
    path.write_text(text)
    assert set(reach(path)) == {was}
    for wide in (2, 7):
        made = wheel.bent(path, wide, tmp_path / "held")
        assert set(reach(made)) == {(f"{100 * wide}", f"{-100 * wide}")}
        assert wheel.bent(path, wide, tmp_path / "held") == made
        assert (made == path) is (wide == 2 and was == ("200", "-200"))


def test_what_does_not_bend_stays_still(tmp_path) -> None:
    path = tmp_path / "a.sfz"
    path.write_text("<region> sample=*sine\n<region> sample=*noise bend_up=0 bend_down=0\n")
    assert reach(wheel.bent(path, 2, tmp_path)) == [("200", "-200"), ("0", "0")]
    assert reach(wheel.bent(path, 5, tmp_path)) == [("500", "-500"), ("0", "0")]


def test_a_patch_is_set_only_when_its_wheel_goes_elsewhere(tmp_path) -> None:
    path = tmp_path / "a.fxp"
    for value, fine, wide, much in ((2, 0, 2, 0), (12, 0, 2, 4), (12, 0, 12, 0), (2, 1, 2, 4)):
        path.write_text(PATCH.format(value, fine))
        found = wheel.turned(path, wide)
        assert len(found) == much
        assert all(at == wide / 24 for _, at in found)


@pytest.mark.parametrize(
    ("mode", "slow", "said"),
    [
        (0, -8, "many voices"),
        (2, -8, "one voice"),
        (4, -3, "one voice, slides 125 ms from note to note"),
        (0, -3, "many voices, slides 125 ms from note to note"),
    ],
)
def test_says_how_many_notes_a_patch_plays(tmp_path, mode, slow, said) -> None:
    path = tmp_path / "a.fxp"
    path.write_text(f'<a_polymode value="{mode}" /><a_portamento value="{slow}" />')
    assert wheel.voices(path) == said


def test_the_wheel_of_a_track_goes_as_far_as_its_bends() -> None:
    song = Song("t", 60)
    lead = song.track("lead", None).note(0, "C4", 4)
    assert lead.wide == 2
    lead.bend((0, 0), (1, -0.5))
    assert lead.wide == 2
    lead.bend((2, 0), (3, -6.5))
    assert lead.wide == 7
    low = min(m.pitch for _, m in song.events(lead) if m.type == "pitchwheel")
    assert low / 8192 * 7 == pytest.approx(-6.5, abs=0.001)
    with pytest.raises(ValueError, match="24 semitones at most"):
        lead.bend((0, 0), (1, 25))
    with pytest.raises(ValueError, match="to a later one"):
        lead.bend((1, 0), (0, 1))


def test_a_bend_takes_the_place_of_what_there_was() -> None:
    lead = Song("t", 60).track("lead", None).bend((0, 1), (4, 1))
    lead.bend((1, 0), (2, -2))
    assert {x for beat, x in lead.bends if 1 <= beat <= 2} <= {-2 * i / 48 for i in range(49)}
    assert {x for beat, x in lead.bends if not 1 <= beat <= 2} == {1}


def test_a_wide_bend_goes_out_and_comes_back(tmp_path) -> None:
    song = Song("t", 120)
    song.track("lead", None).line(0, "C4:4", 90).bend((0, 0), (1, -12), (2, 0))
    song.track("pad", None).line(0, "C3:4", 90).bend((0, 0), (1, 1.5))
    song.end = 4
    written = midi.whole(song)
    (tmp_path / "t.mid").write_bytes(written)
    read = midi.read(tmp_path / "t.mid")
    assert min(x for _, x in read.tracks["lead"].bends) == pytest.approx(-12, abs=0.01)
    assert max(x for _, x in read.tracks["pad"].bends) == pytest.approx(1.5, abs=0.01)
    asked = [
        [m.control for m in lane if m.type == "control_change"]
        for lane in mido.MidiFile(file=io.BytesIO(written)).tracks
    ]
    assert asked == [[], [101, 100, 6], []]
    for part, controls in (("lead", [101, 100, 6]), ("pad", [])):
        alone = mido.MidiFile(file=io.BytesIO(song.alone(song.tracks[part])))
        assert [m.control for m in alone.tracks[0] if m.type == "control_change"] == controls


def test_a_file_whose_wheel_goes_four_octaves_is_read_as_it_sounds(tmp_path) -> None:
    said = ((101, 0), (100, 0), (6, 48))
    lane = mido.MidiTrack([
        *(mido.Message("control_change", control=c, value=v) for c, v in said),
        mido.Message("note_on", note=60, velocity=90),
        *(mido.Message("pitchwheel", pitch=turn, time=120) for turn in (512, 8191, 0)),
        mido.Message("note_off", note=60, time=480),
    ])  # fmt: skip
    mido.MidiFile(type=0, ticks_per_beat=480, tracks=[lane]).save(tmp_path / "t.mid")
    (part,) = midi.read(tmp_path / "t.mid").tracks.values()
    assert [x for _, x in part.bends] == [pytest.approx(3), 24, 0]


def test_a_fall_has_as_many_steps_as_it_needs() -> None:
    kick = Song("t", 65).track("kick", None).bend((0, 23), (0.2, 0))
    steps = [a - b for (_, a), (_, b) in itertools.pairwise(kick.bends)]
    assert max(steps) <= 0.26
    assert len(Song("t", 65).track("sax", None).bend((0, -1), (0.25, 0)).bends) == 13


def test_a_synth_hears_every_turn_of_the_wheel_in_a_short_block(tmp_path) -> None:
    (tmp_path / "p.fxp").write_bytes(b"0" * 60 + b"sub3")
    song = Song("t", 60)
    song.track("still", None).note(0, "C4", 1)
    song.track("falls", None).note(0, "C4", 1).bend((0, 12), (0.5, 0))
    blocks = {}
    for name, track in song.tracks.items():
        asked = []

        def plugin(messages, duration, sample_rate, buffer_size=0, reset=True, *, asked=asked):
            asked.append(buffer_size)
            return np.zeros((2, round(duration * sample_rate)), np.float32)

        job = {"patch": tmp_path / "p.fxp", "midi": song.midi(track).hex(), "set": [], "length": 1}
        surge.play(plugin, job | {"out": tmp_path / "a.wav"}, 48000)
        blocks[name] = asked[-1]
    assert blocks == {"still": surge.BLOCK, "falls": surge.FINE}


def test_a_sampler_with_a_glide_goes_on_to_the_notes_that_touch():
    song = Song("t", 60)
    bass = song.track("bass", None).line(0, "F1:1~ F2:1~ Ab1:.5 -:.5 C2:1 F1:1", 100)
    written = [note.pitch for note in bass.notes]
    slides = wheel.slid(bass, 100)
    assert [(n.pitch, n.start) for n in slides.notes] == [(29, 0), (36, 3), (29, 4)]
    assert slides.notes[0].length == pytest.approx(2.475)

    def at(beat):
        return max([(0.0, 0.0), *(one for one in slides.bends if one[0] <= beat + 1e-6)])[1]

    assert [at(beat) for beat in (0.9, 1.11, 1.9, 2.11, 2.9, 3, 4)] == [0, 12, 12, 3, 3, 0, 0]
    assert [note.pitch for note in bass.notes] == written  # the score says what is heard
    assert not bass.bends


def heard(*points: tuple[float, float]) -> list[tuple[int, float, float]]:
    track = Song("t", 60).track("low", None).note(1, 40, 4).bend(*points)
    return [(note.pitch, round(note.start, 1), round(note.length, 1)) for note in track.sounding]


def test_a_note_is_the_one_that_a_bend_leaves_it_on():
    assert heard((0, 0)) == [(40, 1, 4)]
    assert heard((2, 0), (2.5, -12), (5, -12)) == [(40, 1, 1.5), (28, 2.5, 2.5)]
    assert heard((0.5, 0), (0.6, 2)) == [(42, 1, 4)]  # it was there before the note
    assert heard((2, 0), (2.1, 1), (2.15, 1), (2.2, 0)) == [(40, 1, 4)]  # a flick
    shake = [(1 + turn / 10, 0.6 * (turn % 2)) for turn in range(20)]
    assert heard(*shake) == [(40, 1, 4)]
    assert heard((0.9, 0.5), (6, 0.5)) == [(40, 1, 4)]  # between two: what was written
