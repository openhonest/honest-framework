# scenario: check_orchestrator_duplication warns once for an eligible pair
# inherits: hd=python/honest-check/honest-check.hd::check_orchestrator_duplication -> feature=specs/features/honest-check.feature::check_orchestrator_duplication warns once for an eligible pair
from honest_check import build_context
from honest_check.orchestration_rules import check_orchestrator_duplication

_SOURCE = b"""@orchestrator
def first():
    read()
    shape()

@orchestrator
def second():
    read()
    shape()

@orchestrator
def third():
    read()
    split()
    shape()
"""


def probe_check_orchestrator_duplication():
    context = build_context(_SOURCE, "pairs.py", {})
    failures = []
    for threshold, count in ((1, 3), (2, 1), (3, 0)):
        warnings = check_orchestrator_duplication(context, threshold)
        if len(warnings) != count:
            failures.append(f"{threshold}: expected {count} warnings, got {warnings!r}")
        if threshold == 2 and len(warnings) == 1:
            finding = warnings[0]
            if finding["source_location"] != "pairs.py:7:1" or "2 consecutive" not in finding["message"]:
                failures.append(f"wrong pair: {finding!r}")
    return failures
