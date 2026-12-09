# scenario: open_session calls the first report door
# inherits: hd=python/honest-mutation/honest-mutation.hd::open_session -> feature=specs/features/honest-mutation.feature::open_session calls the first report door -> test=python/honest-mutation/conformance/probe_open_session_calls_the_first_report_door.py::probe_open_session_calls_the_first_report_door
"""open_session calls the first report door."""

import contextlib
import json
import pathlib
import tempfile

import honest_mutation.run as unit


def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")

BOUNDS = {"timeout_seconds": 10, "deadline_seconds": 20, "memory_bytes": 1000}
INPUTS = {"honest-check/src/honest_check/rules.py": b"def f():\n    return 1\n", "honest-check/conformance/probe_a.py": b"assert True\n", "pyproject.toml": b"[tool.uv.workspace]\n", "uv.lock": b"version = 1\n",
          "honest-check/pyproject.toml": b"[project]\nname = 'm'\n"}


def probe_open_session_calls_the_first_report_door():
    bad, seen, answer = [], [], {"fault": None, "frozen": {"module": "stand-in"}}
    real = unit.open_report
    unit.open_report = lambda *given: seen.append(given) or answer
    try:
        got = unit.open_session(["m", "--x"], "/root", BOUNDS)
    finally:
        unit.open_report = real
    check(bad, "answer is the one open_report gave", got is answer, True)
    check(bad, "open_report received argv, root and bounds unchanged", seen, [(["m", "--x"], "/root", BOUNDS)])
    with tempfile.TemporaryDirectory() as tmp, contextlib.chdir(tmp):
        for path, data in INPUTS.items():
            target = pathlib.Path(tmp, path)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        session = unit.open_session(["--evidence-report=out.json", "check"], tmp, BOUNDS)
        check(bad, "session fault", session["fault"], None)
        out = pathlib.Path("out.json")
        doc = json.loads(out.read_bytes()) if out.exists() else {}
        check(bad, "placeholder report at the requested path", (doc.get("complete"), doc.get("incomplete_cause")), (False, "interrupted"))
    return bad
