"""honest-rca generative laws (spec sections 3-8, 12).

The suite.json cases pin exact behaviour at representative points. These laws assert the apophatic
invariants over whole vocabularies and over the pipeline: the hash is order-independent and
change-sensitive, every deterministic signal detector grounds its own relation and nothing else,
the graph honours the enabled-signal set, the trace reaches a fixpoint even on a cycle, the bound
always states both modes, every attestation omission yields its fault, a fixed E and M reproduce an
identical attestation, and no attestation carries a positive "X is the root" field. Each law returns
a list of failure strings; run() prints them and returns an exit code.
"""

import hashlib
import json
import sys

import honest_rca
from honest_type import link_meta
from honest_rca import (
    attest,
    bound,
    causal_graph,
    diagnose,
    evidence_hash,
    evidence_set,
    run_rca,
    signal_edges,
    terminus,
    terminus_is_design_root,
    trace,
    validate_attestation,
)

_SIGNAL_RELATION = {
    "dataflow": "flows_to",
    "controlflow": "controls",
    "change_correlation": "changed_with",
    "temporal": "precedes",
}


def _item(item_id, *, flows_to=None, controls=None, changed_with=None, precedes=None, kind="code", category=""):
    return {
        "id": item_id,
        "kind": kind,
        "ref": f"ref-{item_id}",
        "flows_to": flows_to or [],
        "controls": controls or [],
        "changed_with": changed_with or [],
        "precedes": precedes or [],
        "category": category,
    }


def _item_with_relation(item_id, relation_field, downstream):
    return _item(item_id, **{relation_field: downstream})


def _well_formed_attestation():
    return {
        "symptom": {"id": "s", "description": "d", "site": "c"},
        "evidence_hash": "H1",
        "method_version": "v1",
        "terminus": "a",
        "chain": ["c", "a"],
        "marked_edges": [],
        "bound": {"outside_evidence": [], "invisible_to_method": []},
        "category": "",
        "poka_yoke": "",
    }


def law_evidence_hash_order_independent_and_change_sensitive():
    out = []
    a = _item("a", flows_to=["b"])
    b = _item("b", precedes=["a"])
    if evidence_hash([a, b]) != evidence_hash([b, a]):
        out.append("evidence_hash depends on item order")
    changed = _item("a", flows_to=["z"])
    if evidence_hash([a, b]) == evidence_hash([changed, b]):
        out.append("evidence_hash did not change when an item's relation changed")
    changed_kind = _item("a", flows_to=["b"], kind="event")
    if evidence_hash([a, b]) == evidence_hash([changed_kind, b]):
        out.append("evidence_hash did not change when an item's kind changed")
    reordered_fields = dict(reversed(tuple(a.items())))
    if evidence_hash([a, b]) != evidence_hash([reordered_fields, b]):
        out.append("evidence_hash depends on the order of keys within an item")
    canonical_items = sorted(json.dumps(item, sort_keys=True) for item in (a, b))
    expected = hashlib.sha256((canonical_items[0] + "\n" + canonical_items[1]).encode()).hexdigest()
    if evidence_hash([a, b]) != expected:
        out.append("evidence_hash changed the published digest of the same evidence")
    return out


def law_evidence_set_preserves_items_and_digest():
    items = [_item("a"), _item("b")]
    if evidence_set(items) != {"items": items, "hash": evidence_hash(items)}:
        return ["evidence_set failed to preserve the items and stamp their digest"]
    return []


def law_terminus_is_the_last_node():
    if terminus(["site", "cause"]) != "cause" or terminus(["site"]) != "site":
        return ["terminus did not return the last node"]
    return []


def law_each_deterministic_signal_grounds_its_own_relation():
    out = []
    for kind, field in _SIGNAL_RELATION.items():
        present = {"items": [_item_with_relation("a", field, ["b"])], "hash": "h"}
        edges = signal_edges(present, kind)
        want = {("a", "b", kind, False)}
        got = {(e["cause"], e["effect"], e["signal"], e["marked"]) for e in edges}
        if got != want:
            out.append(f"signal_edges(_, {kind!r}) = {got!r}, expected {want!r}")
        absent = {"items": [_item("a")], "hash": "h"}
        if signal_edges(absent, kind) != []:
            out.append(f"signal_edges(_, {kind!r}) grounded an edge from an absent relation")
    return out


