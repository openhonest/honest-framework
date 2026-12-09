# scenario: read_run_files holds the exact bytes and the defect of a set-aside record that is not JSON
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::read_run_files -> feature=specs/features/honest-mutation.feature::read_run_files holds the exact bytes and the defect of a set-aside record that is not JSON -> test=python/honest-mutation/conformance/probe_read_run_files_present_record.py::probe_read_run_files_present_record
"""read_run_files holds the exact bytes and the defect of a set-aside record that is not JSON."""

import pathlib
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


def probe_read_run_files_present_record():
    bad = []
    with tempfile.TemporaryDirectory() as tmp:
        root = build_tree(tmp)
        pathlib.Path(root, ASIDE).write_bytes(b"not json {")
        got = read_run_files(root, "check")
        check(bad, "set_aside", got["set_aside"], b"not json {")
        check(bad, "fault", got["fault"], None)
        check(bad, "read", got["set_aside_read"], {"value": None, "defect": "not_json"})
        check(bad, "contents", got["contents"].get(ASIDE), b"not json {")
        check(bad, "kind present", ASIDE in got["kinds"], True)
    return bad
