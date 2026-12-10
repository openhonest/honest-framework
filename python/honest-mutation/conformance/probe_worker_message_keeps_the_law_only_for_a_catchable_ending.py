# scenario: worker_message keeps the law only for an ending that can be caught
# inherits: hd=python/honest-mutation/honest-mutation.hd::worker_message -> feature=specs/features/honest-mutation.feature::worker_message keeps the law only for an ending that can be caught -> test=python/honest-mutation/conformance/probe_worker_message_keeps_the_law_only_for_a_catchable_ending.py::probe_worker_message_keeps_the_law_only_for_a_catchable_ending
"""worker_message keeps the law only for an ending that can be caught."""

from honest_mutation.run import worker_message


def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")


KEPT = ("exit_nonzero", "suite_exception", "os_error")
DROPPED = ("returned", "exit_zero", "alarm", "memory_error", "worker_exception", "fixture_fault", "storage_error")


def probe_worker_message_keeps_the_law_only_for_a_catchable_ending():
    bad = []
    for ending in KEPT:
        check(bad, ending, worker_message({"ending": ending, "errno": 5}, True, 30, "law_a")["law"], "law_a")
        check(bad, f"{ending}, no law named", worker_message({"ending": ending, "errno": 5}, True, 30, None)["law"], None)
    for ending in DROPPED:
        check(bad, ending, worker_message({"ending": ending, "errno": None}, True, 30, "law_a")["law"], None)
    check(bad, "cleanup_failed", worker_message({"ending": "exit_nonzero", "errno": None}, False, 30, "law_a"), {"ending": "cleanup_failed", "errno": None, "reason": "PostgreSQL fixture cleanup failed", "law": None})
    check(bad, "the rest of the message is unchanged", worker_message({"ending": "os_error", "errno": 28}, True, 30, "law_a"),
          {"ending": "os_error", "errno": 28, "reason": "the suite stopped on operating system error 28", "law": "law_a"})
    return bad
