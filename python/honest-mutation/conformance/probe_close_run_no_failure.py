# scenario: close_run passes a run with no failed module and advises
# inherits: hd=python/honest-mutation/honest-mutation.hd::close_run -> feature=specs/features/honest-mutation.feature::close_run passes a run with no failed module and advises
"""close_run passes a run with no failed module and advises."""

from honest_mutation.run import close_run

_CASES = [([], 0, True)]


def probe_close_run_no_failure():
    bad = []
    for repeat_only, status, advise in _CASES:
        got = close_run(list(repeat_only))
        if got != {"status": status, "advise": advise}:
            bad.append(f"close_run({repeat_only}) -> {got}, expected status {status} advise {advise}")
    return bad
