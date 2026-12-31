"""A note that was there is the same recording when others come or go."""

import itertools

import mido
import pytest

from levare import turns
from levare.sfz import sections
from levare.turns import Part, Turns, Wheel

KIT = """<group> key=38 seq_length=4
<region> sample=*sine seq_position=1
<region> sample=*sine seq_position=2
<region> sample=*sine seq_position=3
<region> sample=*sine seq_position=4
<group> lokey=36 hikey=38 seq_length=2 lovel=1
<region> sample=*noise seq_position=1
<region> sample=*noise seq_position=2
<group> key=40
<region> sample=*saw
"""


@pytest.fixture
def kit(tmp_path):
    path = tmp_path / "kit.sfz"
    path.write_text(KIT)
    return path


def told(*notes):
    out = []
    for at, key in notes:
        out.append((at, mido.Message("note_on", note=key, velocity=90)))
        out.append((at + 0.1, mido.Message("note_off", note=key)))
    return sorted(out, key=lambda one: one[0])


def played(path, events):
    """Which regions a sampler would choose for each note, and what for: as sfizz does it, that
    counts the notes of the keys of each region."""
    every = [one for one in sections(path.read_text()) if one.header == "region"]
    seen, controls, out = [0] * len(every), {}, []
    for at, said in events:
        if said.type == "control_change":
            controls[said.control] = said.value
        if said.type != "note_on":
            continue
        chosen = []
        for i, one in enumerate(every):
            if not one.low <= said.note <= one.high:
                continue
            long, place = (int(one.said.get(f"seq_{n}", 1)) for n in ("length", "position"))
            turn = seen[i] % long == place - 1
            seen[i] += 1
            asked = [(int(n[4:]), int(v)) for n, v in one.said.items() if n.startswith("locc")]
            open_ = all(
                low <= controls.get(cc, 0) <= int(one.said[f"hicc{cc}"]) for cc, low in asked
            )
            if turn and open_:
                chosen.append(i)
        out.append((at, said.note, tuple(chosen)))
    return out


def test_who_is_alone_is_let_be(kit, tmp_path):
    events = told((1, 38), (2, 38))
    some = Turns(tmp_path)
    assert some.taken("snare", kit, events) == (kit, events)
    again = Turns(tmp_path, some.now)
    assert again.taken("snare", kit, events) == (kit, events)
    assert again.now == some.now


@pytest.mark.parametrize("gone", [(0,), (0, 1, 2), (3,), (2, 5)])
def test_a_note_that_goes_leaves_the_others_their_recordings(kit, tmp_path, gone):
    was = [(float(i), 38 if i % 3 else 36) for i in range(12)]
    first = Turns(tmp_path)
    before = played(*first.taken("kit", kit, told(*was)))
    now = told(*(one for i, one in enumerate(was) if i not in gone))
    after = played(*Turns(tmp_path, first.now).taken("kit", kit, now))
    assert after == [one for i, one in enumerate(before) if i not in gone]


def test_a_new_note_is_neither_the_one_before_nor_the_one_after(kit, tmp_path):
    was = [(float(i), 38) for i in range(8)]
    first = Turns(tmp_path)
    before = played(*first.taken("kit", kit, told(*was)))
    more = [(2.25, 38), (2.5, 38), (5.5, 38)]
    second = Turns(tmp_path, first.now)
    after = played(*second.taken("kit", kit, told(*was, *more)))
    assert [one for one in after if one[0] == int(one[0])] == before
    snares = [min(chosen) for _, _, chosen in after]
    assert all(a != b for a, b in itertools.pairwise(snares))
    # And the piece that comes from that one goes by it, and not by the count.
    third = Turns(tmp_path, second.now)
    assert played(*third.taken("kit", kit, told(*was))) == before
    assert all(len(chosen) == 2 for _, _, chosen in after)


def test_what_moved_with_its_section_is_the_same_note(kit, tmp_path):
    was = [(float(i), 38) for i in range(8)]
    first = Turns(tmp_path)
    before = played(*first.taken("kit", kit, told(*was)))

    def then(at):
        """Two seconds and a half more, after the fourth."""
        return at if at < 3.9 else None if at < 6.4 else at - 2.5

    now = [(at if at < 4 else at + 2.5, key) for at, key in was]
    asked = Turns(tmp_path, first.now, then).taken("kit", kit, told(*now, (4.5, 38)))
    after = [chosen for at, _, chosen in played(*asked) if at != 4.5]
    assert after == [chosen for *_, chosen in before]


def test_another_instrument_begins_again(kit, tmp_path):
    other = tmp_path / "other.sfz"
    other.write_text("<region> key=38 sample=*sine")
    first = Turns(tmp_path)
    first.taken("kit", kit, told((1, 38), (2, 38), (3, 38)))
    asked = Turns(tmp_path, first.now).taken("kit", kit, told((2, 38), (3, 38)))
    assert asked[0] != kit
    events = told((3, 38))
    assert Turns(tmp_path, first.now).taken("kit", other, events) == (other, events)


def test_a_file_with_no_control_to_spare_is_let_be(kit, tmp_path):
    kit.write_text(KIT + "".join(f"<region> key=50 locc{n}=1 sample=*sine\n" for n in turns.SPARE))
    first = Turns(tmp_path)
    first.taken("kit", kit, told((1, 38), (2, 38)))
    events = told((2, 38))
    assert Turns(tmp_path, first.now).taken("kit", kit, events) == (kit, events)


def test_the_turns_are_kept_in_a_few_letters():
    part = Part([0.15, 1.2, 1.25], [38, 36, 38], [(0, 0), (1,), (1, 0)])
    assert turns.unpacked(part.packed()) == part
    assert turns._wheels(KIT) == [Wheel(36, 38, 2), Wheel(38, 38, 4)]
