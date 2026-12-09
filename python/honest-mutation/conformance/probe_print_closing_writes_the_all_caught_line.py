# scenario: print_closing writes the all-caught line to stdout for gate status 0
# inherits: hd=python/honest-mutation/honest-mutation.hd::print_closing -> feature=specs/features/honest-mutation.feature::print_closing writes the all-caught line to stdout for gate status 0 -> test=python/honest-mutation/conformance/probe_print_closing_writes_the_all_caught_line.py::probe_print_closing_writes_the_all_caught_line
"""print_closing writes the all-caught line to stdout for gate status 0."""

import contextlib
import io

import honest_mutation.run as unit


def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")


def probe_print_closing_writes_the_all_caught_line():
    bad = []
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        got = unit.print_closing(0)
    check(bad, "answer", got, None)
    check(bad, "stdout", out.getvalue(), "mutate: every mutant is caught or declared equivalent \u2014 the suite is mutation-adequate.\n")
    check(bad, "stderr", err.getvalue(), "")
    return bad
