# scenario: read_run_files decodes the set-aside record without judging its shape
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::read_run_files -> feature=specs/features/honest-mutation.feature::read_run_files decodes the set-aside record without judging its shape -> test=python/honest-mutation/conformance/probe_read_run_files_record_shapes.py::probe_read_run_files_record_shapes
"""read_run_files decodes the set-aside record without judging its shape."""

import pathlib
import sys
import tempfile

from honest_mutation.report import read_run_files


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


def probe_read_run_files_record_shapes():
    bad = []
    deep = b"[" * 200000 + b"]" * 200000
    rows = [("array", b"[1]", {"value": [1], "defect": None}), ("null", b"null", {"value": None, "defect": None}),
            ("not utf-8", b'{"a": "\xff"}', {"value": None, "defect": "not_utf8"}), ("repeated key", b'{"a": "x", "a": "y"}', {"value": None, "defect": "repeated_key"}),
            ("too deep", deep, {"value": None, "defect": "too_deep"})]
    with tempfile.TemporaryDirectory() as tmp:
        root = build_tree(tmp)
        for name, raw, expected in rows:
            pathlib.Path(root, ASIDE).write_bytes(raw)
            try:
                got = read_run_files(root, "check")
                check(bad, name, (got["set_aside_read"], got["fault"]), (expected, None))
            except Exception as error:
                bad.append(f"{name}: raised {type(error).__name__}")
    return bad
