# scenario: check_parsed_auth uses recovered provider and actor body evidence
# inherits: hd=python/honest-check/honest-check.hd::check_parsed_auth -> feature=specs/features/honest-check.feature::check_parsed_auth uses recovered provider and actor body evidence
"""Check provider and actor evidence from the supplied recovered contexts."""

from honest_check import crossing
from honest_check.context import assemble_context, read_parsed_tree, root_of


def probe_check_parsed_auth() -> list[str]:
    """Require exact findings for the original, no-provider, and parameter-only cases."""
    check = vars(crossing).get("check_parsed_auth")
    if check is None:
        return ["cannot import name 'check_parsed_auth' from 'honest_check.crossing'"]

    gated = b'def gated(request): return "actor"'
    parameter_only = b"def gated(actor): return request"
    links = (
        b"# caf\xc3\xa9\n"
        b"@link(authorizes=True)\n"
        b"def clean(actor): return actor\n"
        b"@link(authorizes=True)\n"
        + gated
        + b"\n@link(authorizes=False)\n"
        b"def ordinary(request): return request\n"
        b"broken =\n"
    )
    fixtures = [
        ("provider", "svc/provider.ts", b"register_auth_provider(provider)\nbroken =\n"),
        ("links", "svc/links.py", links),
        ("parameter-only links", "svc/links.py", links.replace(gated, parameter_only, 1)),
    ]
    contexts = []
    for label, path, source in fixtures:
        parsed = read_parsed_tree(source, "python")
        match parsed:
            case {"err": failure}:
                return [f"{label}: expected a recovered Python tree for {path}, got {failure!r}"]
        root = root_of(parsed)
        if not root.has_error:
            return [f"{label}: expected a recovered Python root for {path} with has_error=True"]
        contexts.append(assemble_context(root, source, path, crossing.empty_rule_config()))

    provider, original, modified = contexts
    actor_error = {
        "rule_id": "HC-A002",
        "severity": "error",
        "source_location": "svc/links.py:5:1",
        "message": "actor trusted from request input instead of the boundary",
        "context": gated.decode("utf-8"),
        "fixable": False,
    }
    provider_warning = {
        "rule_id": "HC-A001",
        "severity": "warning",
        "source_location": "svc/links.py:3:1",
        "message": "no AuthProvider registered; actor-using operations are unverifiable",
        "context": "def clean(actor): return actor",
        "fixable": False,
    }
    cases = [
        ("recovered provider", [provider, original], [actor_error]),
        ("no provider", [original], [provider_warning]),
        (
            "parameter-only actor",
            [provider, modified],
            [{**actor_error, "context": parameter_only.decode("utf-8")}],
        ),
    ]
    failures = []
    for label, supplied, expected in cases:
        observed = check(supplied)
        if observed != expected:
            failures.append(f"check_parsed_auth ({label}): expected {expected!r}, got {observed!r}")
    return failures
