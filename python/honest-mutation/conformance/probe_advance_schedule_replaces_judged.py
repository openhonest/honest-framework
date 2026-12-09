# scenario: advance_schedule disposes of a worker the parent judged and names the judged job on its reap
# inherits: hd=python/honest-mutation/honest-mutation.hd::advance_schedule -> feature=specs/features/honest-mutation.feature::advance_schedule disposes of a worker the parent judged and names the judged job on its reap
"""advance_schedule disposes of a worker the parent judged and names the judged job on its reap."""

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


def probe_advance_schedule_replaces_judged():
    bad = []
    rows = (("failed channel", SIGHT(channel_failed=True), INSIDE, "harness_fault"), ("dead", SIGHT(alive=False), INSIDE, "harness_fault"),
            ("memory", SIGHT(resident=2000), INSIDE, "memory_bound"), ("deadline", SIGHT(), PAST, "time_bound"))
    for name, sight, now, cause in rows:
        for pending in ((), (JOB(7),)):
            def made():
                return SCHEDULE(pending=pending, busy={1: {"job": JOB(4), "since": SINCE}})
            schedule = made()
            got = advance_schedule(schedule, [sight], [], now, BOUNDS)
            label = f"{name} pending={len(pending)}"
            more = [ACT("spawn", 1), ACT("send", 1, JOB(7))] if pending else []
            CHECK(bad, label + " input schedule unchanged", schedule, made())
            CHECK(bad, label + " actions", got["actions"], [ACT("kill", 1), ACT("reap", 1, JOB(4)), *more])
            CHECK(bad, label + " outcome", got["outcomes"], {4: O("undecided", cause)})
            CHECK(bad, label + " not idle", got["idle"], [])
            CHECK(bad, label + " busy and done", (list(got["busy"]), got["done"]), ([1], False) if pending else ([], True))
    return bad
