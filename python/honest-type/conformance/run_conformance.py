"""honest-type conformance runner (sections 2, 3, 6, 9 — units 1-2).

A malformed vocabulary, merge or state machine comes back as a fault VALUE (section 11.2: a
construction error is data, not a raise); the runner reads the returned fault, it never catches.

Each case is data. Two kinds:
  - construction: {declarations, expect: ok|error, error_contains?} — vocabulary() contract.
  - classify:     {declarations, binding?, tokens, expect_manifest?, expect_rejections?,
                   expect_fault?} — classify() contract (set recognizers only; predicate /
                   insensitive / non-string cases need non-JSON inputs and are verified
                   separately).
The runner builds the objects from the data and checks; no per-case hand-coded tests.

  uv run --package honest-type python honest-type/conformance/run_conformance.py
"""

import asyncio
import importlib
import json
import sys
from pathlib import Path

from honest_type import (
    binding,
    catch_at_boundary,
    chain,
    chain_meta,
    check_rejections,
    classify,
    composed,
    fault,
    is_chain,
    is_fault,
    is_link,
    link,
    link_meta,
    maybe,
    merge,
    state_machine,
    transition,
    validate_all,
    vocabulary,
)
from honest_type.boundary import DEFAULT_REJECTION_POLICY


def _build_sm(case):
    transitions = {(t[0], t[1]): t[2] for t in case["transitions"]}
    return state_machine(
        set(case["states"]), set(case["events"]), transitions, case["initial"], case.get("terminal")
    )


def _vocab(declarations):
    return vocabulary({name: set(members) for name, members in declarations.items()})


# Link fixtures for the chain cases (section 12). Links are functions, so they cannot be
# JSON; the cases name them and the runner supplies the implementations. A link returns its
# value (a bare manifest) on success or a bare Fault on failure — no envelope (section 12.1).
def _link_pass(manifest):
    return manifest


def _link_set_role(manifest):
    return {**manifest, "role": "admin"}


def _link_fault(manifest):
    return fault("boom", "boom", "server", [], {})


def _link_unrecognized(manifest):
    return fault("unrecognized", "no", "client", [], {})


def _link_client_fault(manifest):
    # A client-category fault whose code is NOT in _FAULT_TO_OUTPUT, so the boundary routes it by
    # category default (client) — exercising the "client" arm of the category table.
    return fault("denied", "no", "client", [], {})


def _link_raise(manifest):
    raise ValueError("kaboom")


@link(boundary=True, accepts="user_vocab")
def _declared_link(manifest):
    return {**manifest, "role": "admin"}


@link(accepts="v", binds={"slot": "field"}, authorizes=True, emits="evt")
def _rich_link(manifest):
    # Every metadata field set (boundary left default False), so a linkmeta case can pin each one.
    return manifest


@link()
def _plain_link(manifest):
    # All defaults — pins boundary/authorizes False and binds/emits None.
    return manifest


# Async links (section 12.6): a chain or validate_all containing any of these is itself async.
async def _link_async(manifest):
    return {**manifest, "async_ran": "yes"}


async def _link_async_fault(manifest):
    return fault("async_boom", "async link failed", "client", [], {})


_LINKS = {
    "async": _link_async,
    "async_fault": _link_async_fault,
    "pass": _link_pass,
    "set_role": _link_set_role,
    "fault": _link_fault,
    "unrecognized": _link_unrecognized,
    "client_fault": _link_client_fault,
    "raise": _link_raise,
    "declared": _declared_link,
    "rich": _rich_link,
    "plain": _plain_link,
}
_COMBINATORS = {"chain": chain, "validate_all": validate_all}


# Boundary output fixtures (section 11.4): output functions, not status codes.
def _out_success(manifest):
    return {"status": 200, "body": manifest}


def _out_server(failure):
    return {"status": 500, "code": failure["code"]}


def _out_client(failure):
    return {"status": 400, "code": failure["code"]}


_FAULT_TO_OUTPUT = {"unrecognized": lambda failure: {"status": 422, "code": failure["code"]}}


def _slot(spec):
    """A binding value from data: 'slot' or {'maybe': 'slot'}."""
    if hasattr(spec, "get") and "maybe" in spec:
        return maybe(spec["maybe"])
    return spec


