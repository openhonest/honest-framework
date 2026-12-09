# scenario: wait_tick waits the poll interval and answers NOTHING
# inherits: hd=python/honest-mutation/honest-mutation.hd::wait_tick -> feature=specs/features/honest-mutation.feature::wait_tick waits the poll interval and answers NOTHING -> test=python/honest-mutation/conformance/probe_wait_tick_waits_the_poll_interval.py::probe_wait_tick_waits_the_poll_interval
"""wait_tick waits the poll interval and answers NOTHING."""

import time

import honest_mutation.run as unit


def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")


def probe_wait_tick_waits_the_poll_interval():
    bad, slept = [], []
    real = time.sleep
    time.sleep = lambda seconds: slept.append(seconds)
    try:
        got = unit.wait_tick()
    finally:
        time.sleep = real
    check(bad, "answer", got, None)
    check(bad, "one wait of the short poll interval", slept, [0.002])
    return bad
