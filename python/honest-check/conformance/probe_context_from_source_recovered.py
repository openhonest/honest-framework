# scenario: context_from_source assembles a recovered context
# inherits: hd=python/honest-check/honest-check.hd::context_from_source -> feature=specs/features/honest-check.feature::context_from_source assembles a recovered context

from itertools import compress

from honest_check.context import context_from_source

# The fail-closed fault surfaces as honest-parse's own err envelope, the wrapped
# shape {"err": {is_err, code, category, message, results, detail}}.
_FAULT_CODE = "unplaceable_extension"
_FAULT_CATEGORY = "client"

_CASES = [
    {
        # A recognized .py path whose source has a syntax error the parser
        # recovers: context_from_source assembles a CheckContext with a
        # recovered (error-bearing) root and the intact module-level
        # __all__ assignment node still slicing the original byte buffer.
        "kind": "context",
        "given": {
            "source": b'# caf\xc3\xa9\n__all__ = ["read", "write", "read"]\nbroken =\n',
            "path": "src/exports.py",
            "rule_config": {"HC-OR003": {"min_run": 5}},
        },
        "expect": {
            "root type": "module",
            "root has error": True,
            "source": b'# caf\xc3\xa9\n__all__ = ["read", "write", "read"]\nbroken =\n',
            "path": "src/exports.py",
            "rule_config": {"HC-OR003": {"min_run": 5}},
            "assignments": [(8, 43, False, b'__all__ = ["read", "write", "read"]')],
        },
    },
    {
        # Negative control: an extensionless / unregistered suffix fails closed.
        # context_from_source surfaces language_of's unplaceable_extension fault
        # as the ParseFailure by identity, NOT a Python-parsed CheckContext.
        "kind": "fault",
        "given": {
            "source": b"answer = 42\n",
            "path": "path-host.unregistered",
            "rule_config": {},
        },
        "expect": {
            "is_err": True,
            "category": _FAULT_CATEGORY,
            "code": _FAULT_CODE,
            "detail.path": "path-host.unregistered",
        },
    },
]


def _dig(value, *keys):
    for key in keys:
        if not isinstance(value, dict):
            return None
        value = value.get(key)
    return value


def _context_failures(given, expect, context):
    has_context = isinstance(context, dict) and (
        {"root", "nodes", "source", "path", "rule_config"} <= context.keys()
    )
    failures = list(compress(
        [f"context_from_source({given['path']!r}) should return a recovered context, got {context!r}"],
        [not has_context],
    ))
    for recovered in compress([context], [has_context]):
        root = recovered["root"]
        source = recovered["source"]
        assignments = filter(lambda node: node.type == "assignment", recovered["nodes"])
        observed = {
            "root type": root.type,
            "root has error": root.has_error,
            "source": source,
            "path": recovered["path"],
            "rule_config": recovered["rule_config"],
            "assignments": [
                (node.start_byte, node.end_byte, node.has_error,
                 source[node.start_byte:node.end_byte])
                for node in assignments
            ],
        }
        failures.extend(
            f"context_from_source {field}: got {observed[field]!r}, expected {expect[field]!r}"
            for field in expect
            if observed[field] != expect[field]
        )
    return failures


def _fault_failures(given, expect, context):
    is_context = isinstance(context, dict) and "root" in context
    observed = {
        "is_err": _dig(context, "err", "is_err"),
        "category": _dig(context, "err", "category"),
        "code": _dig(context, "err", "code"),
        "detail.path": _dig(context, "err", "detail", "path"),
    }
    not_a_context = list(compress(
        [f"context_from_source({given['path']!r}) must fail closed, not a Python-parsed CheckContext: {context!r}"],
        [is_context],
    ))
    envelope = [
        f"context_from_source({given['path']!r}) {field}: got {observed[field]!r}, "
        f"expected {expect[field]!r} (got {context!r})"
        for field in expect
        if observed[field] != expect[field]
    ]
    return not_a_context + envelope


_CHECKS = {"context": _context_failures, "fault": _fault_failures}


def probe_context_from_source_recovered() -> list[str]:
    """A recognized .py source with a recovered syntax error yields a CheckContext
    carrying the recovered root and the intact __all__ assignment at its original
    byte offsets, while an unregistered suffix fails closed and returns the
    unplaceable_extension ParseFailure instead of a Python-parsed context."""
    failures = []
    for case in _CASES:
        given = case["given"]
        context = context_from_source(**given)
        failures.extend(_CHECKS[case["kind"]](given, case["expect"], context))
    return failures
