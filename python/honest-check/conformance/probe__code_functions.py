# scenario: _code_functions
# inherits: hd=python/honest-check/honest-check.hd::_code_functions -> feature=specs/features/honest-check.feature::_code_functions
"""Check that the package index preserves each definition and its source context."""

from itertools import compress

from honest_check import build_context
from honest_check.crossing import _code_functions


def probe__code_functions() -> list[str]:
    """Index both named definitions alongside the contexts that own them."""
    anchor = build_context(b"limit = 3\n", "pkg/anchor.py", {})
    reader = build_context(
        b"def read_limit():\n    return 3\n", "pkg/reader.py", {},
    )
    writer = build_context(
        b"def write_limit(value):\n    return value\n",
        "pkg/writer.py",
        {"HC-OR003": {"min_run": 5}},
    )
    cases = [
        (
            [anchor, reader, writer],
            {
                "read_limit": {"fdef": reader["root"].named_children[0], "ctx": reader},
                "write_limit": {"fdef": writer["root"].named_children[0], "ctx": writer},
            },
            "expected exactly read_limit and write_limit with their own definition nodes and contexts",
        ),
        ([anchor], {}, "expected an empty index for a package without definitions"),
    ]
    return [
        failure
        for contexts, expected, message in cases
        for failure in compress([message], [_code_functions(contexts) != expected])
    ]
