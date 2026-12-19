# scenario: build_context preserves Python fallback and a recovered root
# inherits: hd=python/honest-check/honest-check.hd::build_context -> feature=specs/features/honest-check.feature::build_context preserves Python fallback and a recovered root

from itertools import compress

from honest_check import build_context

# The fail-closed fault surfaces as honest-parse's own err envelope, the wrapped
# shape {"err": {is_err, code, category, message, results, detail}}.
_FAULT_CODE = "unplaceable_extension"
_FAULT_CATEGORY = "client"

_CASES = [
    {
        # regression guard: a recognized .py path with a damaged-but-parseable
        # tree still yields a CheckContext with a recovered root. Green before
        # and after the fail-closed change.
        "kind": "context",
        "given": {
            "source": b"# caf\xc3\xa9\nimport os\nbroken =\n",
            "path": "src/mod.py",
            "rule_config": {"HC-OR003": {"min_run": 5}},
        },
        "expect": {
            "root type": "module",
            "root has error": True,
            "source": b"# caf\xc3\xa9\nimport os\nbroken =\n",
            "path": "src/mod.py",
            "import byte slices": [b"import os"],
        },
    },
    {
        # fail-closed: an unregistered suffix makes build_context return the
        # ParseFailure, NOT a Python-parsed CheckContext.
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
    has_root = isinstance(context, dict) and "root" in context
    failures = list(compress(
        [f"build_context({given['path']!r}) should return a context with a recovered root, got {context!r}"],
        [not has_root],
    ))
    for root in compress([context.get("root") if has_root else None], [has_root]):
        imports = filter(lambda node: node.type == "import_statement", root.named_children)
        observed = {
            "root type": root.type,
            "root has error": root.has_error,
            "source": context["source"],
            "path": context["path"],
            "import byte slices": [
                given["source"][node.start_byte:node.end_byte] for node in imports
            ],
        }
        failures.extend(
            f"build_context {field}: got {observed[field]!r}, expected {expect[field]!r}"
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
    envelope = [
        f"build_context({given['path']!r}) {field}: got {observed[field]!r}, "
        f"expected {expect[field]!r} (got {context!r})"
        for field in expect
        if observed[field] != expect[field]
    ]
    not_a_context = list(compress(
        [f"build_context({given['path']!r}) must fail closed, not return a Python-parsed CheckContext: {context!r}"],
        [is_context],
    ))
    return not_a_context + envelope


_CHECKS = {"context": _context_failures, "fault": _fault_failures}


def probe_build_context_recovered() -> list[str]:
    """A recognized .py path keeps Python recovery and original byte offsets, and
    an unregistered suffix fails closed with the unplaceable_extension ParseFailure
    instead of a Python-parsed context."""
    failures = []
    for case in _CASES:
        given = case["given"]
        context = build_context(**given)
        failures.extend(_CHECKS[case["kind"]](given, case["expect"], context))
    return failures
