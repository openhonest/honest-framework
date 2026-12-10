# scenario: worker_message copies the ending and gives a reason only for an undecided run
# inherits: hd=python/honest-mutation/honest-mutation.hd::worker_message -> feature=specs/features/honest-mutation.feature::worker_message copies the ending and gives a reason only for an undecided run
"""worker_message copies the ending and gives a reason only for an undecided run."""

def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")


from honest_mutation.run import worker_message

_SILENT = [("returned", None), ("exit_zero", None), ("exit_nonzero", None), ("suite_exception", None)]
_WORDED = [("memory_error", None, "the suite ran out of memory"), ("os_error", 28, "the suite stopped on operating system error 28"),
           ("worker_exception", None, "the worker raised outside the suite"),
           ("storage_error", 28, "job-tree preparation stopped on storage error 28")]


def message(ending, errno):
    return worker_message({"ending": ending, "errno": errno}, True, 30, None)


def probe_worker_message_endings():
    bad = []
    for ending, errno in _SILENT:
        check(bad, ending, message(ending, errno), {"ending": ending, "errno": errno, "reason": None, "law": None})
    check(bad, "alarm", message("alarm", None), {"ending": "alarm", "errno": None, "reason": "did not finish within 30s", "law": None})
    for ending, errno, reason in _WORDED:
        check(bad, ending, message(ending, errno), {"ending": ending, "errno": errno, "reason": reason, "law": None})
    return bad
