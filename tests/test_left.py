"""A mix that is held: what a change does not touch stays where it was."""

from dataclasses import replace

import numpy as np
import pytest
import soundfile

from levare import aim, files, fx, left, mix
from levare.alter import cut
from levare.engine import RATE, Sfz
from levare.loudness import loudness
from levare.mix import Channel, Desk, Duck, Master, mixdown
from levare.score import Song

HALF = 8 * RATE  # samples of each section, at 60


def tune(*parts):
    song = Song("t", 60)
    song.form(("one", 2), ("two", 2))
    for name in parts:
        song.track(name, Sfz(name)).line(0, "C4:16")
    return song


def tone(hz, level, first=1.0, second=1.0, pulse=0.0):
    at = np.arange(2 * HALF) / RATE
    wave = level * sum(np.sin(2 * np.pi * hz * k * at) / k for k in range(1, 6))
    if pulse:
        wave = wave * (0.1 + (at % pulse < pulse / 4))
    wave[:HALF] *= first
    wave[HALF:] *= second
    return np.stack([wave, wave]).astype(np.float32)


TAKES = {
    "low": tone(80, 0.1, pulse=1),
    "chords": tone(300, 0.05),
    "tune": tone(700, 0.08, first=0.5),
}
DESK = Desk(
    {
        "low": Channel(heard=6),
        "chords": Channel(heard=4, fx=[fx.low_cut(100)], sends={"room": -8}),
        "tune": Channel(heard=8, sends={"room": -6}),
    },
    returns={"room": [fx.high_cut(5000)]},
    ducks={"chords": Duck("low", 3)},
    arc={"one": -6, "two": 0},
    master=Master(lufs=-16, genre="folk"),
)
MORE = {"new": tone(1500, 0.1, first=0)}


def apart(one, other, at):
    """How far one is from the other in a section, in dB, but for its edges."""
    here = slice(at * HALF + RATE, (at + 1) * HALF - RATE)
    a, b = one.master[:, here], other.master[:, here]
    return 20 * np.log10(np.sqrt(np.mean((a - b) ** 2)) / np.sqrt(np.mean(a**2)) + 1e-12)


def again(mixed, folder):
    """What it left, as the next run reads it."""
    mixed.left.write(folder)
    return left.read(folder)


def test_a_mix_that_is_held_is_the_same_one(tmp_path):
    first = mixdown(tune(*TAKES), DESK, TAKES)
    was = again(first, tmp_path)
    assert was == first.left
    assert np.array_equal(mixdown(tune(*TAKES), DESK, TAKES, was=was).master, first.master)


def test_who_comes_in_moves_nobody(tmp_path):
    first = mixdown(tune(*TAKES), DESK, TAKES)
    song = tune(*TAKES, *MORE)
    desk = replace(DESK, channels=DESK.channels | {"new": Channel(heard=7)})
    free = mixdown(song, desk, TAKES | MORE)
    held = mixdown(song, desk, TAKES | MORE, was=again(first, tmp_path))
    assert apart(first, held, 0) < -80 < -45 < apart(first, free, 0)
    assert apart(first, held, 1) > -25  # and there it is heard
    stays = {name: one for name, one in held.left.channels.items() if name != "new"}
    assert stays == first.left.channels
    assert held.left.told(song, desk) == "4 parts stand where they were"
    assert first.left.told(song, desk) == "3 parts stand where they were; new: new"


def test_another_sound_or_digit_moves_that_one(tmp_path):
    first = mixdown(tune(*TAKES), DESK, TAKES)
    was = again(first, tmp_path)
    louder = TAKES | {"tune": TAKES["tune"] * 3}
    song = tune(*TAKES)
    song.tracks["tune"].instrument = Sfz("another")
    held = mixdown(song, DESK, louder, was=was)
    # As loud as the one that it takes the place of.
    assert apart(first, held, 1) < -60
    assert was.told(song, DESK) == "2 parts stand where they were; another sound: tune"
    desk = replace(DESK, channels=DESK.channels | {"tune": Channel(heard=5, sends={"room": -6})})
    softer = mixdown(tune(*TAKES), desk, TAKES, was=was)
    now, before = softer.left.channels, first.left.channels
    assert now["low"] == before["low"]
    assert now["tune"].level < before["tune"].level - 2
    assert was.told(tune(*TAKES), desk) == "2 parts stand where they were; another digit: tune"
    desk = replace(
        DESK, channels=DESK.channels | {"tune": Channel(heard=8, pan=0.5, sends={"room": -6})}
    )
    assert (
        was.told(tune(*TAKES), desk) == "2 parts stand where they were; other effects or pan: tune"
    )


