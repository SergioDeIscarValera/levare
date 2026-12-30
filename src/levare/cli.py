"""Write music in code, hear it played by real instruments, and measure what came out."""

import argparse
import os
import re
import signal
import sys
from collections.abc import Callable
from contextlib import suppress
from difflib import get_close_matches
from importlib import import_module
from io import TextIOWrapper
from pathlib import Path
from typing import Any
from zipfile import ZipFile

from levare.errors import LevareError
from levare.genres import SLOPES, named
from levare.sounds import AwayError


class Version(argparse.Action):
    def __call__(self, parser: argparse.ArgumentParser, *_: Any) -> None:
        print("levare", import_module("importlib.metadata").version("levare"))
        parser.exit()


def main() -> int:
    try:
        try:
            return _main()
        finally:
            sys.stdout.flush()
    except LevareError as error:
        print(f"levare: {error}", file=sys.stderr)
        return 1
    except BrokenPipeError:
        # Whoever was reading had enough, as `head` does. It ends as any program does then, and
        # what is still to be written goes nowhere.
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        return 128 + signal.SIGPIPE


def _main() -> int:
    parser = argparse.ArgumentParser(prog="levare", description=__doc__)
    parser.add_argument("--version", action=Version, nargs=0, help="say which one this is")
    act = parser.add_subparsers(dest="act", required=True)
    ready = act.add_parser("setup", help="install the players and the sounds, once")
    ready.add_argument(
        "sets", nargs="*", default=["core", "extended", "ears"],
        help="first, core, extended, ears, or libraries by name",
    )  # fmt: skip
    more = act.add_parser("sounds", help="list the sound libraries, or download some")
    more.add_argument("names", nargs="*", help="libraries or sets")
    play = act.add_parser("run", help="run a song file: play, mix, master, measure and export")
    play.add_argument("--only", nargs="+", default=[], metavar="WHERE",
                      help="after the file: a bar, first and last, or a section")  # fmt: skip
    play.add_argument("--parts", nargs="+", default=[], metavar="NAME", help="only these: the base")
    play.add_argument(
        "--whole", action="store_true", help="say all again, and not only what is new"
    )
    play.add_argument(
        "--hold", action="store_true",
        help="after a change: what did not change stays where the last run left it. After the file"
        " it takes the folder of the piece as it was: --hold out",
    )  # fmt: skip
    play.add_argument("song", type=Path, help="or any script, with what Levare has: - to pipe it")
    play.add_argument("more", nargs=argparse.REMAINDER, help="what is for the script")
    read = act.add_parser("feel", help="read the score of a song file bar by bar, without playing")
    read.add_argument("song", type=Path)
    look_ = act.add_parser("see", help="write down what each part of a song or a recording plays")
    look_.add_argument("song", type=Path, help="a song file, a MIDI file or a recording")
    look_.add_argument("where", nargs="*", help="a bar, the first and the last, or a section")
    look_.add_argument("--parts", nargs="+", default=[], metavar="NAME", help="only these")
    look_.add_argument("--to", type=Path, metavar="FILE.mid", help="all of a recording, as MIDI")
    look_.add_argument("--one", type=float, metavar="SECOND", help="where some bar of it begins")
    look_.add_argument("--bpm", type=float, help="its tempo, more or less")
    look_.add_argument("--whole", action="store_true", help="it is one who plays alone, or a stem")
    near = act.add_parser("zoom", help="how loud some files are at each moment, and their pitch")
    near.add_argument("files", type=Path, nargs="+", help="as many as you like: stems/*.flac")
    near.add_argument("--at", nargs="+", metavar="TIME", help="72.5, or 1:12.5 1:14, not all of it")
    near.add_argument("--bars", nargs="+", metavar="BAR",
                      help="of a piece made here: a bar, first and last, or a section")  # fmt: skip
    spot = act.add_parser("spot", help="find the cuts of a film and the tempo that they fall on")
    spot.add_argument("film", type=Path)
    spot.add_argument("--bpm", type=float, nargs="+", default=[70, 160], metavar="N",
                      help="near this tempo, or between two")  # fmt: skip
    spot.add_argument("--beats", type=int, default=4, help="beats in a bar")
    spot.add_argument("--at", type=float, nargs="+", default=[], metavar="SECOND",
                      help="where something happens that is no cut")  # fmt: skip
    spot.add_argument("--without", type=int, nargs="+", default=[], metavar="CUT",
                      help="cuts that do not matter, by their number")  # fmt: skip
    spot.add_argument("--picture", type=Path, help="what is seen after each cut, as a PNG")
    tell = act.add_parser("hear", help="write down the beat, chords, tune and form of a recording")
    tell.add_argument("files", type=Path, nargs="+", metavar="file",
                      help="several together take less than one by one")  # fmt: skip
    tell.add_argument("--one", type=float, metavar="SECOND", help="where some bar begins")
    tell.add_argument("--bpm", type=float, help="its tempo, more or less")
    tell.add_argument("--whole", action="store_true", help="quickly, and without taking it apart")
    four = act.add_parser(
        "apart", help="take a recording apart: drums, bass, voice and the rest, in mono"
    )
    four.add_argument("file", type=Path)
    four.add_argument(
        "--to",
        type=Path,
        metavar="FOLDER",
        help="where to put NAME-parts, beside the file unless told",
    )
    sung = act.add_parser("hum", help="write down a tune that somebody hums, sings or whistles")
    sung.add_argument("file", type=Path)
    sung.add_argument("--bpm", type=float, help="its tempo, more or less")
    sung.add_argument("--beats", type=int, choices=(3, 4), help="in a bar: a waltz has 3")
    sung.add_argument("--one", type=float, metavar="SECOND", help="where some bar begins")
    sung.add_argument("--key", default="", help="as 'D minor'")
    sung.add_argument("--song", type=Path, metavar="NAME.py", help="write a first arrangement")
    look = act.add_parser("find", help="instruments and patches whose path holds every word")
    look.add_argument("words", nargs="*")
    look.add_argument("--sounds", nargs="+", metavar="WORD", help="dark slow wide: best first")
    look.add_argument(
        "--like",
        metavar="NAME",
        help="nearest to this one, to a note in a file, or to a stroke of a recording, FILE@SECOND",
    )
    look.add_argument("--many", type=int, help="how many: 20 by their sound, or all by their name")
    show = act.add_parser(
        "show",
        help="keys, switches, controls and sound of an instrument, or what `fx.echo` takes",
    )
    show.add_argument("name")
    alone = act.add_parser("audition", help="play an instrument alone and measure it")
    alone.add_argument("names", nargs="+", help="as `find` says them; a Surge patch is surge:NAME")
    alone.add_argument("--cc", nargs="+", default=[], metavar="CC=VALUE", help="its `controls`")
    alone.add_argument("--switch", metavar="KEY", help="the keyswitch that is held, C1 or 24")
    check = act.add_parser("check", help="measure an audio file and draw it")
    check.add_argument("file", type=Path)
    check.add_argument("--genre", default="pop", help="disco, techno, jazz: a wrong one says all")
    check.add_argument(
        "--like",
        type=Path,
        metavar="FILE",
        help="against a file, or against a published piece of a style: disco, salsa, funk",
    )
    style = act.add_parser("style", help="what a published piece of a style is like, before yours")
    style.add_argument("name", nargs="*", help="disco: with no name, the ones that there are")
    check.add_argument("--picture", type=Path)
    act.add_parser("habits", help="what the last pieces made here have in common, before the next")
    said = parser.parse_args()
    # A long download or render is followed from a log, line by line.
    if isinstance(sys.stdout, TextIOWrapper):
        sys.stdout.reconfigure(line_buffering=True)
    return bool(globals()[f"_{said.act}"](said))


