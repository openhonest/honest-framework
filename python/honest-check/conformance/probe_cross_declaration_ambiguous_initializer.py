# scenario: cross_declaration_from_sources leaves a re-export unverified with two matching initializer paths
# inherits: hd=python/honest-check/honest-check.hd::cross_declaration_from_sources -> feature=specs/features/honest-check.feature::cross_declaration_from_sources leaves a re-export unverified with two matching initializer paths

from collections import Counter

from honest_check.crossing import cross_declaration_from_sources
from honest_design import read_hd


def probe_cross_declaration_ambiguous_initializer() -> list[str]:
    """A unique initializer verifies the re-export or anchors the invalid list;
    two matching initializer paths leave the re-export unverified and fall back
    to the common package root, while an extensionless ordinary source fails
    closed to the unplaceable_extension envelope rather than parsing as Python."""
    binding, = read_hd(
        'module demo\n  layer correctness\n  fn read : () -> int raises PublicError note "Returns one."\n'
    )["ok"]["modules"]
    arity, = read_hd(
        'module demo\n  layer correctness\n  fn combine : (left: int) -> int\n'
    )["ok"]["modules"]
    exports = b'from .errors import LocalError as PublicError\n__all__ = ["PublicError"]\n'
    invalid = b'__all__ = ["Ghost", 1]\r\n'
    # The ambiguity is two matching __init__.py-style paths, both recognized .py.
    one, two = "pkg/one/__init__.py", "pkg/two/__init__.py"
    binding_sources = [
        {"path": "pkg/worker.py", "text": b"def read(): return 1\n"},
        {"path": "pkg/one/errors.py", "text": b"class LocalError(Exception): pass\n"},
        {"path": "pkg/two/errors.py", "text": b"class LocalError(Exception): pass\n"},
    ]
    invalid_sources = [
        {"path": "pkg/first.py", "text": b"pass\n"},
        {"path": "pkg/worker.py", "text": b"# caf\xc3\xa9\ndef combine(left, right): return left + right\nbroken =\n"},
    ]
    unverified = {
        "rule_id": "HC-REF005", "severity": "error", "source_location": "pkg/worker.py",
        "message": "the declaration names PublicError, which the code defines nowhere",
        "context": "", "fixable": False,
    }
    invalid_list = {
        "rule_id": "HC-REF005", "severity": "error", "source_location": "pkg",
        "message": "the package initializer requires one literal export list in __all__",
        "context": "", "fixable": False,
    }
    wrong_arity = {
        "rule_id": "HC-REF005", "severity": "error", "source_location": "pkg/worker.py:2:1",
        "message": "'combine' is declared with 1 parameters and defined with 2",
        "context": "def combine(left, right): return left + right", "fixable": False,
    }
    cases = (
        # a single matching initializer uniquely verifies the re-export -> empty
        ("one", binding_sources, binding, exports, (one,), []),
        ("two", binding_sources, binding, exports, (two,), []),
        # two matching initializer paths -> the re-export cannot be verified
        ("one then two", binding_sources, binding, exports, (one, two), [unverified]),
        ("two then one", binding_sources, binding, exports, (two, one), [unverified]),
        # invalid list under two matching paths -> fall back to the common root "pkg"
        ("invalid one then two", invalid_sources, arity, invalid, (one, two), [invalid_list, wrong_arity]),
        ("invalid two then one", invalid_sources, arity, invalid, (two, one), [invalid_list, wrong_arity]),
    )
    failures = []
    for label, sources, declaration, export_source, paths, expected in cases:
        initializers = [{"path": path, "text": export_source} for path in paths]
        observed = cross_declaration_from_sources(
            sources=[*sources, *initializers],
            declaration=declaration,
            export_source=export_source,
            rule_ids=["HC-REF005"],
        )
        if not isinstance(observed, list):
            failures.append(f"{label}: {observed!r}, expected a diagnostic list {expected!r}")
            continue
        if Counter(tuple(sorted(item.items())) for item in observed) != Counter(  # honest: ignore HC-P001: compare complete finding multisets
            tuple(sorted(item.items())) for item in expected
        ):
            failures.append(f"{label}: {observed!r}, expected {expected!r}")
    failures.extend(_fails_closed_on_unrecognized_ordinary(arity, invalid, (one, two)))
    return failures


def _fails_closed_on_unrecognized_ordinary(declaration, export_source, paths) -> list[str]:
    """Negative control: an extensionless ordinary source makes the route return
    the unplaceable_extension ParseFailure envelope by identity, not a diagnostic
    list parsed as Python."""
    initializers = [{"path": path, "text": export_source} for path in paths]
    observed = cross_declaration_from_sources(
        sources=[
            {"path": "pkg/first.py", "text": b"pass\n"},
            {"path": "pkg/worker", "text": b"def combine(left, right): return left + right\n"},
            *initializers,
        ],
        declaration=declaration,
        export_source=export_source,
        rule_ids=["HC-REF005"],
    )
    err = observed.get("err") if isinstance(observed, dict) else None
    expected = {"is_err": True, "code": "unplaceable_extension", "category": "client", "path": "pkg/worker"}
    got = {
        "is_err": err.get("is_err") if isinstance(err, dict) else None,
        "code": err.get("code") if isinstance(err, dict) else None,
        "category": err.get("category") if isinstance(err, dict) else None,
        "path": err.get("detail", {}).get("path") if isinstance(err, dict) else None,
    }
    if got != expected:
        return [f"extensionless ordinary source: {observed!r}, expected fail-closed {expected!r}"]
    return []
