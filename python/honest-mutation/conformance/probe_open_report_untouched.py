# scenario: open_report returns the arguments unchanged and touches nothing without the report option
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::open_report -> feature=specs/features/honest-mutation.feature::open_report returns the arguments unchanged and touches nothing without the report option -> test=python/honest-mutation/conformance/probe_open_report_untouched.py::probe_open_report_untouched
"""open_report returns the arguments unchanged and touches nothing without the report option."""

import contextlib
import os
import pathlib
import sys
import tempfile

from honest_mutation.report import open_report


def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")


RULES = "honest-check/src/honest_check/rules.py"
OTHER = "honest-check/src/honest_check/other.py"
ENGINE = "honest-test/src/honest_test/mutate.py"
SUITE = "honest-check/conformance/probe_a.py"
DATA = "honest-check/conformance/fixtures/data.txt"
ASIDE = "honest-check/conformance/mutants_setaside.json"
PYC = "honest-check/conformance/__pycache__/probe_a.pyc"
INPUTS = {
    RULES: ("mutated_source", b"def f():\n    return 1\n"),
    OTHER: ("mutated_source", b"y = 2\n"),
    ENGINE: ("loaded_source", b"z = 3\n"),
    SUITE: ("suite", b"assert True\n"),
    DATA: ("suite", b"\x00fixture\xff"),
    ASIDE: ("set_aside", b'{"label-a": "why"}'),
    "honest-check/pyproject.toml": ("configuration", b"[project]\nname = 'm'\n"),
    "pyproject.toml": ("configuration", b"[tool.uv.workspace]\n"),
    "uv.lock": ("configuration", b"version = 1\n"),
}


def build_tree(root):
    for path, data in [*((p, d) for p, (_, d) in INPUTS.items()), (PYC, b"pyc"), ("notes.txt", b"unrelated")]:
        target = pathlib.Path(root, path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    return str(root)


BOUNDS = {"timeout_seconds": 10, "deadline_seconds": 20, "memory_bytes": 1000}


_EVENTS = []
_LIVE = []


def _hook(event, args):
    if _LIVE and event in ("open", "os.rename") and isinstance(args[0], (str, bytes)):
        _EVENTS.append((event, [os.path.realpath(os.fsdecode(a)) for a in args[:2 if event == "os.rename" else 1]]))


sys.addaudithook(_hook)


def watched(call):
    del _EVENTS[:]
    _LIVE.append(True)
    try:
        return call(), list(_EVENTS)
    finally:
        _LIVE.clear()


def under(events, root):
    base = os.path.realpath(root) + os.sep
    return sorted({os.path.relpath(p[-1], base) for _, p in events if p[-1].startswith(base)})


def snapshot(root):
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in pathlib.Path(root).rglob("*") if p.is_file()}


def probe_open_report_untouched():
    bad = []
    with tempfile.TemporaryDirectory() as tmp, contextlib.chdir(tmp):
        root = build_tree(tmp)
        before = snapshot(root)
        got, events = watched(lambda: open_report(["check", "persist:query.py"], root, BOUNDS))
        check(bad, "request", got["request"], {"requested": False, "path": None, "selectors": ["check", "persist:query.py"], "fault": None})
        check(bad, "session fault", got["fault"], None)
        check(bad, "frozen", got["frozen"], None)
        check(bad, "files opened", under(events, root), [])
        check(bad, "tree unchanged", snapshot(root) == before, True)
    return bad
