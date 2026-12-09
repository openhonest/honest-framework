# scenario: print_closing writes the advice to stderr for a nonzero gate status
# inherits: hd=python/honest-mutation/honest-mutation.hd::print_closing -> feature=specs/features/honest-mutation.feature::print_closing writes the advice to stderr for a nonzero gate status -> test=python/honest-mutation/conformance/probe_print_closing_writes_the_advice_to_stderr.py::probe_print_closing_writes_the_advice_to_stderr
"""print_closing writes the advice to stderr for a nonzero gate status."""

import contextlib
import io

import honest_mutation.run as unit


def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")

ADVICE = 'mutate: add a conformance case that catches each survivor above, or declare it equivalent with a reason in conformance/mutants_setaside.json. An UNDECIDED mutant is not a survivor and not a catch: its run never finished, so nothing judged it. Give it room to finish, or declare it non-terminating with that reason once someone has looked.'


def probe_print_closing_writes_the_advice_to_stderr():
    bad = []
    for status in (1, 2, 7):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            unit.print_closing(status)
        check(bad, f"status {status}: stderr", err.getvalue(), ADVICE + "\n")
        check(bad, f"status {status}: stdout", out.getvalue(), "")
    return bad