def law_causal_graph_honours_enabled_signals():
    out = []
    items = [_item("a", flows_to=["b"], controls=["b"]), _item("b")]
    evidence = {"items": items, "hash": "h"}
    judgment = {"cause": "x", "effect": "a", "signal": "judgment", "marked": True}

    only_dataflow = causal_graph(evidence, {"version": "v", "signals": ["dataflow"], "traversal": "u"}, [judgment])
    signals_built = {e["signal"] for e in only_dataflow["edges"]}
    if signals_built != {"dataflow"}:
        out.append(f"with only dataflow enabled, edge signals = {signals_built!r}, expected just dataflow (no controlflow, no judgment)")

    with_judgment = causal_graph(evidence, {"version": "v", "signals": ["dataflow", "judgment"], "traversal": "u"}, [judgment])
    if not any(e["signal"] == "judgment" and e["marked"] for e in with_judgment["edges"]):
        out.append("judgment enabled but the supplied marked edge was not added")
    return out


def law_trace_reaches_a_fixpoint_even_on_a_cycle():
    out = []
    linear = {
        "nodes": ["a", "b", "c"],
        "edges": [
            {"cause": "a", "effect": "b", "signal": "dataflow", "marked": False},
            {"cause": "b", "effect": "c", "signal": "dataflow", "marked": False},
        ],
    }
    chain = trace(linear, {"id": "s", "description": "d", "site": "c"})
    if chain[0] != "c" or chain[-1] != "a":
        out.append(f"linear trace = {chain!r}, expected to start at the site c and end at the fixpoint a")
    if len(set(chain)) != len(chain):
        out.append(f"linear trace revisited a node: {chain!r}")

    cyclic = {
        "nodes": ["a", "b"],
        "edges": [
            {"cause": "a", "effect": "b", "signal": "dataflow", "marked": False},
            {"cause": "b", "effect": "a", "signal": "dataflow", "marked": False},
        ],
    }
    cyclic_chain = trace(cyclic, {"id": "s", "description": "d", "site": "a"})
    if cyclic_chain != ["a", "b"]:
        out.append(f"cyclic trace returned {cyclic_chain!r}, expected ['a', 'b']")
    if len(set(cyclic_chain)) != len(cyclic_chain):
        out.append(f"cyclic trace revisited a node (did not terminate at the cycle entry): {cyclic_chain!r}")

    entering_cycle = {
        "nodes": ["site", "a", "b"],
        "edges": [
            {"cause": "a", "effect": "site", "signal": "dataflow", "marked": False},
            {"cause": "a", "effect": "b", "signal": "dataflow", "marked": False},
            {"cause": "b", "effect": "a", "signal": "dataflow", "marked": False},
        ],
    }
    entry_chain = trace(entering_cycle, {"id": "s", "description": "d", "site": "site"})
    if entry_chain != ["site", "a", "b"]:
        out.append(f"trace entered a cycle and returned {entry_chain!r}, expected ['site', 'a', 'b']")
    return out


def law_trace_and_attest_select_only_the_reordered_path():
    items = [
        _item("a", flows_to=["site"]),
        _item("b"),
        _item("c"),
        _item("alt", flows_to=["site"]),
        _item("site"),
    ]
    judgment_a = {"cause": "a", "effect": "site", "signal": "judgment", "marked": True}
    judgment_b = {"cause": "b", "effect": "a", "signal": "judgment", "marked": True}
    judgment_c = {"cause": "c", "effect": "b", "signal": "judgment", "marked": True}
    cycle = {"cause": "a", "effect": "c", "signal": "judgment", "marked": True}
    off_path = {"cause": "b", "effect": "alt", "signal": "judgment", "marked": True}
    symptom = {"id": "s", "description": "d", "site": "site"}
    method = {"version": "v1", "signals": ["dataflow", "judgment"], "traversal": "u"}
    evidence = evidence_set(items)
    judgments = [cycle, off_path, judgment_c, judgment_a, judgment_b, judgment_b]
    graph = causal_graph(evidence, method, judgments)
    expected_chain = ["site", "a", "b", "c"]
    expected_marks = [judgment_b, judgment_c]
    failures = []
    for edges in (graph["edges"], list(reversed(graph["edges"]))):
        ordered_graph = {**graph, "edges": edges}
        chain = trace(ordered_graph, symptom)
        if chain != expected_chain:
            failures.append(f"trace returned {chain}, expected {expected_chain}")
        result = attest(symptom, evidence, method, ordered_graph, chain, "")
        if result["marked_edges"] != expected_marks:
            failures.append(f"attest recorded {result['marked_edges']}, expected {expected_marks}")
    result = diagnose(symptom, list(reversed(items)), method, list(reversed(judgments)), "")
    if isinstance(result, list) or (result["chain"], result["terminus"], result["marked_edges"]) != (
        expected_chain, "c", expected_marks
    ):
        failures.append(f"diagnose did not preserve the selected causal path: {result}")
    return failures


