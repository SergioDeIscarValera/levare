"""TITLE: a first arrangement of SOURCE. All of it is here to be changed."""

import sys

from levare import fx
from levare.breath import breathe
from levare.clay import changes, mould
from levare.drums import Drums
from levare.engine import Sfz
from levare.harmony import voices
from levare.mix import Channel, Desk, Master
from levare.pianist import accompany
from levare.score import Song, chord, voiced
from levare.session import produce

KEY, BPM, BEATS, BARS = "C major", 100, 4, 1
TUNE = "C4:4"
CHORDS = "C"

song = Song("TITLE", BPM, KEY, beats_per_bar=BEATS)
at = song.form(("alone", BARS), ("band", BARS), ("end", 2))
last = CHORDS.split()[-1]

# The tune with a piano, and then once more with everybody.
lead = song.track("lead", Sfz("Tenor Saxophone - Vibrato"), late=8)
for part in ("alone", "band"):
    lead.line(at[part], TUNE, 88)

piano = song.track("piano", Sfz("salamander"))
if BEATS == 4:
    accompany(piano, at["alone"], CHORDS, busy=3, broken=7, high="G4")
    accompany(piano, at["band"], CHORDS, busy=5, low="C3", high="G4")
else:
    hand = [55, 60, 64]
    for start, name in changes(CHORDS, BEATS):
        hand = voiced(name, hand, 50, 72)
        piano.note(at["alone"] + start, chord(name, 2)[0], BEATS, 66)
        for beat in range(1, BEATS):
            piano.strum(at["alone"] + start + beat, hand, 0.8, 58 - 6 * (beat % 2), ms=10)
            piano.strum(at["band"] + start + beat, hand, 0.8, 62 - 6 * (beat % 2), ms=10)

bass = song.track("bass", Sfz("d_smolken_rubner_bass_pizz"), late=5)
steps = " | ".join(["1:1.5! 5:.5 1:1 _:1" if BEATS == 4 else f"1:{BEATS - 1}! 5:1"] * BARS)
bass.line(at["band"], mould(steps, CHORDS, KEY, low="E1", high="A2", beats=BEATS), 84)

violins = song.track("violins", Sfz("ViolinEnsSusVib"), late=-30)
violas = song.track("violas", Sfz("ViolaEnsSusVib"), late=-30)
low, high = voices(CHORDS, ("C3 A4", "G3 E5"), key=KEY, beats=BEATS)
violas.line(at["band"], low, 60, gate=1)
violins.line(at["band"], high, 60, gate=1)

if BEATS == 4:
    drums = Drums(song, "jazz")
    drums.play(at["band"], BARS, kick="x.....x.x.......", snare="....x.......x...", fill=True)
    drums.hit("crash", at["end"], 88)
    drums.hit("kick", at["end"], 90)

song.ritard(at["end"] - BEATS, at["end"], 0.8)
long = 1.5 * BEATS
piano.strum(at["end"], voiced(last, [55, 60, 64]), long, 70, ms=45)
bass.note(at["end"], chord(last, 1)[0], long, 82)
for track, note in ((violas, chord(last, 3)[1]), (violins, chord(last, 4)[0])):
    track.note(at["end"], note, long, 62)

breathe(song, "lead")
breathe(song, "violins", "violas")

desk = Desk(
    channels={
        "lead": Channel(
            heard=9,
            fx=[fx.low_cut(130), fx.compress(-16, 2.5), fx.bell(2000, -5, 0.8)],
            sends={"hall": -9},
        ),
        "piano": Channel(heard=6, pan=-0.2, fx=[fx.low_cut(50)], sends={"hall": -13}),
        "bass": Channel(heard=7, fx=[fx.low_cut(35), fx.compress(-16, 3)]),
        "violins": Channel(heard=4, pan=-0.3, fx=[fx.low_cut(200)], sends={"hall": -7}),
        "violas": Channel(heard=3, pan=0.3, fx=[fx.low_cut(130)], sends={"hall": -7}),
        "kick": Channel(heard=5),
        "snare": Channel(heard=5, pan=0.05, sends={"hall": -14}),
        "hats": Channel(heard=3, pan=0.25),
        "cymbals": Channel(heard=3, pan=-0.2),
        "toms": Channel(heard=4),
    },
    returns={"hall": [fx.space("Musikvereinsaal", predelay=25, low=200, high=8000)]},
    scenes={"alone": -4, "end": -2},
    master=Master(lufs=-15, genre="folk"),
)

if __name__ == "__main__":
    sys.exit(not produce(song, desk, "OUT", lead="lead"))
