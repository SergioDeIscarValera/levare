"""What a second run says."""

from levare.news import news

RUN = """[ok  ] tone: -5.5 dB/octave
[ok  ] punch: 11.9 dB
[warn] centre: the left is 3.0 dB over the other side
        verse 1    chorus 9
loud    2443 5566  7676
busy    2131 3256  6666

heard   verse  chorus
piano   9      7       -9.7 LU
bass    5      6       -7.6 LU
- : silent there

[form] verse -19.2  chorus -15.3
[mask] over piano in its own bands: bass 6%
[done] out/it.wav, 1:31 long, in 34 s"""


def test_nothing_new_is_said_in_a_few_lines() -> None:
    assert news(RUN, RUN).splitlines() == [
        "[warn] centre: the left is 3.0 dB over the other side",
        "[done] out/it.wav, 1:31 long, in 34 s",
        "[ok  ] still: tone, punch",
        "[same] 4 rows of digits",
    ]


def test_what_changed_goes_with_the_names_over_it() -> None:
    now = RUN.replace("2443 5566", "2443 5567").replace(
        "9      7       -9.7", "9      8       -9.7"
    )
    now = now.replace("-7.6 LU", "-7.5 LU")  # all of them move a little with the master
    now = now.replace("[ok  ] punch: 11.9 dB", "[warn] punch: 6.1 dB, squashed")
    now = now.replace("[warn] centre: the left is 3.0", "[ok  ] centre: the left is 0.3")
    assert news(RUN, now).splitlines() == [
        "[warn] punch: 6.1 dB, squashed",
        "[ok  ] centre: the left is 0.3 dB over the other side",
        "        verse 1    chorus 9",
        "loud    2443 5567  7676",
        "heard   verse  chorus",
        "piano   9      8       -9.7 LU",
        "[done] out/it.wav, 1:31 long, in 34 s",
        "[ok  ] still: tone",
        "[same] 2 rows of digits",
    ]


def test_another_form_and_a_first_run_are_said_whole() -> None:
    now = RUN.replace("chorus", "bridge")
    said = news(RUN, now)
    assert all(line in said for line in now.splitlines()[3:6] + now.splitlines()[7:10])
    assert news("", RUN).splitlines() == [line for line in RUN.splitlines() if line]
