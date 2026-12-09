# scenario: read_wall_time reads the wall clock
# inherits: hd=python/honest-mutation/honest-mutation.hd::read_wall_time -> feature=specs/features/honest-mutation.feature::read_wall_time reads the wall clock
"""read_wall_time reads the wall clock."""

import json, os, pathlib, tempfile, time, types
import honest_mutation.run as unit
from _support import canonical

def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")


def probe_read_wall_time_reads_the_wall_clock():
    bad = canonical()
    before = time.time(); got = unit.read_wall_time(); after = time.time()
    check(bad, "a float", isinstance(got, float), True)
    check(bad, "within the call", before <= got <= after, True)
    return bad
