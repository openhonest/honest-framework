# scenario: run_check checks the files under the declarations chosen for them
# inherits: hd=python/honest-check/honest-check-command.hd::run_check -> feature=specs/features/honest-check.feature::run_check checks the files under the declarations chosen for them -> test=python/honest-check/conformance/probe_checked_base.py::probe_checked_base
"""Honest probe for the behavior that p4's _checked_base had, driven through run_check in base mode.

Every rule runs over the files under the declarations already chosen. The answer is the text 0 for a clean file and the text 1 for a file with an error,
and a file whose declaration cannot be chosen answers the discovery fault and no exit code. The three cases of the former probe keep their expectations.
"""
import contextlib
import io
import json
import os
import tempfile
from pathlib import Path

from honest_check import run_check

_IO = "def read_x(path):\n    return open(path).read()\n"
_DECLARATION = (
    'module {name}\n  layer tooling\n  inputs = {{ "file:x" : "a file" }}\n  outputs = {{ "process" : "a process" }}\n\n'
    '  reader fn read_x : (path: str) -> str side_effect reads "file:x"\n'
)


def _run(argv):
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        return run_check(argv)


def probe_checked_base() -> list[str]:
    """run_check answers the exit code for the files under their chosen declarations."""
    bad = []
    with tempfile.TemporaryDirectory() as tmp:
        old = os.getcwd()
        os.chdir(tmp)
        try:
            Path("clean.py").write_text("def add(a, b):\n    return a + b\n")
            Path("dirty.py").write_text(_IO)
            Path("demo").mkdir()
            Path("demo/demo.hd").write_text(_DECLARATION.format(name="demo"))
            Path("demo/dirty.py").write_text(_IO)
            owners = Path("pkg/honest-two")
            owners.mkdir(parents=True)
            (owners / "honest-two.hd").write_text(_DECLARATION.format(name="honest-two"))
            (owners / "a.py").write_text(_IO)
            for sibling in ("honest-two-a", "honest-two-b"):
                (owners / f"{sibling}.hd").write_text("# Ownership: this declaration owns pkg/honest-two/a.py\n" + _DECLARATION.format(name=sibling))
            for files, expect, label in (
                (["clean.py"], "0", "clean file"),
                (["dirty.py"], "1", "I/O in a non-boundary function"),
                (["demo/dirty.py"], "0", "the same file under a declaration naming the door"),
            ):
                got = _run(files)
                if got != expect:
                    bad.append(f"run_check({label}) -> {got!r}, expected {expect!r}")
            fault = _run(["pkg/honest-two/a.py"])
            if not (isinstance(fault, dict) and "conflicting declarations" in fault.get("problem", "")):
                bad.append(f"run_check(two declarations own the file) -> {fault!r}, expected the discovery fault")
            bad.extend(_check_route_intake())
        finally:
            os.chdir(old)
    return bad


def _check_route_intake():
    route = Path("routes.py")
    route.write_text(
        'accepted = vocabulary({"id": {1}, "query": {2}, "form": {3}, "extra": {4}, "state": {5}, "missing": {6}})\n'
        '@link(accepts=accepted)\n'
        'def accept(value): return value\n'
        'pipeline = chain(accept)\n'
        'ROUTES = [{"method": "POST", "path": "/items/{id}?query=1", "chain": "pipeline"}]\n'
        'def route_table(): return [dict(row) for row in ROUTES]\n',
        encoding="utf-8",
    )
    template = Path("rows.html")
    initial = (
        '<script>const appManifest = {state: {selector: "#state"}};</script>\n'
        '<form hx-post="/items/{{ id }}" hx-vals=\'{"extra": true}\'><input name="form"></form>\n'
    )
    checks = (
        (initial, "First chain link 'accept' accepts types absent from the route intake: ['missing']."),
        (initial.replace('name="form"', 'name="{{ dynamic }}"'), "A template sends fields with unknown names. Declare a finite intake vocabulary."),
    )
    failures = []
    for markup, expected in checks:
        template.write_text(markup, encoding="utf-8")
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            result = run_check(["routes.py", "rows.html", "--rule", "HC002", "--format", "json"])
        actual = [(d["rule"], d["line"], d["message"]) for d in json.loads(output.getvalue())["diagnostics"]]
        if (result, actual) != ("1", [("HC002", 4, expected)]):
            failures.append(f"route intake returned {result!r}, {actual!r}")
    initial_route = route.read_text()
    for expression in ("chosen_chain", "build(other)", "chain(external)"):
        route.write_text(initial_route.replace("chain(accept)", expression), encoding="utf-8")
        if _run(["routes.py", "rows.html", "--rule", "HC002"]) != "0":
            failures.append(f"An unverified first link in {expression} must supply no intake evidence")
    route.write_text(initial_route.replace("@link(accepts=accepted)\n", ""), encoding="utf-8")
    if (_run(["routes.py", "rows.html", "--rule", "HC002"]), _run(["routes.py", "--rule", "HC001"])) != ("0", "1"):
        failures.append("An undecorated first link must receive HC001 and supply no HC002 intake evidence")
    route.write_text(initial_route.replace("@link(accepts=accepted)", "@link(accepts=accepted, boundary=True)"))
    if _run(["routes.py", "rows.html", "--rule", "HC002"]) != "0":
        failures.append("an explicit boundary link must receive the raw input")
    return failures
