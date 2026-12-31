"""What holds the project together: its licence, its commands and its documents."""

import ast
import importlib
import inspect
import json
import os
import re
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path

import numpy as np
import pytest

from levare import (
    atlas,
    audition,
    character,
    chop,
    cli,
    drummer,
    drums,
    engine,
    fx,
    install,
    laws,
    session,
    sounds,
    surge,
    wheel,
)  # fmt: skip
from levare.engine import Sfz

ROOT = Path(__file__).parents[1]
SKILL = ROOT / "plugin" / "skills" / "levare"
MODULES = sorted(p.stem for p in (ROOT / "src" / "levare").glob("[a-z]*.py"))


@pytest.mark.parametrize("module", MODULES)
def test_no_name_of_a_module_is_given_twice(module):
    """The second one takes the place of the first for whoever used it: a constant that was called
    as another cut every filter short, and no tool said a word."""
    given = list[str]()
    for line in ast.parse((ROOT / "src" / "levare" / f"{module}.py").read_text()).body:
        if isinstance(line, ast.FunctionDef | ast.ClassDef):
            given.append(line.name)
        elif isinstance(line, ast.Assign | ast.AnnAssign):
            places = line.targets if isinstance(line, ast.Assign) else [line.target]
            given += [n.id for place in places for n in ast.walk(place) if isinstance(n, ast.Name)]
    assert sorted(given) == sorted(set(given))


def test_no_module_loads_a_gpl_library():
    """Levare is MIT: pedalboard may only live in the process that hosts the synth."""
    code = f"import sys, {', '.join(f'levare.{m}' for m in MODULES)}; print(*sys.modules)"
    run = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert "levare.surge" in run.stdout
    assert "pedalboard" not in run.stdout


def test_the_algebra_works_with_one_thread_whoever_loads_it():
    """With one for each core, they burn all of them while they wait for each other."""
    code = """
import os, time, {}, {}
some = numpy.ones((200, 33_000), numpy.float32)
for _ in range(20):
    some @ some[0]
time.sleep(0.3)
before = time.process_time()
wall = time.monotonic()
for _ in range(60):
    some @ some[0]
print((time.process_time() - before) / (time.monotonic() - wall))
"""
    for order in (("levare", "numpy"), ("numpy", "levare")):
        run = [sys.executable, "-c", code.format(*order)]
        env = {k: v for k, v in os.environ.items() if k != "OPENBLAS_NUM_THREADS"}
        cores = subprocess.run(run, capture_output=True, text=True, check=True, env=env).stdout
        assert float(cores) < 1.2, order


def test_to_look_for_an_instrument_loads_no_arithmetic():
    """numpy and scipy take longer to load than the search itself."""
    code = "import sys, levare.cli, levare.engine; print(*sys.modules)"
    run = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert {"numpy", "scipy", "soundfile"} & set(run.stdout.split()) == set()


def test_the_sampler_is_built_from_commits_and_not_from_names_that_move():
    assert all(re.fullmatch("[0-9a-f]{40}", commit) for _, commit in install.PARTS.values())


def test_what_is_changed_in_the_sampler_can_be_read_by_git():
    run = subprocess.run(
        ["git", "apply", "--numstat", install.PATCH], capture_output=True, text=True, check=True
    )
    changed = {line.split("\t")[2] for line in run.stdout.splitlines()}
    assert {"clients/sfizz_render.cpp", "src/sfizz/FilePool.cpp"} < changed


def test_a_sampler_made_in_another_way_is_built_again(tmp_path, monkeypatch):
    monkeypatch.setattr(install, "SFIZZ", tmp_path / "sfizz_render")
    assert not install.sampler_is_ready()
    install.SFIZZ.touch()
    assert not install.sampler_is_ready()
    install._recipe().write_text(install.RECIPE)
    assert install.sampler_is_ready()
    monkeypatch.setattr(install, "RECIPE", "another")
    assert not install.sampler_is_ready()


@pytest.mark.parametrize("asked", [["find"], ["sounds"], ["--version"], ["--help"]])
def test_a_reader_that_had_enough_gets_no_trace(asked, tmp_path):
    (tmp_path / "sounds").mkdir()
    (tmp_path / "sounds" / "sine.sfz").write_text("<region> sample=*sine\n")
    reader, writer = os.pipe()
    os.close(reader)
    done = subprocess.run(
        [sys.executable, "-m", "levare.cli", *asked],
        env={**os.environ, "LEVARE_HOME": str(tmp_path)},
        stdout=writer,
        stderr=subprocess.PIPE,
        text=True,
    )
    os.close(writer)
    assert (done.returncode, done.stderr) == (141, "")


