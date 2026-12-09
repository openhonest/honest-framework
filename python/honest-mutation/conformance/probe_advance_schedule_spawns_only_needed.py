# scenario: advance_schedule spawns only as many new processes as there are pending jobs without an idle number
# inherits: hd=python/honest-mutation/honest-mutation.hd::advance_schedule -> feature=specs/features/honest-mutation.feature::advance_schedule spawns only as many new processes as there are pending jobs without an idle number
"""advance_schedule spawns only as many new processes as there are pending jobs without an idle number."""

from honest_mutation.run import advance_schedule


def O(observation, cause=None):
    return {"observation": observation, "cause": cause}


def CHECK(bad, name, got, expect):
    if got != expect:
        bad.append(f"{name}: got {got!r}, expected {expect!r}")


def JOB(position):
    return {"position": position, "fqmn": "honest_x.a", "path": "honest-x/src/honest_x/a.py", "source": f"x = {position}\n"}


def ACT(kind, worker, job=None):
    return {"kind": kind, "worker": worker, "job": job}


BOUNDS = {"timeout_seconds": 30, "deadline_seconds": 45, "memory_bytes": 1000}
SINCE = 100.0
INSIDE = 140.0  # past the 30 second alarm and inside the 45 second hard deadline
PAST = 146.0


def SCHEDULE(pending=(), idle=(), busy=None):
    return {"pending": list(pending), "idle": list(idle), "busy": busy or {}, "outcomes": {}, "laws": {}, "reasons": {}, "actions": [], "done": False}


def ONE_BUSY():
    return SCHEDULE(busy={1: {"job": JOB(4), "since": SINCE}})


def SIGHT(alive=True, message=None, channel_failed=False, resident=10):
    return {"worker": 1, "alive": alive, "has_result": message is not None, "channel_failed": channel_failed, "message": message, "resident_bytes": resident}


def MESSAGE(ending, errno=None):
    return {"ending": ending, "errno": errno, "reason": None, "law": None}


def probe_advance_schedule_spawns_only_needed():
    bad = []
    schedule = SCHEDULE(pending=[JOB(7)], busy={0: {"job": JOB(4), "since": SINCE}, 1: {"job": JOB(5), "since": SINCE}})
    sights = [{**SIGHT(message=MESSAGE("returned")), "worker": number} for number in (0, 1)]
    got = advance_schedule(schedule, sights, [], INSIDE, BOUNDS)
    CHECK(bad, "actions", got["actions"], [ACT("reap", 0, JOB(4)), ACT("spawn", 0), ACT("reap", 1, JOB(5)), ACT("send", 0, JOB(7))])
    CHECK(bad, "worker 1 not idle", 1 in got["idle"], False)
    return bad
