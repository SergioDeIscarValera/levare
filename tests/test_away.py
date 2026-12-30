"""What is not here yet is named, with the library that brings it, and never taken for another."""

import json
import threading

import pytest

from levare import cli, engine, fx, install, session, sounds
from levare.engine import Sfz
from levare.mix import Channel, Desk
from levare.score import Song
from levare.sounds import AwayError

VIOLIN = "soloists/Solo Violin.sfz"


@pytest.fixture
def bare(monkeypatch, tmp_path):
    """A computer with no library at all."""
    for module in (sounds, fx, session):
        monkeypatch.setattr(module, "HOME", tmp_path)
    monkeypatch.setattr(engine, "SOUNDS", tmp_path)
    engine.away.cache_clear()
    yield tmp_path
    engine.away.cache_clear()


def arrive(home, name, path):
    (home / path).parent.mkdir(parents=True, exist_ok=True)
    (home / path).write_text("<region> sample=*sine")
    (home / name / ".sha256").write_text("")
    engine.away.cache_clear()
    engine.instruments.cache_clear()


def test_an_instrument_that_is_not_here_says_which_library_brings_it(bare):
    with pytest.raises(
        AwayError, match=r"'Solo Violin' is in a library .* `levare sounds soloists`"
    ):
        _ = Sfz("Solo Violin").path


def test_a_name_says_the_same_one_whatever_is_here(bare):
    arrive(bare, "solo-strings", "solo-strings/Solo Violin - Plain.sfz")
    # It is the only one here that holds the name, and it is not the one that is called so.
    with pytest.raises(AwayError, match="soloists"):
        _ = Sfz("Solo Violin").path
    arrive(bare, "soloists", VIOLIN)
    assert Sfz("Solo Violin").path == bare / VIOLIN


def test_a_library_that_is_being_unpacked_is_not_here(bare):
    part = bare / ".soloists.partial" / "Solo Violin.sfz"
    part.parent.mkdir()
    part.write_text("<region> sample=*sine")
    assert part not in engine.instruments(bare, ".sfz")


def test_a_song_says_at_once_all_that_it_lacks(bare):
    song = Song("bare", 120)
    for name in ("Solo Violin", "salamander"):
        song.track(name, Sfz(name)).note(0, "C4", 1)
    desk = Desk({name: Channel() for name in song.tracks})
    with pytest.raises(
        AwayError, match=r"2 libraries .* `levare sounds salamander soloists`, 500 MB"
    ):
        session.produce(song, desk, bare / "out")


def test_a_song_file_says_all_that_it_names_when_the_first_of_them_lacks(bare, tmp_path, capsys):
    file = tmp_path / "song.py"
    file.write_text(
        "from levare.engine import Sfz\n"
        "Sfz('here').path if False else None\n"
        'Sfz("Solo Violin").path\n'
        'piano = Sfz("salamander")\n'
        'Drums(song, "rock", {"snare": "808"})\n'
    )
    with pytest.raises(AwayError) as lost:
        cli._run(cli.argparse.Namespace(
            song=file, only=[], parts=[], whole=False, hold=False, more=[]
        ))  # fmt: skip
    assert lost.value.names == ["machines", "muldjordkit", "salamander", "soloists"]


def test_no_space_and_no_drummer_say_what_brings_them(bare, monkeypatch):
    from levare import drummer

    monkeypatch.setattr(drummer, "HOME", bare)
    with pytest.raises(AwayError, match=r"levare sounds grooves"):
        drummer.root()
    fx.impulse.cache_clear()
    with pytest.raises(AwayError, match=r"levare sounds impulses-echothief impulses-voxengo"):
        fx.impulse("Large Hall")


def test_the_search_finds_what_is_not_here_and_says_so(bare, capsys):
    assert not cli._find(cli.argparse.Namespace(words=["solo", "violin"], sounds=[], like=None,
                                                many=20))  # fmt: skip
    said = capsys.readouterr().out
    assert VIOLIN in said
    assert "`levare sounds solo-strings soloists`, 359 MB" in said


def test_the_core_brings_first_what_is_enough_to_begin():
    manifest = json.loads(sounds.MANIFEST.read_text())
    first = sounds.chosen(["first"])
    assert sounds.chosen(["core"])[: len(first)] == first
    assert sum(manifest[name]["MB"] for name in first) < 1500
    assert {"grooves", "impulses-voxengo", "impulses-echothief", install.PROOF} <= {*first}
    assert all(entry["MB"] > 0 for entry in manifest.values())


def test_the_rest_comes_once_a_note_has_sounded(monkeypatch):
    done = []
    monkeypatch.setattr(install.platform, "system", lambda: "Linux")
    monkeypatch.setattr(install.platform, "machine", lambda: "x86_64")
    monkeypatch.setattr(install, "missing", list)
    monkeypatch.setattr(install, "sampler_is_ready", lambda: True)
    monkeypatch.setattr(install, "find_spec", lambda name: None)
    monkeypatch.setattr(install, "proof", lambda one: done.append("note") or "plays")
    monkeypatch.setattr(sounds, "fetch_all", lambda names: done.append(names) or [])
    said = []
    assert install.setup(["core"], said.append) == 0
    first = sounds.chosen(["first"])
    assert done == [first, "note", [n for n in sounds.chosen(["core"]) if n not in first]]
    assert any(line.startswith("[setup] begin") for line in said)
    done.clear()
    install.setup(["accordion"], said.append)
    assert done == [["salamander"], "note", ["accordion"]]
    said.clear()
    install.setup(["first"], said.append)
    assert "[setup] begin: a piece can be written and played now" in said


def test_two_that_bring_the_same_library_bring_it_once(bare, monkeypatch, capsys):
    began, go, brought = threading.Event(), threading.Event(), []

    def fetch(name, entry, locked, say):
        brought.append(name)
        began.set()
        go.wait(5)
        (bare / name).mkdir()
        (bare / name / ".sha256").write_text(locked)
        return locked

    monkeypatch.setattr(sounds, "fetch", fetch)
    one = threading.Thread(target=sounds.fetch_all, args=(["banjo"],))
    other = threading.Thread(target=sounds.fetch_all, args=(["banjo"],))
    one.start()
    assert began.wait(5)
    assert sounds.coming("banjo")
    cli._away(["banjo/Banjo.sfz"])
    assert "On its way already: banjo" in capsys.readouterr().out
    other.start()
    go.set()
    one.join(5)
    other.join(5)
    assert brought == ["banjo"]
    assert not sounds.coming("banjo")
