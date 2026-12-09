# scenario: print_module says on stderr that a worker cleanup failed when the run was stopped
# inherits: hd=python/honest-mutation/honest-mutation.hd::print_module -> feature=specs/features/honest-mutation.feature::print_module says on stderr that a worker cleanup failed when the run was stopped -> test=python/honest-mutation/conformance/probe_print_module_says_a_worker_cleanup_failed.py::probe_print_module_says_a_worker_cleanup_failed
"""print_module says on stderr that a worker cleanup failed when the run was stopped."""

import contextlib
import io

import honest_mutation.run as unit


def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")

EMPTY = {"caught": 0, "set_aside": 0, "undeclared": [], "undecided": [], "unspliced": [], "total": 0}
NOTHING_UNPARSED = {"unparsed": []}


def streams(**given):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        unit.print_module("m", {"observation": "survived", "cause": None}, given.get("tally", EMPTY), NOTHING_UNPARSED, given.get("reasons", {}), given.get("stopped"))
    return out.getvalue(), err.getvalue()


def probe_print_module_says_a_worker_cleanup_failed():
    bad = []
    line = "mutate: honest-m \u2014 a worker cleanup failed, so the gate does not pass.\n"
    out, err = streams(stopped="harness_fault")
    check(bad, "stopped: stderr", err, line)
    check(bad, "stopped: stdout is the count line only", out, "mutate: honest-m \u2014 0 caught, 0 set aside, 0 undeclared, 0 undecided of 0 mutants\n")
    out, err = streams(stopped=None)
    check(bad, "not stopped: stderr", err, "")
    check(bad, "not stopped: stdout is the same", out, "mutate: honest-m \u2014 0 caught, 0 set aside, 0 undeclared, 0 undecided of 0 mutants\n")
    return bad
