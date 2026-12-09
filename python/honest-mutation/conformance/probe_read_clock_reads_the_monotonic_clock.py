# scenario: read_clock reads the monotonic clock
# inherits: hd=python/honest-mutation/honest-mutation.hd::read_clock -> feature=specs/features/honest-mutation.feature::read_clock reads the monotonic clock -> test=python/honest-mutation/conformance/probe_read_clock_reads_the_monotonic_clock.py::probe_read_clock_reads_the_monotonic_clock
"""read_clock reads the monotonic clock."""

import time

import honest_mutation.run as unit


def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")


def probe_read_clock_reads_the_monotonic_clock():
    bad = []
    first = unit.read_clock()
    second = unit.read_clock()
    check(bad, "the second answer is not less than the first", second >= first, True)
    check(bad, "answers are floats", (type(first), type(second)), (float, float))
    answers = iter([5.0, 7.5])
    real = time.monotonic
    time.monotonic = lambda: next(answers)
    try:
        got = [unit.read_clock(), unit.read_clock()]
    finally:
        time.monotonic = real
    check(bad, "the answer is what the monotonic clock says", got, [5.0, 7.5])
    return bad
