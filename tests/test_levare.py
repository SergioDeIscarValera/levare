import io
import json
import lzma
import re
import subprocess
import zipfile
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import mido
import numpy as np
import pytest
import soundfile

from levare import aim, audition, ear, engine, files, fx, mix, sounds, surge
from levare.audition import fundamental, octave_off
from levare.engine import RATE, Sfz
from levare.loudness import loudness
from levare.mix import Bus, Channel, Desk
from levare.score import Song, chord, pitch, voiced
from levare.sfz import ALWAYS, inspect, plays
from levare.surge import juce64


def tone(hz, seconds=4.0, level=0.2):
    t = np.arange(round(seconds * RATE)) / RATE
    return np.repeat((level * np.sin(2 * np.pi * hz * t))[None], 2, axis=0)


def noise(seconds=6.0, level=0.1, seed=1):
    return np.random.default_rng(seed).normal(0, level, (2, round(seconds * RATE)))


def test_names_become_pitches():
    assert [pitch(n) for n in ("C4", "A4", "F#3", "Bb2", "C-1")] == [60, 69, 54, 46, 0]
    assert chord("F#m7") == [54, 57, 61, 64]
    assert chord("C/E")[0] == 40
    assert chord("F##7") == chord("G7")
    assert chord("Bbb") == chord("A")
    assert chord("Eb5") == [51, 58]


def test_a_mark_without_a_length_is_told_where_it_goes():
    with pytest.raises(ValueError, match="as D4:1\\?"):
        pitch("D4?")
    lead = Song("t", 100).track("lead", None)
    with pytest.raises(ValueError, match=r"lead: no beats in '-:1.5!C5:.5', beat 1 of its line"):
        lead.line(8, "E4:1 -:1.5!C5:.5")


def test_the_first_voicing_has_nothing_near_or_a_pitch():
    assert voiced("Am", 57) == voiced("Am", [57])
    assert voiced("Am", []) == voiced("Am", 62)
    assert voiced("Am", "A3", "G3", "C6") == voiced("Am", 57, 55, 84)
    assert voiced("Am", ["A3", "C4"]) == voiced("Am", [57, 60])


def test_a_small_voicing_keeps_what_names_the_chord():
    for name, kept in (("G13", "BFE"), ("Dm7", "FAC"), ("Am11", "CGD"), ("C13sus4", "FBbA")):
        want = {pitch(f"{n}4") % 12 for n in re.findall("[A-G]b?", kept)}
        assert {n % 12 for n in voiced(name, [], 57, 79, most=3)} == want
    near = []
    for name in ("Cmaj9", "Am9", "Dm9", "G13"):
        near = voiced(name, near, 57, 79, most=3)
        assert 1 not in np.diff(near)  # nobody rubs, with the same notes in another order


@pytest.mark.parametrize("name", ["H", "Cmaj8", "", "C#b"])
def test_what_is_no_chord_says_which_there_are(name):
    with pytest.raises(ValueError, match=r"not a chord.*The kinds are"):
        chord(name)


def test_a_voicing_moves_little_and_keeps_the_chord():
    first = voiced("Am", [])
    second = voiced("F", first)
    assert {n % 12 for n in second} == {5, 9, 0}
    assert sum(min(abs(a - b) for b in first) for a in second) <= 2


def test_a_wide_voicing_parts_the_notes_that_rub():
    near, wide = [], []
    for name in ("Gm9", "D7#9", "G13", "Am11", "Bb13"):
        near, wide = voiced(name, near), voiced(name, wide, wide=True)
        assert {n % 12 for n in wide} == {n % 12 for n in chord(name)}
        assert min(wide) >= 48
        assert max(wide) <= 76
        assert min(c - a for a, c in zip(wide, wide[2:], strict=False)) > 4
    assert min(c - a for a, c in zip(near, near[2:], strict=False)) < 5
    sharp, third = (next(n for n in voiced("D7#9", [], wide=True) if n % 12 == of) for of in (5, 6))
    assert sharp > third
    assert voiced("Am", [60, 64, 69], wide=True) == voiced("Am", [60, 64, 69])


def test_a_tempo_change_moves_what_follows():
    song = Song("t", 120, tempo=[(0, 120), (4, 60)])
    assert song.seconds(4) == pytest.approx(2.0)
    assert song.seconds(6) == pytest.approx(4.0)


def test_a_tempo_map_may_begin_after_the_song():
    song = Song("t", 120, tempo=[(16, 60)])
    assert [song.seconds(beat) for beat in (0, 8, 16, 18)] == [0, 4, 8, 10]


def test_swing_moves_the_offbeat_and_leaves_the_beat():
    song = Song("t", 60)
    track = song.track("a", None, swing=2.0).note(1, 60, 0.4).note(1.5, 62, 0.4)
    assert [round(on, 3) for on, *_ in song.played(track)] == [1.0, 1.667]


def test_nothing_begins_before_the_piece():
    track = Song("t", 60).track("a", None)
    with pytest.raises(ValueError, match="a: beat -1 is before the piece"):
        track.line(-1, "C4:1")


def test_a_repeated_pitch_never_overlaps_itself():
    song = Song("t", 60)
    track = song.track("a", None).note(0, 60, 4).note(1, 60, 1)
    (_, off, *_), (on, *_) = song.played(track)
    assert off < on


def test_the_midi_keeps_its_times():
    song = Song("t", 90)
    data = song.midi(song.track("a", None).note(3, 60, 1, 77))
    times, now = [], 0.0
    for message in mido.MidiFile(file=io.BytesIO(data)):
        now += message.time
        if message.type == "note_on":
            times.append((round(now, 3), message.velocity))
    assert times == [(2.0, 77)]


