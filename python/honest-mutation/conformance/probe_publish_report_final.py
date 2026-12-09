# scenario: publish_report rereads the inputs and writes the final report over the placeholder
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::publish_report -> feature=specs/features/honest-mutation.feature::publish_report rereads the inputs and writes the final report over the placeholder -> test=python/honest-mutation/conformance/probe_publish_report_final.py::probe_publish_report_final
"""publish_report rereads the inputs and writes the final report over the placeholder."""

import honest_parse  # noqa: F401  loads the parser bindings
import contextlib
import hashlib
import json
import os
import pathlib
import sys
import tempfile

from honest_mutation.report import publish_report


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


def sha(data):
    return hashlib.sha256(data).hexdigest()


def request(path, selector="check", requested=True, fault=None):
    return {"requested": requested, "path": path, "selectors": [selector], "fault": fault}


BOUNDS = {"timeout_seconds": 10, "deadline_seconds": 20, "memory_bytes": 1000}


def loaded_bindings():
    """The compiled parser files this process loaded, which the second read will also find."""
    found = {k: getattr(m, "__file__", None) or "" for k, m in list(sys.modules.items()) if k.split(".")[0] == "tree_sitter" or k.startswith("tree_sitter_")}
    return [{"path": f"artifact:{k}", "kind": "parser_artifact", "sha256": sha(pathlib.Path(f).read_bytes())} for k, f in sorted(found.items()) if f.endswith((".so", ".pyd"))]


def tree_session(root, path):
    files = [{"path": p, "kind": k, "sha256": sha(d)} for p, (k, d) in sorted(INPUTS.items())]
    files += loaded_bindings()
    frozen = {
        "module": "check", "only": None, "files": files,
        "units": [{"path": p, "sha256": sha(INPUTS[p][1]), "in_scope": True, "definitions": []} for p in (OTHER, RULES)],
        "generator_sha256": "a" * 64, "runtime": {"implementation": "cpython", "version": "3.13.0"},
        "dependency_sha256": sha(INPUTS["uv.lock"][1]), "approvals": {}, "unverified_artifacts": [],
    }
    return {"request": request(path), "root": root, "bounds": BOUNDS, "frozen": frozen, "fault": None}


def capture(gate_status=0, baseline="passed", changes=(), stopped=None, unparsed=()):
    return {"baseline": baseline, "changes": list(changes), "gate_status": gate_status, "stopped": stopped, "unparsed": list(unparsed)}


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


def probe_publish_report_final():
    bad = []
    for changed, expected in ((False, (True, None, "passed")), (True, (False, "inputs_changed", None))):
        with tempfile.TemporaryDirectory() as tmp, contextlib.chdir(tmp):
            root = build_tree(tmp)
            out = pathlib.Path(root, "out.json")
            out.write_bytes(b"placeholder\n")
            session = tree_session(root, str(out))
            if changed:
                pathlib.Path(root, OTHER).write_bytes(b"y = 99\n")
            status, events = watched(lambda: publish_report(session, capture()))
            check(bad, f"status changed={changed}", status, 0)
            check(bad, f"input reread changed={changed}", RULES in under(events, root), True)
            doc = {} if out.read_bytes() == b"placeholder\n" else json.loads(out.read_bytes())
            check(bad, f"report changed={changed}", (doc.get("complete"), doc.get("incomplete_cause"), doc.get("gate_verdict")), expected)
    return bad
