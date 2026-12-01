# scenario: resolve_aliases
# inherits: hd=python/honest-check/honest-check.hd::resolve_aliases -> feature=specs/features/honest-check.feature::resolve_aliases
from itertools import compress

from honest_check import resolve_aliases
from honest_parse import parse

# Each case: a real Python snippet, and the alias map resolve_aliases must return.
_CASES = [
    # Direct alias: the bound local name maps to the canonical constructor name.
    {
        "source": b"from honest_type import vocabulary as v\n",
        "expect": {"v": "vocabulary"},
    },
    # Module alias: the dotted alias maps to the dotted canonical module.
    {
        "source": b"import honest_type as ht\n",
        "expect": {"ht.*": "honest_type.*"},
    },
    {
        "source": b"from honest_type import vocabulary\n",
        "expect": {"vocabulary": "vocabulary"},
    },
    {
        "source": b"import honest_type\n",
        "expect": {"honest_type.*": "honest_type.*"},
    },
    {
        "source": b"import honest_type\nfrom honest_type import vocabulary as v\nimport os\n",
        "expect": {"honest_type.*": "honest_type.*", "v": "vocabulary"},
    },
    # Nothing framework imported: the empty map.
    {
        "source": b"import os\n",
        "expect": {},
    },
]


def probe_resolve_aliases():
    """resolve_aliases maps each framework-import local name to its canonical name."""
    messages = []
    mismatches = []
    for case in _CASES:
        root = parse(case["source"], "python").root_node
        got = resolve_aliases(root=root, source=case["source"])
        messages.append(
            f"resolve_aliases({case['source']!r}) -> {got!r}, "
            f"expected {case['expect']!r}"
        )
        mismatches.append(got != case["expect"])
    return list(compress(messages, mismatches))
