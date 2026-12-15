"""The pure functions of honest-rca (spec sections 3-8). Every function is pure: it reads no file,
clock, environment or network, and nothing raises. The one error-returning function,
validate_attestation, returns its faults as data in a list; honest-type's Fault is referenced by name
and never redeclared here.

The decision core imports nothing of the world at runtime: evidence arrives as EvidenceItem records
assembled at a sibling's boundary, and each function is pure over that data. The world reaches these
functions only by importing them (the .hd entry rows); honest-rca has no door of its own.
"""

import hashlib
import json

from honest_type import fault, link


# inherits: hd=python/honest-rca/honest-rca.hd::evidence_hash -> feature=specs/features/honest-rca.feature::evidence_hash -> test=python/honest-rca/conformance/laws_hr.py::law_evidence_hash_order_independent_and_change_sensitive
# hd: evidence_hash
def evidence_hash(items):
    """A pure, order-independent, change-sensitive digest of the evidence items (spec section 3). Each
    item is serialized to a canonical JSON string with its keys sorted; the per-item strings are then
    sorted and joined, so the same set of items in any order yields the same hash, while any change to
    an item's id, kind, ref, or a relation changes at least one string and so changes the digest. It
    reads no world and raises nothing."""
    serialized = sorted(json.dumps(item, sort_keys=True) for item in items)
    return hashlib.sha256("\n".join(serialized).encode("utf-8")).hexdigest()


# inherits: hd=python/honest-rca/honest-rca.hd::evidence_set -> feature=specs/features/honest-rca.feature::evidence_set -> test=python/honest-rca/conformance/laws_hr.py::law_evidence_set_preserves_items_and_digest
# hd: evidence_set
def evidence_set(items):
    """Assemble a bounded evidence set and stamp its hash (spec section 3). The items are already read
    from the world at the boundary — evidence_set does no collection itself — so it simply holds them
    and records evidence_hash(items) as the reproducibility key. Pure; raises nothing."""
    return {"items": items, "hash": evidence_hash(items)}


# inherits: hd=python/honest-rca/honest-rca.hd::relation_flows_to -> feature=specs/features/honest-rca.feature::relation_flows_to -> test=python/honest-rca/conformance/laws_hr.py::law_each_deterministic_signal_grounds_its_own_relation
# hd: relation_flows_to
def relation_flows_to(item):
    """The dataflow detector: the item's flows_to relation — the downstream ids whose value depends on
    this item, grounded from parse's data-flow facts (spec section 5). Empty where the relation is
    absent, which yields no edge. Pure; raises nothing."""
    return item["flows_to"]


# inherits: hd=python/honest-rca/honest-rca.hd::relation_controls -> feature=specs/features/honest-rca.feature::relation_controls -> test=python/honest-rca/conformance/laws_hr.py::law_each_deterministic_signal_grounds_its_own_relation
# hd: relation_controls
def relation_controls(item):
    """The controlflow detector: the item's controls relation — the downstream ids whose execution this
    item's branch gates, grounded from parse's control-flow facts (spec section 5). Empty where the
    relation is absent, which yields no edge. Pure; raises nothing."""
    return item["controls"]


# inherits: hd=python/honest-rca/honest-rca.hd::relation_changed_with -> feature=specs/features/honest-rca.feature::relation_changed_with -> test=python/honest-rca/conformance/laws_hr.py::law_each_deterministic_signal_grounds_its_own_relation
# hd: relation_changed_with
def relation_changed_with(item):
    """The change_correlation detector: the item's changed_with relation — the downstream ids that
    changed together with this item, grounded from history's blame/change sets (spec section 5). Empty
    where the relation is absent, which yields no edge. Pure; raises nothing."""
    return item["changed_with"]


# inherits: hd=python/honest-rca/honest-rca.hd::relation_precedes -> feature=specs/features/honest-rca.feature::relation_precedes -> test=python/honest-rca/conformance/laws_hr.py::law_each_deterministic_signal_grounds_its_own_relation
# hd: relation_precedes
def relation_precedes(item):
    """The temporal detector: the item's precedes relation — the downstream ids this item strictly
    happens-before in the event log, grounded from observe's log ordering (spec section 5). Empty where
    the relation is absent, which yields no edge. Pure; raises nothing."""
    return item["precedes"]


# signal_edges' dispatch table (spec section 5). Each deterministic signal kind maps to the detector
# that reads the one EvidenceItem relation field that kind grounds edges on: dataflow->flows_to,
# controlflow->controls, change_correlation->changed_with, temporal->precedes. Adding or changing a
# signal's source is editing this table, never editing control flow. judgment is absent from the table
# because it grounds no edges of its own.
by_signal = {
    "dataflow": relation_flows_to,
    "controlflow": relation_controls,
    "change_correlation": relation_changed_with,
    "temporal": relation_precedes,
}


