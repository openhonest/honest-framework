# scenario: run_check admits only one conventional seam inventory
# inherits: hd=python/honest-check/honest-check-command.hd::run_check -> feature=specs/features/honest-check.feature::run_check admits only one conventional seam inventory
"""Exercise the public CLI with nested, conflicting and absent inventories."""

import io
import json
import sys
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from honest_check import run_check
from honest_check.cli import entry_point

from probe_run_seam_rules import _SRC_CALLER_TWO, _SRC_OTHER, _SRC_TARGET_PLAIN


def _package(root, name, declaration):
    package = root / f"honest-{name}"
    package.mkdir(parents=True)
    (package / f"honest-{name}.hd").write_text(declaration, encoding="utf-8")
    source = package / "entry.py"
    source.write_text("value = 1\n", encoding="utf-8")
    return source


def probe_cli_seam_inventory():
    """Verify the local findings, fail-closed ambiguity and legacy routes."""
    flags = ["--format", "json", "--rule", "HC-REF006", "--rule", "HC-REF007", "--rule", "HC-REF012"]
    with TemporaryDirectory() as tmp:
        outer = Path(tmp)
        root = outer / "nested"
        distant = _package(outer, "distant", _SRC_TARGET_PLAIN.replace("module target", "module distant"))
        caller = _package(root, "caller", _SRC_CALLER_TWO)
        _package(root, "target", _SRC_TARGET_PLAIN)
        _package(root, "other", _SRC_OTHER.replace("module other", "module other-dep") + '  fn probe : () -> str pure_call "absent.nope"\n')
        (caller.parent / "pyproject.toml").write_text(
            '[project]\nname = "caller"\ndependencies = ["Other_Dep>=1"]\n', encoding="utf-8"
        )
        evidence = io.StringIO()
        with redirect_stdout(evidence):
            result = run_check([str(caller), *flags])
        found = [
            (item["rule"], Path(item["file"]).name)
            for item in json.loads(evidence.getvalue())["diagnostics"]
        ]
        expected = [(rule, "honest-caller.hd") for rule in ("HC-REF006", "HC-REF007", "HC-REF012")]
        if result != "1" or found != expected:
            return [f"Nearest inventory should give only caller findings, got {result!r}, {found!r}"]
        for rule, _ in expected:
            single = io.StringIO()
            with redirect_stdout(single):
                result = run_check([str(caller), "--format", "json", "--rule", rule])
            actual = [item["rule"] for item in json.loads(single.getvalue())["diagnostics"]]
            if result != "1" or actual != [rule]:
                return [f"Selecting only {rule} should run the inventory and report that rule, got {result!r}, {actual!r}"]
        fault = run_check([str(caller), str(distant), *flags])
        roots = ", ".join(str(path.resolve()) for path in (outer, root))
        expected_fault = {
            "problem": f"conflicting seam inventory roots: {roots}",
            "remedy": "check one workspace at a time and ensure its declarations and manifests are readable and unique",
        }
        if fault != expected_fault:
            return [f"Expected an inventory fault for mixed roots, got {fault!r}"]
        try:
            with patch.object(sys, "argv", ["honest-check", str(caller), str(distant), *flags]), redirect_stderr(io.StringIO()):
                entry_point()
        except SystemExit as error:
            if error.code != 2:
                return [f"Mixed-root CLI should exit 2, got {error.code!r}"]
        else:
            return ["Mixed-root CLI should exit 2"]
        with redirect_stdout(io.StringIO()):
            explicit = run_check([str(caller), str(distant), "--declaration", str(caller.parent / "honest-caller.hd"), *flags])
            excluded = run_check([str(caller), str(distant), "--rule", "HC-P002"])
        if (explicit, excluded) != ("0", "0"):
            return [f"Explicit and non-seam routes should bypass inventory, got {explicit!r}, {excluded!r}"]
        unowned = root / "standalone.py"
        unowned.write_text("value = 1\n", encoding="utf-8")
        with redirect_stdout(io.StringIO()):
            if run_check([str(unowned), *flags]) != "0":
                return ["An inventory without an affected distribution supplies no seam findings"]
        # The previous package's manifest can name a different module. Its
        # dependency list must never migrate to that unmanifested module.
        stray = _package(root, "00-stray", "module stray\n")
        (stray.parent / "pyproject.toml").write_text(
            '[project]\nname = "caller"\ndependencies = ["other-dep"]\n', encoding="utf-8"
        )
        (caller.parent / "pyproject.toml").unlink()
        inspected = io.StringIO()
        with redirect_stdout(inspected):
            run_check([str(caller), *flags])
        actual = [item["rule"] for item in json.loads(inspected.getvalue())["diagnostics"]]
        if actual != ["HC-REF006", "HC-REF007"]:
            return [f"A package without a manifest must not inherit dependencies: {actual!r}"]
        duplicate = _package(root, "duplicate", _SRC_TARGET_PLAIN)
        fault = run_check([str(caller), *flags])
        if "duplicate module target" not in fault.get("problem", ""):
            return [f"Duplicate declaration should fail inventory admission, got {fault!r}"]
        (duplicate.parent / "honest-duplicate.hd").write_text("module :\n", encoding="utf-8")
        fault = run_check([str(caller), *flags])
        if "unreadable declaration" not in fault.get("problem", ""):
            return [f"Malformed declaration should fail inventory admission, got {fault!r}"]
        (duplicate.parent / "honest-duplicate.hd").unlink()
        (caller.parent / "pyproject.toml").write_text("invalid [\n", encoding="utf-8")
        fault = run_check([str(caller), *flags])
        if "cannot read seam inventory" not in fault.get("problem", ""):
            return [f"Malformed manifest should fail inventory admission, got {fault!r}"]
    with TemporaryDirectory() as tmp:
        standalone = Path(tmp) / "standalone.py"
        standalone.write_text("value = 1\n", encoding="utf-8")
        with redirect_stdout(io.StringIO()):
            if run_check([str(standalone), *flags]) != "0":
                return ["Standalone source should keep its legacy result"]
        standalone.write_text(
            "from honest_persist import flush\ndef interior(): return flush()\n", encoding="utf-8",
        )
        evidence = io.StringIO()
        with redirect_stdout(evidence):
            result = run_check([str(standalone), "--format", "json", "--rule", "HC-ST001"])
        if (result, json.loads(evidence.getvalue())["diagnostics"]) != ("0", []):
            return ["A source without an inventory has no declared persist writers"]
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        caller = _package(
            root, "caller",
            'module caller\n  boundary_out fn door : () -> bool side_effect writes "honest-persist"\n',
        )
        _package(
            root, "persist",
            'module honest-persist\n'
            '  boundary_out fn flush : () -> bool side_effect writes "database:given"\n'
            '  reader fn lookup : () -> bool side_effect reads "database:given"\n'
            '  boundary_out fn write_file : () -> bool side_effect writes "file:given"\n',
        )
        caller.write_text(
            'from honest_persist import flush as write\n'
            'import honest_persist as store\n'
            'def interior():\n'
            '    write()\n'
            '    store.flush()\n'
            '    return store.lookup(), store.write_file()\n'
            'def door(): return interior(), write()\n',
            encoding="utf-8",
        )
        evidence = io.StringIO()
        with redirect_stdout(evidence):
            result = run_check([str(caller), "--format", "json"])
        findings = json.loads(evidence.getvalue())["diagnostics"]
        actual = [(d["rule"], d["severity"], d["line"]) for d in findings]
        expected = [("HC-ST001", "error", 4), ("HC-ST001", "error", 5), ("HC-REF008", "error", None)]
        if (result, actual) != ("1", expected):
            return [f"Expected two interior writes and a bare seam, got {result!r}, {actual!r}"]
        messages = [d["message"] for d in findings if d["rule"] == "HC-ST001"]
        expected_message = "Persisted state write in an interior function. Move it to a declared I/O boundary."
        if messages != [expected_message, expected_message]:
            return [f"Expected an actionable remedy on each persisted-state finding, got {messages!r}"]
        for rule in ("HC-ST001", "HC-REF008"):
            evidence = io.StringIO()
            with redirect_stdout(evidence):
                result = run_check([str(caller), "--format", "json", "--rule", rule])
            selected = [d["rule"] for d in json.loads(evidence.getvalue())["diagnostics"]]
            expected = [item[0] for item in actual if item[0] == rule]
            if (result, selected) != ("1", expected):
                return [f"Selecting only {rule} must retain its inventory evidence: {result!r}, {selected!r}"]
    return []
