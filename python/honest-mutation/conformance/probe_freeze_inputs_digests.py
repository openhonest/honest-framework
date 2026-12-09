# scenario: freeze_inputs digests every input and lists every source unit of the module
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::freeze_inputs -> feature=specs/features/honest-mutation.feature::freeze_inputs digests every input and lists every source unit of the module -> test=python/honest-mutation/conformance/probe_freeze_inputs_digests.py::probe_freeze_inputs_digests
"""freeze_inputs digests every input and lists every source unit of the module."""

from honest_parse import parse
import json
import hashlib
import pathlib
import re

from honest_mutation.report import freeze_inputs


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


def decoded(raw):
    return None if raw is None else {"value": json.loads(raw), "defect": None}


def run_files(set_aside, inputs=None, read=None):
    inputs = {p: v for p, v in INPUTS.items() if p != ASIDE} if inputs is None else inputs
    contents = {p: d for p, (_, d) in inputs.items()}
    kinds = {p: k for p, (k, _) in inputs.items()}
    if set_aside is not None:
        contents[ASIDE] = set_aside
        kinds[ASIDE] = "set_aside"
    return {"contents": contents, "kinds": kinds, "set_aside": set_aside, "set_aside_read": decoded(set_aside) if read is None else read, "unverified_artifacts": [], "fault": None}


RUNTIME = {"implementation": "cpython", "version": "3.13.0"}


def request(path, selector="check", requested=True, fault=None):
    return {"requested": requested, "path": path, "selectors": [selector], "fault": fault}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def trees_of(files):
    return {p: {"root": parse(d, "python").root_node, "gap": None} for p, d in files["contents"].items() if files["kinds"][p] == "mutated_source"}


def probe_freeze_inputs_digests():
    bad = []
    asked = request("out.json", "check:rules.py")
    files = run_files(b'{"label-a": "why"}')
    got = freeze_inputs(asked, files, RUNTIME, trees_of(files))
    check(bad, "module and runtime", (got["module"], got["runtime"]), ("check", RUNTIME))
    check(bad, "files", sorted((f["path"], f["kind"], f["sha256"]) for f in got["files"]), sorted((p, files["kinds"][p], sha(d)) for p, d in files["contents"].items()))
    f_span = {"start_byte": 0, "end_byte": 21}
    check(bad, "units", sorted(got["units"], key=lambda u: u["path"]), [
        {"path": OTHER, "sha256": sha(b"y = 2\n"), "in_scope": False, "definitions": []},
        {"path": RULES, "sha256": sha(b"def f():\n    return 1\n"), "in_scope": True, "definitions": [{"sha256": sha(b"def f():\n    return 1"), "span": f_span}]},
    ])
    check(bad, "dependency", got["dependency_sha256"], sha(b"version = 1\n"))
    check(bad, "approvals", got["approvals"], {"label-a": "why"})
    compact = json.dumps([[ENGINE, sha(b"z = 3\n")]], separators=(",", ":")).encode()
    check(bad, "generator", got["generator_sha256"], sha(compact))
    return bad
