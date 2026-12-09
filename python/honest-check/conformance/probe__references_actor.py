# scenario: _references_actor requires an actor identifier reference in the body
# inherits: hd=python/honest-check/honest-check.hd::_references_actor -> feature=specs/features/honest-check.feature::_references_actor requires an actor identifier reference in the body
"""Check actor evidence in authorizing links from recovered Python roots."""

from honest_check.context import assemble_context, read_parsed_tree, root_of
from honest_check.crossing import _authorizing_links, _references_actor, empty_rule_config


def probe__references_actor() -> list[str]:
    """Require body identifier evidence and reject string and parameter occurrences."""
    path = "svc/links.py"
    source = (
        b'# caf\xc3\xa9\n'
        b'@link(authorizes=True)\ndef clean(actor): return actor\n'
        b'@link(authorizes=True)\ndef gated(request): return "actor"\n'
        b'@link(authorizes=False)\ndef ordinary(request): return request\n'
        b'broken =\n'
    )
    parameter_source = source.replace(
        b'def gated(request): return "actor"', b'def gated(actor): return request'
    )
    fixtures = (
        (source, (("clean", "body identifier", True), ("gated", "body string", False))),
        (parameter_source, (("gated", "parameter only", False),)),
    )
    failures = []
    for fixture_source, cases in fixtures:
        parsed = read_parsed_tree(fixture_source, "python")
        match parsed:
            case {"err": failure}:
                failures.append(f"{path}: expected a recovered Python tree, got {failure!r}")
                continue
        root = root_of(parsed)
        match root.has_error:
            case False:
                failures.append(f"{path}: expected a recovered Python root with has_error=True")
                continue
        ctx = assemble_context(root, fixture_source, path, empty_rule_config())
        entries = {entry["name"]: entry for entry in _authorizing_links(ctx)}
        for name, occurrence, expected in cases:
            match name in entries:
                case False:
                    failures.append(f"{path}: missing authorizing link {name}")
                    continue
            observed = _references_actor(entries[name])
            match observed is expected:
                case False:
                    failures.append(
                        f"_references_actor {name} ({occurrence}): expected {expected!r}, got {observed!r}"
                    )
    return failures