def _composed(spec):
    """A composed type from data; captures is 'type' or {'maybe': 'type'}."""
    return composed(spec["name"], spec["requires"], _slot(spec["captures"]))


def _check_construction(case):
    composed_types = [_composed(spec) for spec in case.get("composed_types", [])]
    built = vocabulary(
        {name: set(members) for name, members in case["declarations"].items()},
        composed_types=composed_types,
    )
    # A malformed vocabulary comes back as a fault value, not a raise; a built vocabulary has no code.
    failure = built if "code" in built else None
    outcome = "error" if failure else "ok"
    if "expect_fault" in case:
        got = failure or {}
        matched = failure is not None and all(got.get(field) == value for field, value in case["expect_fault"].items())
        return matched, f"got {outcome} fault={failure}"
    message = failure.get("message", "") if failure else ""
    needles = case.get("error_contains", [])
    needles = [needles] if isinstance(needles, str) else needles
    ok = outcome == case["expect"] and all(needle in message for needle in needles)
    return ok, f"got {outcome} ({message[:60]})"


def _check_classify(case):
    composed_types = [_composed(spec) for spec in case.get("composed_types", [])]
    vocab = vocabulary(
        {name: set(members) for name, members in case["declarations"].items()},
        composed_types=composed_types,
    )
    bind = binding({k: _slot(v) for k, v in case["binding"].items()}) if "binding" in case else None
    result = classify(case["tokens"], vocab, bind)
    # classify returns a bare manifest or a bare Fault (section 12.1); is_fault tells them apart.
    if "expect_fault" in case:
        spec = case["expect_fault"]
        failure = result if is_fault(result) else {}
        if isinstance(spec, dict):  # honest: ignore HC-P005  (str vs dict is a case-format shape, not a domain discriminant)
            ok = is_fault(result) and all(failure.get(field) == value for field, value in spec.items())
        else:
            ok = is_fault(result) and failure.get("code") == spec
        return ok, f"got {result}"
    reasons = [r["reason"] for r in result.get("_rejections", [])]
    # `slot in result` distinguishes Nothing (present, null) from an absent slot.
    manifest_ok = all(
        slot in result and result.get(slot) == value
        for slot, value in case.get("expect_manifest", {}).items()
    )
    absent_ok = all(slot not in result for slot in case.get("expect_absent", []))
    rejections_ok = all(reason in reasons for reason in case.get("expect_rejections", []))
    forbid_ok = all(reason not in reasons for reason in case.get("forbid_rejections", []))
    return manifest_ok and absent_ok and rejections_ok and forbid_ok, f"got {result}"


def _check_merge(case):
    def build(decls, composed):
        return vocabulary({name: set(members) for name, members in decls.items()}, composed_types=[_composed(spec) for spec in composed])

    va = build(case["merge_a"], case.get("merge_a_composed", []))
    vb = build(case["merge_b"], case.get("merge_b_composed", []))
    merged = merge(va, vb)
    failure = merged if "code" in merged else None  # a collision comes back as a fault value
    outcome = "error" if failure else "ok"
    message = failure.get("message", "") if failure else ""
    needles = case.get("error_contains", [])
    needles = [needles] if isinstance(needles, str) else needles
    ok = outcome == case["expect"] and all(needle in message for needle in needles)
    if case["expect"] == "ok":
        ok = ok and failure is None and "base_types" in merged and "composed_types" in merged
    return ok, f"got {outcome} ({message[:60]})"


def _check_chainrun(case):
    links = [_LINKS[name] for name in case["links"]]
    result = _COMBINATORS[case["combinator"]](*links)(case["initial"])
    if asyncio.iscoroutine(result):
        result = asyncio.run(result)
    # The chain returns a bare manifest or a bare Fault (section 12.3); is_fault tells them apart.
    if case["expect"] == "err":
        matched = is_fault(result) and result.get("code") == case["expect_code"]
        if case.get("expect_fault_results") and "results" not in result:
            matched = False
        for field in ("detail", "message", "category"):
            key = f"expect_{field}"
            if key in case:
                matched = matched and result.get(field) == case[key]
        if "expect_message_contains" in case:
            matched = matched and case["expect_message_contains"] in result.get("message", "")
        return matched, f"got {result}"
    matched = not is_fault(result) and all(
        result.get(slot) == value for slot, value in case.get("expect_manifest", {}).items()
    )
    return matched, f"got {result}"


