# scenario: _configured_findings binds only explicitly configured callbacks
# inherits: hd=python/honest-check/honest-check.hd::_configured_findings -> feature=specs/features/honest-check.feature::_configured_findings binds only explicitly configured callbacks
from honest_check import build_context
from honest_check.orchestration_rules import _configured_findings

_SOURCE = b"""@orchestrator
def first():
    read()

@orchestrator
def second():
    read()
"""


def probe_configured_findings():
    failures = []
    for config, count in (
        ({}, 0),
        ({"HC-OR003": {}}, 0),
        ({"HC-OR003": {"min_run": 1}}, 1),
        ({"HC-OR003": {"min_run": 2}}, 0),
        ({"unrelated": {"min_run": 1}}, 0),
    ):
        context = build_context(_SOURCE, "configured.py", config)
        findings = _configured_findings(context)
        if len(findings) != count:
            failures.append(f"{config!r}: expected {count} warnings, got {findings!r}")
    return failures
