# honest-rca: Architecture Specification

**Date:** July 2026 | **Status:** Active | **Author:** Adam Zachary Wasserman

---

`honest-rca` implements the framework's apophatic debugging discipline as a module of pure functions (see `methodology/root-cause-analysis.md`). You can never prove that no upstream factor contributed to an incident, so `honest-rca` never asserts "X is the root cause." Instead, it produces a falsifiable, reproducible negative claim: *under a stated evidence set and a stated method, the causal chain terminates at X, and no upstream factor was identified.* When you widen the evidence or sharpen the method, you may uncover an upstream factor; when you re-run with identical inputs, you reproduce the exact output.

## 1. Purpose and Scope

### 1.1 The abstract requirement

Given a precisely stated symptom, a bounded set of evidence, and a versioned causal method, `honest-rca` traces upstream edges to a fixpoint and returns a **bounded-completeness attestation** (`Attestation`). `honest-rca` records the terminus, the evidence searched, the method version, any judgment-only edges, and the explicit bound (items outside the evidence or invisible to the method), always expressing a bounded negative claim.

### 1.2 Which bug categories this eliminates (poka-yoke)

`honest-rca` prevents **fake root cause analysis**, where someone pairs an unbounded causal guess with a local patch (such as "it failed because `X` was `None`, so add a `None` check"). Without an evidence set, method version, termination point, or bound, local patches leave the underlying bug category reachable elsewhere.

To keep unbounded guesses unrepresentable, `honest-rca` accepts root-cause claims only as `Attestation` records. `validate_attestation` rejects any `Attestation` missing its `evidence_hash`, `method_version`, `terminus`, `marked_edges`, or `bound`. When the terminus represents a **design root** (a bug category rather than a single incident), `validate_attestation` also requires both `category` and `poka_yoke`, ensuring you name the bug category a fix closes.

### 1.3 Relationships

`honest-rca` composes three existing modules without duplicating their responsibilities:

- **`honest-observe`** supplies recorded event evidence. Its unified event log and per-request records colocate control flow, queries, faults, and timestamps so `honest-rca` reads observed facts instead of guessing; `honest-rca` never emits or stores events.
- **`honest-parse` and `honest-check`** supply deterministic code relations. Data-flow and control-flow links between code sites come from parsed syntax trees; `honest-rca` reads those relations without re-parsing.
- **`poka-yoke`** (`principles/poka-yoke.md`) receives design-root findings. `honest-rca` locates the fixpoint and records `category` and `poka_yoke`, while programmers implement the structural fix elsewhere.

### 1.4 What honest-rca covers

`honest-rca` defines seven core elements:

- `EvidenceSet` (`E`), a bounded, snapshot-hashable collection of evidence items;
- `Method` (`M`), a versioned set of enabled causal signals plus an upstream traversal rule;
- `CausalGraph`, built by applying `M`'s enabled signals to `E`;
- fixpoint traversal (`trace` and `terminus`) from a symptom to `X`;
- `Attestation` assembly (`attest`) and validation (`validate_attestation`);
- `Bound` computation (`bound`) stating what lies outside `E` or stays invisible to `M`; and
- design-root enforcement requiring `category` and `poka_yoke`.

### 1.5 What honest-rca does not cover

`honest-rca` leaves three tasks outside the module:

- **Collecting evidence:** Callers describe `Symptom` and assemble `EvidenceItem` lists from `honest-observe`, `honest-parse`, and git history.
- **Choosing or writing fixes:** `honest-rca` identifies and bounds the terminus, while programmers design and apply the poka-yoke fix.
- **Re-analyzing source code:** `honest-rca` consumes precomputed data-flow, control-flow, co-change, and timing relations rather than re-parsing source.

---

## 2. The Causal IR

`honest-rca` operates exclusively on immutable data records with no attached methods. Implementers in each target language represent these records using their idiomatic immutable record type.

