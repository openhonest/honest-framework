# scenario: context_from_source assembles a recovered context
# inherits: hd=python/honest-check/honest-check.hd::context_from_source -> feature=specs/features/honest-check.feature::context_from_source assembles a recovered context

from itertools import compress

from honest_check.context import context_from_source


_CASES = [
    {
        "given": {
            "source": b'# caf\xc3\xa9\n__all__ = ["read", "write", "read"]\nbroken =\n',
            "path": "src/exports.unrecognized",
            "rule_config": {"HC-OR003": {"min_run": 5}},
        },
        "expect": {
            "root type": "module",
            "root has error": True,
            "source": b'# caf\xc3\xa9\n__all__ = ["read", "write", "read"]\nbroken =\n',
            "path": "src/exports.unrecognized",
            "rule_config": {"HC-OR003": {"min_run": 5}},
            "assignments": [(8, 43, False, b'__all__ = ["read", "write", "read"]')],
        },
    },
]


def probe_context_from_source_recovered() -> list[str]:
    """Assemble the recovered Python root and intact assignment on a suffix miss."""
    failures = []
    for case in _CASES:
        context = context_from_source(**case["given"])
        has_context = {"root", "nodes", "source", "path", "rule_config"} <= context.keys()
        failures.extend(compress(
            ["context_from_source should return a recovered context"],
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
            mismatches = filter(
                lambda field: observed[field] != case["expect"][field],
                case["expect"],
            )
            for field in mismatches:
                expected = case["expect"][field]
                failures.append(
                    f"context_from_source {field}: got {observed[field]!r}, expected {expected!r}"
                )
    return failures
