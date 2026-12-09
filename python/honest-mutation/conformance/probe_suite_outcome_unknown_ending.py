# scenario: suite_outcome records an unknown ending as a harness fault
# inherits: hd=python/honest-mutation/honest-mutation-capture.hd::suite_outcome -> feature=specs/features/honest-mutation.feature::suite_outcome records an unknown ending as a harness fault -> test=python/honest-mutation/conformance/probe_suite_outcome_unknown_ending.py::probe_suite_outcome_unknown_ending
"""suite_outcome records an unknown ending as a harness fault."""

import errno

from honest_mutation.capture import suite_outcome


def probe_suite_outcome_unknown_ending():
    bad = []
    expect = {"observation": "undecided", "cause": "harness_fault"}
    for ending in ("finished", "RETURNED", ""):
        for number in (None, errno.ENOSPC):
            got = suite_outcome(ending, number)
            if got != expect:
                bad.append(f"{ending!r} errno {number!r}: got {got!r}, expected {expect!r}")
    return bad