def test_a_motif_comes_back_whole():
    song = Song("t", 60)
    track = song.track("a", None).line(0, "C4:1 E4:1! -:1 G4:1").copy(0, 4, [8, 16])
    assert [n.start for n in track.notes] == [0, 1, 3, 8, 9, 11, 16, 17, 19]


def test_an_sfz_says_its_keys_through_includes_and_defines(tmp_path):
    (tmp_path / "part.txt").write_text("<region> sample=a.wav lokey=c4 hikey=e4\n")
    (tmp_path / "i.sfz").write_text(
        "#define $SW 24\n<control> label_cc1=Bow set_cc1=30 set_hdcc20=0.5\n"
        '<group> sw_last=$SW sw_label=Long #include "part.txt"\n'
        "<group> trigger=release <region> sample=r.wav key=90\n"
    )
    facts = inspect(tmp_path / "i.sfz")
    assert facts["keys"] == set(range(60, 65))
    assert facts["switches"] == {24: "Long"}
    assert facts["controls"] == {1: "Bow"}
    assert facts["starts"] == {1: 30, 20: 64}
    assert facts["answers"] == ALWAYS
    (tmp_path / "bow.sfz").write_text(
        "<control> default_path=sounds/ label_cc2=Air set_cc3=5\n"
        "<global> cutoff_oncc1=99 <region> locc100=64 sample=a.wav key=60\n"
    )
    assert inspect(tmp_path / "bow.sfz")["answers"] == ALWAYS | {1, 100}
    # A file whose samples are not where it says is a part of another: alone it is silent.
    assert not plays(tmp_path / "bow.sfz")
    (tmp_path / "sounds").mkdir()
    (tmp_path / "sounds" / "a.wav").touch()
    assert plays(tmp_path / "bow.sfz")


def test_an_archive_cannot_write_outside_its_library(tmp_path):
    with zipfile.ZipFile(tmp_path / "a.zip", "w") as bundle:
        bundle.writestr("../out.txt", "x")
    with pytest.raises(sounds.SoundError):
        sounds.unzip(tmp_path / "a.zip", tmp_path / "lib")
    assert not (tmp_path / "out.txt").exists()


def test_a_download_that_changed_is_refused_and_leaves_the_old_one(tmp_path, monkeypatch):
    monkeypatch.setattr(sounds, "HOME", tmp_path / "home")
    source = tmp_path / "s.sf2"
    entry = {"url": source.as_uri(), "kind": "file"}
    source.write_bytes(b"good")
    locked = sounds.fetch("s", entry, None)
    source.write_bytes(b"evil")
    with pytest.raises(sounds.SoundError, match="expected"):
        sounds.fetch("s", entry, locked)
    assert (tmp_path / "home/s/s.sf2").read_bytes() == b"good"


def test_a_library_is_packed_to_the_bit_and_keeps_its_names_its_loops_and_its_age(tmp_path):
    wave, loop = (noise(1.0).T * 2**30).astype(np.int32), b"smpl\x04\x00\x00\x00loop"
    for name, subtype in {"16.wav": "PCM_16", "24.WAV": "PCM_24", "float.wav": "FLOAT"}.items():
        soundfile.write(tmp_path / name, wave, 44100, subtype, format="WAV")
    (tmp_path / "._24.wav").write_bytes(b"not a sound")
    (tmp_path / "24.WAV").write_bytes(
        (tmp_path / "24.WAV").read_bytes() + b"odd \x01\0\0\0xx" + loop
    )
    paths = sorted(tmp_path.iterdir())
    was = {path: soundfile.read(path, dtype="int32")[0] for path in paths[1:]}
    ages, size = [p.stat().st_mtime_ns for p in paths], sum(p.stat().st_size for p in paths)
    freed = sounds.pack(tmp_path)
    assert sorted(tmp_path.iterdir()) == paths
    assert [p.stat().st_mtime_ns for p in paths] == ages
    assert size - sum(p.stat().st_size for p in paths) == freed > 0
    assert all(np.array_equal(soundfile.read(p, dtype="int32")[0], was[p]) for p in was)
    assert [soundfile.info(p).format for p in paths[1:]] == ["FLAC", "FLAC", "WAV"]
    # A player looks for the loops among the first blocks of a FLAC.
    assert (tmp_path / "24.WAV").read_bytes()[42:58] == b"\x02\x00\x00\x10riff" + loop[:8]
    assert b"riff" not in (tmp_path / "16.wav").read_bytes()[:200]
    assert sounds.pack(tmp_path) == 0


def test_what_a_flac_cannot_hold_stays_as_it_is(tmp_path):
    wave = np.ones((100, 1), np.int16)
    soundfile.write(tmp_path / "empty.wav", wave[:0], 44100)
    soundfile.write(tmp_path / "wide.wav", np.tile(wave, 9), 44100, format="WAVEX")
    soundfile.write(tmp_path / "fast.wav", wave, 1_234_567)
    soundfile.write(tmp_path / "table.wav", wave, 44100)
    with (tmp_path / "table.wav").open("ab") as file:
        file.write(b"clm \x04\0\0\x002048")
    was = {path: path.read_bytes() for path in tmp_path.iterdir()}
    assert sounds.pack(tmp_path) == 0
    assert {path: path.read_bytes() for path in tmp_path.iterdir()} == was
    # Two that differ only in how their ending is written do not trip on each other.
    for name in ("a.wav", "a.WAV"):
        soundfile.write(tmp_path / name, np.tile(wave, (99, 1)) * len(name), 44100, format="WAV")
    assert sounds.pack(tmp_path) > 0
    assert soundfile.info(tmp_path / "a.WAV").format == "FLAC"