def stocked(home):
    """A place for the sounds where no library lacks, whatever they have in them."""
    for name in json.loads(sounds.MANIFEST.read_text()):
        (home / "sounds" / name).mkdir(parents=True)
        (home / "sounds" / name / ".sha256").touch()


def test_a_name_that_nothing_has_is_answered(tmp_path):
    stocked(tmp_path)
    for name in ("sine", "Marimba", "xRimshots", "What Now"):
        (tmp_path / "sounds" / f"{name}.sfz").write_text("<region> sample=*sine\n")
    for asked, said, found in (
        ("sine", "", "sine.sfz"),
        ("rim", "", "xRimshots.sfz"),  # and no marimba
        ("hat", "", "What Now.sfz"),  # for want of a better one
        ("sidestick", 'Drums(song, "vintage").hit("sidestick"', ""),
        ("xyz", "find WORD", ""),
    ):
        done = subprocess.run(
            [sys.executable, "-m", "levare.cli", "find", asked],
            env={**os.environ, "LEVARE_HOME": str(tmp_path)},
            capture_output=True,
            text=True,
        )
        assert done.returncode == bool(said)
        assert said in done.stderr
        assert done.stdout.split("\n")[0] == found


def test_a_name_that_nothing_has_brings_the_nearest(tmp_path):
    stocked(tmp_path)
    for name in (
        "Horn Long",
        "Horn Short",
        "Stab",
        "Upright Piano",
        "Music Box",
        "Lead 1",
        "Lead 2",
    ):
        (tmp_path / "sounds" / f"{name}.sfz").write_text("<region> sample=*sine\n")
    for asked, *found in (
        ("felt", "nothing is called felt. What does it here, by levare find upright piano:",
         "Upright Piano.sfz"),
        ("felt celesta", "nothing is called felt. What does it here, by levare find upright piano:",
         "Upright Piano.sfz",
         "nothing is called celesta. What does it here, by levare find music box:",
         "Music Box.sfz"),
        ("horn stab", "nothing is called all of that: horn stab. The nearest:",
         "Stab.sfz", "Horn Long.sfz", "Horn Short.sfz"),  # fewer are called stab
        ("leads", "Lead 1.sfz", "Lead 2.sfz"),
        ("lead --many 1", "Lead 1.sfz", "and 1 more"),
    ):  # fmt: skip
        done = subprocess.run(
            [sys.executable, "-m", "levare.cli", "find", *asked.split()],
            env={**os.environ, "LEVARE_HOME": str(tmp_path)},
            capture_output=True,
            text=True,
        )
        assert (done.returncode, done.stderr, done.stdout.splitlines()) == (0, "", found)


def test_a_word_too_many_does_not_hide_what_was_recorded(tmp_path, monkeypatch, capsys):
    sounds, patches = tmp_path / "sounds", tmp_path / "patches"
    for folder, names in ((sounds, ("Bass.sfz", "Bass Pick.sfz")), (patches, ("Bass Guitar.fxp",))):
        folder.mkdir()
        for name in names:
            (folder / name).write_text("<region> sample=*sine\n")
    monkeypatch.setattr(engine, "SOUNDS", sounds)
    monkeypatch.setattr(engine, "PATCHES", patches)
    monkeypatch.setattr(engine, "lacking", list)
    monkeypatch.setattr("sys.argv", ["levare", "find", "bass", "guitar"])
    cli.main()
    first, second = capsys.readouterr().out.splitlines()
    assert first == "These are synths. Of recorded instruments, `levare find bass` has 2."
    assert second == "surge:Bass Guitar.fxp"