# Each act loads what it needs and no more: to look for a name takes no studio.


def _setup(said: argparse.Namespace) -> int:
    from levare import install

    return install.main(said.sets)


def _sounds(said: argparse.Namespace) -> bool:
    from levare import sounds

    if said.names:
        return bool(sounds.fetch_all(said.names))
    print("\n".join(sounds.listing()))
    return False


def _run(said: argparse.Namespace) -> None:
    # What comes after the file is for the script, and people say these there.
    asks = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
    asks.add_argument("--only", nargs="+", default=said.only)
    asks.add_argument("--parts", nargs="+", default=said.parts)
    asks.add_argument("--whole", action="store_true", default=said.whole)
    asks.add_argument("--hold", nargs="?", type=Path, const=True, default=said.hold)
    known, said.more = asks.parse_known_args(said.more)
    if known.hold and (known.only or known.parts):
        raise LevareError("`--hold` is for all of the piece: some bars of it have their own mix")
    if known.only or known.parts:
        _cut(known.only, known.parts)
    if known.whole or known.hold:
        from levare import session

        session.WHOLE, session.HOLD = known.whole, known.hold
    try:
        _left(said)
    except AwayError as lost:
        # At once, and not one more each time that it is run.
        raise AwayError({*lost.names, *_named(said.song)}) from None


def _named(song: Path) -> set[str]:
    """The libraries that are not here, of the instruments that a song file names."""
    from levare.drums import KITS
    from levare.engine import SOUNDS, find

    text, gone = song.read_text() if song.is_file() else "", set[str]()
    asked = re.findall(r'(?:Drums\([^)"]*|:\s*)"([\w-]+)"', text)  # a kit, or a piece of another
    kits = [KITS[kit][0].name for kit in asked if kit in KITS]
    for name in (*re.findall(r'Sfz\(\s*"([^"]+)"', text), *kits):
        try:
            find(name, SOUNDS, ".sfz")
        except AwayError as lost:
            gone |= set(lost.names)
        except LevareError:
            continue  # it will say so itself when it gets there
    return gone


