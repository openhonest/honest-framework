# scenario: Exception export traversal parses eligible sources once before completion
# inherits: hd=python/honest-check/honest-check.hd::exported_exception_names_from_sources -> feature=specs/features/honest-check.feature::Exception export traversal parses eligible sources once before completion
from unittest.mock import patch

from honest_check import crossing


def probe_exception_export_completion():
    """Check exact parser input order, original-root reuse and terminal resolution."""
    normalized = b"from .errors import LocalError as PublicError\n__all__ = ['PublicError']\n"
    original = normalized.replace(b"\n", b"\r\n")
    binding = b"class LocalError(Exception): pass\n"
    empty = b"__all__ = []\n"
    sources = [
        {"path": "src/example/__init__.py", "text": original},
        {"path": "src/example/ignored.js", "text": b"not a Python source"},
        {"path": "src/example/errors.py", "text": binding},
    ]
    cases = (
        (normalized, [normalized, binding], {"PublicError"}, 1),
        (original, [normalized, original, binding], {"PublicError"}, 1),
        (empty, [empty], set(), 0),
        (b"", [], set(), 0),
    )
    failures = []
    for exports, expected_reads, expected_names, expected_completions in cases:
        matching_sources = [{**sources[0], "text": normalized}, *sources[1:]] if exports == normalized else sources
        with (
            patch.object(crossing, "read_parsed_tree", wraps=crossing.read_parsed_tree) as reader,
            patch.object(crossing, "parsed_exception_names", wraps=crossing.parsed_exception_names) as resolver,
        ):
            names = crossing.exported_exception_names_from_sources(matching_sources, exports)
        reads = [call.args[0] for call in reader.call_args_list]
        if (reads, names, resolver.call_count) != (expected_reads, expected_names, expected_completions):
            failures.append(f"{exports!r}: reads {reads!r}, names {names!r}, completions {resolver.call_count}")
    with (
        patch.object(crossing, "read_parsed_tree", wraps=crossing.read_parsed_tree) as reader,
        patch.object(crossing, "advance_parse", wraps=crossing.advance_parse) as assemble,
    ):
        names = crossing.exported_exception_names_from_sources(
            [{"path": "src/example/copy.py", "text": original}], original,
        )
    actual = (names, [call.args[0] for call in reader.call_args_list], [call.args[2] for call in assemble.call_args_list])
    expected = (set(), [normalized, original, original], ["exports.py", "__init__.py", "src/example/copy.py"])
    if actual != expected:
        failures.append(f"missing initializer with a byte-identical unrelated file: {actual!r}")
    return failures
