# scenario: resolve_aliases returns the exact map for the closed Python module set
# inherits: hd=python/honest-check/honest-check.hd::resolve_aliases -> feature=specs/features/honest-check.feature::resolve_aliases returns the exact map for the closed Python module set
from itertools import compress

from honest_check import resolve_aliases
from honest_parse import parse

_CASES = [
    {
        "source": (
            b'import honest_type as type_api\n'
            b'import honest_test as test_api\n'
            b'import honest_persist as persist_api\n'
            b'import honest_dom as dom_api\n'
            b'import honest_page as page_api\n'
            b'import honest_format as format_api\n'
            b'import honest_check as check_api\n'
            b'import honest_design as design_api\n'
            b'import honest_parse as parse_api\n'
            b'import honest_auth as auth_api\n'
            b'import honest_state as state_api\n'
            b'import honest_observe as observe_api\n'
            b'import honest_components as components_api\n'
            b'import honest_compose as compose_api\n'
            b'import honest_type\n'
            b'import os\n'
        ),
        "expect": {
            "type_api.*": "honest_type.*",
            "test_api.*": "honest_test.*",
            "persist_api.*": "honest_persist.*",
            "dom_api.*": "honest_dom.*",
            "page_api.*": "honest_page.*",
            "format_api.*": "honest_format.*",
            "check_api.*": "honest_check.*",
            "design_api.*": "honest_design.*",
            "parse_api.*": "honest_parse.*",
            "auth_api.*": "honest_auth.*",
            "state_api.*": "honest_state.*",
            "observe_api.*": "honest_observe.*",
            "components_api.*": "honest_components.*",
            "compose_api.*": "honest_compose.*",
            "honest_type.*": "honest_type.*",
        },
    },
]


def probe_resolve_aliases_closed_modules():
    """Return the exact alias map for the closed Python module set."""
    messages = []
    mismatches = []
    for case in _CASES:
        source = case["source"]
        root = parse(source, "python").root_node
        actual = resolve_aliases(root=root, source=source)
        messages.append(
            f"resolve_aliases({source!r}) -> {actual!r}, expected {case['expect']!r}"
        )
        mismatches.append(actual != case["expect"])
    return list(compress(messages, mismatches))
