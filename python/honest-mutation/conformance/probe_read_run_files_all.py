# scenario: read_run_files reads exactly the declared run inputs as bytes
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::read_run_files -> feature=specs/features/honest-mutation.feature::read_run_files reads exactly the declared run inputs as bytes -> test=python/honest-mutation/conformance/probe_read_run_files_all.py::probe_read_run_files_all
"""read_run_files reads exactly the declared run inputs as bytes."""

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


def own(paths):
    return sorted(p for p in paths if not p.startswith("artifact:"))


GRAMMARS = ("tree-sitter-honest-hd", "tree-sitter-honest-jinja")
LOADED = ["mutate.py", "mutate_extra.py", *(f"{g}/{f}" for g in GRAMMARS for f in ("grammar.js", "setup.py", "pyproject.toml", "src/parser.c", "bindings/python/binding.c"))]
SKIPPED = [f"{g}/{f}" for g in GRAMMARS for f in ("src/parser.o", "bindings/python/_binding.so", "bindings/python/_binding.pyd", "bindings/python/__pycache__/x.pyc")]


def probe_read_run_files_all():
    bad = []
    with tempfile.TemporaryDirectory() as tmp:
        root = build_tree(tmp)
        for path in [*LOADED, *SKIPPED]:
            target = pathlib.Path(root, path)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(path.encode())
        got = read_run_files(root, "check")
        check(bad, "paths", own(got["contents"]), sorted([*INPUTS, *LOADED]))
        check(bad, "kind paths", own(got["kinds"]), sorted([*INPUTS, *LOADED]))
        check(bad, "bytes", sorted(p for p, (_, d) in INPUTS.items() if got["contents"].get(p) != d), [])
        check(bad, "loaded bytes and kinds", sorted(p for p in LOADED if (got["contents"].get(p), got["kinds"].get(p)) != (p.encode(), "loaded_source")), [])
        check(bad, "fault", got["fault"], None)
    return bad
