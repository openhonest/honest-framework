# scenario: _pass_one_hit resolves a successful recognizer hit
# inherits: hd=python/honest-type/honest-type.hd::_pass_one_hit -> feature=specs/features/honest-type.feature::_pass_one_hit resolves a successful recognizer hit
# scenario: _pass_one_type handles one recognizer outcome
# inherits: hd=python/honest-type/honest-type.hd::_pass_one_type -> feature=specs/features/honest-type.feature::_pass_one_type handles one recognizer outcome
# scenario: _pass_one_step leaves a completed token scan stopped
# inherits: hd=python/honest-type/honest-type.hd::_pass_one_step -> feature=specs/features/honest-type.feature::_pass_one_step leaves a completed token scan stopped
# scenario: _pass_one_outcome returns the completed token ticket or rejection
# inherits: hd=python/honest-type/honest-type.hd::_pass_one_outcome -> feature=specs/features/honest-type.feature::_pass_one_outcome returns the completed token ticket or rejection
# scenario: _requirement_met checks one required ticket value
# inherits: hd=python/honest-type/honest-type.hd::_requirement_met -> feature=specs/features/honest-type.feature::_requirement_met checks one required ticket value
# scenario: _non_string_fault reports the nonstring token and its runtime type
# inherits: hd=python/honest-type/honest-type.hd::_non_string_fault -> feature=specs/features/honest-type.feature::_non_string_fault reports the nonstring token and its runtime type
# scenario: _append_rejection appends one rejection to the running scan
# inherits: hd=python/honest-type/honest-type.hd::_append_rejection -> feature=specs/features/honest-type.feature::_append_rejection appends one rejection to the running scan
# scenario: _append_ticket appends one ticket to the running scan
# inherits: hd=python/honest-type/honest-type.hd::_append_ticket -> feature=specs/features/honest-type.feature::_append_ticket appends one ticket to the running scan
# scenario: _scan_classified routes the token result to its scan destination
# inherits: hd=python/honest-type/honest-type.hd::_scan_classified -> feature=specs/features/honest-type.feature::_scan_classified routes the token result to its scan destination
# scenario: _scan_token handles invalid tokens before classification
# inherits: hd=python/honest-type/honest-type.hd::_scan_token -> feature=specs/features/honest-type.feature::_scan_token handles invalid tokens before classification
# scenario: _scan_step preserves the first stopped scan
# inherits: hd=python/honest-type/honest-type.hd::_scan_step -> feature=specs/features/honest-type.feature::_scan_step preserves the first stopped scan
"""Exact token-fold witnesses for the classification helper group."""

from importlib import import_module

from honest_type import predicate

classification = import_module("honest_type.classify")


def probe_classification_helpers():
    hit = {"kind": "set", "members": frozenset({"sample"})}
    no_hit = {"kind": "set", "members": frozenset()}
    assert classification._pass_one_hit(None, "left", hit, "sample") == {"matched": "left"}
    rejection = classification._pass_one_hit("previous", "right", predicate(lambda _: True), "if")["done"]
    assert rejection == {"token": "if", "reason": "reserved_word", "detail": "right"}, rejection
    fault = classification._pass_one_hit("left", "right", hit, "sample")["done"]
    assert fault["code"] == "vocabulary_overlap" and fault["detail"] == {"token": "sample", "types": ["left", "right"]}, fault

    def unexpected(_):
        raise ValueError("called")

    thrown = classification._pass_one_type(None, ("fragile", predicate(unexpected)), "sample")["done"]
    assert thrown["code"] == "predicate_error" and thrown["detail"] == {
        "type_name": "fragile", "token": "sample", "exception": "called",
    }, thrown
    assert classification._pass_one_type("left", ("right", no_hit), "sample") == {"matched": "left"}
    assert classification._pass_one_type(None, ("left", hit), "sample") == {"matched": "left"}
    done = {"done": fault}
    assert classification._pass_one_step(done, ("fragile", predicate(unexpected)), "sample") is done
    assert classification._pass_one_step({"matched": None}, ("left", hit), "sample") == {"matched": "left"}

    ticket = classification._pass_one_outcome("left", "sample")
    assert ticket == {"type": "left", "value": "sample"}, ticket
    unknown = classification._pass_one_outcome(None, "sample")
    assert unknown["reason"] == "unrecognized" and unknown["token"] == "sample", unknown
    assert classification._requirement_met(("left", "sample"), {"left": [0]}, [ticket])
    assert not classification._requirement_met(("left", "different"), {"left": [0]}, [ticket])
    assert not classification._requirement_met(("left", "sample"), {}, [])
    assert classification._requirement_met(
        ("left", "sample"), {"left": [0, 1]}, [{"type": "left", "value": "other"}, ticket]
    )

    invalid = classification._non_string_fault(2)
    assert invalid == {
        "is_err": True, "code": "non_string_token", "message": "classify() requires string tokens. Got: int 2",
        "category": "server", "results": [], "detail": {"token": 2, "received_type": "int"},
    }, invalid
    state = {"tickets": [], "rejections": []}
    assert classification._append_rejection(state, unknown) is state
    assert state == {"tickets": [], "rejections": [unknown]}
    assert classification._append_ticket(state, ticket) is state
    assert state == {"tickets": [ticket], "rejections": [unknown]}
    routed = {"tickets": [], "rejections": []}
    assert classification._scan_classified(routed, unknown) is routed
    assert classification._scan_classified(routed, ticket) is routed
    assert routed == state
    assert classification._scan_classified(routed, fault)["stopped"] is fault

    vocabulary = {"base_types": {"left": hit}, "composed_types": []}
    scanned = {"tickets": [], "rejections": []}
    for token, reason in ((None, "null_token"), ("", "empty_token")):
        assert classification._scan_token(scanned, token, vocabulary) is scanned
        assert scanned["rejections"][-1]["reason"] == reason
    assert classification._scan_token(scanned, 2, vocabulary) == {"stopped": invalid}
    assert classification._scan_token(scanned, "sample", vocabulary) is scanned
    assert scanned["tickets"] == [ticket]
    stopped = {"stopped": invalid}
    assert classification._scan_step(stopped, "sample", {}) is stopped
    running = {"tickets": [], "rejections": []}
    assert classification._scan_step(running, "sample", vocabulary) is running
    assert running == {"tickets": [ticket], "rejections": []}
    return []
