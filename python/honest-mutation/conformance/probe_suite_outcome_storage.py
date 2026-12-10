# scenario: suite_outcome separates storage exhaustion from other operating system errors
# inherits: hd=python/honest-mutation/honest-mutation-capture.hd::suite_outcome -> feature=specs/features/honest-mutation.feature::suite_outcome separates storage exhaustion from other operating system errors -> test=python/honest-mutation/conformance/probe_suite_outcome_storage.py::probe_suite_outcome_storage
"""suite_outcome separates storage exhaustion from other operating system errors."""

import errno

from honest_mutation.capture import suite_outcome

def O(observation, cause):
    return {"observation": observation, "cause": cause}

_CASES = [
    ('ENOSPC', {"ending": 'os_error', "errno": errno.ENOSPC}, O("undecided", "storage_bound")),
    ('setup ENOSPC', {"ending": 'storage_error', "errno": errno.ENOSPC}, O("undecided", "storage_bound")),
    ('EDQUOT', {"ending": 'os_error', "errno": errno.EDQUOT}, O("undecided", "storage_bound")),
    ('ENOENT', {"ending": 'os_error', "errno": errno.ENOENT}, O("caught", None)),
    ('EIO', {"ending": 'os_error', "errno": errno.EIO}, O("caught", None)),
    ('ENOMEM', {"ending": 'os_error', "errno": errno.ENOMEM}, O("caught", None)),
]


def probe_suite_outcome_storage():
    bad = []
    for name, given, expect in _CASES:
        got = suite_outcome(**given)
        if got != expect:
            bad.append(f"{name}: got {got!r}, expected {expect!r}")
    return bad
