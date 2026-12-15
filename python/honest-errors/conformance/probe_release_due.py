# scenario: release_due
# inherits: hd=python/honest-errors/honest-errors.hd::release_due -> feature=specs/features/honest-errors.feature::release_due
from copy import deepcopy

from honest_errors import NOTHING, pick, read_or, release_due

_NOW = "2026-11-15T12:00:00Z"


def _entry(line, status, due):
    return {
        "key": {"exception_type": "ValueError", "file": "svc.py", "line": line},
        "status": status,
        "until": NOTHING,
        "due": due,
    }


def probe_release_due():
    """Release only dated pending entries, once, in input order."""
    overdue = _entry(1, "pending", "2026-11-15T11:59:00Z")
    legacy = _entry(2, "showing", _NOW)
    exact = _entry(3, "pending", _NOW)
    future = _entry(4, "pending", "2026-11-15T12:01:00Z")
    undated = _entry(5, "pending", NOTHING)
    state = {"live": [overdue, legacy, exact, future, undated]}
    before = deepcopy(state)
    expected_live = [
        {**_entry(1, "showing", NOTHING), "released_schedule": True},
        legacy,
        {**_entry(3, "showing", NOTHING), "released_schedule": True},
        future,
        undated,
    ]
    expected_actions = [{"key": entry["key"], "report": NOTHING, "kind": "show"} for entry in (overdue, exact)]
    first = release_due(state, _NOW)
    again = release_due(first["state"], _NOW)
    failures = []
    if first != {"state": {"live": expected_live}, "actions": expected_actions}:
        failures.append(f"Wrong release state or actions: {first!r}")
    if again != {"state": {"live": expected_live}, "actions": []}:
        failures.append(f"Repeated advance should emit no release: {again!r}")
    if state != before:
        failures.append("release_due mutated its input")
    return failures


def probe_dispatch():
    calls = []

    def fallback():
        calls.append("fallback")
        return "fallback"

    results = [
        pick(True, lambda: "true", fallback),
        pick(False, fallback, lambda: "false"),
        read_or({"key": NOTHING}, "key", fallback),
        read_or({}, "key", fallback),
    ]
    if results != ["true", "false", NOTHING, "fallback"] or calls != ["fallback"]:
        return [f"Unexpected dispatch results {results!r}, fallback calls {calls!r}"]
    return []
