# scenario: classify propagates an unknown recognizer Fault
"""An unknown kind must never act as a successful recognizer."""

from honest_type import classify, is_fault, predicate
from honest_type.classify import _scan_classified
from honest_type.recognizers import recognize


def probe_unknown_recognizer_propagation():
    unknown = {"kind": "future-kind"}
    expected = recognize("sample", unknown)
    if not is_fault(expected) or expected["code"] != "unknown_recognizer_kind":
        return [f"recognize did not return the declared Fault: {expected!r}"]

    calls = []

    def later(token):
        calls.append(token)
        return True

    failures = []
    for types in (
        {"unknown": unknown, "later": predicate(later)},
        {"known": {"kind": "set", "members": {"sample"}}, "unknown": unknown},
    ):
        actual = classify(["sample", "next"], {"base_types": types, "composed_types": []})
        if actual != expected:
            failures.append(f"classify changed the original recognition Fault: {actual!r}")
    if calls:
        failures.append(f"classify ran a later recognizer after the Fault: {calls!r}")

    tagged = {"is_err": False}
    state = {"tickets": [], "rejections": []}
    stopped = _scan_classified(state, tagged)
    if stopped.get("stopped") is not tagged or state["tickets"]:
        failures.append(f"the scan did not stop on the reserved Fault tag: {stopped!r}")

    # Claiming one base type cannot hide a required slot named after that type.
    bound = classify(["sample"], {
        "base_types": {
            "captured": {"kind": "set", "members": {"sample"}},
            "word": {"kind": "set", "members": {"other"}},
        },
        "composed_types": [{"name": "combo", "requires": {"captured": "sample"}, "captures": "captured"}],
    }, {"word": "captured", "combo": "result"})
    missing = {"result": "sample", "_rejections": [
        {"token": None, "reason": "missing_required", "detail": "word"},
    ]}
    if bound != missing:
        failures.append(f"the required base token was lost when its slot shared a captured type name: {bound!r}")
    return failures