def test_a_soloist_and_a_key_of_percussion_are_found_by_what_they_are(tmp_path):
    stocked(tmp_path)
    for name in ("SViolinVib", "ViolinEnsTrem"):
        (tmp_path / "sounds" / f"{name}.sfz").write_text("<region> sample=*sine\n")
    (tmp_path / "sounds" / "Cymbal.sfz").write_text(
        "<region> sample=c_bowed1.wav key=60\n<region> sample=c_crash.wav key=61\n"
    )
    for wave in ("c_bowed1.wav", "c_crash.wav"):
        (tmp_path / "sounds" / wave).touch()
    keyed = "Some keys of these are that, and `levare show` says which:"
    for asked, *found in (
        ("violin", "SViolinVib.sfz", "ViolinEnsTrem.sfz"),
        ("bowed", keyed, "Cymbal.sfz"),
    ):
        done = subprocess.run(
            [sys.executable, "-m", "levare.cli", "find", asked],
            env={**os.environ, "LEVARE_HOME": str(tmp_path)},
            capture_output=True,
            text=True,
        )
        assert (done.returncode, done.stderr, done.stdout.splitlines()) == (0, "", found)


def test_a_search_says_how_each_one_sounds_as_the_atlas_does():
    first, *_, last = atlas.places()
    said = cli._digits([first.name, "nobody", last.name])
    assert " ".join(atlas.TRAITS) in said[0]
    assert said[1] == f"{first.name}  {''.join(map(str, first.digits))}"
    assert said[2] == "nobody"
    assert said[3] == f"{last.name}  {''.join(map(str, last.digits))}"
    assert cli._digits(["nobody"]) == ["nobody"]


def test_what_stands_in_for_a_name_is_here():
    names = [place.name.lower() for place in atlas.places()]
    for asked, (words, traits) in cli.MADE_OF.items():
        assert not set(words.split()) & cli.MADE_OF.keys(), asked
        assert any(all(word in name for word in words.split()) for name in names), asked
        atlas.search(words.split(), traits)


def test_a_style_brings_who_plays_it(tmp_path):
    (tmp_path / "sounds").mkdir()
    (tmp_path / "sounds" / "Funk Horn.sfz").write_text("<region> sample=*sine\n")
    for asked, *told in (
        ("reggae", "reggae is a style.", 'master: Master(like="reggae"), at -14 LUFS'),
        ("funk", "funk is a style.", 'guitar: pick(TRACK, BEAT, CHORDS, "funk")',
         'master: Master(like="funk"), at -14 LUFS', "", "And by that name:", "Funk Horn.sfz"),
        ("horn funk", "funk is a style.", 'guitar: pick(TRACK, BEAT, CHORDS, "funk")',
         'master: Master(like="funk"), at -14 LUFS', "", "And by that name:", "Funk Horn.sfz"),
    ):  # fmt: skip
        done = subprocess.run(
            [sys.executable, "-m", "levare.cli", "find", *asked.split()],
            env={**os.environ, "LEVARE_HOME": str(tmp_path)},
            capture_output=True,
            text=True,
        )
        assert (done.returncode, done.stderr, done.stdout.splitlines()) == (0, "", told)


def test_the_drummers_of_a_style_are_counted(monkeypatch):
    rows = [
        {"style": "latin/samba-reggae", "bpm": "96", "duration": "10", "midi_filename": "a.mid"},
        {"style": "latin/sambareggae", "bpm": "90", "duration": "900", "midi_filename": "b.mid"},
        {"style": "reggae/groove1", "bpm": "120", "duration": "40", "midi_filename": "c.mid"},
    ]
    monkeypatch.setattr(drums, "grooves", lambda _: rows)
    said = cli._who_plays("reggae")[0]
    assert "2 human performances, 96 to 120 bpm. The longest, 20 bars at 120:" in said
    assert 'd.groove("c.mid", BEAT, BEATS)' in said


def test_a_song_that_nobody_produces_is_told(tmp_path, monkeypatch, capsys):
    song = tmp_path / "song.py"
    song.write_text("made = True")
    monkeypatch.setattr(session, "produce", session.produce)  # what `see` puts there, it leaves
    monkeypatch.setattr(sys, "argv", ["levare", "see", str(song)])
    assert cli.main() == 1
    assert "never calls produce" in capsys.readouterr().err


@pytest.mark.parametrize("what", ["see", "feel"])
def test_a_song_that_is_not_finished_can_be_looked_at(what, tmp_path, monkeypatch, capsys):
    song = tmp_path / "song.py"
    song.write_text(
        "from levare.score import Song\n"
        "song = Song('Half', 100)\n"
        "song.track('tune', None).line(0, 'D5:1 E5:1 F5:2')\n"
    )
    monkeypatch.setattr(session, "produce", session.produce)
    monkeypatch.setattr(sys, "argv", ["levare", what, str(song)])
    assert cli.main() == 0
    assert {"see": "tune", "feel": "tension"}[what] in capsys.readouterr().out


