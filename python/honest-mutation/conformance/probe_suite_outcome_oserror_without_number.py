# scenario: suite_outcome catches an operating system error that carries no number
# inherits: hd=python/honest-mutation/honest-mutation-capture.hd::suite_outcome -> feature=specs/features/honest-mutation.feature::suite_outcome catches an operating system error that carries no number -> test=python/honest-mutation/conformance/probe_suite_outcome_oserror_without_number.py::probe_suite_outcome_oserror_without_number
"""suite_outcome catches an operating system error that carries no number."""

from honest_mutation.capture import suite_outcome


def probe_suite_outcome_oserror_without_number():
    got = suite_outcome("os_error", None)
    expect = {"observation": "caught", "cause": None}
    return [] if got == expect else [f"os_error without a number: got {got!r}, expected {expect!r}"]
