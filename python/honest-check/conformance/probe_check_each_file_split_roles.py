# scenario: _check_each_file resolves sibling ownership from exact source definition and card
# inherits: hd=python/honest-check/honest-check-command.hd::_check_each_file -> feature=specs/features/honest-check.feature::_check_each_file resolves sibling ownership from exact source definition and card
"""Check split role resolution and per-file rules against prepared contexts."""

from pathlib import Path
from unittest.mock import patch

from honest_check import orchestrate

from honest_check.context import assemble_context, read_parsed_tree, root_of
from honest_check.crossing import empty_rule_config
from honest_check.orchestrate import _check_each_file
from honest_design import read_hd

_BOUNDARY = "src/honest_check/boundary.py"
_COLLISION = "src/honest_check/collision.py"
_PRIMARY = "honest-check.hd"
_SIBLING = "honest-check-command.hd"
_DEFINITION = "read_format_manifest"
_ROW = {"source": _BOUNDARY, "definition": _DEFINITION, "owner": f"{_SIBLING}::{_DEFINITION}"}
_ORIGINAL_TRY = ("HC-P002", "error", f"{_BOUNDARY}:2:5")
_BOUNDARY_SOURCE = b"def read_format_manifest(path):\n    try:\n        pass\n    except ValueError:\n        pass\n"
_COLLISION_SOURCE = b"def read_format_manifest():\n    try:\n        pass\n    except ValueError:\n        pass\n"
_NESTED_SUFFIX = (
    b"\ndef wrapper():\n    def read_format_manifest():\n"
    b"        try:\n            pass\n        except ValueError:\n            pass\n"
)
_CASES = (
    ("valid binding", ("original",), [_ROW], []),
    ("noncanonical source", ("original",), [{**_ROW, "source": "src/honest_check/./boundary.py"}], [_ORIGINAL_TRY]),
    ("wrong definition case", ("original",), [{**_ROW, "definition": "Read_format_manifest"}], [_ORIGINAL_TRY]),
    ("missing owner card", ("original",), [{**_ROW, "owner": f"{_SIBLING}::missing"}], [_ORIGINAL_TRY]),
    ("duplicate binding", ("original",), [_ROW, _ROW], [_ORIGINAL_TRY]),
    ("no ownership rows", ("original",), [], [_ORIGINAL_TRY]),
    (
        "same name in another file",
        ("original", "collision"),
        [_ROW],
        [("HC-P002", "error", f"{_COLLISION}:2:5")],
    ),
    (
        "same name in a nested function",
        ("nested",),
        [_ROW],
        [("HC-P002", "error", f"{_BOUNDARY}:9:9")],
    ),
)

_LITERAL_PATH = "src/boundary.py"
_LITERAL_SOURCE = b"def read():\n    try:\n        pass\n    except ValueError:\n        pass\n"
_LITERAL_PRIMARY = "module honest-check\n  layer correctness\n"
_LITERAL_SIBLING = (
    'module honest-check-command\n  layer correctness\n  inputs = { "file" : "fixture" }\n'
)
_READER_CARD = '  reader fn read : () -> int side_effect reads "file" note "Read the fixture."\n'
_LITERAL_ROW = {"source": _LITERAL_PATH, "definition": "read", "owner": f"{_SIBLING}::read"}
_LITERAL_TRY = ("HC-P002", "error", f"{_LITERAL_PATH}:2:5")


def probe_check_each_file_split_roles() -> list[str]:
    """Apply the sibling role only to the unique bound definition in its file."""
    package = Path(__file__).resolve().parents[1]
    primary, = read_hd((package / _PRIMARY).read_text(encoding="utf-8"))["ok"]["modules"]
    sibling, = read_hd((package / _SIBLING).read_text(encoding="utf-8"))["ok"]["modules"]
    sources = {
        "original": (_BOUNDARY, _BOUNDARY_SOURCE),
        "collision": (_COLLISION, _COLLISION_SOURCE),
        "nested": (_BOUNDARY, _BOUNDARY_SOURCE + _NESTED_SUFFIX),
    }
    contexts = {
        key: assemble_context(root_of(read_parsed_tree(source, "python")), source, path, empty_rule_config())
        for key, (path, source) in sources.items()
    }

    failures = []
    for label, inputs, rows, expected in _CASES:
        files = [
            {
                "context": contexts[key],
                "declaration": {
                    "source_path": contexts[key]["path"],
                    "primary": primary,
                    "siblings": {_SIBLING: sibling},
                    "metadata": {"tool": {"honest-check": {"role-owners": rows}}},
                },
            }
            for key in inputs
        ]
        findings = _check_each_file(files)
        observed = [
            (finding["rule_id"], finding["severity"], finding["source_location"])
            for finding in findings
            if finding["rule_id"] in ("HC-P002", "HC-SYN")
        ]
        if observed != expected:
            failures.append(f"{label}: expected {expected!r}, got {observed!r}")
    return failures + _probe_literal_split_package()