def test_no_program_reads_what_was_typed_for_another():
    """A player that inherits the keyboard eats the rest of a script that a shell reads."""
    left = []
    for path in sorted((ROOT / "src" / "levare").glob("*.py")):
        for node in ast.walk(ast.parse(path.read_text())):
            if isinstance(node, ast.Call) and ast.unparse(node.func) in (
                *("subprocess.run", "subprocess.Popen"),
                *("subprocess.check_output", "subprocess.check_call"),
            ):
                said = {word.arg for word in node.keywords}
                if not said & {"stdin", "input"}:
                    left.append(f"{path.name}:{node.lineno}")
    assert not left


def test_an_audition_goes_on_after_a_wrong_name(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["levare", "audition", "no such", "surge:horn"])

    def report(kind):
        if kind.name == "no such":
            raise engine.RenderError("nothing is called that")
        return f"{kind.name} plays"

    monkeypatch.setattr(audition, "report", report)
    assert cli.main() == 1
    out, err = capsys.readouterr()
    assert (out, err) == ("horn plays\n", "levare: no such: nothing is called that\n")


def test_a_synth_is_shown_by_its_name_alone(tmp_path, monkeypatch, capsys):
    (tmp_path / "Hell Choir.fxp").touch()
    monkeypatch.setattr(engine, "SOUNDS", tmp_path)
    monkeypatch.setattr(engine, "PATCHES", tmp_path)
    monkeypatch.setattr(wheel, "voices", lambda _: "many voices")
    monkeypatch.setattr(sys, "argv", ["levare", "show", "hell choir"])
    assert cli.main() == 0
    assert capsys.readouterr().out.startswith("surge:Hell Choir.fxp\nkeys: all of them")


def test_percussion_is_shown_by_its_pieces_and_where_it_is_written(tmp_path, monkeypatch, capsys):
    region = "<region> key={} sample=Shaker_{}_rr{}_f.wav\n"
    hits = [(48, "Rattle"), (49, "Rattle"), (50, "Rim_Shot")]
    text = "".join(region.format(key, name, turn) for key, name in hits for turn in (1, 2))
    (tmp_path / "Shaker.sfz").write_text(text)
    (tmp_path / "Bell.sfz").write_text("<region> key=60 sample=Bell_C4.wav\n")
    for sample in "Bell_C4", *(f"Shaker_{name}_rr{turn}_f" for _, name in hits for turn in (1, 2)):
        (tmp_path / f"{sample}.wav").touch()
    monkeypatch.setattr(engine, "SOUNDS", tmp_path)
    monkeypatch.setattr(engine, "facts", lambda _: {"octave": 12})
    for name, first, *rest in (
        ("shaker", "keys: C2-D2 (36-38)", "pieces: C2-C#2 (36-37) Rattle, D2 (38) Rim Shot"),
        ("bell", "keys: C3 (48)"),
    ):
        monkeypatch.setattr(sys, "argv", ["levare", "show", name])
        assert cli.main() == 0
        said = capsys.readouterr().out.splitlines()
        assert said[1] == first
        assert [line for line in said if line.startswith("pieces")] == rest


def test_levare_shows_what_its_own_functions_take_and_do(monkeypatch, capsys):
    def shown(name):
        monkeypatch.setattr(sys, "argv", ["levare", "show", name])
        code = cli.main()
        out, err = capsys.readouterr()
        return code, out or err

    code, said = shown("fx.echo")
    assert (code, said.count("\n")) == (0, 1)
    assert said.startswith("fx.echo(beats=0.75, feedback=0.35, cut=3500.0, ping=True): Repeats in ")
    assert "\nfx.saturate(drive=6.0, mix=1.0, bias=0.08): " in shown("fx")[1]
    assert shown("levare.fx.echo") == (0, said)
    assert shown("Track.fall") == shown("score.Track.fall") == shown("levare.score.Track.fall")
    assert shown("Track.fall")[1].startswith("score.Track.fall(")
    assert "\nscore.Track.fall(*beats, by=-6, over=1): " in shown("score.Track")[1]
    assert shown("fx.eco") == (1, "levare: levare.fx has no `eco`: it has echo\n")
    for path in (ROOT / "src" / "levare").glob("[!_]*.py"):
        if cli._public(importlib.import_module(f"levare.{path.stem}")):
            assert shown(path.stem)[0] == 0, path


