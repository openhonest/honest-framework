# scenario: advance_schedule counts equality as inside each bound
# inherits: hd=python/honest-mutation/honest-mutation.hd::advance_schedule -> feature=specs/features/honest-mutation.feature::advance_schedule counts equality as inside each bound
"""advance_schedule counts equality as inside each bound."""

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


def REPLACED(judged):
    return [ACT("kill", 1), ACT("reap", 1, judged), ACT("spawn", 1)]


def TWO_BUSY():
    return SCHEDULE(busy={0: {"job": JOB(4), "since": SINCE}, 1: {"job": JOB(5), "since": SINCE}})


def probe_advance_schedule_strict_bounds():
    bad = []
    for name, resident, now in (("resident equal to the cap", 1000, INSIDE), ("resident unknown", None, INSIDE), ("busy exactly the deadline", 10, SINCE + 45)):
        got = advance_schedule(ONE_BUSY(), [SIGHT(resident=resident)], [], now, BOUNDS)
        CHECK(bad, name, (got["outcomes"], got["busy"]), ({}, ONE_BUSY()["busy"]))
    for name, resident, now, cause in (("one byte above the cap", 1001, INSIDE, "memory_bound"), ("longer than the deadline", 10, SINCE + 45.5, "time_bound")):
        got = advance_schedule(ONE_BUSY(), [SIGHT(resident=resident)], [], now, BOUNDS)
        CHECK(bad, name, got["outcomes"], {4: O("undecided", cause)})
    return bad