# inherits: hd=python/honest-rca/honest-rca.hd::signal_edges -> feature=specs/features/honest-rca.feature::signal_edges -> test=python/honest-rca/conformance/laws_hr.py::law_each_deterministic_signal_grounds_its_own_relation
# hd: signal_edges
def signal_edges(evidence, kind):
    """Build the grounded edges for one signal kind (spec section 5). It dispatches on kind through
    by_signal to pick the relation detector, applies that detector to each item, and emits one
    CausalEdge per downstream id the relation names — cause the item's id, effect the downstream id,
    signal the kind, marked false (a grounded edge is a recorded fact). An absent relation produces no
    edge. judgment is the one SIGNAL_KINDS word the table does not carry: it grounds no edges of its
    own, so it yields the empty list rather than a silent miss. Pure; raises nothing."""
    # The merge closes the dispatch: a known kind takes its detector from by_signal; judgment — the one
    # SIGNAL_KINDS word the table omits — falls to the empty detector, grounding no edges and no silent miss.
    detector = {kind: lambda item: [], **by_signal}[kind]

    # inherits: hd=python/honest-rca/honest-rca.hd::edges_from -> feature=specs/features/honest-rca.feature::edges_from -> test=python/honest-rca/conformance/laws_hr.py::law_each_deterministic_signal_grounds_its_own_relation
    # hd: edges_from
    def edges_from(item):
        return [
            {"cause": item["id"], "effect": downstream, "signal": kind, "marked": False}
            for downstream in detector(item)
        ]

    return [edge for item in evidence["items"] for edge in edges_from(item)]


# inherits: hd=python/honest-rca/honest-rca.hd::causal_graph -> feature=specs/features/honest-rca.feature::causal_graph -> test=python/honest-rca/conformance/laws_hr.py::law_causal_graph_honours_enabled_signals
# hd: causal_graph
def causal_graph(evidence, method, judgments):
    """Build the causal graph by applying each enabled signal's detector to E, then adding the supplied
    judgments only when judgment is enabled (spec section 5). For each kind in method.signals it calls
    signal_edges(evidence, kind) and collects the grounded edges (judgment yields none of its own); it
    then appends the supplied marked judgments exactly when 'judgment' is in method.signals, so an edge
    whose signal is not enabled is not built. The nodes are the evidence items' ids. Pure; raises
    nothing."""
    grounded = [
        edge
        for kind in method["signals"]
        for edge in signal_edges(evidence, kind)
    ]
    enabled_judgments = {True: judgments, False: []}["judgment" in method["signals"]]
    return {
        "nodes": [item["id"] for item in evidence["items"]],
        "edges": grounded + enabled_judgments,
    }


# inherits: hd=python/honest-rca/honest-rca.hd::trace -> feature=specs/features/honest-rca.feature::trace -> test=python/honest-rca/conformance/laws_hr.py::law_trace_reaches_a_fixpoint_even_on_a_cycle
# hd: trace
def trace(graph, symptom):
    """Follow the graph upstream from the symptom's site, cause by cause, to a fixpoint (spec section
    6). The upstream causes of a node N are the causes of edges whose effect is N. The traversal is
    deterministic and terminating: it chooses the smallest unvisited cause id at each step and stops
    before a revisit. The returned chain runs from the site to the last unique node.
    When the site has no upstream edge at all, the chain is the site alone. Pure; raises nothing."""
    # inherits: hd=python/honest-rca/honest-rca.hd::next_upstream -> feature=specs/features/honest-rca.feature::next_upstream -> test=python/honest-rca/conformance/laws_hr.py::law_trace_reaches_a_fixpoint_even_on_a_cycle
    # hd: next_upstream
    def next_upstream(node, visited):
        causes = [
            edge["cause"]
            for edge in filter(
                lambda edge: edge["effect"] == node and edge["cause"] not in visited,
                graph["edges"],
            )
        ]
        return min(causes, default="")

    chain = [symptom["site"]]
    seen = {symptom["site"]}
    upstream = next_upstream(symptom["site"], seen)
    while upstream != "":
        chain.append(upstream)
        seen.add(upstream)
        upstream = next_upstream(upstream, seen)
    return chain


# inherits: hd=python/honest-rca/honest-rca.hd::terminus -> feature=specs/features/honest-rca.feature::terminus -> test=python/honest-rca/conformance/laws_hr.py::law_terminus_is_the_last_node
# hd: terminus
def terminus(chain):
    """The last node of a non-empty chain, the terminus X (spec section 6) — not 'the root', but the
    node past which this bounded search finds nothing. When the chain is the site alone, the terminus
    is that site. Pure; raises nothing."""
    return chain[-1]


