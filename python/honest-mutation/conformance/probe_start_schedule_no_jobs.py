# scenario: start_schedule is done at once with no jobs
# inherits: hd=python/honest-mutation/honest-mutation.hd::start_schedule -> feature=specs/features/honest-mutation.feature::start_schedule is done at once with no jobs
"""start_schedule is done at once with no jobs."""

from honest_mutation.run import start_schedule


def CHECK(bad, name, got, expect):
    if got != expect:
        bad.append(f"{name}: got {got!r}, expected {expect!r}")


def JOB(position):
    return {"position": position, "fqmn": "honest_x.a", "path": "honest-x/src/honest_x/a.py", "source": f"x = {position}\n"}


def probe_start_schedule_no_jobs():
    bad = []
    got = start_schedule([], 4)
    CHECK(bad, "schedule", got, {"pending": [], "idle": [], "busy": {}, "outcomes": {}, "laws": {}, "reasons": {}, "actions": [], "done": True})
    return bad