def test_any_script_runs_with_what_levare_has(tmp_path):
    script = "import sys, numpy, scipy, soundfile; print(__name__, sys.argv)"
    (tmp_path / "own.py").write_text(script)
    for asked, piped in (("-", script), ("own.py", "")):
        done = subprocess.run(
            [sys.executable, "-m", "levare.cli", "run", asked, "a.flac", "--by", "3"],
            cwd=tmp_path, input=piped, capture_output=True, text=True,
        )  # fmt: skip
        assert done.stdout == f"__main__ {[asked, 'a.flac', '--by', '3']}\n", done.stderr


def test_every_library_is_pinned_by_its_hash_and_says_its_licence():
    manifest, lock = json.loads(sounds.MANIFEST.read_text()), json.loads(sounds.LOCK.read_text())
    assert set(manifest) == set(lock)
    for name, entry in manifest.items():
        assert entry["url"].startswith("https://"), name
        assert entry["licence"], name
        assert "credit" in entry or not entry["licence"].startswith("CC-BY"), name
        assert re.fullmatch("[0-9a-f]{64}", lock[name]), name


def test_the_words_of_the_character_are_written_down():
    with np.load(character.DATA) as kept:
        words = " ".join(kept["words"].tolist())
    assert f"`{words}`" in (SKILL / "SKILL.md").read_text()


def test_every_library_is_counted_and_credited_in_the_documents():
    manifest = json.loads(sounds.MANIFEST.read_text())
    who = (ROOT / "THIRD_PARTY.md").read_text()
    played = {name for name, entry in manifest.items() if entry["set"] != "ears"}
    assert not [name for name in played if f"`{name}`" not in who]
    others = {"grooves", "impulses-voxengo", "impulses-echothief"}
    said = f"{len(played - others)} libraries"
    assert said in (ROOT / "README.md").read_text()
    assert said in (ROOT / "docs" / "readme" / "works.svg").read_text()


def test_an_unknown_library_is_refused_by_name():
    with pytest.raises(SystemExit, match="no such library or set: \\['piano'\\]"):
        sounds.fetch_all(["piano"])


def test_setup_names_what_is_missing_before_it_touches_anything(monkeypatch, capsys):
    monkeypatch.setattr(install.shutil, "which", lambda tool: None if tool == "ffmpeg" else tool)
    monkeypatch.setattr(install, "install_sfizz", lambda say: pytest.fail("it went on"))
    monkeypatch.setattr(install.platform, "system", lambda: "Linux")
    monkeypatch.setattr(install.platform, "machine", lambda: "x86_64")
    assert install.main(["core"]) == 1
    assert "['ffmpeg']" in capsys.readouterr().err


def test_who_brings_the_sampler_needs_nothing_to_build_it(monkeypatch, tmp_path):
    monkeypatch.setattr(install.shutil, "which", lambda tool: tool if tool == "ffmpeg" else None)
    monkeypatch.setattr(install, "SFIZZ", tmp_path / "sfizz_render")
    assert install.missing() == ["git", "c++"]
    install.SFIZZ.touch()
    install._recipe().write_text(install.RECIPE)
    assert not install.missing()


@pytest.mark.parametrize("machine", install.SURGE_NEEDS)
def test_each_machine_gets_a_synth_and_its_patches(machine, monkeypatch, tmp_path):
    patch = "patches_factory/a"
    held = {
        install.WHOLE: ["./lib/vst3/Surge XT.vst3/x86", f"./share/surge-xt/{patch}"],
        install.CONTENT: [f"./Surge Synth Team/SurgeXTData/{patch}", "./README.txt"],
        install.FOR_ARM: ["./Surge XT.vst3/arm", "./Surge XT.clap"],
        install.FOR_A_MAC: ["Surge XT.vst3/mac", "Surge XT Effects.vst3/mac"],
    }

    def download(url, target, say):
        (sha, names) = next((sha, names) for (at, sha), names in held.items() if at == url)
        if url.endswith(".zip"):
            with zipfile.ZipFile(target, "w") as bundle:
                for name in names:
                    bundle.writestr(name, "")
            return sha
        with tarfile.open(target, "w:gz") as bundle:
            for name in [*names, "./bin/surge"]:
                bundle.addfile(tarfile.TarInfo(name))
        return sha

    monkeypatch.setattr(install, "ROOT", tmp_path)
    monkeypatch.setattr(install, "CACHE", tmp_path / "cache" / "takes")
    monkeypatch.setattr(install, "_machine", lambda: machine)
    monkeypatch.setattr(sounds, "download", download)
    install.install_surge(lambda said: None)
    found = {str(p.relative_to(tmp_path / "surge")) for p in tmp_path.rglob("*") if p.is_file()}
    plugin = {"Linux x86_64": "x86", "Linux aarch64": "arm"}.get(machine, "mac")
    assert found == {f"lib/vst3/Surge XT.vst3/{plugin}", f"share/surge-xt/{patch}"}


