# scenario: worker_message lets a cleanup error replace what the run observed
# inherits: hd=python/honest-mutation/honest-mutation.hd::worker_message -> feature=specs/features/honest-mutation.feature::worker_message lets a cleanup error replace what the run observed
"""worker_message lets a cleanup error replace what the run observed."""

def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")


from honest_mutation.run import worker_message

_CASES = [
    {"given": {"run": {"ending": "os_error", "errno": 28}, "cleaned": False, "timeout_seconds": 30, "law": None},
     "expect": {"ending": "cleanup_failed", "errno": None, "reason": "PostgreSQL fixture cleanup failed", "law": None}},
]


def probe_worker_message_cleanup():
    bad = []
    for case in _CASES:
        check(bad, "message", worker_message(**case["given"]), case["expect"])
    return bad
