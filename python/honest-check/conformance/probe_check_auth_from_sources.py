# scenario: check_auth_from_sources uses recovered provider and actor body evidence
# inherits: hd=python/honest-check/honest-check.hd::check_auth_from_sources -> feature=specs/features/honest-check.feature::check_auth_from_sources uses recovered provider and actor body evidence
"""Pin the auth adapter's diagnostics for recovered sources and provider eligibility."""

from honest_check import crossing

def probe_check_auth_from_sources() -> list[str]:
    """Compare the full ordered diagnostics for the three source lists."""
    check = vars(crossing).get("check_auth_from_sources")
    match check:
        case None:
            return ["cannot import name 'check_auth_from_sources' from 'honest_check.crossing'"]

    provider = {
        "path": "svc/provider.ts",
        "text": b"register_auth_provider(provider)\nbroken =\n",
    }
    links = {
        "path": "svc/links.py",
        "text": b"# caf\xc3\xa9\n"
        b"@link(authorizes=True)\n"
        b"def clean(actor): return actor\n"
        b"@link(authorizes=True)\n"
        b'def gated(request): return "actor"\n'
        b"@link(authorizes=False)\n"
        b"def ordinary(request): return request\n"
        b"broken =\n",
    }
    ignored_provider = {
        "path": "svc/provider",
        "text": b"register_auth_provider(ignored)\n",
    }
    parameter_only = {
        "path": links["path"],
        "text": links["text"].replace(
            b'def gated(request): return "actor"', b"def gated(actor): return request"
        ),
    }
    missing_actor = {
        "rule_id": "HC-A002",
        "severity": "error",
        "source_location": "svc/links.py:5:1",
        "message": "actor trusted from request input instead of the boundary",
        "context": 'def gated(request): return "actor"',
        "fixable": False,
    }
    cases = [
        (
            "recovered .ts provider and string-literal actor",
            [provider, links, ignored_provider],
            [missing_actor],
        ),
        (
            "extensionless provider alone",
            [links, ignored_provider],
            [{
                "rule_id": "HC-A001",
                "severity": "warning",
                "source_location": "svc/links.py:3:1",
                "message": "no AuthProvider registered; actor-using operations are unverifiable",
                "context": "def clean(actor): return actor",
                "fixable": False,
            }],
        ),
        (
            "recovered .ts provider and parameter-only actor",
            [provider, parameter_only, ignored_provider],
            [{**missing_actor, "context": "def gated(actor): return request"}],
        ),
    ]
    failures = []
    for label, sources, expected in cases:
        observed = check(sources=sources)
        match observed == expected:
            case False:
                failures.append(f"{label}: expected {expected!r}, got {observed!r}")
    return failures