def trace_progress_failures():
    """Bound the small no-edge and cycle witnesses before the rest of conformance runs."""
    trace_code = trace.__code__
    remaining = 128

    def count_lines(frame, event, arg):
        nonlocal remaining
        if frame.f_code is not trace_code:
            return None
        if event == "line":
            remaining -= 1
            if remaining == 0:
                raise AssertionError("trace exceeded the line budget for the small fixtures")
        return count_lines

    old_tracer = sys.gettrace()
    sys.settrace(count_lines)
    try:
        symptom = {"id": "s", "description": "d", "site": "a"}
        if trace({"nodes": ["a"], "edges": []}, symptom) != ["a"]:
            return ["trace did not terminate at a site with no upstream cause"]
        return law_trace_reaches_a_fixpoint_even_on_a_cycle()
    except AssertionError as error:
        return [str(error)]
    finally:
        sys.settrace(old_tracer)


def law_bound_always_states_both_modes():
    out = []
    for items, edges in (
        ([_item("a", flows_to=["z"]), _item("b")], []),
        ([_item("a"), _item("b")], []),
    ):
        evidence = {"items": items, "hash": "h"}
        graph = {"nodes": [i["id"] for i in items], "edges": edges}
        result = bound(evidence, graph)
        if set(result.keys()) != {"outside_evidence", "invisible_to_method"}:
            out.append(f"bound keys = {sorted(result.keys())}, expected both modes always stated")
    evidence = {"items": [_item("a", flows_to=["b"], controls=["z"]), _item("b")], "hash": "h"}
    graph = {"nodes": ["a", "b"], "edges": [
        {"cause": "a", "effect": "b", "signal": "dataflow", "marked": False},
    ]}
    expected = {"outside_evidence": ["z"], "invisible_to_method": ["a->z"]}
    if bound(evidence, graph) != expected:
        out.append("bound did not distinguish grounded and ungrounded relations")
    return out


def law_bound_checks_grounding_per_signal():
    evidence = evidence_set([
        _item("a", flows_to=["b"], controls=["b"], precedes=["b"]),
        _item("b"),
    ])
    judgment = {"cause": "a", "effect": "b", "signal": "judgment", "marked": True}
    cases = (
        (["judgment"], ["a->b"]),
        (["dataflow", "judgment"], ["a->b"]),
        (["dataflow", "controlflow", "temporal", "judgment"], []),
    )
    failures = []
    for signals, invisible in cases:
        method = {"version": "v1", "signals": signals, "traversal": "u"}
        graph = causal_graph(evidence, method, [judgment])
        result = bound(evidence, graph)
        if result != {"outside_evidence": [], "invisible_to_method": invisible}:
            failures.append(f"bound for enabled signals {signals}: {result}, expected {invisible}")
    return failures


def law_attest_treats_a_terminus_outside_the_evidence_as_ordinary():
    symptom = {"id": "s", "description": "d", "site": "a"}
    items = [_item("a")]
    method = {"version": "v1", "signals": ["judgment"], "traversal": "u"}
    judgments = [{"cause": "outside", "effect": "a", "signal": "judgment", "marked": True}]
    result = diagnose(symptom, items, method, judgments, "")
    if isinstance(result, list) or result["terminus"] != "outside" or result["category"] != "":
        return [f"the externally referenced terminus did not remain ordinary: {result!r}"]
    return []


