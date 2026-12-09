# scenario: close_run fails without advice when every failed module fails by a repeat alone
# inherits: hd=python/honest-mutation/honest-mutation.hd::close_run -> feature=specs/features/honest-mutation.feature::close_run fails without advice when every failed module fails by a repeat alone
"""close_run fails without advice when every failed module fails by a repeat alone."""

from honest_mutation.run import close_run

_CASES = [([True], 1, False), ([True, True], 1, False)]


def probe_close_run_repeat_only():
    bad = []
    for repeat_only, status, advise in _CASES:
        got = close_run(list(repeat_only))
        if got != {"status": status, "advise": advise}:
            bad.append(f"close_run({repeat_only}) -> {got}, expected status {status} advise {advise}")
    return bad