def _cut(where: list[str], parts: list[str]) -> None:
    """Whatever the file produces is some bars of it, in a folder inside its own."""
    from levare import feel, session
    from levare.excerpt import only

    produce = session.produce

    def some(song: Any, desk: Any, folder: Path | str, lead: Any = (), **more: Any) -> bool:
        song, desk = only(song, desk, where, parts)
        for whole in ("film", "loop", "cues"):
            more.pop(whole, None)
        heard = [part for part in feel.leads(lead) if part in song.tracks]
        return produce(song, desk, Path(folder) / "only", heard, **more)

    session.produce = some  # type: ignore[assignment]


def _left(said: argparse.Namespace) -> dict[str, Any]:
    """Runs a song file, and hands over what it left written."""
    import runpy

    sys.argv = [str(said.song), *getattr(said, "more", ())]  # as python does it
    if str(said.song) == "-":
        sys.path.insert(0, "")
        left: dict[str, Any] = {"__name__": "__main__"}
        exec(compile(sys.stdin.read(), "<stdin>", "exec"), left)  # noqa: S102
        return left
    if not said.song.is_file():
        raise LevareError(f"there is no {said.song}")
    if said.song.suffix != ".py":
        raise LevareError(f"{said.song} is not a song file, which is written in Python")
    # So that a song can import what lies beside it.
    sys.path.insert(0, str(said.song.resolve().parent))
    return runpy.run_path(str(said.song), run_name="__main__")


def _feel(said: argparse.Namespace) -> None:
    from levare import mix, session

    read = []

    def feel(song: Any, *about: Any, **more: Any) -> bool:
        read.append(song)
        return session.read(song, *about, **more)

    def bare(song: Any) -> None:
        feel(song, mix.Desk({name: mix.Channel() for name in song.tracks}), ".")

    session.produce = feel
    _alone(_left(said), read, said.song, bare)


def _alone(left: dict[str, Any], seen: list[Any], file: Path, look: Callable[[Any], Any]) -> None:
    """Looks at the song of a file that is not finished, and never calls `produce`."""
    from levare.score import Song

    songs = {id(what): what for what in left.values() if isinstance(what, Song)}
    if seen or len(songs) == 1:
        for song in () if seen else songs.values():
            look(song)
        return
    raise LevareError(f"{file} never calls produce, that says which song is its own")


def _see(said: argparse.Namespace) -> None:
    from levare import midi, page, session

    shown = []

    def show(song: Any, *_: Any, **__: Any) -> bool:
        print(page.page(song, *page.place(song, said.where), said.parts))
        shown.append(song)
        return True

    if said.song.suffix.lower() == ".py":
        session.produce = show
        _alone(_left(said), shown, said.song, show)
        return
    if said.song.suffix.lower() in (".mid", ".midi"):
        song = midi.read(said.song)
        if midi.loose(song):
            print("played with no click: its bars and its beats are not those of the music")
    else:
        from levare.dictation import take
        from levare.tape import keep_the_room

        keep_the_room()
        _of_a_part(said, said.song)
        song = take(said.song, said.one, said.bpm, said.whole, _going)
        if said.to:
            said.to.write_bytes(midi.whole(song))
            print(said.to)
    show(song)


def _zoom(said: argparse.Namespace) -> None:
    from levare import files, loupe, midi

    if missing := [str(path) for path in said.files if not path.is_file()]:
        raise LevareError(f"there is no {', '.join(missing)}")
    if said.at and said.bars:
        raise LevareError("say --at or --bars, and not both")
    score = None if said.at else midi.beside(said.files[0])
    if said.bars and not score:
        raise LevareError(f"no score is beside {said.files[0]} to count its bars: say --at instead")
    if score:
        grid = loupe.by_bars(score, said.bars or [])
    elif said.at:
        begin, *end = map(loupe.moment, said.at)
        grid = loupe.by_seconds(begin, end[0] if end else begin + 0.5)
    else:
        grid = loupe.by_seconds(0, max(map(files.lasts, said.files)))
    print(loupe.look(said.files, grid))


def _spot(said: argparse.Namespace) -> None:
    from levare import film

    if len(said.bpm) > 2:
        raise LevareError("--bpm takes a tempo, or the lowest and the highest")
    pace = (min(said.bpm), max(said.bpm)) if len(said.bpm) == 2 else said.bpm[0]
    seen = film.spot(said.film, pace, said.beats, said.at, said.without)
    print(seen)
    if said.picture:
        print(f"\n{film.sheet(seen, said.picture)}")


def _of_a_part(said: argparse.Namespace, file: Path) -> None:
    """A stem is one who plays alone, and the score of its piece says its tempo."""
    from levare import midi, own

    if file.resolve().parent.name != "stems" and not file.resolve().parent.name.endswith("-parts"):
        return
    said.whole = True
    if own.score(file):  # and all of its beats
        return
    score = midi.beside(file)
    if score and said.bpm is None and said.one is None:
        said.bpm, said.one = score.bpm, 0.0
        print(f"[stem] heard alone, at the {score.bpm:g} bpm of its piece", file=sys.stderr)


def _going(done: str) -> None:
    print(f"[apart] {done}", file=sys.stderr)