def law_validate_returns_the_fault_for_each_omission():
    out = []
    cases = (
        (_well_formed_attestation(), []),
        ({**_well_formed_attestation(), "evidence_hash": ""}, ["missing_evidence_hash"]),
        ({**_well_formed_attestation(), "method_version": ""}, ["missing_method_version"]),
        ({**_well_formed_attestation(), "terminus": ""}, ["missing_terminus"]),
        ({**_well_formed_attestation(), "bound": None}, ["missing_bound"]),
        ({**_well_formed_attestation(), "category": "missing_invariant"}, ["missing_poka_yoke"]),
        ({**_well_formed_attestation(), "category": "missing_invariant", "poka_yoke": "pk"}, []),
    )
    message_parts = {
        "missing_evidence_hash": ("carries no evidence hash", "EvidenceSet it searched"),
        "missing_method_version": ("carries no method version", "compared against the same method"),
        "missing_terminus": ("names no terminus", "found nothing upstream"),
        "missing_bound": ("states no bound", "hides what may lie outside the evidence"),
        "missing_poka_yoke": ("the terminus is a design root", "poka-yoke; a fix"),
    }
    for attestation, want in cases:
        faults = validate_attestation(attestation)
        codes = sorted(f["code"] for f in faults)
        for fault in faults:
            if not all(part in fault["message"] for part in message_parts.get(fault["code"], ())):
                out.append(f"{fault['code']} did not explain the failure and its consequence")
        if codes != sorted(want):
            out.append(f"validate_attestation codes = {codes}, expected {sorted(want)} for {attestation.get('category')!r}/{attestation.get('evidence_hash')!r}")
    return out


def law_poka_yoke_matches_the_terminus_category():
    symptom = {"id": "s", "description": "d", "site": "a"}
    method = {"version": "v1", "signals": [], "traversal": "u"}
    cases = (
        ("", "", None),
        ("", "pk", "unexpected_poka_yoke"),
        ("missing_invariant", "", "missing_poka_yoke"),
        ("missing_invariant", "pk", None),
    )
    failures = []
    for category, poka_yoke, expected_code in cases:
        items = [_item("a", category=category)]
        evidence = evidence_set(items)
        graph = causal_graph(evidence, method, [])
        draft = attest(symptom, evidence, method, graph, ["a"], poka_yoke)
        if (draft["category"], draft["poka_yoke"]) != (category, poka_yoke):
            failures.append(f"attest changed the draft pair {category!r}/{poka_yoke!r}")
        faults = validate_attestation(draft)
        result = diagnose(symptom, items, method, [], poka_yoke)
        if expected_code is None:
            if faults or result != draft:
                failures.append(f"valid pair {category!r}/{poka_yoke!r} was refused")
        else:
            actual = [
                (fault["is_err"], fault["code"], fault["category"], fault["detail"])
                for fault in faults
            ]
            expected = [(True, expected_code, "client", {"field": "poka_yoke"})]
            if actual != expected or result != faults:
                failures.append(f"expected {expected_code} from validation and diagnose, got {actual}")
            if faults and expected_code == "unexpected_poka_yoke" and "only for a design root" not in faults[0]["message"]:
                failures.append("orphan fault did not explain when a poka-yoke can be named")
    return failures


def law_fixed_evidence_and_method_reproduce_the_attestation():
    """§12: the bounded-completeness invariant — a fixed E and M reproduce an identical attestation."""
    items = [_item("a", flows_to=["b"]), _item("b", flows_to=["c"]), _item("c")]
    method = {"version": "v1", "signals": ["dataflow"], "traversal": "u"}
    symptom = {"id": "s", "description": "d", "site": "c"}

    def produce():
        e = evidence_set(items)
        graph = causal_graph(e, method, [])
        chain = trace(graph, symptom)
        return attest(symptom, e, method, graph, chain, "")

    if produce() != produce():
        return ["a fixed E and M did not reproduce an identical attestation"]
    return []


def law_attestation_carries_no_positive_root_claim():
    """§2, §12: the record has no field that asserts 'X is the root'."""
    items = [_item("a", flows_to=["c"]), _item("c")]
    method = {"version": "v1", "signals": ["dataflow"], "traversal": "u"}
    symptom = {"id": "s", "description": "d", "site": "c"}
    e = evidence_set(items)
    graph = causal_graph(e, method, [])
    chain = trace(graph, symptom)
    attestation = attest(symptom, e, method, graph, chain, "")
    expected_fields = {
        "symptom", "evidence_hash", "method_version", "terminus", "chain",
        "marked_edges", "bound", "category", "poka_yoke",
    }
    if set(attestation.keys()) != expected_fields:
        return [f"attestation fields = {sorted(attestation.keys())}, expected exactly the nine negative-claim fields"]
    return []


def law_terminus_is_design_root_iff_category():
    out = []
    for kind in honest_rca.EVIDENCE_KINDS:
        if terminus_is_design_root(_item("a", kind=kind, category="unbounded_input")) is not True:
            out.append(f"terminus_is_design_root false for a {kind!r} item carrying a category")
        if terminus_is_design_root(_item("a", kind=kind, category="")) is not False:
            out.append(f"terminus_is_design_root true for a {kind!r} item with no category")
    return out


