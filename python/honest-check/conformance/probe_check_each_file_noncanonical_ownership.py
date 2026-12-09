# scenario: _check_each_file rejects ownership rows with noncanonical package-relative paths
# inherits: hd=python/honest-check/honest-check-command.hd::_check_each_file -> feature=specs/features/honest-check.feature::_check_each_file rejects ownership rows with noncanonical package-relative paths

from pathlib import Path
from tempfile import TemporaryDirectory

from honest_check import build_context
from honest_check.orchestrate import _check_each_file, discover_declaration, file_check


def probe_check_each_file_noncanonical_ownership() -> list[str]:
    """Only the canonical row suppresses HC-P002 on the parsed definition."""
    boundary = "src/boundary.py"
    backslash = r"src/bad\name.py"
    rejected = [("HC-P002", "error", "src/boundary.py:2:5")]
    cases = (
        (boundary, boundary, boundary, []),
        (boundary, boundary, "src//boundary.py", rejected),
        (boundary, boundary, "src/./boundary.py", rejected),
        (boundary, boundary, "src/../src/boundary.py", rejected),
        (backslash, backslash, backslash, [("HC-P002", "error", r"src/bad\name.py:2:5")]),
        ("src/bound.py", "src/bound.py", "src/bound.py", []),
        ("src/bound.py", "src/bound", "src/bound", [("HC-P002", "error", "src/bound.py:2:5")]),
        ("src/bound.ts", "src/bound.py", "src/bound.py", [("HC-P002", "error", "src/bound.ts:2:5")]),
    )
    failures = []
    for path, discovered_path, row_source, expected in cases:
        with TemporaryDirectory() as directory:
            package = Path(directory) / "honest-check"
            (package / "src").mkdir(parents=True)
            (package / "honest-check.hd").write_bytes(b"module honest-check\n  layer correctness\n")
            (package / "honest-check-command.hd").write_bytes(
                b'module honest-check-command\n  layer correctness\n  inputs = { "file" : "fixture" }\n'
                b'  reader fn read : () -> int side_effect reads "file" note "Read the fixture."\n'
            )
            source = package / path
            target = package / discovered_path
            target.write_bytes(b"def read():\n    try:\n        pass\n    except ValueError:\n        pass\n")
            if source != target:  # honest: ignore HC-P001: create the fixture's real symbolic link
                source.symlink_to(target.name)
            spelling = row_source.replace("\\", "\\\\")
            (package / "pyproject.toml").write_text(
                f'[[tool.honest-check.role-owners]]\nsource = "{spelling}"\n'
                'definition = "read"\nowner = "honest-check-command.hd::read"\n',
                encoding="utf-8",
            )
            discovery = discover_declaration(path=str(source))
            rows = discovery["metadata"]["tool"]["honest-check"]["role-owners"]
            evidence = (discovery["source_path"], rows[0]["source"])
            expected_evidence = (discovered_path, row_source)
            if evidence != expected_evidence:  # honest: ignore HC-P001: record a failed comparison
                failures.append(f"{row_source!r} discovery: {evidence!r}, expected {expected_evidence!r}")
            # The checker also receives RoleEvidence from API callers. An
            # exact string match cannot make a malformed claim canonical.
            if any(part in {"", ".", ".."} for part in row_source.split("/")):
                discovery = {**discovery, "source_path": row_source}
            context = build_context(source=source.read_bytes(), path=path, rule_config={})
            findings = _check_each_file(files=[file_check(context=context, declaration=discovery)])
            observed = [
                (finding["rule_id"], finding["severity"], finding["source_location"])
                for finding in findings if finding["rule_id"] == "HC-P002"  # honest: ignore HC-P001: select the scenario rule
            ]
            if observed != expected:  # honest: ignore HC-P001: record a failed comparison
                failures.append(f"{row_source!r}: {observed!r}, expected {expected!r}")
    return failures
