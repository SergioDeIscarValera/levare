from dataclasses import replace

import numpy as np
import pytest
from scipy import signal

from levare import balance, engine, session
from levare.engine import RATE, Sfz
from levare.loudness import loudness
from levare.mix import Channel, Desk, Duck, Master, mixdown
from levare.score import Song

type Table = np.ndarray


def hiss(low: float, high: float, seconds: float = 16, seed: int = 0) -> Table:
    """Noise between two pitches: a part that lives there."""
    noise = np.random.default_rng(seed).normal(size=(2, round(seconds * RATE)))
    cut = signal.butter(4, (low, high), "band", fs=RATE, output="sos")
    return np.asarray(0.1 * signal.sosfilt(cut, noise), np.float32)


@pytest.fixture(scope="module")
def band() -> dict[str, Table]:
    """Two that share a register, one under them, and one that rests in the first section."""
    late = hiss(2000, 5000, seed=3)
    late[:, : 8 * RATE] = 0
    return {
        "lead": hiss(500, 1500, seed=1),
        "pad": hiss(300, 2000, seed=2),
        "bass": hiss(50, 150, seed=4),
        "hats": late,
    }


@pytest.fixture
def song() -> Song:
    out = Song("t", 60)
    out.sections, out.end = [("verse", 0), ("chorus", 8)], 16
    return out