def _hear(said: argparse.Namespace) -> None:
    from levare import own
    from levare.hear import hear
    from levare.tape import keep_the_room

    keep_the_room()
    if len(said.files) > 1 and (said.one is not None or said.bpm is not None):
        raise LevareError("--one and --bpm are of one recording, and here there are several")
    for file in said.files:
        this = argparse.Namespace(**vars(said))
        _of_a_part(this, file)
        score = own.score(file) if this.one is None and this.bpm is None else None
        if score:
            print(
                "[score] its own is beside it, and says the beats and the bars. A copy of the file"
                " somewhere else is heard as anybody would",
                file=sys.stderr,
            )
        found = hear(file, None, this.one, this.bpm, this.whole, _going, score).told()
        print(f"== {file}\n{found}\n" if len(said.files) > 1 else found, flush=True)


def _apart(said: argparse.Namespace) -> None:
    from levare.apart import written

    print("\n".join(written(said.file, said.to or said.file.parent, _going)))


def _hum(said: argparse.Namespace) -> None:
    from levare.hum import hum

    found = hum(said.file, bpm=said.bpm, beats=said.beats, one=said.one, key=said.key)
    print(found.told())
    if said.song:
        from levare.sketch import sketch

        key = f"{found.key.letter} {found.key.name}"
        sketch(said.song, said.file.name, found.bpm, found.beats, key, found.line, found.chords)
        print(f"\n{said.song} plays it: levare run {said.song}")


HEARD = "bright quick held tail noise bell rough moves wide touch"  # the digits of the atlas
# What people ask for under a name that no instrument has, and what does that here: its words, and
# how it sounds.
MADE_OF = {
    "alegre": ("conga", ""),
    "apito": ("ball whistle", ""),
    "audience": ("applause", ""),
    "balalaika": ("strumstick", ""),
    "bodhran": ("frame drum", ""),
    "bombo": ("bass drum", ""),
    "bouzouki": ("strumstick", ""),
    "braam": ("brass", "aggressive held dark"),
    "cafe": ("people", ""),
    "caixa": ("marching", ""),
    "campana": ("cowbell", ""),
    "castanets": ("claves", ""),
    "castañuelas": ("claves", ""),
    "cavaquinho": ("ukulele", ""),
    "celesta": ("music box", ""),
    "celeste": ("music box", ""),
    "charango": ("ukulele", ""),
    "chocalho": ("shaker", ""),
    "cicadas": ("crickets", ""),
    "cimbalom": ("dulcimer", ""),
    "cittern": ("spanish guitar", ""),
    "clavinet": ("clavisynth", ""),
    "concertina": ("concert accordion", ""),
    "crotales": ("glockenspiel", ""),
    "crowd": ("people", ""),
    "cuatro": ("ukulele", ""),
    "dobro": ("pluck", "bright expressive"),
    "drop": ("bass", "dark long"),
    "euphonium": ("tuba", ""),
    "felt": ("upright piano", ""),
    "fiddle": ("violin", ""),
    "flauta": ("flute", ""),
    "flugel": ("trumpet", "dark soft"),
    "flugelhorn": ("trumpet", "dark soft"),
    "footstep": ("steps", ""),
    "footsteps": ("steps", ""),
    "gaita": ("bagpipe", ""),
    "gamelan": ("gong", ""),
    "ganza": ("shaker", ""),
    "guacharaca": ("guiro", ""),
    "guira": ("guiro", ""),
    "güiro": ("guiro", ""),
    "handclap": ("claps", ""),
    "handpan": ("hang", ""),
    "hurdy": ("button accordion", ""),
    "kora": ("folk harp", ""),
    "laud": ("spanish guitar", ""),
    "llamador": ("conga", ""),
    "lute": ("spanish guitar", ""),
    "lyre": ("folk harp", ""),
    "mandolin": ("strumstick", ""),
    "maraca": ("shaker", ""),
    "maracas": ("shaker", ""),
    "mellotron": ("string machine", ""),
    "melodica": ("accordion", ""),
    "mug": ("knock", ""),
    "mugs": ("knock", ""),
    "murmur": ("people", ""),
    "oud": ("spanish guitar", ""),
    "palmas": ("body", ""),
    "pandeiro": ("tambourine", ""),
    "quena": ("recorder", ""),
    "repinique": ("tom", ""),
    "requinto": ("spanish guitar", ""),
    "santur": ("dulcimer", ""),
    "screech": ("lead", "aggressive rough bright"),
    "shamisen": ("koto", ""),
    "shawm": ("oboe", ""),
    "solina": ("string machine", ""),
    "steelpan": ("steel drum", ""),
    "stinger": ("fx", "percussive ringing"),
    "surdo": ("bass drum", ""),
    "tabla": ("bongos", ""),
    "tabor": ("frame drum", ""),
    "tambora": ("bass drum", ""),
    "tamborim": ("bongos", ""),
    "tankard": ("knock", ""),
    "timbal": ("conga", ""),
    "timbale": ("conga", ""),
    "timbales": ("conga", ""),
    "traffic": ("city", ""),
    "tsimbl": ("dulcimer", ""),
    "tumbadora": ("conga", ""),
    "wurlitzer": ("rhodes", ""),
    "zurna": ("oboe", ""),
}