# inherits: hd=python/honest-rca/honest-rca.hd::bound -> feature=specs/features/honest-rca.feature::bound -> test=python/honest-rca/conformance/laws_hr.py::law_bound_always_states_both_modes
# inherits: hd=python/honest-rca/honest-rca.hd::bound -> feature=specs/features/honest-rca.feature::bound -> test=python/honest-rca/conformance/laws_hr.py::law_bound_checks_grounding_per_signal
# hd: bound
def bound(evidence, graph):
    """Derive the stated limit from fact, never asserted (spec section 7.1). outside_evidence is the
    set of item ids the evidence's relations reference but that are not themselves items in E — a cause
    may lie in one of them. invisible_to_method is the set of referenced edges that no enabled signal
    grounded — a cause may hide in a signal M did not run, each rendered as a 'cause->effect' string.
    Both lists are always present; an empty bound is a stated empty bound. Pure; raises nothing."""
    item_ids = {item["id"] for item in evidence["items"]}
    referenced_edges = [
        (item["id"], downstream, signal)
        for signal, detect in by_signal.items()
        for item in evidence["items"]
        for downstream in detect(item)
    ]
    grounded_edges = {(edge["cause"], edge["effect"], edge["signal"]) for edge in graph["edges"]}
    outside = {
        downstream
        for _cause, downstream, _signal in filter(lambda edge: edge[1] not in item_ids, referenced_edges)
    }
    invisible = {
        f"{cause}->{effect}"
        for cause, effect, _signal in filter(lambda edge: edge not in grounded_edges, referenced_edges)
    }
    return {"outside_evidence": sorted(outside), "invisible_to_method": sorted(invisible)}


# inherits: hd=python/honest-rca/honest-rca.hd::attest -> feature=specs/features/honest-rca.feature::attest -> test=python/honest-rca/conformance/laws_hr.py::law_poka_yoke_matches_the_terminus_category
# hd: attest
def attest(symptom, evidence, method, graph, chain, poka_yoke):
    """Assemble the negative claim (spec sections 2, 7, 8). It reads the evidence's hash into
    evidence_hash and the method's version into method_version, reads the marked judgment edges from
    the graph, calls terminus(chain) for the terminus id, looks the terminus item up and classifies it
    with terminus_is_design_root, and calls bound(evidence, graph) for the Bound; a design-root terminus
    carries its named bug category and an ordinary one carries the empty string, and the supplied
    poka_yoke is copied. The record has no field asserting 'X is the root'.
    Pure; raises nothing — a construction failure is caught by validate_attestation, not by a raise."""
    terminus_id = terminus(chain)
    items_by_id = {item["id"]: item for item in evidence["items"]}
    terminus_item = {terminus_id: {"category": ""}, **items_by_id}[terminus_id]
    the_bound = bound(evidence, graph)
    category = {True: terminus_item["category"], False: ""}[terminus_is_design_root(terminus_item)]
    grounded_pairs = {
        (edge["cause"], edge["effect"])
        for edge in filter(lambda edge: not edge["marked"], graph["edges"])
    }
    judgments = {
        (edge["cause"], edge["effect"]): edge
        for edge in filter(lambda edge: edge["marked"], graph["edges"])
    }
    steps = zip(chain[1:], chain)
    marked_edges = [
        judgments[step]
        for step in filter(lambda step: step in judgments and step not in grounded_pairs, steps)
    ]
    return {
        "symptom": symptom,
        "evidence_hash": evidence["hash"],
        "method_version": method["version"],
        "terminus": terminus_id,
        "chain": chain,
        "marked_edges": marked_edges,
        "bound": the_bound,
        "category": category,
        "poka_yoke": poka_yoke,
    }


