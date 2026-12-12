# scenario: advance_parse prepares the context for an intact tree
# inherits: hd=python/honest-check/honest-check.hd::advance_parse -> feature=specs/features/honest-check.feature::advance_parse prepares the context for an intact tree
# scenario: advance_parse prepares the context for a recovered tree
# inherits: hd=python/honest-check/honest-check.hd::advance_parse -> feature=specs/features/honest-check.feature::advance_parse prepares the context for a recovered tree
# scenario: advance_parse preserves the failure for an explicit unknown grammar
# inherits: hd=python/honest-check/honest-check.hd::advance_parse -> feature=specs/features/honest-check.feature::advance_parse preserves the failure for an explicit unknown grammar

from cProfile import Profile
from itertools import compress

from honest_check.context import advance_parse, assemble_context
from honest_parse import parse

_TREE_CASES = (
    ("intact", b"answer = 42\n", False),
    ("recovered", b"broken =\n", True),
)


def probe_advance_parse() -> list[str]:
    """Keep the parser's tree or failure and offer only assembled contexts to continue."""
    failures = []
    path = "pkg/module.py"
    for label, fixture, has_error in _TREE_CASES:
        # Give each call a separate buffer so an equal substitute fails the identity check.
        source = bytes(bytearray(fixture))
        rule_config = {"HC-OR003": {"min_run": 7}}
        tree = parse(source, "python")
        expected_root = tree.root_node
        progress = advance_parse(
            parsed=tree, source=source, path=path, rule_config=rule_config,
        )
        value = progress.get("value")
        match value:
            case {"root": root, "source": actual_source, "path": actual_path,
                  "rule_config": actual_config}:
                ready = progress.get("ready")
                # Tree-sitter compares native node identity across fresh Python wrappers.
                checks = (
                    (root == expected_root, "expected the supplied tree's root"),
                    (root.has_error is has_error, f"expected has_error={has_error}"),
                    (actual_source is source, "expected the original byte buffer"),
                    (actual_path == path, "expected path pkg/module.py"),
                    (actual_config == {"HC-OR003": {"min_run": 7}}, "expected min_run=7"),
                    (
                        ready == [value] and ready[0] is value,
                        "expected ready to contain only the same context as value",
                    ),
                )
                for passed, message in checks:
                    failures.extend({True: (), False: (f"{label}: {message}",)}[passed])
            case _:
                failures.append(f"{label}: expected a context in value")

    source = b"broken =\n"
    envelope = parse(source, "zzz")
    profile = Profile()
    progress = profile.runcall(
        advance_parse, parsed=envelope, source=source, path=path,
        rule_config={"HC-OR003": {"min_run": 7}},
    )
    value = progress.get("value")
    match value:
        case {"err": {"code": code, "detail": detail}}:
            failures.extend(compress(
                ("zzz: expected unknown_grammar", "zzz: expected detail.language to be zzz"),
                (code != "unknown_grammar", detail.get("language") != "zzz"),
            ))
        case _:
            failures.append("zzz: expected a grammar fault in value")
    checks = (
        (value is envelope, "zzz: expected the original failure envelope"),
        (progress.get("ready") == [], "zzz: expected empty ready"),
        (
            all(entry.code is not assemble_context.__code__ for entry in profile.getstats()),
            "zzz: expected zero context assembly",
        ),
    )
    for passed, message in checks:
        failures.extend({True: (), False: (message,)}[passed])
    return failures
