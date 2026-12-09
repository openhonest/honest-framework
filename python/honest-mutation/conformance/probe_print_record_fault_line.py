# scenario: print_record_fault writes the one set-aside record line to stderr
# inherits: hd=python/honest-mutation/honest-mutation.hd::print_record_fault -> feature=specs/features/honest-mutation.feature::print_record_fault writes the one set-aside record line to stderr
"""print_record_fault writes the one set-aside record line to stderr."""

def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")


import contextlib
import io

from honest_mutation.run import print_record_fault

_LINE = ("mutate: honest-check \u2014 set-aside record honest-check/conformance/mutants_setaside.json is malformed or cannot be read, "
         "so the run has no usable approvals and the gate does not pass.\n")


def probe_print_record_fault_line():
    bad = []
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        answer = print_record_fault("check")
    check(bad, "stderr", err.getvalue(), _LINE)
    check(bad, "stdout", out.getvalue(), "")
    check(bad, "answer", answer, None)
    return bad
