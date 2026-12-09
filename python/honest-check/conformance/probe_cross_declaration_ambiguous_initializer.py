# scenario: cross_declaration_from_sources leaves a re-export unverified with two matching initializer paths
# inherits: hd=python/honest-check/honest-check.hd::cross_declaration_from_sources -> feature=specs/features/honest-check.feature::cross_declaration_from_sources leaves a re-export unverified with two matching initializer paths

from collections import Counter

from honest_check.crossing import cross_declaration_from_sources
from honest_design import read_hd


def probe_cross_declaration_ambiguous_initializer() -> list[str]:
    """Only a unique initializer verifies the re-export or anchors the invalid list."""
    binding, = read_hd(
        'module demo\n  layer correctness\n  fn read : () -> int raises PublicError note "Returns one."\n'
    )["ok"]["modules"]
    arity, = read_hd(
        'module demo\n  layer correctness\n  fn combine : (left: int) -> int\n'
    )["ok"]["modules"]
    exports = b'from .errors import LocalError as PublicError\n__all__ = ["PublicError"]\n'
    invalid = b'__all__ = ["Ghost", 1]\r\n'
    one, two = "pkg/one/__init__.py", "pkg/two/__init__.py"
    binding_sources = [
        {"path": "pkg/worker.py", "text": b"def read(): return 1\n"},
        {"path": "pkg/one/errors.py", "text": b"class LocalError(Exception): pass\n"},
        {"path": "pkg/two/errors.py", "text": b"class LocalError(Exception): pass\n"},
    ]
    invalid_sources = [
        {"path": "pkg/first.py", "text": b"pass\n"},
        {"path": "pkg/worker", "text": b"# caf\xc3\xa9\ndef combine(left, right): return left + right\nbroken =\n"},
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
        "rule_id": "HC-REF005", "severity": "error", "source_location": "pkg/worker:2:1",
        "message": "'combine' is declared with 1 parameters and defined with 2",
        "context": "def combine(left, right): return left + right", "fixable": False,
    }
    cases = (
        ("one", binding_sources, binding, exports, (one,), []),
        ("two", binding_sources, binding, exports, (two,), []),
        ("one then two", binding_sources, binding, exports, (one, two), [unverified]),
        ("two then one", binding_sources, binding, exports, (two, one), [unverified]),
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
        if Counter(tuple(sorted(item.items())) for item in observed) != Counter(  # honest: ignore HC-P001: compare complete finding multisets
            tuple(sorted(item.items())) for item in expected
        ):
            failures.append(f"{label}: {observed!r}, expected {expected!r}")
    return failures