- **`Symptom`** captures `{id, description, site}`, where `site` names the evidence-item id where you observed the failure. You write *what happened* in `Symptom`, never *why*.
- **`EvidenceItem`** captures `{id, kind, ref, flows_to, controls, changed_with, precedes, category}`. `kind` comes from the evidence vocabulary (§2.1), and `ref` locates the artifact (code site, event id, commit, config key, or deploy entry). Four relation lists store downstream item ids for deterministic signals: `flows_to` (data dependency from `honest-parse`), `controls` (control-flow gating from `honest-parse`), `changed_with` (co-change from history), and `precedes` (temporal happens-before from `honest-observe`). Without a recorded relation to a target, deterministic detectors emit no edge to it. When non-empty, `category` marks a **design root** (§8) and names its bug category; ordinary items set `category` to `""`.
- **`EvidenceSet` (`E`)** stores `{items, hash}`. `evidence_hash` (§3) computes `hash` as the reproducibility key so identical items always yield the same digest and auditors can re-verify against the exact `E`.
- **`CausalEdge`** stores a directed cause→effect link `{cause, effect, signal, marked}`, where `signal` comes from §2.1. `marked` is `true` if and only if `signal` is `judgment`, distinguishing reserved human judgments from grounded factual edges (`marked = false`).
- **`Method` (`M`)** stores `{version, signals, traversal}`. `version` pins reproducibility, `signals` lists enabled signal kinds, and `traversal` names the upstream rule (§6). When you enable more deterministic signals, `honest-rca` grounds more of the chain in recorded facts and relies on fewer judgment edges.
- **`CausalGraph`** stores `{nodes, edges}` built from `E` under `M`.
- **`Bound`** stores `{outside_evidence, invisible_to_method}`. `outside_evidence` lists item ids referenced by relations in `E` yet absent from `E`. `invisible_to_method` lists endpoints of referenced deterministic edges left ungrounded by their own signal. `honest-rca` always populates `Bound`, so an empty bound states explicitly that no gaps were found.
- **`Attestation`** stores `{symptom, evidence_hash, method_version, terminus, chain, marked_edges, bound, category, poka_yoke}`. `terminus` names where the bounded search stopped, `chain` lists the path from symptom to terminus, `marked_edges` lists the judgment edges used along `chain`, and `bound` holds the `Bound`. In any valid `Attestation`, `category` and `poka_yoke` are both non-empty if and only if `terminus` is a design root (§8); otherwise both are `""`. No field asserts "X is the root"—`Attestation` always states *terminates at `terminus`; no upstream factor identified under `evidence_hash` and `method_version`.*

### 2.1 Bounded vocabularies

We close three vocabularies so `honest-test` can generate exhaustive Cartesian-product suites:

- **Evidence kinds:** `code`, `event`, `history`, `config`, and `deploy` (the five methodology sources).
- **Signal kinds:** `dataflow`, `controlflow`, `change_correlation`, `temporal`, and `judgment` (four deterministic grounds plus reserved judgment).
- **Bound kinds:** `outside_evidence` and `invisible_to_method` (the two completeness limits).

---

## 3. Evidence Assembly and the Hash

`evidence_set(items) -> EvidenceSet` builds a bounded evidence set and stamps its digest via `evidence_hash(items) -> str`. `evidence_hash` computes a pure, order-independent digest: reordering `items` keeps the hash identical, while changing any item's `id`, `kind`, `ref`, or relations alters it. Auditors verify reproducibility by checking that re-derived `E` matches `evidence_hash` and re-running `M` produces the exact same `Attestation`.

Callers assemble `items` from `honest-observe` logs, version history, and config; `honest-rca` performs no I/O to gather them.

---

## 4. The Method

`Method` carries `{version, signals, traversal}`. Because marked (`judgment`) edges reproduce only up to the judge's version, `attest` records `method_version` so auditors compare re-runs against the same method. `signals` enables a subset of deterministic signal kinds plus optional `judgment`, and `causal_graph` omits edges for disabled signals. `traversal` selects the upstream traversal rule (§6).

---

## 5. Edge Construction

`causal_graph(evidence, method, judgments) -> CausalGraph` runs each enabled deterministic detector on `E` and appends supplied `judgments` (marked edges) only when `judgment` is enabled in `M`. `honest-rca` dispatches purely by signal kind through a lookup table rather than an `if`/`elif` chain, using one parameterized detector:

- **`signal_edges(evidence, kind) -> [CausalEdge]`** emits one grounded edge per recorded relation for `kind`, reading the mapped field on each `EvidenceItem`: `dataflow` reads `flows_to` (from `honest-parse`), `controlflow` reads `controls` (from `honest-parse`), `change_correlation` reads `changed_with` (from git history), and `temporal` reads `precedes` (from `honest-observe`). When a relation is absent, `signal_edges` returns an empty list.

Each detector emits only edges supported by recorded relations. `judgment` generates no edges automatically; callers supply judgment edges explicitly with `marked = true` for links no deterministic signal settles, and `causal_graph` includes them only when `M` enables `judgment`.

---

## 6. Fixpoint Traversal

`trace(graph, symptom) -> [id]` walks upstream from `symptom.site` until it reaches a **fixpoint** (a node with no unvisited upstream cause in `graph`). At each step, `trace` selects the lexicographically smallest unvisited cause id while leaving alternative causes in `graph`. `trace` returns a duplicate-free path from symptom to terminus regardless of edge order, stopping before revisiting any node on a cycle so the last unique node becomes the terminus.

`terminus(chain) -> id` returns the final node of a non-empty chain. When `symptom.site` has no upstream edges, `trace` returns `[symptom.site]` and `terminus` returns `symptom.site`, reporting honestly that the bounded search found nothing upstream.

---