def _probe_literal_split_package() -> list[str]:
    """Use the literal package's prepared evidence for both per-file scenarios."""
    primary, = read_hd(_LITERAL_PRIMARY)["ok"]["modules"]
    sibling, = read_hd(_LITERAL_SIBLING + _READER_CARD)["ok"]["modules"]
    duplicate, = read_hd(_LITERAL_SIBLING + _READER_CARD * 2)["ok"]["modules"]
    empty, = read_hd(_LITERAL_SIBLING)["ok"]["modules"]
    siblings = {_SIBLING: sibling}
    rows = [_LITERAL_ROW]
    python = assemble_context(
        root_of(read_parsed_tree(_LITERAL_SOURCE, "python")),
        _LITERAL_SOURCE, _LITERAL_PATH, empty_rule_config(),
    )
    repeated_source = _LITERAL_SOURCE + b"\n" + _LITERAL_SOURCE
    repeated = assemble_context(
        root_of(read_parsed_tree(repeated_source, "python")),
        repeated_source, _LITERAL_PATH, empty_rule_config(),
    )
    cases = (
        ("literal valid binding", python, rows, siblings, []),
        ("owner-only row", python, [*rows, {"owner": f"{_SIBLING}::other"}], siblings, []),
        ("row without owner", python, [{"source": _LITERAL_PATH, "definition": "read"}], siblings, [_LITERAL_TRY]),
        ("owner claimed by another source", python, [*rows, {**_LITERAL_ROW, "source": "src/other.py"}],
         siblings, [_LITERAL_TRY]),
        ("duplicate top-level definition", repeated, rows, siblings,
         [_LITERAL_TRY, ("HC-P002", "error", f"{_LITERAL_PATH}:8:5")]),
        ("duplicate sibling reader card", python, rows, {_SIBLING: duplicate}, [_LITERAL_TRY]),
        ("removed sibling reader card", python, rows, {_SIBLING: empty}, [_LITERAL_TRY]),
        ("unusable sibling omitted from discovery evidence", python, rows, {}, [_LITERAL_TRY]),
    )
    failures = []
    for label, context, owners, declarations, expected in cases:
        findings = _check_each_file([_prepared_file(context, primary, declarations, owners)])
        observed = [
            (finding["rule_id"], finding["severity"], finding["source_location"])
            for finding in filter(lambda item: item["rule_id"] == "HC-P002", findings)
        ]
        match observed != expected:
            case True:
                failures.append(f"{label}: expected {expected!r}, got {observed!r}")

    # Scenario: _check_each_file
    recovered_source = _LITERAL_SOURCE + b"    broken =\n"
    recovered = assemble_context(
        root_of(read_parsed_tree(recovered_source, "python")),
        recovered_source, _LITERAL_PATH, empty_rule_config(),
    )
    javascript_source = b"const value = 1;\n"
    javascript = assemble_context(
        root_of(read_parsed_tree(javascript_source, "javascript")),
        javascript_source, "src/boundary.js", empty_rule_config(),
    )
    for label, context, expected in (
        ("recovered Python", recovered, [("HC-SYN", "error", _LITERAL_PATH, "source does not parse")]),
        ("non-Python split evidence", javascript, []),
    ):
        with patch.object(orchestrate, "check_source", wraps=orchestrate.check_source) as observed_check:
            findings = _check_each_file([_prepared_file(context, primary, siblings, rows)])
        if label == "recovered Python" and observed_check.call_args.args[1] != {}:
            failures.append("a damaged Python definition was assigned a role before the syntax gate")
        if label == "non-Python split evidence" and observed_check.call_args.args[1] is not primary:
            failures.append("a non-Python source did not receive its original primary declaration")
        observed = [
            (finding["rule_id"], finding["severity"], finding["source_location"], finding["message"])
            for finding in filter(lambda item: item["rule_id"] in ("HC-P002", "HC-SYN"), findings)
        ]
        match observed != expected:
            case True:
                failures.append(f"{label}: expected {expected!r}, got {observed!r}")
    prepared = _prepared_file({**python, "role_cards": {}}, primary, siblings, rows)
    with patch.object(orchestrate, "check_source", wraps=orchestrate.check_source) as observed_check:
        _check_each_file([prepared])
    if observed_check.call_args.args[1] != {}:
        failures.append("an explicitly empty prepared role map was replaced by rediscovered evidence")
    return failures


def _prepared_file(context, primary, siblings, rows):
    return {
        "context": context,
        "declaration": {
            "source_path": context["path"],
            "primary": primary,
            "siblings": siblings,
            "metadata": {"tool": {"honest-check": {"role-owners": rows}}},
        },
    }