BANDS = (  # the styles that have a module of their own
    (
        {"salsa", "mambo", "montuno", "guaracha", "tumbao"},
        "clave",
        "the hands, the piano and the bass, percussion(DRUMS, BEAT, BARS, PART), "
        'montuno(TRACK, BEAT, CHORDS), tumbao(TRACK, BEAT, CHORDS), Master(genre="latin")',
    ),
    (
        {"metal", "thrash", "djent", "metalcore"},
        "heavy",
        'two guitars that mute with the palm, guitars(song, low="D2"), its '
        '.riff(BEAT, "x6 Eb/2 x4 F/4") and its .channels(), through fx.high_gain()',
    ),
    (
        {"flamenco", "bulerias", "solea", "tangos", "alegrias", "siguiriya", "sevillanas"},
        "compas",
        "palmas(song, BEAT, TIMES, PALO), rasgueo(TRACK, BEAT, CHORDS, PALO), cajon, tremolo",
    ),
    (
        {"bigband", "swing"},
        "band",
        "harmony([ALTO, TENOR, ...], BEAT, LINE, CHORDS), brass(TRUMPETS, TROMBONES, ...), catch",
    ),
    (
        {"jazz", "swing", "bebop"},
        "trio",
        "a bass and a left hand, TRACK.line(BEAT, walk(CHORDS, KEY)), "
        "comp(TRACK, BEAT, CHORDS, KEY), four(GUITAR, BEAT, CHORDS)",
    ),
)


def _who_plays(style: str) -> list[str]:
    """The people here that play a style, and the master that knows it: a name for no instrument."""
    from levare import pieces
    from levare.drums import grooves
    from levare.guitarist import STYLES

    out, some = [], []
    with suppress(LevareError, OSError):  # the drummers are not here
        some = grooves(style)
        some = [one for one in some if style in re.split("[/-]", one["style"])] or some
    if some:
        long = max(some, key=lambda one: float(one["duration"]))
        bars = round(float(long["duration"]) * float(long["bpm"]) / 240)
        slow, fast = (end(int(one["bpm"]) for one in some) for end in (min, max))
        out.append(
            f'drums: grooves("{style}"), {len(some)} human performances, {slow} to {fast} bpm. '
            f"The longest, {bars} bars at {long['bpm']}: "
            f'd.groove("{long["midi_filename"]}", BEAT, BEATS)'
        )
    if style in STYLES:
        out.append(f'guitar: pick(TRACK, BEAT, CHORDS, "{style}")')
    out += [f"by `levare.{module}`: {what}" for words, module, what in BANDS if style in words]
    if named(style) in SLOPES:
        how = f'like="{style}"), at -14 LUFS' if pieces.of(style) else f'genre="{style}")'
        out.append(f"master: Master({how}")
    return out


def _keyed(words: list[re.Pattern[str]], but: set[str]) -> list[str]:
    """The instruments of percussion with keys that are called so, by what their files say: a cymbal
    that is bowed has no other name than the rest of the cymbal."""
    from levare.engine import SOUNDS, instruments
    from levare.sfz import inspect

    out = []
    for path, name in instruments(SOUNDS, ".sfz").items():
        text = path.read_text(errors="replace").lower()
        if name in but or not all(word.search(text) for word in words):
            continue
        some = {piece.lower() for piece in inspect(path)["pieces"].values()}
        if any(all(word.search(piece) for word in words) for piece in some):
            out.append(name)
    return out


def _digits(names: list[str]) -> list[str]:
    """The names, each with how it sounds beside it if that was measured. It reads the atlas by
    itself: numpy takes longer to load than all the rest of a search."""
    with ZipFile(Path(__file__).parent / "data" / "atlas.npz") as kept:

        def table(name: str) -> bytes:
            said = kept.read(f"{name}.npy")
            return said[10 + int.from_bytes(said[8:10], "little") :]  # after its header

        every = table("names").decode("utf-32-le").split("\n")
        digits = table("digits")
    # Column by column, as they are kept: a digit of each instrument, and then the next digit.
    known = {name: "".join(map(str, digits[at :: len(every)])) for at, name in enumerate(every)}
    out = [f"{name}  {known[name]}" if name in known else name for name in names]
    if any(name in known for name in names):
        out.insert(0, f"The digits, 0 to 9: {HEARD}. `--sounds dark slow` sorts them")
    return out


def _instead(word: str) -> str:
    """How to look for what does it here under another name."""
    called, sounds = MADE_OF[word]
    return f"levare find {called}{' --sounds ' * bool(sounds)}{sounds}"


