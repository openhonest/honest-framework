# scenario: advance_schedule copies the law of a delivered message
# inherits: hd=python/honest-mutation/honest-mutation.hd::advance_schedule -> feature=specs/features/honest-mutation.feature::advance_schedule copies the law of a delivered message -> test=python/honest-mutation/conformance/probe_advance_schedule_copies_the_law.py::probe_advance_schedule_copies_the_law
"""advance_schedule copies the law of a delivered message."""

from honest_mutation.run import advance_schedule


def CHECK(bad, name, got, expect):
    if got != expect:
        bad.append(f"{name}: got {got!r}, expected {expect!r}")


def JOB(position):
    return {"position": position, "fqmn": "honest_x.a", "path": "honest-x/src/honest_x/a.py", "source": f"x = {position}\n"}


BOUNDS = {"timeout_seconds": 30, "deadline_seconds": 45, "memory_bytes": 1000}
SINCE, NOW = 100.0, 140.0


def SCHEDULE(laws):
    busy = {1: {"job": JOB(4), "since": SINCE}, 2: {"job": JOB(5), "since": SINCE}, 3: {"job": JOB(6), "since": SINCE}}
    return {"pending": [], "idle": [], "busy": busy, "outcomes": {}, "laws": laws, "reasons": {}, "actions": [], "done": False}


def SIGHT(worker, message):
    return {"worker": worker, "alive": True, "has_result": True, "channel_failed": False, "message": message, "resident_bytes": 10}


def MESSAGE(ending, law):
    return {"ending": ending, "errno": None, "reason": None, "law": law}


def probe_advance_schedule_copies_the_law():
    bad = []
    before = {7: "law_z"}
    given = SCHEDULE(before)
    sights = [SIGHT(1, MESSAGE("exit_nonzero", "law_a")), SIGHT(2, MESSAGE("exit_nonzero", None)), SIGHT(3, MESSAGE("returned", None))]
    got = advance_schedule(given, sights, [], NOW, BOUNDS)
    CHECK(bad, "laws", got["laws"], {7: "law_z", 4: "law_a"})
    CHECK(bad, "the job positions that delivered", sorted(got["outcomes"]), [4, 5, 6])
    CHECK(bad, "the schedule handed in is not changed", before, {7: "law_z"})
    other = advance_schedule(SCHEDULE({}), [SIGHT(2, MESSAGE("exit_nonzero", "law_b"))], [], NOW, BOUNDS)
    CHECK(bad, "the law belongs to the delivering job's position", other["laws"], {5: "law_b"})
    judged = advance_schedule(SCHEDULE({}), [{**SIGHT(1, None), "has_result": False, "channel_failed": True}], [], NOW, BOUNDS)
    CHECK(bad, "a judged worker has no law", judged["laws"], {})
    return bad