def test_a_machine_that_nobody_tried_is_sent_to_the_container(monkeypatch, capsys):
    monkeypatch.setattr(install, "_machine", lambda: "Windows AMD64")
    assert install.main(["core"]) == 1
    assert "Windows AMD64 is not one of Linux x86_64" in capsys.readouterr().err


def test_the_container_sees_what_it_is_told_of_and_no_network(tmp_path):
    here, there = tmp_path / "my songs", tmp_path / "films"
    here.mkdir()
    there.mkdir()

    def asked(*words):
        run = subprocess.run(
            [ROOT / "container" / "levare", *words], cwd=here, capture_output=True, text=True,
            check=True, env={"PATH": os.environ["PATH"], "LEVARE_ENGINE": "echo"},
        )  # fmt: skip
        return run.stdout

    said = asked("spot", "../films/a film.mp4", "--at", "1.5")
    assert said.endswith("spot ../films/a film.mp4 --at 1.5\n")
    assert f"-v {here}:{here}" in said
    assert f"-v {there}:{there}" in said
    assert "--network none" in said
    assert "--network bridge" in asked("setup", "salamander")


def test_a_library_that_was_only_packed_again_is_not_brought_twice(monkeypatch, tmp_path):
    monkeypatch.setattr(sounds, "HOME", tmp_path)
    monkeypatch.setattr(sounds, "fetch", lambda *_: pytest.fail("it was here"))
    said = json.loads(sounds.MANIFEST.read_text())["world"]
    (tmp_path / "world").mkdir()
    (tmp_path / "world" / ".sha256").write_text(said["was"])
    assert sounds.stale(["world"], tmp_path) == []
    assert sounds.fetch_all(["world"]) == []


def test_surge_gets_a_home_of_its_own_and_keeps_its_settings(tmp_path):
    home = surge.private_home(tmp_path / "home")
    [settings] = home.rglob("*.xml")
    settings.write_text("changed")
    assert surge.private_home(home) == home
    assert settings.read_text() == "changed"


def test_run_plays_a_song_file_from_any_folder(tmp_path, monkeypatch, capsys):
    song = tmp_path / "song.py"
    (tmp_path / "motifs.py").write_text("said = 'played'\n")
    song.write_text("import motifs\nif __name__ == '__main__':\n    print(motifs.said)\n")
    monkeypatch.setattr(sys, "path", list(sys.path))
    monkeypatch.setattr(sys, "argv", ["levare", "run", str(song)])
    assert cli.main() == 0
    assert capsys.readouterr().out == "played\n"


def test_the_reference_names_every_effect():
    said = (SKILL / "references" / "mixing.md").read_text()
    made = inspect.getmembers(fx, inspect.isfunction)
    made = [(n, f) for n, f in made if n[0] != "_"]
    effects = {n for n, f in made if inspect.signature(f).return_annotation is fx.Effect}
    assert len(effects) > 15
    assert {n for n in effects if f"{n}(" not in said} == set()


def test_the_reference_names_every_piece_of_the_kits():
    said = (SKILL / "references" / "api.md").read_text().replace("`", " ").replace(",", " ").split()
    assert {piece for _, keys in drums.KITS.values() for piece in keys} - set(said) == set()