@pytest.fixture(autouse=True)
def shelf(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(engine, "CACHE", tmp_path)


@pytest.fixture(scope="module")
def stirs(band: dict[str, Table]) -> dict[str, Table]:
    return {name: balance.excites(audio) for name, audio in band.items()}


def test_a_share_is_among_the_others(stirs: dict[str, Table]) -> None:
    parts = np.stack(list(stirs.values()))
    own, through = balance.shares(parts)
    assert ((own > 0) & (own < 1) & (through > 0) & (through < 1)).all()
    assert balance.shares(parts, np.full(4, 7.0))[0] == pytest.approx(own, rel=1e-3)
    more, _ = balance.shares(parts, np.array([4.0, 1, 1, 1]))
    assert more[0] > own[0]
    assert (more[1:] < own[1:]).all()
    assert balance.shares(parts[:1])[0] == pytest.approx(1, abs=0.05)


def test_a_whisper_between_two_strokes_is_not_in_front() -> None:
    """Each instant by itself, it was: there was nobody else in it."""
    drum = 10 * hiss(60, 8000, 8, seed=5)
    drum *= (np.arange(drum.shape[1]) % RATE < RATE // 8).astype(np.float32)
    whisper = 0.03 * hiss(1000, 4000, 8, seed=6) * (drum == 0)
    parts = np.stack([balance.excites(drum), balance.excites(whisper)])
    in_front, behind = balance.digits(balance.shares(parts)[0])
    assert in_front > 9
    assert behind < 4


def test_what_stays_in_the_ear_comes_fast_and_leaves_slowly() -> None:
    loud = np.array([1.0] + [10.0] * 20 + [1.0] * 40)
    left = balance.stays(loud)
    assert (left >= loud).all()
    assert left[1] == 10
    assert left[22] > 9
    assert 1 < left[-1] < 3
    assert balance.stays(7 * loud) == pytest.approx(7 * left)


def test_finds_faders_that_somebody_moved(stirs: dict[str, Table]) -> None:
    parts = np.stack(list(stirs.values()))
    wishes = balance.digits(balance.shares(parts)[0])
    moved = np.array([9.0, -7, 4, -6])
    level, over = balance.solved(parts * 10 ** (moved / 10)[:, None, None], wishes)
    assert level == pytest.approx(-moved, abs=0.4)
    assert over == pytest.approx(0, abs=0.1)


def test_wishes_that_are_too_much_fall_short_together(stirs: dict[str, Table]) -> None:
    parts = np.stack(list(stirs.values()))
    level, over = balance.solved(parts, np.full(4, 9.0))
    assert over < -1
    got = balance.digits(balance.shares(parts, 10 ** (level / 10))[0])
    assert got == pytest.approx(np.full(4, 9 + over), abs=0.1)


def test_a_fader_moves_a_little_by_itself_and_much_when_asked(
    song: Song, stirs: dict[str, Table]
) -> None:
    plain = balance.balanced(song, stirs, {"lead": 8, "pad": 4, "bass": 6, "hats": 4})
    assert np.abs(list(plain.rides.values())).max() <= balance.RIDES
    assert plain.rides["hats"][0] == 0
    assert plain.levels["lead"] > plain.levels["pad"]
    asked = balance.balanced(
        song, stirs, {"lead": 8, "pad": {"": 3, "chorus": 8}, "bass": 6, "hats": 4}
    )
    assert asked.rides["pad"][1] - asked.rides["pad"][0] > 5


def test_a_fader_is_for_where_a_part_is_played_out(song: Song, stirs: dict[str, Table]) -> None:
    """The toms of a loud fill came out two digits over what was asked, for the four soft strokes
    that they had in another section."""
    wishes = {"lead": 8, "pad": 5, "bass": 6, "hats": 4}
    loud = dict(stirs, hats=stirs["pad"][::-1].copy())
    half = loud["hats"].shape[1] // 2
    even = balance.balanced(song, loud, wishes).levels["hats"]
    loud["hats"][:, half:] /= 100  # 20 dB softer in the chorus
    level = balance.balanced(song, loud, wishes).levels["hats"]
    assert even < level < even + 7
    parts = np.stack([loud[name] for name in wishes])
    assert balance.strength(parts, balance.looks(song, 2 * half))[3] == pytest.approx(
        [1, 0.25], abs=0.05
    )


def test_the_desk_gives_each_part_its_digit(song: Song, band: dict[str, Table]) -> None:
    wishes = {"lead": 9, "pad": 5, "bass": 7, "hats": 4}
    desk = Desk({name: Channel(heard=w) for name, w in wishes.items()}, master=Master(lufs=-16))
    # What comes out of the instruments does not matter.
    loud = {name: audio * (0.1 + 3 * i) for i, (name, audio) in enumerate(band.items())}
    made = mixdown(song, desk, loud)
    assert made.balance
    rows = balance.heard(song, {n: balance.excites(a) for n, a in made.stems.items()})
    assert rows["hats"][0] == -1
    assert [rows[name][1] for name in ("lead", "bass", "pad", "hats")] == sorted(
        (rows[name][1] for name in wishes), reverse=True
    )
    gaps = [rows[name][1] - wish for name, wish in wishes.items()]
    assert max(gaps) - min(gaps) <= 1
    told = balance.told(song, {n: balance.excites(a) for n, a in made.stems.items()}, made.balance)
    assert told.splitlines()[0].split() == ["heard", "verse", "chorus"]
    assert told.splitlines()[1].startswith("lead")
    assert not list(engine.CACHE.iterdir())


def test_what_is_written_and_no_digit_reaches_is_told(song: Song, stirs: dict[str, Table]) -> None:
    name = "lead"
    part = song.track(name, None).note(8, 60, 8)
    assert balance.told(song, stirs).splitlines()[-1][:2] != ". "
    begin, end = song.spans()[0]
    first = slice(*(round(at * RATE * 2 / balance.SIZE) for at in (begin, end)))
    whisper = stirs[name].copy()
    whisper[:, first] *= 1e-9
    part.note(0, 60, song.beat(end), 5)
    told = balance.told(song, stirs | {name: whisper}).splitlines()
    assert next(row for row in told if row.startswith(name)).split()[1] == "."
    assert told[-1].startswith(". : written there")


def test_a_part_that_plays_little_is_not_told_as_silent(
    song: Song, stirs: dict[str, Table]
) -> None:
    said = "- : silent there, or it plays too little for a digit"
    assert said not in balance.told(song, stirs)
    song.track("hats", None).note(0, 60, 0.1)  # one stroke of a verse
    assert said in balance.told(song, stirs).splitlines()


def test_a_bus_has_a_row_as_one_part(song: Song, stirs: dict[str, Table]) -> None:
    lone, *rest = stirs
    before = balance.heard(song, stirs)
    rows = balance.told(song, stirs, None, {"few": rest, "one": [lone]}).splitlines()
    assert len(rows) == len(stirs) + 2  # who is alone in its bus has said it all
    assert rows[-1].startswith(f"few, all {len(rest)}")
    few = balance.together(song, stirs, {"few": rest})[f"few, all {len(rest)}"]
    each = zip(*(before[name] for name in rest), strict=True)
    assert all(whole >= max(some) for whole, some in zip(few, each, strict=True))


def test_who_holds_through_the_holes_of_the_rest_is_named() -> None:
    looks = np.arange(400)
    drums = np.where(looks % 12 < 3, 1.0, 1e-5)  # half a second from one stroke to the next
    held = np.full(400, 0.05)
    said = balance.filled({"drums": drums, "organ": held}, (), 13)
    assert balance.filled({"drums": drums, "organ": held}, ["organ"], 13) == ""
    assert "full of organ" in said
    assert "dB more" in said
    assert balance.filled({"drums": drums, "bass": 0.05 * drums}, (), 50) == ""
    assert "the master take" in balance.filled({"drums": drums, "bass": 0.05 * drums}, (), 9)


def test_says_what_is_wrong(song: Song, stirs: dict[str, Table]) -> None:
    asked = balance.balanced(song, stirs, dict.fromkeys(stirs, 9))
    said = " ".join(balance.complaints(song, stirs, asked))
    assert "in chorus all are" in said
    assert f"room for two, and 7 or more is asked for by {', '.join(stirs)}: who doubles" in said
    quiet = stirs | {"pad": stirs["pad"] * 1e-4}
    assert balance.complaints(song, quiet) == ["nobody hears pad: 0 at most"]


def test_a_crowd_in_many_sections_is_said_once() -> None:
    front = [["kick", "snare", "lead"], ["kick", "snare"], ["lead", "kick", "snare"]]
    how = balance.Balance({}, {}, [-2.0, 0.0, -3.0], front)
    (said,) = balance._crowds(["riff", "verse", "solo"], how)
    assert "in riff, solo all are 2 to 3 digits under their wish" in said
    assert "kick (2 of them), snare (2 of them), lead (2 of them)" in said


def test_no_fader_goes_over_the_ceiling(song: Song, stirs: dict[str, Table]) -> None:
    """What hardly sounds asked once for 80 LU, and the others went down for it."""
    faint = stirs | {"pad": stirs["pad"] * 1e-7}
    how = balance.balanced(song, faint, {"lead": 7, "pad": 6, "bass": 6, "hats": 4})
    assert max(how.levels.values()) <= balance.MOST + 1e-6
    said = " ".join(balance.complaints(song, faint, how))
    assert "pad does not get to its digit with a fader at +6 LU" in said


def test_a_ride_goes_on_top_of_the_balance(song: Song, band: dict[str, Table]) -> None:
    channels = {name: Channel(heard=6) for name in band}
    still = mixdown(song, Desk(channels), band).stems["pad"]
    channels["pad"] = replace(channels["pad"], ride=[(0, 0), (8, 0), (8.01, 6), (16, 6)])
    moved = mixdown(song, Desk(channels, ducks={"pad": Duck("bass", 0)}), band).stems["pad"]
    for cut, more in ((slice(0, 8 * RATE), 0), (slice(9 * RATE, 15 * RATE), 6)):
        assert loudness(moved[:, cut]) - loudness(still[:, cut]) == pytest.approx(more, abs=0.2)


def test_the_rain_stays_where_it_is(song: Song, band: dict[str, Table]) -> None:
    def moves(still: bool) -> float:
        channels = {name: Channel(heard=6) for name in band}
        channels["pad"] = Channel(heard=2, still=still)
        desk = Desk(channels, arc={"verse": -10, "chorus": 0})
        pad = mixdown(song, desk, band).stems["pad"]
        return loudness(pad[:, 9 * RATE : 15 * RATE]) - loudness(pad[:, RATE : 7 * RATE])

    assert moves(still=False) > 7
    assert abs(moves(still=True)) < 1
    wrong = Desk({name: Channel(heard={"": 2}, still=True) for name in band})
    with pytest.raises(ValueError, match="one digit and not one for each section"):
        mixdown(song, wrong, band)


def test_a_digit_for_all_or_for_nobody(song: Song, band: dict[str, Table]) -> None:
    desk = Desk({name: Channel(-9) for name in band} | {"lead": Channel(heard=9)})
    with pytest.raises(ValueError, match="every channel or in none"):
        mixdown(song, desk, band)


def test_a_note_that_jumps_out_of_its_part_is_named(song: Song) -> None:
    """One note of a violin, 12 dB louder than the ones beside it, took the whole section down."""
    many, wide = song.seconds(32), balance.SIZE / 2 / RATE
    row = np.full(round(many / wide), 1e-6)
    for at in range(32):
        begins = round(song.seconds(at) / wide)
        row[begins : begins + 6] = 10 if at == 17 else 0.6 + 0.4 * (at % 3 == 0)
    parts = {"lead": np.stack([row, row]), "hats": np.stack([row, row])}
    for track in (song.track("lead", Sfz("violin")), song.track("hats", Sfz("k", tuned=False))):
        for at in range(32):
            track.note(at, 60, 0.5)
    (said,) = balance.jumps(song, parts)
    assert said == "lead, bar 5: a note jumps out, 10 dB over the rest of the part around it"
    parts["lead"] = np.minimum(parts["lead"], 1)
    assert balance.jumps(song, parts) == []


def test_who_plays_in_the_silence_of_the_rest_is_as_loud_as_its_digit(song: Song) -> None:
    """A knock on the table where the band stops is all that is heard, however soft: its digit is
    a level there, and not a share."""
    band, knock = hiss(300, 2000, seed=2), hiss(500, 1500, seed=1)
    stops = np.arange(band.shape[1]) % (4 * RATE) > 3 * RATE
    parts = {"band": band * ~stops, "low": hiss(50, 150, seed=4) * ~stops, "knock": knock * stops}
    stirs = {name: balance.excites(audio) for name, audio in parts.items()}
    found = balance.balanced(song, stirs, {"band": 8, "low": 6, "knock": 7})
    assert found.levels["knock"] == pytest.approx(-8, abs=0.5)
    assert abs(found.levels["knock"] - found.levels["band"]) < 6
    alone = balance.balanced(song, stirs, {"band": 8, "low": 6, "knock": 9})
    assert alone.levels["knock"] - found.levels["knock"] == pytest.approx(4, abs=0.5)


def test_two_that_never_sound_at_once_take_no_fader_to_infinity() -> None:
    parts = np.zeros((2, 40, 100), np.float32)
    parts[0, :, :50] = parts[1, :, 50:] = 1e15
    found, _ = balance.solved(parts, np.array([5.0, 9.0]))
    assert np.isfinite(found).all()


def test_how_far_the_drums_stand_over_the_rest_where_they_strike(band: dict[str, Table]) -> None:
    snare = hiss(2000, 5000, seed=9)
    at = np.arange(snare.shape[1]) / RATE
    snare = (snare * np.exp(-(at % 1) / 0.03)).astype(np.float32)
    parts = {name: balance.excites(some) for name, some in band.items()}
    over = [
        balance.stands(parts | {"snare": balance.excites(snare * much)}, ["snare"], 2000, 5000)
        for much in (1, 2)
    ]
    assert over[1] - over[0] == pytest.approx(6, abs=0.3)
    assert np.isnan(balance.stands({"snare": parts["hats"]}, ["snare"], 2000, 5000))
    assert np.isnan(balance.stands(parts, ["snare"], 2000, 5000))


def test_a_run_says_how_far_the_drums_stand_and_did() -> None:
    at = np.arange(16 * RATE) / RATE
    stroke = (hiss(2000, 5000) * np.exp(-(at % 1) / 0.03)).astype(np.float32)
    parts = {"snare": stroke, "snare rock": stroke, "guitar": hiss(1000, 6000, seed=5)}
    stirs = {name: balance.excites(some) for name, some in parts.items()}
    now, said = session._drums(stirs, {})
    assert list(now) == ["snare"]
    assert said == f"the snare {now['snare']:.1f} dB"
    assert session._drums(stirs, {"snare": 1.0})[1] == f"{said}, and 1.0 before"
    assert session._drums({"guitar": stirs["guitar"]}, {}) == ({}, "")
