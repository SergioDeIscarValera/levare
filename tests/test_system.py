"""How much memory there is, asked in the way of each system."""

import subprocess
import sys

from levare import system

VM_STAT = """Mach Virtual Memory Statistics: (page size of 16384 bytes)
Pages free:                               100000.
Pages active:                             400000.
Pages inactive:                            30000.
Pages speculative:                          2000.
Pages wired down:                         100000.
"""


def test_what_a_mac_says_is_added_up():
    assert system._free_on_a_mac(VM_STAT) == 132_000 * 16384
    assert system._free_on_a_mac("something else") == 0


SEEN = """
from levare import system
assert system.free() > 1 << 20
system.count_again()
before = system.held()
some = b"x" * (64 << 20)
print(system.held() - before >> 20, system.most_held() - before >> 20)
"""


def test_what_is_held_is_seen():
    """In a process with little of its own, that the system could take back in the meantime."""
    run = [sys.executable, "-c", SEEN]
    said = subprocess.run(run, capture_output=True, text=True, check=True).stdout
    assert all(50 < int(grown) < 80 for grown in said.split()), said