def _find(said: argparse.Namespace) -> None:
    from levare.drums import GM
    from levare.engine import PATCHES, SOUNDS, away, instruments

    if said.like and "@" in said.like:
        _find_near(said)
        return
    if said.sounds or said.like:
        from levare import atlas

        some = (
            atlas.like(said.like, said.words)
            if said.like
            else atlas.search(said.words, " ".join(said.sounds))
        )
        print(atlas.table(some := some[: said.many or 20]))
        _away([place.name for place in some])
        return
    words = [word.lower() for word in said.words]
    names = [
        f"{mark}{name}"
        for root, suffix, mark in ((SOUNDS, ".sfz", ""), (PATCHES, ".fxp", "surge:"))
        for name in (*instruments(root, suffix).values(), *away(root).values())
    ]
    # At the start of a word if there is any there: a rim is no marimba, and a hat no what.
    begins = [re.compile(rf"(?<![a-z]){re.escape(word)}") for word in words]
    between = r"(?<=[a-z])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])"
    apart = {name: re.sub(between, " ", name).lower() for name in names}
    found = [name for name in names if all(word.search(apart[name]) for word in begins)]
    found = found or [name for name in names if all(word in name.lower() for word in words)]
    keyed = _keyed(begins, set(found)) if words else []
    people = {word: lines for word in words if len(word) > 3 and word not in MADE_OF
              if (lines := _who_plays(word))}  # fmt: skip
    if people:
        print("\n".join(line for word, lines in people.items()
                        for line in (f"{word} is a style.", *lines)))  # fmt: skip
        if not found:
            return
        print("\nAnd by that name:")
    if words and names and not found and (pieces := {*words, "_".join(words)} & GM.keys()):
        raise LevareError(
            f"no instrument is called {' '.join(words)}: it is a piece of a kit. "
            f'Drums(song, "vintage").hit("{pieces.pop()}", BEAT, VELOCITY)'
        )
    if words and names and not found and not keyed:
        asked = " ".join(words)
        if near := [word for word in words if word in MADE_OF]:
            for word in near:
                print(f"nothing is called {word}. What does it here, by {_instead(word)}:")
                called, sounds = MADE_OF[word]
                said.words, said.sounds = called.split(), sounds.split()
                _find(said)
            return
        ones = [re.compile(rf"(?<![a-z]){re.escape(word.removesuffix('s'))}") for word in words]
        found = [name for name in names if all(one.search(apart[name]) for one in ones)]
    if words and names and not found and not keyed:
        # The nearest have the word that fewest of them have.
        there = [{name for name in names if word.search(apart[name])} for word in begins]
        worth = {name: sum(1 / len(some) for some in there if name in some) for name in names}
        found = sorted(filter(worth.get, names), key=lambda name: -worth[name])[: said.many or 20]
        if not found:
            raise LevareError(
                f"nothing is called {asked}. Ask by sound: levare find WORD --sounds dark slow"
            )
        print(f"nothing is called all of that: {asked}. The nearest:")
    if found and len(words) > 1 and all(name.startswith("surge:") for name in found):
        # One word too many, and what was recorded does not show.
        played = {word: sum(bool(one.search(apart[name])) and not name.startswith("surge:")
                            for name in names) for word, one in zip(words, begins, strict=True)
                 if word != "surge"}  # fmt: skip
        if more := [f"`levare find {word}` has {many}" for word, many in played.items() if many]:
            print(f"These are synths. Of recorded instruments, {' and '.join(more)}.")
    for line in _digits(found[: said.many]):
        print(line)
    if said.many and len(found) > said.many:
        print(f"and {len(found) - said.many} more")
    _away(found[: said.many])
    for word in filter(MADE_OF.get, words):
        print(f"What does a {word} here too: {_instead(word)}")
    if keyed:
        print("\n".join(["Some keys of these are that, and `levare show` says which:", *keyed]))
    return


def _away(names: list[str]) -> None:
    """Which of these are not here, and how to have them."""
    from levare import sounds

    gone = set(sounds.lacking())
    if some := sorted({name.split("/")[0] for name in names} & gone):
        print(f"What begins with {' or '.join(some)} is in {sounds.bring(some)}")
        if coming := [name for name in some if sounds.coming(name)]:
            print(f"On its way already: {', '.join(coming)}")


def _code(name: str) -> str:
    """What `fx.echo` or `Track.fall` takes and does, all that `score.Track` has, or all the
    functions of `fx`. Nothing, if no module of Levare is called so."""
    folder = Path(__file__).parent
    module, *way = name.removeprefix("levare.").split(".")
    if way and module[:1].isupper():  # `Track.fall`: whoever writes it knows the class and no more
        homes = (
            one for one in sorted(folder.glob("*.py")) if f"\nclass {module}" in one.read_text()
        )
        if home := next(homes, None):
            module, way = home.stem, [module, *way]
    if not module.isidentifier() or not (folder / f"{module}.py").exists():
        return ""
    here: Any = import_module(f"levare.{module}")
    said = module
    for step in way:
        if step not in (there := _public(here)):
            near = get_close_matches(step, there, 3) or sorted(there)
            raise LevareError(f"levare.{said} has no `{step}`: it has {', '.join(near)}")
        here, said = there[step], f"{said}.{step}"
    whole = [_told(said, here, not isinstance(here, type))] if way else []
    inside = _public(here) if not way or isinstance(here, type) else {}
    return "\n".join(whole + [_told(f"{said}.{one}", what, False) for one, what in inside.items()])


