# scenario: check_source respects the explicit orchestrator duplication threshold
# inherits: hd=python/honest-check/honest-check.hd::check_source -> feature=specs/features/honest-check.feature::check_source respects the explicit orchestrator duplication threshold
"""Exercise the public Checker source entry with declared orchestrators."""

from honest_check import build_context, check_source

_SOURCE = b"""def alpha():
    head()
    read()
    shape()
    alpha_tail()

def beta():
    read()
    shape()
    beta_tail()

def unrelated():
    read()
    shape()
"""
_ROLES = {0: "orchestrator", _SOURCE.index(b"def beta"): "orchestrator"}


def probe_check_source_or003_threshold():
    failures = []
    cases = (
        ({"HC-OR003": {"min_run": 2}}, 1),
        ({"HC-OR003": {"min_run": 3}}, 0),
        ({"HC-OR003": {}}, 0),
        ({}, 0),
    )
    for config, expected in cases:
        context = build_context(_SOURCE, "orchestration.py", config)
        findings = [
            finding for finding in check_source(context, _ROLES)
            if finding["rule_id"] == "HC-OR003"
        ]
        if len(findings) != expected:
            failures.append(f"{config!r}: expected {expected} warning(s), got {findings!r}")
        for finding in findings:
            message = finding["message"]
            if not (
                finding["severity"] == "warning"
                and finding["source_location"] == "orchestration.py:7:1"
                and all(value in message for value in ("alpha", "beta", "2 consecutive", "pure helper", "chain"))
            ):
                failures.append(f"wrong warning: {finding!r}")
    return failures
