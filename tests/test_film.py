"""Films: where their cuts are, the tempo that they fall on, and the music put to them."""

import itertools
import subprocess
from pathlib import Path

import numpy as np
import pytest
import soundfile
from scipy import ndimage

from levare import eyes, files, film, session
from levare.cli import main
from levare.engine import RATE, Sfz
from levare.errors import LevareError
from levare.eyes import Cut
from levare.mix import Channel, Desk, Master
from levare.score import Song

COLOURS = ("maroon", "teal", "gold", "navy", "olive")
AT = (2.0, 3.4, 5.6, 8.0)  # the cuts of the film below
PLACES = ((0, 1.9), (2, 3), (4, 5))  # seconds of it: silent, with music, with a beep


@pytest.fixture(scope="module")
def clip(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Ten seconds: five pictures that move, with a beep over the third."""
    out = tmp_path_factory.mktemp("film") / "clip.mp4"
    longs = np.diff([0, *AT, 10])
    parts = [
        f"color={colour}:s=192x108:r=25:d={long:.2f}[c{n}];color=white:s=30x30:r=25:d={long:.2f}"
        f"[b{n}];[c{n}][b{n}]overlay=x='20+60*t':y={20 + 10 * n}[v{n}]"
        for n, (colour, long) in enumerate(zip(COLOURS, longs, strict=True))
    ]
    joined = "".join(f"[v{n}]" for n in range(5)) + "concat=n=5:v=1[v]"
    beep = "sine=f=500:r=48000:d=10,volume='between(t,4,5)':eval=frame[a]"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-filter_complex", ";".join([*parts, joined, beep]),
         "-map", "[v]", "-map", "[a]", "-c:v", "mpeg4", "-q:v", "3", out],
        check=True,
    )  # fmt: skip
    return out


def test_the_cuts_are_where_the_picture_changes(clip: Path) -> None:
    seen, rate = eyes.frames(clip)
    assert (rate, len(seen)) == (25, 250)
    assert [cut.second for cut in eyes.cuts(seen, rate)] == pytest.approx(AT)


def test_a_flash_is_a_cut_and_a_picture_that_moves_is_not() -> None:
    dice = np.random.default_rng(1)
    rough = dice.uniform(20, 200, (eyes.HIGH, eyes.WIDE + 100, 3))
    picture = ndimage.gaussian_filter(rough, (4, 4, 0)) * 4 % 200
    moving = [ndimage.shift(picture, (0, -at / 4, 0))[:, : eyes.WIDE] for at in range(200)]
    seen = np.stack(moving).reshape(200, -1)
    assert eyes.cuts(seen.astype(np.uint8), 25) == []
    seen[100] = 255
    (flash,) = eyes.cuts(seen.astype(np.uint8), 25)
    assert flash.second == pytest.approx(4, abs=0.05)


def test_a_title_is_found_when_it_is_half_there_and_a_picture_that_moves_is_none() -> None:
    dice = np.random.default_rng(2)
    seen = np.zeros((300, eyes.HIGH, eyes.WIDE, 3))
    words = np.zeros((eyes.HIGH, eyes.WIDE, 3))
    words[13, 10:38] = 90
    # Out of black in a second, and still for three.
    seen[50:150] = np.linspace(0, 1, 25).tolist()[-1] * words
    seen[50:75] = np.linspace(0, 1, 25)[:, None, None, None] * words
    # A picture that never stops, and then one that comes over it and stays.
    seen[150:260] = dice.uniform(0, 120, (110, eyes.HIGH, eyes.WIDE, 3))
    seen[250:] = 200 - words
    seen[200:250] += np.linspace(0, 1, 50)[:, None, None, None] * (200 - words - seen[200:250])
    flat = seen.reshape(300, -1).astype(np.uint8)
    found = eyes.titles(flat, 25, [Cut(6.0, 1.0)])
    assert [cut.what for cut in found] == ["title", "title"]
    assert found[0].second == pytest.approx(62 / 25, abs=0.1)
    assert 8 < found[1].second < 10
    assert eyes.titles(flat[150:200], 25, []) == []


def brute(hits: list[Cut], bpm: float) -> float:
    """The least that it can cost, with no other freedom than to be on a beat or to be let go."""
    best = 1.0
    whole = sum(hit.weight for hit in hits)
    beats = [round(hit.second * bpm / 60) for hit in hits]
    for some in itertools.product([None, -1, 0, 1], repeat=len(hits)):
        cost, last, now = 0.0, 0, 0.0
        for move, hit, near in zip(some, hits, beats, strict=True):
            if move is None:
                cost += hit.weight
                continue
            beat = near + move
            pace = (beat - last) / max(hit.second - now, 1e-9) / (bpm / 60) - 1
            if abs(pace) > film.MOST:
                cost = 9
                break
            place = 0.0 if beat % 4 == 0 else film.HALF if beat % 2 == 0 else film.BEAT
            place -= film.PHRASE * (beat % 16 == 0)
            cost += 0.4 * (pace / film.MOST) ** 2 + hit.weight * place
            last, now = beat, hit.second
        best = min(best, cost / whole)
    return best


@pytest.mark.parametrize("seed", range(6))
def test_no_way_to_count_is_better_than_the_one_it_finds(seed: int) -> None:
    dice = np.random.default_rng(seed)
    times = np.sort(dice.uniform(1, 12, 5))
    hits = [Cut(float(at), float(dice.uniform(0.4, 1))) for at in times]
    way = film.landing(hits, 110)
    assert way.cost <= brute(hits, 110) + 1e-9
    song = Song("", way.tempo[0][1], tempo=way.tempo[1:])
    for beat, hit in zip(way.beats, hits, strict=True):
        if beat is not None:
            assert way.start + song.seconds(beat) == pytest.approx(hit.second, abs=0.041)
    assert all(abs(pace / 110 - 1) <= film.MOST + 1e-6 for _, pace in way.tempo)


def test_a_film_cut_to_a_beat_gives_that_beat_back() -> None:
    hits = [Cut(bar * 4 * 60 / 128, 1.0) for bar in (2, 4, 8, 12, 14)]
    way = film.landings(hits)[0]
    assert way.bpm == pytest.approx(128, rel=0.01) or way.bpm == pytest.approx(64, rel=0.01)
    assert all(beat is not None and beat % 4 == 0 for beat in way.beats)
    assert film.landings([])[0].beats == []


def test_a_song_for_the_film_is_heard_where_it_is_seen(
    clip: Path, studio: object, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    del studio
    seen = film.spot(clip, (100, 140))
    assert len(seen.beats) >= 3
    song = seen.song("A Clip", "C")
    assert seen.way.start + song.seconds(song.end) == pytest.approx(10)
    hits = song.track("hits", Sfz("sine"))
    for beat in list(seen.beats.values())[:-1]:
        hits.note(beat, "C5", 0.5, 110)
    desk = Desk({"hits": Channel(-6)}, master=Master(lufs=-18))
    session.produce(song, desk, tmp_path, film=seen)
    said = capsys.readouterr().out
    last = max(seen.beats)
    assert f"nothing begins with {last} on beat" in said
    assert f"[film] {tmp_path / 'a-clip.mp4'}" in said
    again, _ = eyes.frames(tmp_path / "a-clip.mp4")
    assert len(again) == 250
    sound = files.load(tmp_path / "a-clip.mp4")
    assert sound.shape[1] / RATE == pytest.approx(10, abs=0.05)
    # Nothing before the first cut, then the music, and its own beep is still there.
    tops = [np.abs(sound[0, round(a * RATE) : round(b * RATE)]).max() for a, b in PLACES]
    assert tops[0] < 0.01 < min(tops[1:])


def test_any_second_has_its_beat_and_what_was_let_go_is_told(clip: Path) -> None:
    seen = film.spot(clip, 120)
    song = seen.song("x")
    song.track("a", Sfz("sine")).note(song.beat(1.0 - seen.way.start), "C4", 1)
    assert seen.beat(seen.way.start) == pytest.approx(0)
    for number, beat in seen.beats.items():
        assert seen.beat(seen.cuts[number].second) == pytest.approx(beat, abs=0.1)
    far = film.nearest(seen, song)
    assert far[1] == pytest.approx(1, abs=0.01)
    seen.way.beats[0] = None
    said = [found.said for found in session._watched(seen, song)]
    assert any(f"on no beat: 1 at beat {seen.beat(2.0):.2f}" in some for some in said)


def test_what_it_says_of_a_film(
    clip: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    sheet = tmp_path / "s.png"
    said = ["levare", "spot", str(clip), "--bpm", "120", "--at", "9", "--without", "1"]
    monkeypatch.setattr("sys.argv", [*said, "--picture", str(sheet)])
    assert main() == 0
    out = capsys.readouterr().out
    assert "0:10.0, 25 frames a second, 3 cuts and 1 of yours. It has sound of its own." in out
    assert "\nsound " in out
    assert "  9.00 " in out
    assert "  2.00 " not in out
    assert [line.split()[0] for line in out.splitlines()[4:8]] == ["2", "3", "4", "5"]
    assert sheet.read_bytes().startswith(b"\x89PNG")


def test_what_cannot_be_looked_at_says_why(tmp_path: Path, clip: Path) -> None:
    soundfile.write(tmp_path / "a.wav", np.zeros((RATE, 2)), RATE)
    (tmp_path / "b.mp4").write_bytes(b"no")
    for name in ("a.wav", "b.mp4", "c.mp4"):
        with pytest.raises(LevareError):
            film.spot(tmp_path / name)
    with pytest.raises(LevareError, match="there is no second 12"):
        film.spot(clip, more=[12])
    with pytest.raises(LevareError, match="no music goes"):
        film.spot(clip, 5)
