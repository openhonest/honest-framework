# scenario: begin_report calls no reader or writer for an invalid request
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::begin_report -> feature=specs/features/honest-mutation.feature::begin_report calls no reader or writer for an invalid request -> test=python/honest-mutation/conformance/probe_begin_report_invalid.py::probe_begin_report_invalid
"""begin_report calls no reader or writer for an invalid request."""

import contextlib
import io
import os
import pathlib
import sys
import tempfile

import honest_mutation.report as mutate_report
from honest_mutation.report import begin_report


def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")


BOUNDS = {"timeout_seconds": 10, "deadline_seconds": 20, "memory_bytes": 1000}
BAD = {"problem": "bad_option"}
COUNT = {"problem": "selector_count"}
_CASES = [
    {"name": "wrong syntax", "args": ["--evidence-report", "check"], "problem": "bad_option"},
    {"name": "two selectors", "args": ["--evidence-report=OUT", "check", "parse"], "problem": "selector_count"},
]
IO_CARDS = ("read_run_files", "read_trees", "read_runtime", "write_report", "write_notice")
_EVENTS = []
_LIVE = []


def _hook(event, args):
    if _LIVE and event in ("open", "os.rename", "os.scandir", "os.listdir") and isinstance(args[0], (str, bytes)):
        _EVENTS.append(os.path.realpath(os.fsdecode(args[0])))


sys.addaudithook(_hook)


def watched(call):
    del _EVENTS[:]
    called = []

    def profile(frame, event, arg):
        if event == "call" and frame.f_code.co_filename == mutate_report.__file__ and frame.f_code.co_name in IO_CARDS:
            called.append(frame.f_code.co_name)

    out, err = io.StringIO(), io.StringIO()
    previous = sys.getprofile()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        _LIVE.append(True)
        sys.setprofile(profile)
        try:
            got = call()
        finally:
            sys.setprofile(previous)
            _LIVE.clear()
    return got, called, list(_EVENTS), out.getvalue() + err.getvalue()


def probe_begin_report_invalid():
    bad = []
    for case in _CASES:
        with tempfile.TemporaryDirectory() as tmp, contextlib.chdir(tmp):
            root = os.path.realpath(tmp)
            older = pathlib.Path(root, "out.json")
            older.write_bytes(b"older\n")
            source = pathlib.Path(root, "honest-check/src/honest_check/rules.py")
            source.parent.mkdir(parents=True)
            source.write_bytes(b"x = 1\n")
            args = [arg.replace("OUT", str(older)) for arg in case["args"]]
            try:
                got, called, events, printed = watched(lambda: begin_report(args, root, BOUNDS))
            except Exception as error:
                bad.append(f"{args}: raised {type(error).__name__}")
                continue
            fault = got["fault"] or {}
            check(bad, f"{case['name']} fault problem", fault.get("problem"), case["problem"])
            check(bad, f"{case['name']} fault is the request fault", got["fault"], got["request"]["fault"])
            check(bad, f"{case['name']} fault is the parser's", got["fault"], mutate_report.parse_report_option(args)["fault"])
            check(bad, f"{case['name']} frozen", got["frozen"], None)
            check(bad, f"{case['name']} readers and writers called", called, [])
            check(bad, f"{case['name']} files touched", [p for p in events if p.startswith(root)], [])
            check(bad, f"{case['name']} older report", older.read_bytes(), b"older\n")
            check(bad, f"{case['name']} printed", printed, "")
    return bad