# inherits: hd=python/honest-rca/honest-rca.hd::validate_attestation -> feature=specs/features/honest-rca.feature::validate_attestation -> test=python/honest-rca/conformance/laws_hr.py::law_poka_yoke_matches_the_terminus_category
# hd: validate_attestation
def validate_attestation(attestation):
    """The poka-yoke guard: the runtime check that an attestation is a well-formed bounded-completeness
    statement (spec sections 7, 8). It returns one honest-type Fault per missing element and an empty
    list for a real RCA: missing_evidence_hash when the hash is empty, missing_method_version when the
    version is empty, missing_terminus when there is no terminus, missing_bound when the bound is
    absent (an empty-but-present bound is valid), and missing_poka_yoke when the terminus is a design
    root but no poka_yoke is named. An ordinary terminus with a poka_yoke yields unexpected_poka_yoke.
    Pure; returns faults as data, never raising."""
    bound_present = "bound" in attestation and attestation["bound"] is not None
    checks = [
        (attestation["evidence_hash"] == "", "missing_evidence_hash",
         "the attestation carries no evidence hash; a bounded-completeness claim must name the "
         "EvidenceSet it searched so a re-run can prove the same evidence was used"),
        (attestation["method_version"] == "", "missing_method_version",
         "the attestation carries no method version; a bounded-completeness claim must name the "
         "Method it used so a re-run is compared against the same method"),
        (attestation["terminus"] == "", "missing_terminus",
         "the attestation names no terminus; the bounded search must state the node past which it "
         "found nothing upstream"),
        (not bound_present, "missing_bound",
         "the attestation states no bound; an empty bound is present and valid, but an absent bound "
         "hides what may lie outside the evidence or be invisible to the method"),
        (attestation["category"] != "" and attestation["poka_yoke"] == "", "missing_poka_yoke",
         "the terminus is a design root (it carries a bug category) but the attestation names no "
         "poka-yoke; a fix that cannot name the category it eliminates has not reached a design root"),
        (attestation["category"] == "" and attestation["poka_yoke"] != "", "unexpected_poka_yoke",
         "the terminus is ordinary; the attestation may name a poka-yoke only for a design root"),
    ]
    return [
        fault(code=code, message=message, category="client", results=[],
              detail={"field": code.removeprefix("missing_").removeprefix("unexpected_")})
        for _failed, code, message in filter(lambda check: check[0], checks)
    ]


# inherits: hd=python/honest-rca/honest-rca.hd::terminus_is_design_root -> feature=specs/features/honest-rca.feature::terminus_is_design_root -> test=python/honest-rca/conformance/laws_hr.py::law_terminus_is_design_root_iff_category
# hd: terminus_is_design_root
def terminus_is_design_root(item):
    """Tell whether a terminus item is a design root rather than an instance (spec section 8): true
    exactly when the item carries a non-empty category — a design decision (a missing invariant, an
    unowned mutation, an unbounded input, a bug category) rather than a single instance. A pure
    predicate; reads no world and raises nothing."""
    return item["category"] != ""


# inherits: hd=python/honest-rca/honest-rca.hd::run_rca -> feature=specs/features/honest-rca.feature::run_rca -> test=python/honest-rca/conformance/laws_hr.py::law_run_rca_sequences_the_pure_steps
# hd: run_rca
def run_rca(symptom, items, method, judgments, poka_yoke):
    """The one orchestrator: the sequenced RCA path (spec sections 3-7). It runs the pure steps in
    order, passing each its inputs — evidence_set(items) builds the hashed EvidenceSet; causal_graph
    builds the graph over it under the Method's enabled signals plus the supplied judgments; trace
    follows the graph upstream from the symptom's site to the terminus; attest assembles the
    Attestation; validate_attestation checks it is well-formed. It returns the attestation when the
    fault list is empty — a real RCA — and the fault list otherwise, chosen by an eager two-row
    dict-subscript keyed on whether any fault was named, so a malformed construction comes back as named
    data (spec section 7; P01). Pure orchestration: it reads no world and raises nothing, carrying
    faults back by return (spec sections 1.5, 7, 9)."""
    e = evidence_set(items)
    graph = causal_graph(e, method, judgments)
    chain = trace(graph, symptom)
    attestation = attest(symptom, e, method, graph, chain, poka_yoke)
    faults = validate_attestation(attestation)
    return {False: attestation, True: faults}[bool(faults)]


@link(boundary=True)
# inherits: hd=python/honest-rca/honest-rca.hd::diagnose -> feature=specs/features/honest-rca.feature::diagnose -> test=python/honest-rca/conformance/laws_hr.py::law_diagnose_delegates_to_run_rca
# hd: diagnose
def diagnose(symptom, items, method, judgments, poka_yoke):
    """The one door, the composition root the host calls (spec sections 1.3, 1.5). The host assembles
    the evidence from honest-observe's log, honest-parse/check's flow facts and version history, and
    takes the person's Symptom and the config Method — all of that is boundary I/O that lives OUTSIDE
    honest-rca — then calls diagnose with it already in hand. diagnose does no collection and reads no
    side of the world; it hands the assembled inputs straight to run_rca and returns what run_rca
    returns: the Attestation when the run is well-formed, or the list of Faults when it is not, carried
    back by return rather than raised (spec sections 7, 9)."""
    return run_rca(symptom, items, method, judgments, poka_yoke)