def _public(here: Any) -> dict[str, Any]:
    """What is called in a module or in a class, and was written there."""
    home = here.__module__ if isinstance(here, type) else here.__name__
    return {
        name: what
        for name, what in vars(here).items()
        if callable(what)
        and what.__module__ == home
        and not name.startswith("_")
        and not (isinstance(what, type) and issubclass(what, Exception))
    }


def _told(name: str, what: Any, whole: bool) -> str:
    """A line with what it takes, and the first paragraph of what it does, or all of them."""
    from inspect import getdoc, signature

    takes: list[str] = []
    with suppress(ValueError):  # a list with a name of its own does not say
        takes = [_taken(one) for one in signature(what).parameters.values() if one.name != "self"]
    said = (getdoc(what) or "").split("\n\n")
    does = " ".join(" ".join(said if whole else said[:1]).split())
    if does.startswith(f"{what.__name__}("):  # what a dataclass says when nobody wrote it
        does = ""
    return f"{name}({', '.join(takes)})" + f": {does}" * bool(does)


def _taken(one: Any) -> str:
    """A parameter as whoever calls writes it, and what it is when nobody does."""
    stars = {one.VAR_POSITIONAL: "*", one.VAR_KEYWORD: "**"}.get(one.kind, "")
    what = "" if one.default is one.empty else f"={one.default!r}"
    return f"{stars}{one.name}{'=...' if '<' in what or len(what) > 60 else what}"


def _find_near(said: argparse.Namespace) -> None:
    from levare import near
    from levare.engine import PATCHES, SOUNDS, instruments
    from levare.score import NAMES

    if not (stroke := near.said(said.like)):
        raise LevareError(f"{said.like!r}: a stroke of a recording is FILE@SECOND or FILE@FROM-TO")
    names = [
        f"{mark}{name}"
        for root, suffix, mark in ((SOUNDS, ".sfz", ""), (PATCHES, ".fxp", "surge:"))
        for name in instruments(root, suffix).values()
        if all(word.lower() in f"{mark}{name}".lower() for word in said.words)
    ]
    if not names:
        raise LevareError(f"no instrument is called {' '.join(said.words)}")
    key, found = near.near(stroke, names)
    print("no note in it" if key is None else f"its note: {NAMES[key % 12]}{key // 12 - 1}")
    print(near.table(found[: said.many or 12]))


def _synth(name: str) -> bool:
    """Whether it is a synth patch: it says so, or it is one and no sampler is called that."""
    from levare import engine

    if name.startswith("surge:"):
        return True
    try:
        engine.find(name, engine.SOUNDS, ".sfz")
        return False
    except AwayError:  # it is one all the same
        return False
    except LevareError:
        pass
    with suppress(LevareError):
        engine.find(name, engine.PATCHES, ".fxp")
        return True
    return False


def _show(said: argparse.Namespace) -> None:
    from levare import atlas, engine
    from levare.sfz import ALWAYS, inspect, ranges, sounding
    from levare.tongue import brother
    from levare.wheel import voices

    if code := _code(said.name):
        print(code)
        return
    if _synth(said.name):
        path = engine.find(said.name.removeprefix("surge:"), engine.PATCHES, ".fxp")
        name = f"surge:{path.relative_to(engine.PATCHES)}"
        print(f"{name}\nkeys: all of them, and it has no switches\nplays: {voices(path)}")
    else:
        path = engine.find(said.name, engine.SOUNDS, ".sfz")
        name = engine.instruments(engine.SOUNDS, ".sfz")[path]
        facts = inspect(path)
        print(path.relative_to(engine.SOUNDS), f"{facts['regions']} regions")
        # As they are written: it may be an octave away from what its file says, and that is undone.
        moved = engine.facts(engine.Sfz(name))["octave"] if facts["keys"] else 0
        print("keys:", ranges({key - moved for key in facts["keys"]}))
        if facts["pieces"]:
            runs: list[tuple[list[int], str]] = []
            for key, piece in sorted(facts["pieces"].items()):
                if runs and runs[-1][1] == piece and runs[-1][0][-1] == key - 1:
                    runs[-1][0].append(key)
                else:
                    runs.append(([key], piece))
            told = (f"{ranges({k - moved for k in some})} {what or '-'}" for some, what in runs)
            print("pieces:", ", ".join(told))
        if struck := brother(path):
            print(f'short notes: Sfz("{path.stem}", short="{struck.stem}")')
        print("keyswitches:", facts["switches"] or "none")
        there = {switch: sounding(path, switch) for switch in facts["switches"]}
        if any(keys != facts["keys"] for keys in there.values()):
            for switch, keys in there.items():
                now = ", until another is asked for" * (switch == facts["switched"])
                print(f"  {switch} plays {ranges({key - moved for key in keys})}{now}")
        told = (
            f"{cc} {name} ({facts['starts'].get(cc, 0)})" for cc, name in facts["controls"].items()
        )
        print("controls:", ", ".join(told) or "none")
        if other := sorted(facts["answers"] - {*facts["controls"], *ALWAYS}):
            print("also answers to CC", ", ".join(map(str, other)))
    if place := next((place for place in atlas.places() if place.name == name), None):
        print(atlas.table([place]))