## 7. The Attestation and Its Validation

`attest(symptom, evidence, method, graph, chain, poka_yoke) -> Attestation` builds a draft `Attestation` containing `terminus`, `chain`, the `marked_edges` used along `chain`, and `bound` (§7.1). For each adjacent `(effect, cause)` step in `chain`, `attest` prefers a grounded edge over a parallel judgment edge and includes at most one judgment edge per step (only when no grounded edge covers that step). `attest` copies `evidence_hash`, `method_version`, the terminus item's `category` (`""` for an ordinary terminus), and `poka_yoke` verbatim so `validate_attestation` can report any mismatch alongside other faults.

`validate_attestation(attestation) -> [fault]` checks every completeness requirement and returns a fault for each violation:

- `missing_evidence_hash` when `evidence_hash` is empty;
- `missing_method_version` when `method_version` is empty;
- `missing_terminus` when `terminus` is empty;
- `missing_bound` when `bound` is absent (an empty `Bound` is valid, while a missing `Bound` is not);
- `missing_poka_yoke` when `category` is non-empty (design root) yet `poka_yoke` is empty (§8); and
- `unexpected_poka_yoke` when `category` is empty (ordinary terminus) yet `poka_yoke` is non-empty. Both poka-yoke faults set `detail.field` to `"poka_yoke"`.

When `validate_attestation` returns an empty list, `attestation` is a valid bounded-completeness RCA. Because `Attestation` has no schema for an unbounded positive claim and `validate_attestation` rejects missing hashes, versions, or bounds, fake RCA cannot pass validation.

### 7.1 The bound is computed, not asserted

`bound(evidence, graph) -> Bound` computes search limits directly from `E` and `graph`. It puts every referenced item id absent from `E` into `outside_evidence`, and puts every referenced deterministic edge left ungrounded by its matching `(cause, effect, signal)` into `invisible_to_method`. Neither a judgment edge nor a different deterministic signal between the same endpoints grounds a missing signal. `bound` emits each affected pair once as `cause->effect` even when multiple signals miss it.

---

## 8. The Design Root and the Poka-Yoke

`terminus_is_design_root(item) -> bool` returns `true` when `item.category` is non-empty, marking a systemic bug category (such as a missing invariant, an unowned mutation, or an unbounded input) rather than a one-off incident. For a design root, programmers close the category with a poka-yoke, and `Attestation` must name both `category` and `poka_yoke`. `attest` copies `category` from the terminus item while `validate_attestation` rejects design roots lacking `poka_yoke` and ordinary termini carrying one.

---

## 9. honest-check Integration

`honest-rca` adds no new structural check rule to `honest-check`; instead, `validate_attestation` (§7) enforces completeness at runtime on produced `Attestation` records. `honest-check` applies all existing structural rules (no classes, dict-dispatch, pure functions, I/O at boundaries) directly to `honest-rca`'s source code.

---

## 10. honest-test Integration

Because the signal, evidence, and bound vocabularies are closed (§2.1), `honest-test` generates exhaustive tests automatically. The test suite exercises every signal detector with and without recorded relations, places every evidence kind at a terminus, verifies that every malformed `Attestation` yields its expected fault, and confirms reproducibility (identical `E` and `M` produce identical attestations). Programmers supply only the vocabularies.

---

## 11. Composition Contracts

`honest-rca` connects to four adjacent modules purely through data:

- **`honest-observe`:** `event` items supply `precedes` from log ordering and request-id joins; `honest-rca` never emits events.
- **`honest-parse` and `honest-check`:** `code` items supply `flows_to` and `controls` from syntax-tree analysis; `honest-rca` never re-parses source.
- **Version history:** `history` items supply `changed_with` from commit and blame sets.
- **Poka-yoke fixes:** Design-root attestations name `category` and `poka_yoke`, while programmers implement the fix separately.

All `honest-rca` functions compute purely from the supplied evidence, symptom, and method.

---

## 12. Conformance

`honest-rca` verifies its apophatic contract through six conformance invariants:

- `evidence_hash` is order-independent and change-sensitive so identical items reproduce the same hash.
- `signal_edges` emits exactly the grounded edges supported by recorded relations and none where a relation is absent.
- `trace` reaches a fixpoint on every graph—including cyclic ones—and returns `[symptom.site]` when nothing lies upstream.
- `bound` lists every referenced-but-absent item and every ungrounded deterministic edge, always emitting an explicit `Bound` even when empty.
- `validate_attestation` returns no faults on valid attestations and emits the exact fault code for each omission or design-root mismatch.
- Re-running with fixed `E` and `M` reproduces an identical `Attestation`.

The verification gate runs `python/honest-rca/conformance/suite.json` as a portable value oracle, testing each invariant on planted evidence sets and confirming that no `Attestation` asserts an unbounded positive "X is the root" claim.
