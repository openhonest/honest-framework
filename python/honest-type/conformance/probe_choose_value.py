# scenario: _choose returns the selected value without invoking it
# inherits: hd=python/honest-type/honest-type.hd::_choose -> feature=specs/features/honest-type.feature::_choose returns the selected value without invoking it
"""Check exact eager branch values, including a function carried as data."""

from honest_type._util import _choose


def probe_choose_value():
    def callback():
        raise AssertionError("the selected function is data")

    falsey_value = []
    if _choose(1, falsey_value, callback) is not falsey_value:
        return ["truthy flag lost the falsey arm value"]
    if _choose([], falsey_value, callback) is not callback:
        return ["falsey flag did not return the selected function unchanged"]
    return []