def test_a_plugin_state_is_in_the_alphabet_of_juce():
    # Read back from a state that Surge XT wrote itself.
    assert juce64(b"sub3\x86\xc4\x00\x00").startswith("8.yUmXyXH")


def test_the_pitch_of_a_tone_is_heard_and_noise_has_none():
    assert fundamental(tone(110)[0][:24000]) == pytest.approx(110, rel=0.002)
    assert fundamental(noise()[0][:24000]) is None
    # A glockenspiel: its partials are of no scale, and one of them is all that is heard.
    bar = tone(880)[0][:24000] + 0.25 * tone(880 * 2.756)[0][:24000]
    assert fundamental(bar) == pytest.approx(880, rel=0.002)


def test_an_overtone_does_not_pass_for_a_note_out_of_tune():
    def struck(*lines):
        return sum(much * tone(hz)[0][:24000] for hz, much in lines)

    # A low bar of a vibraphone, with one that is no multiple nearly as loud, and a weak note under
    # its twelfth, as in a reed.
    bar, reed = [(196, 1), (784, 0.3), (2136, 0.9)], [(440, 0.3), (1320, 1), (2640, 0.5)]
    assert fundamental(struck(*bar), 196) == pytest.approx(196, rel=0.002)
    assert fundamental(struck(*reed), 440) == pytest.approx(440, rel=0.002)
    # What is out of tune still is, and so is what sounds an octave away.
    assert fundamental(struck((455, 1), (910, 0.5)), 440) == pytest.approx(455, rel=0.002)
    assert fundamental(struck((1760, 1)), 880) == pytest.approx(1760, rel=0.002)
    assert fundamental(struck((300, 1), (600, 0.5)), 440) == pytest.approx(300, rel=0.002)


def desk_of(channels, **more):
    return mix.Desk(channels, master=mix.Master(lufs=-14, genre="pop"), **more)


def test_the_desk_puts_each_part_at_its_level_and_the_master_at_its_loudness():
    song = Song("t", 60)
    takes = {"a": noise(level=0.3), "b": noise(level=0.001, seed=2)}
    done = mix.mixdown(song, desk_of({"a": mix.Channel(-4), "b": mix.Channel(-10)}), takes)
    apart = mix.loudness(done.stems["a"]) - mix.loudness(done.stems["b"])
    assert apart == pytest.approx(6, abs=0.1)
    assert mix.loudness(done.master) == pytest.approx(-14, abs=0.3)


def test_a_duck_lowers_the_part_only_while_the_other_plays():
    key = noise()
    key[:, 3 * RATE :] = 0
    takes = {"kick": key, "bass": noise(seed=2)}
    desk = desk_of(
        {"kick": mix.Channel(-10), "bass": mix.Channel(-10)},
        ducks={"bass": mix.Duck("kick", depth=6)},
    )
    bass = mix.mixdown(Song("t", 60), desk, takes).stems["bass"]
    assert 20 * np.log10(bass[:, : 2 * RATE].std() / bass[:, 4 * RATE :].std()) < -4


def test_two_may_push_the_same_part_down():
    kick, snare = noise(), noise(seed=3)
    kick[:, 2 * RATE :] = snare[:, : 4 * RATE] = 0
    takes = {"kick": kick, "snare": snare, "bass": noise(seed=2)}
    desk = desk_of(
        {name: mix.Channel(-10) for name in takes},
        ducks={"bass": (mix.Duck("kick", 6), mix.Duck("snare", 9))},
    )
    bass = mix.mixdown(Song("t", 60), desk, takes).stems["bass"]
    first, free, last = (bass[:, a * RATE : (a + 1) * RATE].std() for a in (0, 3, 5))
    assert 20 * np.log10(first / free) == pytest.approx(-5, abs=2)
    assert 20 * np.log10(last / free) == pytest.approx(-8, abs=2)


def test_a_bus_goes_down_with_all_that_goes_to_it_but_who_pushes():
    channels = {
        "kick": mix.Channel(bus="loop"),
        "keys": mix.Channel(bus="loop"),
        "lead": mix.Channel(),
    }
    kick = mix.Duck("kick")
    desk = desk_of(
        channels, buses={"loop": mix.Bus()}, ducks={"loop": kick, "keys": mix.Duck("lead")}
    )
    assert desk.pushed == {"keys": [kick, mix.Duck("lead")]}
    assert not desk.wrong(Song("t", 90))
    assert "no such channels: hall" in desk_of({"kick": mix.Channel()}, ducks={"hall": kick}).wrong(
        Song("t", 90)
    )


def test_digits_in_the_place_of_the_level_are_told():
    desk = desk_of({"keys": mix.Channel({"": 7})})
    assert "Channel(heard={'': 7})" in desk.wrong(Song("t", 90))


def test_a_pan_keeps_what_was_on_the_far_side():
    audio = np.stack([np.ones(10), np.zeros(10)])
    assert mix._panned(audio, 1.0)[1].min() > 0.5


@pytest.fixture
def heard(tmp_path):
    def listen(audio, **asked):
        path = tmp_path / "x.wav"
        soundfile.write(path, audio.T, RATE, subtype="FLOAT")
        return {f.check: f.level for f in ear.measure(path, **asked)}

    return listen


