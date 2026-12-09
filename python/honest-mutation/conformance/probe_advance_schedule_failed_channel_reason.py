# scenario: advance_schedule records the parent's diagnostic for a failed channel with a result
# inherits: hd=python/honest-mutation/honest-mutation.hd::advance_schedule -> feature=specs/features/honest-mutation.feature::advance_schedule records the parent's diagnostic for a failed channel with a result
"""advance_schedule records the parent's diagnostic for a failed channel with a result."""

from honest_mutation.run import advance_schedule


def probe_advance_schedule_failed_channel_reason():
    job = {"position": 4, "fqmn": "honest_x.a", "path": "honest-x/src/honest_x/a.py", "source": "x = 4\n"}
    schedule = {"pending": [], "idle": [], "busy": {1: {"job": job, "since": 100.0}}, "outcomes": {}, "laws": {}, "reasons": {}, "actions": [], "done": False}
    sight = {"worker": 1, "alive": True, "has_result": True, "channel_failed": True, "message": None, "resident_bytes": None}
    got = advance_schedule(schedule, [sight], [], 140.0, {"timeout_seconds": 30, "deadline_seconds": 45, "memory_bytes": 1000})
    rows = [
        ("outcomes", got["outcomes"], {4: {"observation": "undecided", "cause": "harness_fault"}}),
        ("reasons", got["reasons"], {4: "the worker or its channel failed"}),
        ("actions", got["actions"], [{"kind": "kill", "worker": 1, "job": None}, {"kind": "reap", "worker": 1, "job": job}]),
    ]
    return [f"{name}: got {value!r}, expected {expect!r}" for name, value, expect in rows if value != expect]
