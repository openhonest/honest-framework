# scenario: advance_schedule reaps a live worker that delivered a result whatever ending it reports
# inherits: hd=python/honest-mutation/honest-mutation.hd::advance_schedule -> feature=specs/features/honest-mutation.feature::advance_schedule reaps a live worker that delivered a result whatever ending it reports
"""advance_schedule reaps a live worker that delivered a result whatever ending it reports."""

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


def probe_advance_schedule_keeps_live_worker():
    bad = []
    rows = (("returned", O("survived")), ("alarm", O("undecided", "time_bound")), ("memory_error", O("undecided", "memory_bound")),
            ("worker_exception", O("undecided", "harness_fault")), ("cleanup_failed", O("undecided", "harness_fault")))
    for ending, expect in rows:
        for pending in ((), (JOB(7),)):
            schedule = SCHEDULE(pending=pending, busy={1: {"job": JOB(4), "since": SINCE}})
            got = advance_schedule(schedule, [SIGHT(message=MESSAGE(ending), resident=2000)], [], PAST, BOUNDS)
            label = f"{ending} pending={len(pending)}"
            more = [ACT("spawn", 1), ACT("send", 1, JOB(7))] if pending else []
            CHECK(bad, label + " actions", got["actions"], [ACT("reap", 1, JOB(4)), *more])
            CHECK(bad, label + " not idle", got["idle"], [])
            CHECK(bad, label + " busy", list(got["busy"]), [1] if pending else [])
            CHECK(bad, label + " outcome", got["outcomes"], {4: expect})
    return bad