def test_a_snare_under_a_wall_is_told_with_no_piece_beside_it(heard):
    claps, wall = noise(level=0.3), noise(level=0.05, seed=2)
    claps[:, np.arange(claps.shape[1]) % (RATE // 2) > RATE // 20] = 0
    assert heard(claps + wall, struck=True)["strokes"] == "ok"
    assert heard(claps + 8 * wall, struck=True)["strokes"] == "warn"
    assert "strokes" not in heard(claps + wall)


def band(parts, stays):
    """Sixteen bars at 120, where all play up to the one before the last or leave one by one."""
    song = Song("t", 120)
    song.form(("all", 16))
    for i in range(parts):
        track = song.track(f"part {i}", None)
        for bar in range(16 if i < 2 else 15 if stays else 15 - 2 * i):
            track.note(4 * bar, 60, 1, 90)
    return song


def ended(fall):
    """Half a minute, and a fall of so many dB in a second."""
    t = np.arange(40 * RATE) / RATE
    return noise(40) * 10 ** (-fall * np.maximum(0, t - 30) / 20)


def test_an_end_that_comes_too_soon_is_told(heard):
    assert heard(ended(60))["ending"] == "warn"
    assert heard(ended(9))["ending"] == "ok"
    # A jingle may stop as it likes.
    assert heard(ended(60)[:, 24 * RATE :])["ending"] == "ok"


def test_a_band_that_plays_on_to_the_last_bar_says_no_goodbye():
    (said,) = ear.goodbye(ended(9), band(6, stays=True))
    assert said.level == "warn"
    assert "6 parts, of 6 at most, play on to bar 15, and all is gone 3.0 s" in said.said
    assert not ear.goodbye(ended(9), band(6, stays=False))
    # What rings for long says it by itself, and so does each one of four.
    assert not ear.goodbye(ended(3), band(6, stays=True))
    assert not ear.goodbye(ended(9), band(4, stays=True))


def test_what_leans_to_a_side_says_who():
    left, middle = np.stack([tone(300)[0], tone(300)[0] / 3]), tone(500, level=0.1)
    said = ear._leaning(6.0, {"harp": left, "bass": middle, "nobody": 0 * middle})
    assert said == ": harp by 9.5 dB. A `pan` with more in it turns them, and 1 is all to the right"
    assert not ear._leaning(-6.0, {"harp": left})


def test_the_ear_catches_what_is_wrong(heard):
    fine = noise() * np.linspace(1, 0, 6 * RATE) ** 2
    assert heard(fine)["ending"] == "ok"
    assert heard(noise())["ending"] == "fail"
    assert heard(tone(200, level=1.3))["true peak"] == "fail"
    assert heard(fine, lufs=-5)["loudness"] == "fail"
    assert heard(np.stack([fine[0], -fine[0]]))["phase"] == "warn"
    assert heard(np.stack([tone(60)[0], -tone(60)[0]]))["bass"] == "warn"
    assert heard(np.stack([fine[0], fine[0] / 1.5]))["centre"] == "warn"
    assert heard(np.stack([fine[0], fine[0] / 1.1]))["centre"] == "ok"
    cut = tone(200, level=0.5)
    cut[:, 2 * RATE + 60 :] *= -1
    assert heard(cut)["clicks"] == "warn"  # nobody says who played it
    assert heard(tone(200, level=0.5))["clicks"] == "ok"
    kick = tone(200, level=0.5)
    kick[:, : 2 * RATE + 60] *= 0.02  # driven, it is there at once, and that is how it strikes
    assert heard(kick)["clicks"] == "ok"
    gap = tone(200, level=0.5)
    gap[:, 2 * RATE + 60 : 2 * RATE + 90] = 0
    assert heard(gap)["clicks"] == "warn"  # nobody says who played it


def test_the_dust_of_a_record_is_no_fault(tmp_path):
    cut = tone(200, level=0.5)
    cut[:, 2 * RATE + 60 :] *= -1
    clean = tone(200, level=0.5)
    soundfile.write(tmp_path / "x.wav", cut.T, RATE, subtype="FLOAT")

    def said(take, pops):
        some = {"loop": take}
        told = ear.measure(tmp_path / "x.wav", takes=some, stems={"loop": cut}, pops=pops)
        return next(f for f in told if f.check == "clicks")

    assert said(clean, False).level == "fail"
    assert said(clean, True).level == "warn"
    assert "the pops of `vinyl`" in said(clean, True).said
    assert said(cut, True).level == "fail"  # the loop itself was cut: that is no dust
    song = Song("t", 90)
    song.track("loop", Sfz("loop")).note(0, "C4", 1)
    assert Desk({"loop": Channel(fx=[fx.vinyl()])}).dusty
    assert Desk({"loop": Channel(bus="b")}, buses={"b": Bus([fx.vinyl()])}).dusty
    assert not Desk({"loop": Channel(fx=[fx.sampler()])}).dusty


def test_a_master_that_people_approve_is_no_fault_beside_a_louder_one(tmp_path):
    def said(mine, theirs):
        wave = tone(1000)
        wave *= 10 ** ((mine - loudness(wave)) / 20)
        soundfile.write(tmp_path / f"{-mine}.wav", wave.T, RATE, subtype="FLOAT")
        to = aim.of_file(tmp_path / f"{-mine}.wav")
        to = replace(to, levels=to.levels | {"lufs": theirs})
        told = ear.measure(tmp_path / f"{-mine}.wav", to)
        return next(f for f in told if f.check == "loudness")

    assert said(-14.0, -10.0).level == "ok"
    assert said(-14.0, -10.0).said.endswith("those that people approved -16 to -13")
    assert said(-18.0, -10.0).level == "warn"
    assert said(-14.0, -18.0).level == "warn"
    assert said(-14.0, -15.0).level == "ok"


def test_the_ear_says_who_whistles(tmp_path):
    t = np.arange(8 * RATE) / RATE
    low, high = (np.tile(0.2 * np.sin(2 * np.pi * hz * t), (2, 1)) for hz in (300, 3900))
    high = high * ((t > 5) & (t < 6))
    soundfile.write(tmp_path / "x.wav", (low + high).T, RATE, subtype="FLOAT")
    told = ear.measure(tmp_path / "x.wav", stems={"bass": low, "harmonica": high})
    found = next(f for f in told if f.check == "shrill")
    assert found.level == "warn"
    assert re.search(r"at 0:05\.\d+ and 39\d\d Hz \(harmonica\)", found.said)


def test_the_ear_says_when_each_click_happens(tmp_path):
    cut = tone(200, level=0.5)
    for second in (2, 3):
        cut[:, second * RATE + 60 :] *= -1
    soundfile.write(tmp_path / "x.wav", cut.T, RATE, subtype="FLOAT")
    said = next(f.said for f in ear.measure(tmp_path / "x.wav") if f.check == "clicks")
    assert said.startswith("2 jumps in the wave, at 0:02.001, 0:03.001. Something struck")


def test_a_click_has_a_name_and_an_attack_is_none():
    """A clap in the middle of a loud band jumps as a cut sample does, and that is how it begins."""
    cut, clap = tone(200, level=0.5), np.zeros((2, 6 * RATE), np.float32)
    cut[:, 2 * RATE + 60 :] *= -1
    ring = np.arange(RATE // 2) / RATE
    clap[:, 3 * RATE : 3 * RATE + len(ring)] = 0.5 * np.cos(1800 * ring) * np.exp(-20 * ring)
    takes = {"pad": cut, "claps": clap}
    at, said = zip(*ear._blamed([2 + 60 / RATE, 3.0, 4.0], takes, {}), strict=True)
    assert at == (2 + 60 / RATE, 4.0)
    nobody = " (in no part as it was played: the effects of {} made it)"
    assert said == (" (pad)", nobody.format("a bus or the master"))
    assert ear._blamed([4.0], {}, {}) == [(4.0, "")]
    broken = np.roll(tone(300, level=0.5), 40, 1)
    broken[:, 3 * RATE + RATE // 2 :] *= -1
    stems = {"pad": cut, "bells": broken}
    assert ear._blamed([3.5], takes, stems) == [(3.5, nobody.format("bells"))]


def test_a_note_that_rubs_from_the_bar_before_says_so():
    song = Song("t", 60)
    song.track("guitar", engine.Sfz("g")).note(3, "Bb4", 4)
    song.track("keys", engine.Sfz("k")).note(4, "A4", 4)
    song.end = 8
    said = {f.check: f.said for f in ear.score_findings(song)}
    assert "bar 2 guitar Bb4 held from bar 1 / keys A4" in said["clashes"]
    assert "bar 2 guitar Bb4 held from bar 1 / keys A4, 3.0 s" in said["rubs"]


def test_a_piece_that_begins_with_a_blow_has_no_click(heard):
    blow = np.zeros((2, 6 * RATE), np.float32)
    ring = np.arange(RATE) / RATE
    blow[:, :RATE] = np.cos(1500 * ring + 0.6) * np.exp(-9 * ring) * 0.8
    assert heard(blow)["clicks"] == "ok"


@pytest.mark.parametrize(
    ("title", "name"),
    [
        ("Gran Plató", "gran-plato"),
        ("Señor Pingüino, 2", "senor-pinguino--2"),
        ("A Piece", "a-piece"),
        ("Ночь", "ночь"),
        ("がくや", "がくや"),
        ("?", "piece"),
    ],
)
def test_a_file_has_a_name_that_any_server_takes(title, name):
    assert files.named(title) == name


def test_the_ear_reads_any_rate_and_format_alike(tmp_path):
    """A file at 44.1 kHz used to be measured as if it were at 48: all of it a tone too high."""
    for name, rate in (("a.wav", RATE), ("b.wav", 44_100), ("mono.flac", 22_050)):
        t = np.arange(3 * rate) / rate
        soundfile.write(tmp_path / name, 0.2 * np.sin(2 * np.pi * 440 * t), rate)
    subprocess.run(
        ["ffmpeg", "-v", "error", "-i", tmp_path / "a.wav", tmp_path / "c.m4a"], check=True
    )
    for name in ("a.wav", "b.wav", "mono.flac", "c.m4a"):
        audio = files.load(tmp_path / name)
        assert audio.shape[1] / RATE == pytest.approx(3, abs=0.05), name
        assert fundamental(audio[0, RATE : 2 * RATE]) == pytest.approx(440, rel=0.001), name


def test_an_octave_is_corrected_only_when_the_keys_agree():
    assert octave_off([-1201.0, -1196.0, -1205.0, 3.0]) == 12
    assert octave_off([2.0, -4.0, 8.0, 13.0]) == 0
    assert octave_off([1194.0, 1.0, 0.0, 3.0]) == 0
    assert octave_off([2390.0, 2100.0, None, 1700.0]) == 0


def test_what_an_audition_learns_does_not_depend_on_who_asked_first(tmp_path, monkeypatch):
    """Learnt from a transposed part, the octave used to be undone for every other part."""
    monkeypatch.setattr(engine, "ROOT", tmp_path)
    monkeypatch.setattr(engine, "SOUNDS", tmp_path)
    monkeypatch.setattr(engine, "CATALOGUE", tmp_path / "catalogue.json")
    (tmp_path / "flute.sfz").touch()
    asked = []

    def learn(instrument):
        asked.append(instrument)
        return {
            "octave": 12 - instrument.transpose,
            "attack": 0,
            "still": [],
            "hand": [],
            "even": [],
            "late": [],
            "tune": [],
        }

    monkeypatch.setattr(audition, "learn", learn)
    flute = engine.Sfz("flute.sfz")
    for kind in (replace(flute, transpose=12), flute, replace(flute, transpose=-12)):
        assert engine.facts(kind)["octave"] == 12
    assert engine.facts(replace(flute, tuned=False))["octave"] == 0
    assert len(asked) == 1
    engine.facts(replace(flute, switch=24))
    assert len(asked) == 2


def test_the_library_comes_with_what_is_known_of_it(monkeypatch, tmp_path):
    monkeypatch.setattr(engine, "ROOT", tmp_path)
    monkeypatch.setattr(engine, "SOUNDS", tmp_path)
    monkeypatch.setattr(engine, "LEARNT", tmp_path / "facts.json.xz")
    monkeypatch.setattr(engine, "CATALOGUE", tmp_path / "catalogue.json")
    path = tmp_path / "flute.sfz"
    path.write_text("<region> sample=*sine key=60")
    known = {
        "octave": 12,
        "still": [],
        "hand": [],
        "even": [],
        "late": [],
        "tune": [],
        "attack": 5,
        "cents": [],
    }
    said = {"flute.sfz": {"file": engine.signed(path), **known}}
    engine.LEARNT.write_bytes(lzma.compress(json.dumps(said).encode()))
    engine.learnt.cache_clear()
    monkeypatch.setattr(audition, "learn", lambda _: known | {"attack": 9})
    assert engine.facts(engine.Sfz("flute.sfz"))["attack"] == 5
    assert not engine.CATALOGUE.exists()
    path.write_text("<region> sample=*saw key=60")  # another file of the same name
    assert engine.facts(engine.Sfz("flute.sfz"))["attack"] == 9
    engine.learnt.cache_clear()


def test_what_is_held_is_told_from_what_dies_away(monkeypatch):
    t = np.arange(12 * RATE) / RATE
    wave = np.sin(2 * np.pi * 300 * t) * (t < 10)
    horn = wave * np.clip((5 - t) / 0.3, 0, 1)
    played = np.concatenate([horn, wave * np.exp(-t), wave])
    monkeypatch.setattr(audition, "render", lambda *_, **__: {"solo": np.stack([played, played])})
    found = audition.holds(engine.Sfz("any"), [40, 50, 60])
    assert found["still"] == [True, False, True]
    assert found["lasts"] == pytest.approx([5, 3.4, 10], abs=0.2)
    # A string that is gone in less than two seconds is no short note of a horn.
    string = wave * np.clip(t / 0.05, 0, 1) * 10 ** (-(18 * np.minimum(t, 1.7)) / 20)
    string *= np.clip((2 - t) / 0.3, 0, 1)
    short = wave * np.clip(t / 0.3, 0, 1) * np.clip((2 - t) / 0.3, 0, 1)
    played = np.concatenate([string, short])
    monkeypatch.setattr(audition, "render", lambda *_, **__: {"solo": np.stack([played, played])})
    assert audition.holds(engine.Sfz("any"), [40, 50])["still"] == [False, True]


def test_a_drum_is_not_out_of_tune_and_a_flute_is(monkeypatch):
    known = {"attack": 1, "octave": 0, "keys": [40, 50, 60, 70]}
    known |= {"loud": [(-30, -20, -10)] * 4, "hand": [(40, -9.0), (80, -4.0), (115, 0.0)]}
    known |= {"lasts": [10.0, 5.0, 2.0, 10.0], "still": [False, True, False, False]}
    known |= {"even": [(0, 101, 0, 49, [0.0, 2.0]), (101, 128, 0, 49, [0.0, -3.0])]}
    known |= {"late": [(0, 128, 0, 40, [-10, 0, 85])]}
    known |= {"tune": [(0, 128, 0, 49, [0, 0])]}
    for cents, said, unsaid in (
        ([-53, 761, -1189, -1840], "a pitch of its own", "OUT OF TUNE"),
        (
            [2, 41, -1, 1200],
            "+41 cents       (-37.0, -22.0, -13.0)  recorded for 5.0 s  <-- OUT OF TUNE",
            "names",
        ),
    ):
        monkeypatch.setattr(audition, "facts", lambda _, cents=cents: known | {"cents": cents})
        told = audition.report(SimpleNamespace(path=Path("any.sfz")))
        assert said in told
        assert "Recorded at uneven strengths" in told
        assert "Keys recorded up to 3 dB off" in told
        assert "speak 95 ms later" in told
        assert unsaid not in told


def test_an_audition_says_who_the_ear_takes_it_for(monkeypatch):
    asked = []

    def render(song, **_):
        asked.extend(note.pitch for note in song.tracks["solo"].notes)
        return {"solo": np.ones((2, RATE), np.float32)}

    known = {"attack": 1, "octave": 0, "keys": [40, 60, 80], "loud": [(-30, -20, -10)] * 3}
    known |= {
        "cents": [0, 0, 0],
        "lasts": [5.0] * 3,
        "still": [False] * 3,
        "hand": [],
        "even": [],
        "late": [],
        "tune": [],
    }
    monkeypatch.setattr(audition, "facts", lambda _: known)
    monkeypatch.setattr(audition, "render", render)
    monkeypatch.setattr(audition.cast, "ready", lambda: True)
    monkeypatch.setattr(audition.cast, "heard", lambda audio: audio)
    chances = {"flute": 0.25, "sax": 0.9, "organ": 0.1}
    monkeypatch.setattr(audition.cast, "players", lambda _: chances)
    sax = SimpleNamespace(path=Path("any.sfz"))
    assert "The ear takes it for: sax 90%, flute 25%" in audition.report(sax)
    assert set(asked) <= set(range(40, 81))  # it plays where the instrument does
    chances = dict.fromkeys(chances, 0.1)
    assert "nobody that it can name" in audition.report(sax)
    assert "ear" not in audition.report(SimpleNamespace(path=Path("kit.sfz"), tuned=False))


def test_a_shaker_with_two_keys_is_heard_on_them(monkeypatch):
    asked = []

    def render(song, **_):
        asked.extend(note.pitch for note in song.tracks["solo"].notes)
        return {"solo": np.ones((2, RATE), np.float32)}

    monkeypatch.setattr(audition, "sounding", lambda *_: {20, 60, 61})
    monkeypatch.setattr(audition, "render", render)
    monkeypatch.setattr(audition.cast, "heard", lambda audio: audio)
    monkeypatch.setattr(audition.cast, "players", lambda _: {"shaker": 1.0})
    shaker = engine.Sfz("any")
    monkeypatch.setattr(engine.Sfz, "path", Path("any.sfz"))
    assert audition.taken_for(shaker, [60, 61]) == {"shaker": 1.0}
    assert set(asked) == {60, 61}


def test_there_is_room_for_an_echo_until_the_form_ends(tmp_path, monkeypatch):
    monkeypatch.setattr(engine, "CACHE", tmp_path)
    song, take = Song("t", 60), tmp_path / "take.wav"
    song.track("a", engine.Sfz("any")).note(0, 60, 1)
    soundfile.write(take, np.zeros((3 * RATE, 2)), RATE)
    jobs = {"a": (engine.Sfz("any"), tmp_path, b"", 7.0, take)}
    assert engine.render(song, say=lambda _: None, jobs=jobs).size == 7 * RATE
    song.end = 20
    assert engine.render(song, say=lambda _: None, jobs=jobs).size == 26 * RATE


def test_a_piece_without_a_pitch_clashes_with_nobody():
    song = Song("t", 60)
    song.track("horns", engine.Sfz("h")).note(0, "A4", 4)
    for tuned, level in ((True, "warn"), (False, "ok")):
        song.tracks.pop("boom", None)
        song.track("boom", engine.Sfz("b", tuned=tuned)).note(0, "Bb4", 4)
        song.end = 4
        (found,) = [f for f in ear.score_findings(song) if f.check == "clashes"]
        assert found.level == level


def test_a_drum_of_a_synth_has_no_pitch_unless_it_plays_a_tune(tmp_path, monkeypatch):
    for name in ("Drums/Kick", "Basses/Sub", "Synths/Noise Make"):
        (tmp_path / name).parent.mkdir()
        (tmp_path / f"{name}.fxp").touch()
    monkeypatch.setattr(engine, "PATCHES", tmp_path)

    def asks(kind, line):
        track = Song("t", 60).track("low", kind)
        track.line(0, line)
        return engine.pitched(track)

    assert not asks(engine.Surge("Kick"), "C2:1 C2:1")
    assert asks(engine.Surge("Kick"), "C2:1 Eb2:1")  # somebody tuned it
    assert not asks(engine.Surge("Kick", tuned=False), "C2:1 Eb2:1")
    assert asks(engine.Surge("Sub"), "C2:1 C2:1")
    assert not asks(engine.Surge("Noise Make"), "C7:4")
    assert asks(engine.Surge("one that is not here"), "C2:1 C2:1")


def test_a_bar_that_was_counted_wrong_is_told():
    song = Song("t", 93)
    song.end = 8
    song.track("bass", "bass").line(0, "G1:.75 -:.75 G1:.5 -:1 C2:1.5 | Db2:4")
    song.track("lead", "lead").line(3.5, "E4:.5 | G4:4 | A4:2 -:1")
    said = [f.said for f in ear.score_findings(song) if f.check == "bars"]
    assert said == ["bass draws a `|` in bar 2 after 0.5 of its 4 beats: count what is before it"]


def test_two_parts_that_rub_after_the_first_beat_are_told():
    def rubs(guitar, harp, after="C4 E4"):
        song = Song("t", 100)
        for name in ("guitar", "harp"):
            song.track(name, engine.Sfz(name))
        for note in guitar:
            song.tracks["guitar"].note(*note)
        for note in harp:
            song.tracks["harp"].note(*note)
        song.tracks["guitar"].note(4, after.split(), 4)
        song.end = 8
        return [f.said for f in ear.score_findings(song) if f.check == "rubs"]

    held = [(0, "G4", 4)]
    (said,) = rubs(held, [(0.5, "F#4", 2)])
    assert "bar 1 guitar G4 / harp F#4, 1.2 s" in said
    assert not rubs(held, [(0.5, "F#4", 1)])  # it passes
    assert not rubs(held, [(0.5, "F#5", 2)])  # a seventh is no semitone
    assert not rubs([*held, (0, "F#4", 4)], [(0.5, "F#4", 2)])  # the colour of the chord
    assert not rubs(held, [(2, "F#4", 1.9)], after="D4 F#4")  # early for the next one
    assert rubs(held, [(2, "F#4", 1.9)], after="D4 F#4 G4")  # and the next one has both


def test_a_loud_master_is_reached_under_a_kick_with_high_peaks():
    audio = noise(level=0.03)
    for start in range(0, audio.shape[1], RATE // 2):
        audio[:, start : start + 200] += 0.9
    done = mix.master(audio, mix.Master(lufs=-10, genre="electronic"), Song("t", 60))
    assert mix.loudness(done) == pytest.approx(-10, abs=0.5)
    assert np.abs(done).max() <= 10 ** (-1 / 20)


def test_the_silence_after_the_last_note_is_cut():
    song = Song("t", 60)
    song.end = 2
    takes = {"a": np.concatenate([tone(300, 2), np.zeros((2, 6 * RATE))], axis=1)}
    out = mix.mixdown(song, mix.Desk({"a": mix.Channel(0)}, master=mix.Master(-20)), takes)
    assert out.master.shape[1] / RATE == pytest.approx(2.4, abs=0.1)
    assert out.stems["a"].shape == out.master.shape


class Synth:
    """What a plugin is seen to do: it wakes with the settings of its patch, and forgets others."""

    def __init__(self):
        self.done = []
        self.raw_state = b""

    def __call__(self, events, duration, sample_rate, buffer_size=8192, reset=True):
        self.done.append(("plays" if events else "waits", dict(self.heard)))
        return np.zeros((2, round(duration * sample_rate)), np.float32)

    def __setattr__(self, name, value):
        super().__setattr__(name, value)
        if name == "raw_state":
            self.heard = {}


@pytest.mark.parametrize("asked", [[], [["a_volume", 0.3]]])
def test_what_is_set_goes_on_top_of_the_patch_once_it_is_there(asked, tmp_path, monkeypatch):
    def turn(plugin, wanted):
        assert plugin.done, "the patch would land on it"
        plugin.heard.update(wanted)

    monkeypatch.setattr(surge, "turn", turn)
    (tmp_path / "a.fxp").write_bytes(bytes(60) + b"sub3")
    song = Song("t", 60)
    song.track("lead", None).note(0, "C4", 1)
    job = {"patch": tmp_path / "a.fxp", "set": asked, "midi": song.midi(song.tracks["lead"]).hex()}
    synth = Synth()
    surge.play(synth, job | {"out": tmp_path / "a.wav", "length": 1.0}, RATE)
    assert [did for did, _ in synth.done] == ["waits"] * (2 if asked else 1) + ["plays"]
    assert synth.done[-1][1] == dict(asked)


def test_a_wrong_parameter_is_told_the_right_one():
    known = ["a_filter_1_cutoff", "b_filter_1_cutoff", "a_pitch", "a_amp_eg_attack", "m1", ""]
    assert surge.near("filter_cutoff", known).startswith("Near it: a_filter_1_cutoff, ")
    assert surge.near("attack", known).startswith("Near it: a_amp_eg_attack, ")
    assert "b_" not in surge.near("nothing", known)


def test_a_glide_is_set_in_both_halves_and_nothing_is_set_without_it():
    assert engine.Surge("x").settings == ()
    slides = dict(engine.Surge("x", glide=125, set=(("m1", 0.5),)).settings)
    assert slides == {
        **{"a_play_mode": 0.8, "a_portamento": 0.5, "b_play_mode": 0.8, "b_portamento": 0.5},
        "m1": 0.5,
    }


def test_a_pedal_is_changed_at_each_beat_and_let_go_at_the_last():
    piano = Song("t", 60).track("piano", None).pedal(0, 4, 8)
    assert piano.controls == [
        (0, 64, 0), (0.15, 64, 127), (4, 64, 0), (4.15, 64, 127), (8, 64, 0)
    ]  # fmt: skip
    for wrong in ((0,), (4, 0), (0, 0)):
        with pytest.raises(ValueError, match="a pedal takes the beat"):
            piano.pedal(*wrong)


def test_a_bar_that_is_nearly_lost_is_said() -> None:
    song = Song("some", 120, sections=[("one", 0), ("two", 16)])
    song.end = 32
    notes = song.track("notes", None)
    for beat in (*range(24), *range(28, 32)):  # in the seventh bar there is a rest
        notes.note(beat, "A4", 1, 80)
    t = np.arange(16 * RATE) / RATE
    wave = np.repeat(np.sin(2 * np.pi * 440 * t)[None] / 4, 2, 0).astype(np.float32)
    assert not ear.faint(wave, song)
    wave[:, 4 * RATE : 6 * RATE] *= 0.1  # the third bar
    wave[:, 12 * RATE : 14 * RATE] *= 0.001  # and the one of the rest
    (said,) = ear.faint(wave, song)
    assert said.level == "warn"
    assert said.said.startswith("one, bars 3: 20 LU under the rest of it.")


def test_three_thirds_of_a_beat_are_one():
    track = Song("t", 120).track("a", engine.Sfz("salamander")).line(40, "C4:1/3 " * 9 + "D4:1")
    assert track.notes[-1].start == 43


def test_a_door_that_is_knocked_three_times_says_so():
    t = np.arange(round(2 * RATE)) / RATE
    knock = np.random.default_rng(0).normal(size=len(t)) * np.exp(-t * 40)
    three = sum(np.roll(knock, round(at * RATE)) * (t >= at) for at in (0.05, 0.4, 0.75))
    assert audition.strokes(np.stack([three, three])) == pytest.approx([50, 400, 750], abs=10)
    swell = np.sin(2 * np.pi * 90 * t) * np.interp(t, (0, 0.1, 0.6), (0.05, 1, 0))
    (one,) = audition.strokes(np.stack([swell, swell]))
    assert one == pytest.approx(100, abs=10)
