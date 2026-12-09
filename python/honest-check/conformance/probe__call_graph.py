# scenario: _call_graph connects direct calls and referenced dispatch tables
# inherits: hd=python/honest-check/honest-check.hd::_call_graph -> feature=specs/features/honest-check.feature::_call_graph connects direct calls and referenced dispatch tables
"""Pin the complete graph of known calls and referenced dispatch tables."""

from itertools import compress

from honest_check.context import assemble_context, read_parsed_tree, root_of
from honest_check.crossing import _call_graph, _role_entries, empty_rule_config


def probe__call_graph() -> list[str]:
    cases = [
        {
            "sources": [
                (
                    "app.py",
                    b"def run():\n    helper()\n    unknown()\n"
                    b"    return routes['ok']\n\ndef helper(): pass\n",
                ),
                ("target.py", b"def picked(): pass\ndef stranded(): pass\n"),
            ],
            "tables": {"routes": {"picked"}},
            "expect": {
                "run": {"helper", "dispatch:routes"},
                "helper": set(),
                "picked": set(),
                "stranded": set(),
                "dispatch:routes": {"picked"},
            },
        },
    ]
    bad = []
    for case in cases:
        contexts = [
            assemble_context(root_of(read_parsed_tree(source, "python")), source, path, empty_rule_config())
            for path, source in case["sources"]
        ]
        graph = _call_graph(_role_entries(contexts), case["tables"])
        observed = {name: sorted(edges) for name, edges in graph.items()}
        expected = {name: sorted(edges) for name, edges in case["expect"].items()}
        bad.extend(compress(
            [f"_call_graph returned {observed!r}, expected {expected!r}"],
            [graph != case["expect"]],
        ))
    return bad
