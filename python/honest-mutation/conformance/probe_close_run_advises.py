# scenario: close_run fails with advice when any failed module fails by more than a repeat
# inherits: hd=python/honest-mutation/honest-mutation.hd::close_run -> feature=specs/features/honest-mutation.feature::close_run fails with advice when any failed module fails by more than a repeat
"""close_run fails with advice when any failed module fails by more than a repeat."""

from honest_mutation.run import close_run

_CASES = [([False], 1, True), ([True, False], 1, True), ([False, True], 1, True)]


def probe_close_run_advises():
    bad = []
    for repeat_only, status, advise in _CASES:
        got = close_run(list(repeat_only))
        if got != {"status": status, "advise": advise}:
            bad.append(f"close_run({repeat_only}) -> {got}, expected status {status} advise {advise}")
    return bad
