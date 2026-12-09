# scenario: print_repeat writes the one repeated-identity line to stderr
# inherits: hd=python/honest-mutation/honest-mutation.hd::print_repeat -> feature=specs/features/honest-mutation.feature::print_repeat writes the one repeated-identity line to stderr
"""print_repeat writes the one repeated-identity line to stderr."""

def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")


import contextlib
import io

from honest_mutation.run import print_repeat

_LINE = ("mutate: honest-check \u2014 repeated located identity: the generator produced one located identity more than once, "
         "so the harness cannot tell those changes apart and the gate does not pass.\n")


def probe_print_repeat_line():
    bad = []
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        print_repeat("check")
    check(bad, "stderr", err.getvalue(), _LINE)
    check(bad, "stdout", out.getvalue(), "")
    return bad
