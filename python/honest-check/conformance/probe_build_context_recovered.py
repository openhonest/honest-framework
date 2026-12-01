# scenario: build_context preserves Python fallback and a recovered root
# inherits: hd=python/honest-check/honest-check.hd::build_context -> feature=specs/features/honest-check.feature::build_context preserves Python fallback and a recovered root

from itertools import compress

from honest_check import build_context


_CASES = [
    {
        "given": {
            "source": b"# caf\xc3\xa9\nimport os\nbroken =\n",
            "path": "src/extensionless",
            "rule_config": {"HC-OR003": {"min_run": 5}},
        },
        "expect": {
            "root type": "module",
            "root has error": True,
            "source": b"# caf\xc3\xa9\nimport os\nbroken =\n",
            "path": "src/extensionless",
            "import byte slices": [b"import os"],
        },
    },
]


def probe_build_context_recovered() -> list[str]:
    """Keep Python recovery and original byte offsets on an extensionless path."""
    failures = []
    for case in _CASES:
        given = case["given"]
        context = build_context(**given)
        has_root = "root" in context
        failures.extend(compress(
            ["build_context should return a context with a recovered root"],
            [not has_root],
        ))
        for root_key in compress(["root"], [has_root]):
            root = context[root_key]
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
            mismatches = filter(
                lambda field: observed[field] != case["expect"][field],
                case["expect"],
            )
            for field in mismatches:
                expected = case["expect"][field]
                failures.append(
                    f"build_context {field}: got {observed[field]!r}, expected {expected!r}"
                )
    return failures
