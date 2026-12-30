"""How much memory there is, asked in the way of each system."""

import numpy as np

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


def test_what_is_held_is_seen():
    assert system.free() > 1 << 20
    system.count_again()
    before = system.held()
    some = np.ones(8 << 20)
    assert system.held() - before > 50 << 20
    assert system.most_held() - before > 50 << 20
    del some
