# scenario: _orchestrator_sequences uses exact roles and a definition's own calls
# inherits: hd=python/honest-check/honest-check.hd::_orchestrator_sequences -> feature=specs/features/honest-check.feature::_orchestrator_sequences uses exact roles and a definition's own calls
from honest_check import build_context
from honest_check.orchestration_rules import _orchestrator_sequences

_SOURCE = b"""def repeat():
    start()
    def local():
        hidden()
    factory()()
    finish()

def repeat():
    unowned()

@orchestrator
def declared():
    publish()
"""


def probe_orchestrator_sequences():
    context = build_context(_SOURCE, "sequences.py", {})
    cases = (
        ({0: "orchestrator"}, [
            ("repeat", ["start", f"<unknown call at byte {_SOURCE.index(b'factory')}>", "factory", "finish"]),
            ("declared", ["publish"]),
        ]),
        ({"repeat": "orchestrator", "declared": "pure"}, [
            ("repeat", ["start", f"<unknown call at byte {_SOURCE.index(b'factory')}>", "factory", "finish"]),
            ("repeat", ["unowned"]),
        ]),
    )
    failures = []
    for roles, expected in cases:
        results = _orchestrator_sequences({**context, "roles": roles})
        actual = [(entry["name"], entry["calls"]) for entry in results]
        if actual != expected:
            failures.append(f"{roles!r}: {actual!r} != {expected!r}")
    return failures