def _check_boundary(case):
    handler = chain(*[_LINKS[name] for name in case["links"]])
    wrapped = catch_at_boundary(
        handler, _FAULT_TO_OUTPUT, _out_success, _out_server, _out_client
    )
    result = wrapped(case["initial"])
    status_ok = result["status"] == case["expect_status"]
    code_ok = "expect_code" not in case or result.get("code") == case["expect_code"]
    return status_ok and code_ok, f"got {result}"


def _check_rejections(case):
    result = check_rejections(case["rejection_manifest"], case.get("policy", DEFAULT_REJECTION_POLICY))
    # check_rejections returns a bare manifest or a bare Fault (section 13.5).
    if case["expect"] == "err":
        matched = is_fault(result) and result.get("code") == case["expect_code"]
        for field in ("category", "message", "detail"):
            key = f"expect_{field}"
            if key in case:
                matched = matched and result.get(field) == case[key]
        return matched, f"got {result}"
    matched = not is_fault(result) and "_rejections" not in result
    return matched, f"got {result}"


def _check_linkmeta(case):
    fn = _LINKS[case["link"]]
    meta = link_meta(fn)
    matched = is_link(fn) and callable(fn)
    for field in ("boundary", "name", "accepts", "binds", "authorizes", "emits"):
        key = f"expect_{field}"
        if key in case:
            matched = matched and meta.get(field) == case[key]
    return matched, f"got {meta}"


def _check_chainmeta(case):
    """chain() records its ordered links so honest-test can recover a chain's adjacent
    pairs (§12.7): is_chain(built) is True, chain_meta(built)["links"] is exactly the
    links it was built from, and a plain link is neither (is_chain False, chain_meta {})."""
    built = chain(*[_LINKS[name] for name in case["chain_links"]])
    expected = [_LINKS[name] for name in case["chain_links"]]
    plain = _LINKS[case.get("not_chain", "pass")]
    matched = (
        is_chain(built)
        and chain_meta(built).get("links") == expected
        and not is_chain(plain)
        and chain_meta(plain) == {}
    )
    return matched, f"is_chain={is_chain(built)} meta_links={chain_meta(built).get('links')} plain_is_chain={is_chain(plain)}"


def _check_statemachine(case):
    if "apply" in case:
        machine = _build_sm(case)
        state, event = case["apply"]
        result = transition(machine, state, event)
        # transition returns a bare {"state": next} or a bare Fault (section 12.1).
        if "expect_state" in case:
            return not is_fault(result) and result["state"] == case["expect_state"], f"got {result}"
        matched = is_fault(result) and result.get("code") == case["expect_code"]
        for field in ("message", "category", "detail"):
            key = f"expect_{field}"
            if key in case:
                matched = matched and result.get(field) == case[key]
        return matched, f"got {result}"
    built = _build_sm(case)
    failure = built if "code" in built else None  # an invalid machine comes back as a fault value
    outcome = "error" if failure else "ok"
    message = failure.get("message", "") if failure else ""
    ok_ = outcome == case["expect"] and case.get("error_contains", "") in message
    if failure is None:
        if "expect_initial" in case:
            ok_ = ok_ and built["initial"] == case["expect_initial"]
        if "expect_terminal" in case:
            # terminal is an immutable tuple (section 7c); compare it as a sequence against the case list.
            ok_ = ok_ and list(built["terminal"]) == case["expect_terminal"]
    return ok_, f"got {outcome} ({message[:40]})"


def _check_value(case):
    """A value-oracle case: call a named function with literal args and confirm its exact output. Pins
    the constructor/predicate results (the shapes of fault, rejection, ok/err, and the bounded predicate)
    that the behavioural checkers only exercise indirectly. `module` defaults to the package."""
    import importlib

    module = importlib.import_module(case.get("module", "honest_type"))
    fn = getattr(module, case["call"])
    got = fn(*case.get("args", []), **case.get("kwargs", {}))
    return got == case["expect"], f"got {got!r}"