def law_run_rca_sequences_the_pure_steps():
    """§1.5, §3-§7: the orchestrator runs the pure steps in order and returns exactly the attestation a
    caller composing the pure functions by hand would get. run_rca(symptom, items, method, judgments,
    poka_yoke) sequences evidence_set -> causal_graph -> trace -> attest, and when the attestation is
    well-formed it returns that attestation."""
    out = []
    items = [_item("a", flows_to=["b"]), _item("b", flows_to=["c"]), _item("c")]
    method = {"version": "v1", "signals": ["dataflow"], "traversal": "u"}
    symptom = {"id": "s", "description": "d", "site": "c"}

    e = evidence_set(items)
    graph = causal_graph(e, method, [])
    chain = trace(graph, symptom)
    by_hand = attest(symptom, e, method, graph, chain, "")

    produced = run_rca(symptom, items, method, [], "")
    if produced != by_hand:
        out.append(f"run_rca result != the hand-composed attestation; run_rca gave {produced!r}")
    if run_rca(symptom, items, method, [], "") != produced:
        out.append("run_rca is not reproducible for a fixed E and M")
    return out


def law_run_rca_returns_faults_for_a_malformed_attestation():
    """§7, §9: when the run yields an attestation validate_attestation refuses, the orchestrator returns
    the list of faults as data, never a half-formed attestation and never a raise. A Method with no
    version makes the attestation carry an empty method_version, which validate_attestation names
    missing_method_version."""
    out = []
    items = [_item("a", flows_to=["c"]), _item("c")]
    method = {"version": "", "signals": ["dataflow"], "traversal": "u"}
    symptom = {"id": "s", "description": "d", "site": "c"}

    result = run_rca(symptom, items, method, [], "")
    if not isinstance(result, list):
        out.append(f"run_rca on a malformed run returned {type(result).__name__}, expected a list of faults")
    else:
        codes = sorted(f["code"] for f in result)
        if "missing_method_version" not in codes:
            out.append(f"run_rca faults = {codes}, expected to include missing_method_version")
    return out


def law_diagnose_delegates_to_run_rca():
    """§1.3, §1.5: the door does no work of its own — it hands the host's already-assembled inputs to
    run_rca and returns what run_rca returns, for a well-formed run and for a malformed one alike."""
    out = []
    items = [_item("a", flows_to=["b"]), _item("b", flows_to=["c"]), _item("c")]
    method = {"version": "v1", "signals": ["dataflow"], "traversal": "u"}
    symptom = {"id": "s", "description": "d", "site": "c"}
    if diagnose(symptom, items, method, [], "") != run_rca(symptom, items, method, [], ""):
        out.append("diagnose did not return exactly what run_rca returns for a well-formed run")

    if link_meta(diagnose)["boundary"] is not True:
        out.append("diagnose did not publish its host-boundary marker")

    bad_method = {"version": "", "signals": ["dataflow"], "traversal": "u"}
    if diagnose(symptom, items, bad_method, [], "") != run_rca(symptom, items, bad_method, [], ""):
        out.append("diagnose did not return exactly what run_rca returns for a malformed run")
    return out


_LAWS = (
    law_evidence_hash_order_independent_and_change_sensitive,
    law_evidence_set_preserves_items_and_digest,
    law_terminus_is_the_last_node,
    law_attest_treats_a_terminus_outside_the_evidence_as_ordinary,
    law_each_deterministic_signal_grounds_its_own_relation,
    law_causal_graph_honours_enabled_signals,
    law_trace_reaches_a_fixpoint_even_on_a_cycle,
    law_trace_and_attest_select_only_the_reordered_path,
    law_bound_always_states_both_modes,
    law_bound_checks_grounding_per_signal,
    law_validate_returns_the_fault_for_each_omission,
    law_poka_yoke_matches_the_terminus_category,
    law_fixed_evidence_and_method_reproduce_the_attestation,
    law_attestation_carries_no_positive_root_claim,
    law_terminus_is_design_root_iff_category,
    law_run_rca_sequences_the_pure_steps,
    law_run_rca_returns_faults_for_a_malformed_attestation,
    law_diagnose_delegates_to_run_rca,
)


def run():
    passed = 0
    failed = 0
    for law in _LAWS:
        failures = law()
        if failures:
            failed += 1
            for failure in failures:
                print(f"FAIL {law.__name__}: {failure}")
        else:
            passed += 1
    print(f"laws: {passed} passed, {failed} failed, {passed + failed} total")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    import sys

    sys.exit(run())
