# scenario: print_module prints the host's present lines for a passing baseline
# inherits: hd=python/honest-mutation/honest-mutation.hd::print_module -> feature=specs/features/honest-mutation.feature::print_module prints the host's present lines for a passing baseline -> test=python/honest-mutation/conformance/probe_print_module_prints_the_present_lines_for_a_passing_baseline.py::probe_print_module_prints_the_present_lines_for_a_passing_baseline
"""print_module prints the host's present lines for a passing baseline."""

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


TALLY = {"caught": 3, "set_aside": 1, "undeclared": ["a.py:1 undeclared"], "undecided": [{"line": "a.py:2 one", "excused": True, "position": 4}, {"line": "a.py:3 two", "excused": False, "position": 5}],
         "unspliced": ["a.py:9 lost"], "total": 6}
REASONS = {4: "timed out", 5: "memory ceiling"}


def probe_print_module_prints_the_present_lines_for_a_passing_baseline():
    bad = []
    out, err = streams(tally=TALLY, reasons=REASONS)
    check(bad, "stdout", out.split("\n"), [
        "mutate: honest-m \u2014 3 caught, 1 set aside, 1 undeclared, 2 undecided of 6 mutants",
        "  SURVIVED  a.py:1 undeclared",
        "  UNDECIDED a.py:2 one", "              timed out; declared",
        "  UNDECIDED a.py:3 two", "              memory ceiling; UNDECLARED \u2014 this is what fails the gate", ""])
    lines = err.split("\n")
    check(bad, "stderr: the unspliced block, a message then one line per entry", (len(lines), lines[1], lines[2:]), (3, "  UNSPLICED a.py:9 lost", [""]))
    check(bad, "stderr names the count of mutants not placed", lines[0].startswith("mutate: honest-m \u2014 1 of 7 mutants could not be spliced into the source."), True)
    out, err = streams(tally={**TALLY, "unspliced": [], "undecided": [], "undeclared": []}, reasons={})
    check(bad, "no entries: no entry lines", out.count("\n"), 1)
    check(bad, "no unspliced entries: nothing on stderr", err, "")
    return bad
