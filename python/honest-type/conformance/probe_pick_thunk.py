# scenario: _pick calls only the selected zero-argument function
# inherits: hd=python/honest-type/honest-type.hd::_pick -> feature=specs/features/honest-type.feature::_pick calls only the selected zero-argument function
"""Check branch calls and return identity for falsey and truthy flags."""

from honest_type._util import _pick


def probe_pick_thunk():
    calls = []
    truthy_answer = []
    falsey_answer = object()

    def when_true():
        calls.append("true")
        return truthy_answer

    def when_false():
        calls.append("false")
        return falsey_answer

    result = _pick([None], when_true, when_false)
    if result is not truthy_answer or calls != ["true"]:
        return [f"truthy flag returned {result!r} after calls {calls!r}"]
    calls.clear()
    result = _pick(0, when_true, when_false)
    if result is not falsey_answer or calls != ["false"]:
        return [f"falsey flag returned {result!r} after calls {calls!r}"]
    return []