def test_another_digit_in_a_section_leaves_the_fader_of_who_rests(tmp_path):
    takes = TAKES | {"tune": tone(700, 0.08, first=0)}
    first = mixdown(tune(*TAKES), DESK, takes)
    was = again(first, tmp_path)
    wish = {"": 8, "two": 9}
    desk = replace(DESK, channels=DESK.channels | {"tune": Channel(heard=wish)})
    held = mixdown(tune(*TAKES), desk, takes, was=was).left.channels["tune"]
    before = first.left.channels["tune"]
    now, then = ([one.level + ride for ride in one.rides] for one in (held, before))
    assert now[0] == pytest.approx(then[0])
    assert now[1] == pytest.approx(then[1] + 2, abs=0.2)


def test_a_stroke_or_two_go_with_the_digit_of_the_others(tmp_path):
    few = tone(700, 0.08, first=0)
    few[:, RATE : RATE + RATE // 5] = tone(700, 0.08)[:, : RATE // 5]
    takes = TAKES | {"tune": few}
    first = mixdown(tune(*TAKES), DESK, takes)
    assert first.left.channels["tune"].sounds[0] is None
    desk = replace(DESK, channels=DESK.channels | {"tune": Channel(heard=9)})
    held = mixdown(tune(*TAKES), desk, takes, was=again(first, tmp_path)).left.channels["tune"]
    before = first.left.channels["tune"]
    now, then = ([one.level + ride for ride in one.rides] for one in (held, before))
    assert now == pytest.approx([one + 2 for one in then], abs=0.2)


def test_who_takes_the_place_of_another_is_as_loud_as_it_was(tmp_path):
    plain = replace(DESK, master=Master(lufs=-16, genre="folk", match=0))
    first = mixdown(tune(*TAKES), plain, TAKES)
    was = again(first, tmp_path)
    # In the second section another one plays the tune, by a player much softer and brighter.
    takes = TAKES | {"tune": tone(700, 0.08, first=0.5, second=0), "new": tone(2100, 0.004, 0)}
    song = tune(*takes)
    for wish, by in ((8, 0), (6, -4)):
        desk = replace(plain, channels=DESK.channels | {"new": Channel(heard=wish)})
        held = mixdown(song, desk, takes, was=was)
        assert apart(first, held, 0) < -80
        inside = slice(HALF + RATE, 2 * HALF - RATE)
        one, two = first.stems["tune"][:, inside], held.stems["new"][:, inside]
        assert loudness(two) - loudness(one) == pytest.approx(by, abs=0.5)


def test_who_takes_the_place_of_another_is_as_loud_out_of_the_master(tmp_path):
    first = mixdown(tune(*TAKES), DESK, TAKES)
    was = again(first, tmp_path)
    # The tone of this master gives to what is high.
    was.press.tone = np.where(aim.CENTRES > 1200, 4.0, 0.0).tolist()
    takes = TAKES | {"tune": tone(700, 0.08, first=0.5, second=0), "new": tone(2100, 0.08, 0)}
    desk = replace(DESK, channels=DESK.channels | {"new": Channel(heard=8)})
    for one in was.channels.values():
        one.toned = [0.0, 0.0]
    held = mixdown(tune(*takes), desk, takes, was=was)
    inside = slice(HALF + RATE, 2 * HALF - RATE)
    one, two = first.stems["tune"][:, inside], held.stems["new"][:, inside]
    assert loudness(two) - loudness(one) == pytest.approx(-4, abs=0.5)
    # What an older version left says nothing of it, and then nothing is counted.
    for one in was.channels.values():
        one.toned = []
    held = mixdown(tune(*takes), desk, takes, was=was)
    one, two = first.stems["tune"][:, inside], held.stems["new"][:, inside]
    assert loudness(two) - loudness(one) == pytest.approx(0, abs=0.5)


def test_who_plays_more_is_not_turned_down_where_it_was(tmp_path):
    first = mixdown(tune(*TAKES), DESK, TAKES)
    more = TAKES | {"low": tone(80, 0.1, second=2, pulse=1)}
    held = mixdown(tune(*TAKES), DESK, more, was=again(first, tmp_path))
    assert apart(first, held, 0) < -80


def test_an_arc_that_asks_for_more_gets_it(tmp_path):
    first = mixdown(tune(*TAKES), DESK, TAKES)
    desk = replace(DESK, arc={"one": -3, "two": 0})
    held = mixdown(tune(*TAKES), desk, TAKES, was=again(first, tmp_path))
    (a, _), (b, _) = first.left.moves[0], held.left.moves[0]
    assert b - a == pytest.approx(3)
    assert held.left.moves[1] == pytest.approx(first.left.moves[1])


def test_an_arc_that_lifts_its_loudest_section_leaves_the_others(tmp_path):
    first = mixdown(tune(*TAKES), DESK, TAKES)
    was = again(first, tmp_path)
    held = mixdown(tune(*TAKES), replace(DESK, arc={"one": -6, "two": 3}), TAKES, was=was)
    assert held.left.moves[0] == pytest.approx(first.left.moves[0])
    assert held.left.moves[1][0] - first.left.moves[1][0] == pytest.approx(3)
    # Written again with other numbers and the same shape, it is the same arc.
    held = mixdown(tune(*TAKES), replace(DESK, arc={"one": -3, "two": 3}), TAKES, was=was)
    assert held.left.moves == [pytest.approx(pair) for pair in first.left.moves]


def test_another_form_keeps_the_sections_that_it_has(tmp_path):
    first = mixdown(tune(*TAKES), DESK, TAKES)
    was = again(first, tmp_path)
    assert was.starts == [0, 8, 16]
    # The first one is gone.
    short = tune(*TAKES)
    short.sections, short.end = [("two", 0)], 8
    cut = {name: take[:, HALF:] for name, take in TAKES.items()}
    desk = replace(DESK, arc={"two": 0})
    free, held = (mixdown(short, desk, cut, was=some) for some in (None, was))
    inside = slice(2 * RATE, HALF - RATE)
    by = [
        20 * np.log10(np.std(one.master[:, inside]) / np.std(first.master[:, HALF:][:, inside]))
        for one in (held, free)
    ]
    assert abs(by[0]) < 0.05 < abs(by[1])
    assert "sections gone: one" in was.told(short, desk)
    # Another one comes in its place: louder by as much as was asked, and the old one stays.
    new = tune(*TAKES)
    new.sections = [("two", 0), ("three", 8)]
    turned = {name: np.roll(take, HALF, 1) for name, take in TAKES.items()}
    desk = replace(DESK, arc={"two": 0, "three": -6})
    held = mixdown(new, desk, turned, was=was)
    assert held.left.sections == ["two", "three"]
    assert not np.isnan([one.rides for one in held.left.channels.values()]).any()
    assert not np.isnan(held.left.moves).any()
    level = [np.std(held.master[:, at * HALF :][:, inside]) for at in (0, 1)]
    assert abs(20 * np.log10(level[0] / np.std(first.master[:, HALF:][:, inside]))) < 0.05
    assert abs(20 * np.log10(level[1] / level[0]) + 6) < 1.5
    assert mixdown(new, desk, turned, was=held.left).left == held.left


def test_a_form_with_no_section_of_the_other_holds_nothing(tmp_path):
    was = again(mixdown(tune(*TAKES), DESK, TAKES), tmp_path)
    was.sections = ["three", "four"]
    free = mixdown(tune(*TAKES), DESK, TAKES)
    assert np.array_equal(mixdown(tune(*TAKES), DESK, TAKES, was=was).master, free.master)
    (tmp_path / left.NOTE).write_text('{"sections": 3}')
    assert left.read(tmp_path) is None


def test_the_bars_that_changed(tmp_path):
    song, old = tune("a"), tmp_path / "a.wav"
    audio = tone(300, 0.05)
    assert left.changed(song, old, audio) == ""
    files.save(old, audio, "PCM_24")
    assert left.changed(song, old, audio) == "All of it sounds as it did"
    audio[:, HALF : HALF + 4 * RATE] *= 2
    said = left.changed(song, old, audio)
    assert said == "Bars 3 (+6.0 LU) changed, and the other 3 of 4 are as they were, to the sample"
    # Another recording of the same note is another wave, and nobody hears it.
    audio[:, :HALF] *= -1
    said = left.changed(song, old, audio)
    assert said == (
        "Bars 3 (+6.0 LU) changed, and the other 3 of 4 sound as they did, 1 of them to the sample"
    )
    said = left.changed(song, old, -tone(300, 0.05))
    assert said == "No bar changed, and all 4 sound as they did"
    audio = tone(300, 0.05)
    audio[:, HALF : HALF + 4 * RATE] *= 2
    # The same bars, in a form that lost its first section.
    was = left.Left(["one", "two"], [0, 8, 16])
    short = tune("a")
    short.sections, short.end = [("two", 0)], 8
    files.save(old, audio, "PCM_24")
    assert left.changed(short, old, audio[:, HALF:], was) == "All of it sounds as it did"
    short.sections = [("three", 0)]
    said = left.changed(short, old, audio[:, HALF:], was)
    assert said == "Bars 1-2 changed"


def test_the_bar_before_a_change_is_not_one_that_changed(tmp_path):
    song, old = tune("a"), tmp_path / "a.wav"
    audio = tone(300, 0.05)
    files.save(old, audio, "PCM_24")
    # What is new is asked for a tenth of a second before its bar.
    for early, said in ((0.1, "Bars 3 "), (1.0, "Bars 2-3 ")):
        now = audio.copy()
        now[:, HALF - round(early * RATE) : HALF + 4 * RATE] *= 4
        assert left.changed(song, old, now).startswith(said)


def test_a_section_that_lost_its_first_bar_is_laid_over_what_is_mixof_it(tmp_path):
    song, old = tune("a"), tmp_path / "a.wav"
    audio = tone(300, 0.05)
    audio[:, HALF : HALF + 4 * RATE] *= 2  # the third bar, that goes
    files.save(old, audio, "PCM_24")
    was = left.Left(["one", "two"], [0, 8, 16], [0, 8, 16])
    cut(song, 8, 4)
    now = np.hstack([audio[:, :HALF], audio[:, HALF + 4 * RATE :]])
    assert left.changed(song, old, now, was) == "All of it sounds as it did"


def test_another_sound_is_told_where_it_plays_though_it_is_under_the_rest(tmp_path):
    song, old = tune("a", "b"), tmp_path / "a.wav"
    files.save(old, tone(300, 0.05), "PCM_24")
    was = left.Left(["one", "two"], [0, 8, 16], [0, 8, 16])
    was.channels = {name: left.Fader(f"{song.tracks[name].instrument!r} 0 x", 0) for name in "ab"}
    now = -tone(300, 0.05)
    assert left.changed(song, old, now, was).startswith("No bar changed")
    was.channels["b"].kind = "another 0 x"
    assert left.changed(song, old, now, was).startswith("Bars 1 changed")


def test_a_new_section_moves_no_fader_in_the_one_before():
    song = tune(*TAKES)
    song.sections = [("two", 0), ("new", 8)]
    last = slice(HALF - RATE, HALF - RATE // 10)
    free, held = (mix._steps([0.0, 12.0], song, there)(last) for there in ((), ["one", "two"]))
    assert free[-1] > 2
    assert np.allclose(held, 1)
    there = mix._steps([0.0, 12.0], song, ["one", "two"])(slice(HALF, HALF + 9))
    assert there[0] == pytest.approx(4, rel=0.01)


def test_a_master_that_lasts_what_was_asked():
    song, desk = tune(*TAKES), replace(DESK, master=replace(DESK.master, length=16))
    free, made = (mixdown(song, one, TAKES).master for one in (DESK, desk))
    assert made.shape[1] == 16 * RATE
    assert np.array_equal(made[:, : 15 * RATE], free[:, : 15 * RATE])
    assert abs(made[:, -1]).max() < 1e-6 < abs(made[:, -RATE // 4]).max()
    longer = replace(desk, master=replace(desk.master, length=17.5))
    made = mixdown(song, longer, TAKES).master
    assert made.shape[1] == round(17.5 * RATE)
    assert not made[:, 17 * RATE :].any()
    wrong = replace(desk, master=replace(desk.master, length=15)).wrong(song)
    assert wrong == "the form ends at 16.00 s and `length` is 15: fewer bars, or 64.00 bpm"


def test_who_changed_is_named_by_the_stems(tmp_path):
    song, old = tune("a", "b"), tmp_path / "a.wav"
    (tmp_path / "stems").mkdir()
    one, two = tone(300, 0.05), tone(700, 0.05)
    files.save(old, one + two, "PCM_24")
    for name, wave in {"a": one, "b": two, "gone": two}.items():
        files.save(tmp_path / "stems" / f"{name}.flac", wave / 2)
    louder = two.copy()
    louder[:, HALF:] *= 2
    now = {
        name: np.rint(wave / 2 * 32767).astype(np.int16)
        for name, wave in (("a", one), ("b", louder))
    }
    said = left.changed(song, old, one + louder, None, now)
    assert said.startswith("Bars 3-4 (")
    assert "changed (b +6.0 LU, gone out), and the other 2 of 4 are as they were" in said
    more = one.copy()
    now["a"][:, : 4 * RATE] *= 2
    more[:, : 4 * RATE] *= 2
    said = left.changed(song, old, more + louder, None, now)
    assert said.startswith("Bars that changed: 1 (+3.7 LU) by a +6.0 LU, gone out; 3-4 (")
    assert ") by b +6.0 LU, gone out, and the other 1" in said


def test_the_folder_that_holds_the_piece_is_as_good_as_its_own(tmp_path):
    for name in ("one", "two"):
        (tmp_path / name).mkdir()
    (tmp_path / "one" / left.NOTE).touch()
    assert left.where(tmp_path, "other") == tmp_path / "one"
    assert left.where(tmp_path / "one", "one") == tmp_path / "one"
    (tmp_path / "two" / left.NOTE).touch()
    assert left.where(tmp_path, "two") == tmp_path / "two"
    assert left.where(tmp_path, "other") == tmp_path  # and it says that there is nothing there


@pytest.mark.parametrize("where", ["master", "low"])
def test_a_filter_takes_out_what_was_asked_and_gives_nothing_back(tmp_path, where):
    first = mixdown(tune(*TAKES), DESK, TAKES)
    was, less = again(first, tmp_path), fx.shelf_low(100, -6)
    if where == "master":
        desk = replace(DESK, master=replace(DESK.master, fx=[less]))
    else:
        low = replace(DESK.channels["low"], fx=[less])
        desk = replace(DESK, channels=DESK.channels | {"low": low})
    now = mixdown(tune(*TAKES), desk, TAKES, was=was)
    assert (now.left.press.gain, now.left.press.tone) == (was.press.gain, was.press.tone)
    for name, fader in was.channels.items():
        here = now.left.channels[name]
        assert (here.loud, here.level, here.rides) == (fader.loud, fader.level, fader.rides)
    said = was.told(tune(*TAKES), desk)
    assert "3 parts stand where they were" in said
    assert "other filters" in said


def test_a_master_that_is_another_says_so(tmp_path):
    was = again(mixdown(tune(*TAKES), DESK, TAKES), tmp_path)
    assert "master" not in was.told(tune(*TAKES), DESK)
    desk = replace(DESK, master=replace(DESK.master, fx=[fx.saturate(6)]))
    assert "another master" in was.told(tune(*TAKES), desk)


def test_the_bars_of_another_tempo_are_laid_side_by_side(tmp_path):
    def piece(bpm):
        song = Song("pace", bpm)
        song.form(("one", 2), ("two", 2))
        at = np.arange(round(song.seconds(song.end) * RATE)) / RATE
        bar = at * bpm // 240  # each has a note and a level of its own
        wave = np.sin(2 * np.pi * 220 * (1 + bar) * at) / (2 + bar)
        return song, np.stack([wave, wave]).astype(np.float32)

    (old, before), (song, now) = piece(92), piece(96)
    path = tmp_path / "old.wav"
    soundfile.write(path, before.T, RATE, "FLOAT")
    was = left.Left(["one", "two"], [old.seconds(b) for b in (0, 8, 16)], [0, 8, 16])
    said = left.changed(song, path, now, was)
    assert said == "No bar changed, and all 4 sound as they did, at the other tempo"
    now[:, round(song.seconds(12) * RATE) :] = 0
    assert left.changed(song, path, now, was).startswith("Bars 4")


def test_a_bar_that_stops_halfway_is_quieter(tmp_path):
    song, path = tune("a"), tmp_path / "a.wav"
    wave = tone(300, 0.1)
    soundfile.write(path, wave.T, RATE, "FLOAT")
    wave[:, 2 * RATE : 4 * RATE] = 0
    assert left.changed(song, path, wave).startswith("Bars 1 (-3.0 LU) changed, and the other 3")


def test_a_bar_with_somebody_new_is_told_however_soft(tmp_path):
    first = tune("a")
    wave, path = tone(300, 0.1), tmp_path / "a.wav"
    soundfile.write(path, wave.T, RATE, "FLOAT")
    was = left.Left(["one", "two"], channels={"a": left.Fader("", 0)})
    song = tune("a")
    song.track("b", Sfz("b")).line(8, "C4:4")
    now = wave.copy()
    now[:, 8 * RATE : 16 * RATE] += tone(301, 0.002)[:, 8 * RATE : 16 * RATE]
    assert "Bars 3 changed" in left.changed(song, path, now, was)
    assert "No bar changed" in left.changed(first, path, now, was)


def test_a_piece_in_another_key_is_the_same_one(tmp_path):
    def band(up):
        return sum(tone(hz * 2 ** (up / 12), 0.02) for hz in (110, 165, 220, 262, 330, 440, 523))

    song, path = tune("a"), tmp_path / "a.wav"
    soundfile.write(path, band(0).T, RATE, "FLOAT")
    was = left.Left(["one", "two"], [0, 8, 16], [0, 8, 16], "A minor")
    song.key, now = "F# minor", band(-3)
    assert left.changed(song, path, now, was) == (
        "No bar changed, and all 4 sound as they did, at the other key"
    )


def test_a_part_that_comes_out_softer_of_its_own_effects_is_told():
    was = left.Left(["one", "two"], channels={"a": left.Fader("k", 0, sounds=[-20.0, -10.0])})
    now = left.Left(["two"], channels={"a": left.Fader("k", 0, sounds=[-11.5])})
    assert was.slipped(now).endswith("a -1.5 dB")
    assert not was.slipped(was)
    now.channels["a"].kind = "another"
    assert not was.slipped(now)


def test_who_steps_back_further_lost_nothing():
    def one(depth, *sounds):
        mix = left.Left(["one", "two"], beats=[0, 8, 16 - depth], pushed={"a": f"{depth}"})
        mix.channels = {
            "a": left.Fader("k", 0, wish=5, level=-3.0, sounds=[*sounds]),
            "b": left.Fader("k", 0, wish=5, level=-3.0, sounds=[-20.0, -20.0]),
        }
        return mix

    was, now = one(3, -20.0, -10.0), one(6, -21.5, -11.5)
    was.put_back(now)
    assert now.channels["a"].level == -3
    assert not was.slipped(now)
    assert was.moved(now) == "out of the desk, in dB: a -1.5; the other 1 as loud as they were"
    # What an older version left does not say who stepped back.
    was.pushed = None
    was.put_back(now)
    assert now.channels["a"].level == -1.5
    assert not was.moved(now)


def test_who_moved_in_the_desk_is_told_once():
    def one(kick, snare, *cymbals):
        some = {"kick": [kick] * 3, "snare": [snare] * 3, "cymbals": [*cymbals]}
        return left.Left(["one", "two", "three"], channels={
            name: left.Fader("k", 0, level=-3.0, sounds=sounds) for name, sounds in some.items()
        })  # fmt: skip

    was, now = one(-20.0, -20.0, None, -30.0, -30.0), one(-16.0, -16.0, -20.0, -30.0, -27.0)
    assert (
        was.moved(now) == "out of the desk, in dB: kick, snare +4.0; cymbals +1.5 (+3.0 in three)"
    )
    assert not was.moved(was)
    # A piece that lost a section, and a part that nobody had.
    now = left.Left(["three"], channels={
        "kick": left.Fader("k", 0, level=-3.0, sounds=[-20.0]),
        "horn": left.Fader("k", 0, level=-3.0, sounds=[-20.0]),
    })  # fmt: skip
    assert not was.moved(now)


def test_a_part_that_a_cut_mixsofter_goes_back_to_where_it_was():
    def one(beats, *sounds):
        return left.Left(["one", "two"], beats=beats, channels={
            "a": left.Fader("k", 0, wish=5, level=-3.0, sounds=[*sounds]),
            "b": left.Fader("k", 0, wish=5, level=-3.0, sounds=[-20.0, -20.0]),
        })  # fmt: skip

    was, now = one([0, 8, 16], -20.0, -10.0), one([0, 8, 12], -21.5, -11.5)
    was.put_back(now)
    assert (now.channels["a"].level, now.channels["b"].level) == (-1.5, -3)
    assert (
        was.slipped(now)
        == "up or down to be as loud as they were, for the cut moved them: a +1.5 dB"
    )
    # The same form with other notes: whoever wrote them softer wanted them softer.
    now = one([0, 8, 16], -21.5, -11.5)
    was.put_back(now)
    assert now.channels["a"].level == -3
    assert was.slipped(now).endswith("come otherwise: a -1.5 dB")
    # And who was given another digit goes where that digit says.
    now = one([0, 8, 12], -21.5, -11.5)
    now.channels["a"].wish = 6
    was.put_back(now)
    assert now.channels["a"].level == -3
