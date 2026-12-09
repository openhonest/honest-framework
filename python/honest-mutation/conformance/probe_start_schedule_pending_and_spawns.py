# scenario: start_schedule makes every job pending and spawns no more workers than jobs
# inherits: hd=python/honest-mutation/honest-mutation.hd::start_schedule -> feature=specs/features/honest-mutation.feature::start_schedule makes every job pending and spawns no more workers than jobs
"""start_schedule makes every job pending and spawns no more workers than jobs."""

from honest_mutation.run import start_schedule


def CHECK(bad, name, got, expect):
    if got != expect:
        bad.append(f"{name}: got {got!r}, expected {expect!r}")


def JOB(position):
    return {"position": position, "fqmn": "honest_x.a", "path": "honest-x/src/honest_x/a.py", "source": f"x = {position}\n"}


def probe_start_schedule_pending_and_spawns():
    bad = []
    for count, workers in ((2, 4), (5, 2)):
        got = start_schedule([JOB(position) for position in range(count)], workers)
        spawns = [{"kind": "spawn", "worker": number, "job": None} for number in (0, 1)]
        CHECK(bad, f"{count} jobs, {workers} workers", got, {"pending": [JOB(position) for position in range(count)], "idle": [0, 1], "busy": {}, "outcomes": {}, "laws": {}, "reasons": {}, "actions": spawns, "done": False})
    return bad