_CHECKERS = {
    "construction": _check_construction,
    "classify": _check_classify,
    "merge": _check_merge,
    "chainrun": _check_chainrun,
    "boundary": _check_boundary,
    "rejections": _check_rejections,
    "linkmeta": _check_linkmeta,
    "chainmeta": _check_chainmeta,
    "statemachine": _check_statemachine,
    "value": _check_value,
}


def _kind(case):
    if "call" in case:
        return "value"
    if "sm" in case:
        return "statemachine"
    if "chain_links" in case:
        return "chainmeta"
    if "link" in case:
        return "linkmeta"
    if "expect_status" in case:
        return "boundary"
    if "rejection_manifest" in case:
        return "rejections"
    if "combinator" in case:
        return "chainrun"
    if "merge_a" in case:
        return "merge"
    return "classify" if "tokens" in case else "construction"


import honest_type as _ht


@_ht.link()
def value_link(manifest):
    return {**manifest, "seen": True}


def _make_machine(states, events, transitions, initial):
    return _ht.state_machine(set(states), set(events), {(t[0], t[1]): t[2] for t in transitions}, initial)


# The value-oracle function map: the public functions, plus fixtures a value case may $ref/$call —
# a sample link (for is_link/link_meta/execute_chain) and a JSON-able machine builder (for transition,
# whose tuple-keyed transitions dict cannot be carried directly). proof_run and value-check.py read it.
_VALUE_FUNCTIONS = {
    **{name: getattr(_ht, name) for name in _ht.__all__ if callable(getattr(_ht, name))},
    "value_link": value_link,
    "make_machine": _make_machine,
}


def run(suite_path):
    suite = json.loads(Path(suite_path).read_text(encoding="utf-8"))
    passed = 0
    failed = 0
    for case in suite["cases"]:
        if "value_case" in case:
            continue  # value cases are checked centrally by value-check.py; a module cannot run the oracle on itself
        try:
            ok, detail = _CHECKERS[_kind(case)](case)
        except Exception as exc:
            # The contract returns faults as data; a function that raises instead fails its own case
            # here rather than killing the run, so the report names every case that is off-contract.
            ok, detail = False, f"raised {type(exc).__name__}: {exc}"
        if ok:
            passed += 1
        else:
            failed += 1
            print(f"FAIL {case['id']} [{_kind(case)}]: {detail}")
    print(f"conformance: {passed} passed, {failed} failed, {passed + failed} total")
    return 0 if failed == 0 else 1


# One probe file per feature scenario, named here so that a deleted or renamed file fails the run.
_PROBES = (
    "probe_fault_boundary_contracts",
    "probe_catch_at_boundary_categorized_routes",
    "probe_catch_at_boundary_legacy_category",
    "probe_catch_at_boundary_missing_code",
    "probe_catch_at_boundary_uncategorized_listed",
    "probe_catch_at_boundary_uncategorized_unlisted",
    "probe_is_fault_legacy_code_record",
    "probe_is_fault_non_record",
    "probe_is_fault_non_record_at_boundary",
    "probe_is_fault_plain_record",
    "probe_is_fault_tagged_record",
    "probe_choose_value",
    "probe_pick_thunk",
    "probe_read_or_lookup",
    "probe_vocabulary_helpers",
    "probe_classification_helpers",
    "probe_unknown_recognizer_propagation",
    "probe_vocabulary_unknown_recognizer",
    "probe_chains_helpers",
)


def run_probes():
    failed = 0
    for name in _PROBES:
        try:
            failures = getattr(importlib.import_module(name), name)()
        except Exception as exc:  # a probe that raises fails itself and the rest still run
            failures = [f"raised {type(exc).__name__}: {exc}"]
        failed += bool(failures)
        for failure in failures:
            print(f"FAIL {name}: {failure}")
    print(f"probes: {len(_PROBES) - failed} passed, {failed} failed, {len(_PROBES)} total")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    import laws_ht

    default = str(Path(__file__).parent / "suite.json")
    suite_status = run(sys.argv[1] if len(sys.argv) > 1 else default)
    laws_status = laws_ht.run()
    probe_status = run_probes()
    raise SystemExit(suite_status or laws_status or probe_status)
