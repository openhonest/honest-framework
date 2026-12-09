# scenario: read_sources reads the source files in scope
# inherits: hd=python/honest-mutation/honest-mutation.hd::read_sources -> feature=specs/features/honest-mutation.feature::read_sources reads the source files in scope -> test=python/honest-mutation/conformance/probe_read_sources_reads_the_files_in_scope.py::probe_read_sources_reads_the_files_in_scope
"""read_sources reads the source files in scope."""

import pathlib
import tempfile

import honest_mutation.run as unit


def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")


def probe_read_sources_reads_the_files_in_scope():
    bad = []
    with tempfile.TemporaryDirectory() as tmp:
        pkg = pathlib.Path(tmp, "honest-m/src/honest_m")
        pkg.mkdir(parents=True)
        (pkg / "__init__.py").write_text("x = 1\n", encoding="utf-8")
        (pkg / "alpha.py").write_text("y = 'caf\u00e9'\n", encoding="utf-8")
        (pkg / "notes.txt").write_text("not source\n", encoding="utf-8")
        other = pathlib.Path(tmp, "honest-n/src/honest_n")
        other.mkdir(parents=True)
        (other / "alpha.py").write_text("z = 3\n", encoding="utf-8")
        every = unit.read_sources(tmp, "m", None)
        check(bad, "each file, sorted, with unit, fqmn, path and text", every, [
            {"unit": "honest-m/src/honest_m/__init__.py", "fqmn": "honest_m", "path": str(pkg / "__init__.py"), "text": "x = 1\n"},
            {"unit": "honest-m/src/honest_m/alpha.py", "fqmn": "honest_m.alpha", "path": str(pkg / "alpha.py"), "text": "y = 'caf\u00e9'\n"}])
        check(bad, "only names part of one filename", [s["unit"] for s in unit.read_sources(tmp, "m", "alp")], ["honest-m/src/honest_m/alpha.py"])
        check(bad, "only names the initialiser", [s["fqmn"] for s in unit.read_sources(tmp, "m", "init")], ["honest_m"])
        check(bad, "only names no file", unit.read_sources(tmp, "m", "nomatch"), [])
        check(bad, "the other module is read only when asked for", [s["unit"] for s in unit.read_sources(tmp, "n", None)], ["honest-n/src/honest_n/alpha.py"])
    return bad