@pytest.mark.parametrize("act", ["show", "run", "check"])
def test_a_wrong_name_is_one_line_and_not_a_trace(act, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(engine, "SOUNDS", tmp_path)
    monkeypatch.setattr(engine, "PATCHES", tmp_path)
    monkeypatch.setattr(sys, "argv", ["levare", act, "theremin"])
    assert cli.main() == 1
    said = capsys.readouterr().err
    assert "theremin" in said
    assert said.count("\n") == 1


def test_every_link_in_the_documents_leads_somewhere():
    tracked = subprocess.run(
        ["git", "ls-files", "*.md"], cwd=ROOT, capture_output=True, text=True, check=True
    )
    for name in tracked.stdout.split():
        for link in re.findall(r"\]\((?!https?:|#)([^)#]+)", (ROOT / name).read_text()):
            assert ((ROOT / name).parent / link).exists(), f"{name}: {link}"


def test_the_versions_agree():
    plugin = json.loads((ROOT / "plugin" / ".claude-plugin" / "plugin.json").read_text())
    assert f'version = "{plugin["version"]}"' in (ROOT / "pyproject.toml").read_text()


CLAY = (SKILL / "references" / "clay.md").read_text()


def test_the_page_on_clay_names_every_law_and_what_it_shows_works():
    named = {name for name, law in inspect.getmembers(laws, inspect.isclass) if _law(law)}
    assert {name for name in named if f"`{name}(" not in CLAY} == {"Near"}  # `again` brings it
    code = re.findall(r"```python\n(.*?)```", CLAY, re.S)[0].partition("lead.line")[0]
    said: dict = {}
    exec(code, said)  # noqa: S102
    tune = said["tune"]
    assert tune.startswith("E4:1.5 ")
    assert tune.endswith("E4:4")
    assert "held    Echo(bar=3, of=1, steps=1)" in tune.why()


def _law(found):
    return issubclass(found, laws.Law) and found is not laws.Law


def test_what_the_page_on_clay_says_in_passing_works_too():
    said = {"key": "A minor", "style": "folk", "steps": 2, "chords": "Am | Dm | E7 | Am"}
    exec("from levare.clay import *\nfrom levare.harmony import *\nfrom levare.laws import *", said)  # noqa: S102
    said["tune"] = said["mould"]("_ _ _ _ | _ _ _ _ | _ _ _ _ | A4:4", said["chords"], "A minor")
    calls = re.findall(r"`((?:mould|progression|voices|moved|tune\.\w+)\([^`]*\))`", CLAY)
    assert len(calls) > 7
    said["ranges"] = ("E2 C4", "C3 G4", "G3 D5", "C4 A5")
    for call in calls:
        for shown, meant in (
            ("9, 16", "2, 3"),
            ('chords="..."', "chords=chords"),
            ('"..."', "key"),
        ):
            call = call.replace(shown, meant)
        assert eval(call, said)  # noqa: S307


def test_a_style_with_a_module_of_its_own_brings_it(monkeypatch):
    monkeypatch.setattr(drums, "grooves", lambda _: [])
    assert "montuno(TRACK, BEAT, CHORDS)" in cli._who_plays("salsa")[0]
    for words, module, what in cli.BANDS:
        there = vars(importlib.import_module(f"levare.{module}"))
        said = set(re.findall(r"(?<![.\w])([a-z]+)\(", what))
        assert said, words
        assert said <= there.keys(), words


STYLES = sorted((SKILL / "references" / "styles").glob("*.md"))


@pytest.mark.parametrize("page", STYLES, ids=lambda page: page.stem)
def test_the_page_of_a_style_is_told_of_and_its_groove_is_played(page, monkeypatch):
    assert f"(styles/{page.name})" in (SKILL / "references" / "craft.md").read_text()
    text = page.read_text()
    assert len(text.split()) < 700  # it is read whole, in the middle of a job

    def seek(_, bars, beats, *__):
        return drummer.Take("ann", "rock", 100, 1, bars * beats, ())

    monkeypatch.setattr(drummer, "seek", seek)
    monkeypatch.setattr(chop, "chop", lambda *_, **__: Sfz("Upright Piano, Knight"))  # in silence
    (code,) = re.findall(r"```python\n(.*?)```", text, re.S)
    said: dict = {}
    exec(code, said)  # noqa: S102
    song, known = said["song"], [f"/{place.name}".lower() for place in atlas.places()]
    for name, track in song.tracks.items():
        assert track.notes, name
        assert max(n.start for n in track.notes) < song.end, name
        asked = track.instrument.name.lower()
        assert any(asked in there for there in known), asked