def _audition(said: argparse.Namespace) -> None:
    from levare.audition import report
    from levare.engine import Sfz, Surge
    from levare.score import pitch

    switch = None
    try:
        controls = tuple((int(a), int(b)) for a, b in (one.split("=") for one in said.cc))
        if said.switch:
            switch = int(said.switch) if said.switch.isdecimal() else pitch(said.switch)
    except ValueError:
        raise LevareError("--cc takes 100=115, and --switch a key: C1 or 24") from None
    failed = []
    for name in said.names:
        synth = _synth(name)
        if synth and (controls or switch is not None):
            raise LevareError(f"{name} is a synth: --cc and --switch are for samplers")
        try:
            print(report(Surge(name.removeprefix("surge:")) if synth
                         else Sfz(name, switch, controls)))  # fmt: skip
        except LevareError as error:
            failed.append(f"{name}: {error}")
    if failed:
        raise LevareError("\n".join(failed))


def _style(said: argparse.Namespace) -> None:
    from levare import pieces

    if said.name:
        name = " ".join(said.name)
        print("\n".join([*pieces.told(pieces.beside(name)), *_who_plays(name.lower())]))
        return
    for piece in pieces.pieces():
        print(f"{', '.join(piece.styles)}: {piece.name}, by {piece.by}")


def _habits(_: argparse.Namespace) -> None:
    from levare.habits import told

    print(told())


def _changed(file: Path) -> Path | None:
    """The song file that was written after this was made from it, if there is one. A copy that was
    put away of the one that it was made from is no change."""
    from levare.files import named

    folder, made, old = file.resolve().parent, file.stat().st_mtime, {b""}
    songs = [*folder.glob("*.py"), *folder.parent.glob("*.py")]
    for song in sorted(songs, key=lambda one: one.stat().st_mtime):
        text = song.read_bytes()
        if song.stat().st_mtime <= made:
            old.add(text)
        elif text not in old:
            titles = re.findall(r'\bSong\(\s*"([^"]+)"', text.decode(errors="replace"))
            if file.stem in map(named, titles):
                return song
    return None


def _check(said: argparse.Namespace) -> bool:
    from levare import aim, apart, character, ear, files
    from levare.aside import Task, alone, tasks
    from levare.groove import against, groove, least
    from levare.loudness import moved, moves
    from levare.own import score
    from levare.pieces import beside
    from levare.tape import keep_the_room

    keep_the_room()
    audio, written = files.taped(said.file), score(said.file)
    bar = written.beats_per_bar if written else 0
    to = aim.of_file(said.like) if said.like else aim.of_genre(said.genre)
    likened = said.like and character.ready()
    piece = beside(str(said.like)) if said.like and not said.like.is_file() else None
    measured = alone(lambda: ear.measure(said.file, to, audio=audio))

    def grooves(theirs: Any) -> list[Any]:
        return [alone(lambda: groove(theirs, wide=whole)), alone(lambda: groove(audio, bar=bar))]

    much = 0.0
    if piece:
        listened = character.listening(audio) if likened else Task[Any]([], lambda _: None)
        beat = alone(lambda: groove(audio, bar=bar))
        found, own, *yours = tasks([measured, listened, beat])
        its, beats = piece.like, [piece.groove, *yours]
        much = (to.levels or {})["moves"]
    elif likened:
        from levare.hear import bare

        whole = files.taped(said.like)
        theirs = bare(said.like, whole, say=_going)
        some = (character.listening(theirs), character.listening(audio))
        found, its, own, *beats = tasks([measured, *some, *grooves(theirs)])
        much = moves(theirs)
    elif said.like:
        whole = files.taped(said.like)
        found, *beats = tasks([measured, *grooves(whole)])
    else:
        (found,) = tasks([measured])
    if song := _changed(said.file):
        print(f"[warn] file: {song} changed after this was made: run it, or these are old numbers")
    for finding in found:
        print(f"[{finding.level:4}] {finding.check}: {finding.said}")
    if likened:
        print("\n".join(["", *character.against(its, own)]))
        less = moves(audio)
        places = f"more than {moved(much):.0f} ({moved(less):.0f}) of a hundred"
        print(f"  moves           {much:.1f} dB ({less:.1f}) from quiet to loud, {places}")
    elif said.like:
        print(f"\nWhat compares their character is not here: {apart.BRING}.")
    if said.like and all(beats):
        print("\n".join(["", *against(*beats)]))
    elif said.like:
        print(f"\nIts groove was not compared: it takes {least(bar)} eighths, 8 bars of 4/4 or 6/8."
              " Write the base twice over")  # fmt: skip
    if said.picture:
        from levare.picture import picture

        print(picture(said.file, said.picture, audio=audio, to=to))
    return any(f.level == "fail" for f in found)


if __name__ == "__main__":
    sys.exit(main())
