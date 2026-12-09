# scenario: build_context
# inherits: hd=python/honest-check/honest-check.hd::build_context -> feature=specs/features/honest-check.feature::build_context
"""Honest probe for honest-check's build_context (feature Scenario: build_context).

build_context is the one pure builder of the per-file CheckContext (section 3.4).
Given real source bytes, a path and the project's declared rule_config, it parses
the source under the grammar honest-parse selects from the path, resolves the
import aliases by calling resolve_aliases, walks the syntax-tree nodes into the
node list, reads the declared function-to-role map, merges honest-check's one
configurable rule's documented value (HC-OR003 min_run = 3) over the project's
declared rule_config, and returns one CheckContext record carrying the parsed
root, the node list, the alias map, the role map, the source bytes, the path and
the resolved per-rule settings.

Each case feeds concrete bytes + path + rule_config and pins the fields the
scenario fixes. The returned source and path are those handed in verbatim. The
resolved rule_config always carries {"HC-OR003": {"min_run": N}}: N = 3 when the
project declared nothing (the documented value merged in), the project's override
otherwise. The alias map is the resolve_aliases result — {"v": "vocabulary"} for a
direct framework import, the empty map when nothing framework is imported (the
explicit absence case). The root is a clean Python module over the supplied
source, and the node list is the full honest-parse walk from that root.
"""
from itertools import compress

import honest_parse


# Each case: the bytes, path and project-declared rule_config handed to
# build_context, and the context fields the scenario fixes. expect_aliases pins
# the resolve_aliases result; expect_rule_config pins the documented-value merge.
_CASES = [
    {
        "source": b"from honest_type import vocabulary as v\n",
        "path": "mod.py",
        "rule_config": {},
        "expect_rule_config": {"HC-OR003": {"min_run": 3}},
        "expect_aliases": {"v": "vocabulary"},
    },
    {
        # No framework import: resolve_aliases answers the empty map (the explicit
        # absence case). A project override of min_run survives the merge unchanged.
        "source": b"x = 1\n",
        "path": "other.py",
        "rule_config": {"HC-OR003": {"min_run": 5}},
        "expect_rule_config": {"HC-OR003": {"min_run": 5}},
        "expect_aliases": {},
    },
]


def probe_build_context():
    """build_context returns the CheckContext holding the verbatim source and path, the resolved rule_config, the resolve_aliases map and the full node walk."""
    try:
        from honest_check import build_context
    except ImportError as exc:
        return [f"cannot import build_context: {exc}"]

    bad = []
    for case in _CASES:
        ctx = build_context(
            source=case["source"],
            path=case["path"],
            rule_config=case["rule_config"],
        )
        if ctx["source"] != case["source"]:
            bad.append(
                f"build_context({case['source']!r}).source -> {ctx['source']!r}, "
                f"expected {case['source']!r}"
            )
        if ctx["path"] != case["path"]:
            bad.append(
                f"build_context({case['source']!r}).path -> {ctx['path']!r}, "
                f"expected {case['path']!r}"
            )
        if ctx["rule_config"] != case["expect_rule_config"]:
            bad.append(
                f"build_context({case['source']!r}).rule_config -> {ctx['rule_config']!r}, "
                f"expected {case['expect_rule_config']!r}"
            )
        if ctx["aliases"] != case["expect_aliases"]:
            bad.append(
                f"build_context({case['source']!r}).aliases -> {ctx['aliases']!r}, "
                f"expected {case['expect_aliases']!r}"
            )
        root = ctx["root"]
        expected_nodes = honest_parse.walk(root)
        root_failures = [
            f"build_context({case['source']!r}).root -> "
            f"type={root.type!r}, has_error={root.has_error}, "
            "expected type='module', has_error=False",
            f"build_context({case['source']!r}).root.text -> {root.text!r}, "
            f"expected {case['source']!r}",
            f"build_context({case['source']!r}).nodes differs from "
            f"the full walk from its root ({len(expected_nodes)} nodes)",
        ]
        bad.extend(compress(root_failures, (
            (root.type, root.has_error) != ("module", False),
            root.text != case["source"],
            ctx["nodes"] != expected_nodes,
        )))
    return bad
