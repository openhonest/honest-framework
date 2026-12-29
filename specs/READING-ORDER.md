# Reading Order and Document Key

We maintain this guide as the active index for every specification and prose document in the repository.

The repository holds roughly 19,400 lines of Markdown across 67 files, 12,900 lines of Gherkin across 23 feature files in `specs/features/`, and two machine-readable definitions (`specs/rules.json` and `specs/finite-testability-vectors.json`).

Use this guide to find which documents are canonical, what background each one assumes, and which reading path matches your goal.

## Why the build order makes a poor reading order

In `specs/01-framework/honest-framework-spec.md`, the section **"Bootstrapping a New Language Implementation"** (lines 335–460) lists modules in dependency order so you can implement the toolchain from scratch. Following that same order when reading the specs works backwards for human understanding.

When you build from scratch, you implement `parse` first, `design` second, and `type` third. As a reader, starting with `parse` gives you a tiny 51-line spec without any core vocabulary, and you would only meet the fundamental concepts (`manifest`, `recognizer`, `vocabulary`, `slot`, `binding`, `link`, `chain`, `fault`, and `rejection`) on your third stop.

Instead, read the concepts first, move to the gate enforcing them, continue through the modules building on them, and finish with the empirical research setup.

## Track 1: Evaluating the framework (~1,500 lines)

Start here if you are deciding whether Honest Framework is worth a deeper look. Read these five documents in order:

1. Read `README.md` (~175 lines) to see concrete code passing linters and unit tests, failing `honest-check`, and clearing the full structural, live execution, and mutation gate.
2. Read `specs/GLOSSARY.md` (~90 lines) before opening any spec, because the specs use coined framework terms without re-defining them.
3. Read the opening sections of `specs/01-framework/honest-framework-spec.md` (*Definition*, *Origin*, *Vision*, *Apophasis*, lines 9–70) plus *Comparison with Compiler-Enforced and Language-Level Purity* and *The Verification Model* (lines 226–334). You can skip the rest on a first pass.
4. Read `specs/01-framework/honest-formal-method.md` (~106 lines) for the formal $(V, A, R)$ model, the Trusted Computing Base, the four mechanical rules of inference, and the explicit soundness bounds for the `Formal` adoption tier.
5. Read `principles/poka-yoke.md` (~173 lines) to see the concrete bug category each rule prevents, such as silent fallbacks or hidden mutable state.

If you stop after these five files, you will understand the core argument, architecture, and trade-offs without getting buried in implementation details.

## Track 2: Implementing the framework in a new language (~8,500 lines)

Follow this track if you plan to port Honest Framework to another language. We keep the dependency build order after putting the core vocabulary and type model up front:

1. Start with `specs/GLOSSARY.md` (~90 lines) for core terminology.
2. Read `specs/02-code-quality/honest-type-architecture.md` (~1,491 lines) straight through. It defines the concept core: `classify()`, composed types, `Maybe`, the manifest, state machines, chain execution, fault and rejection semantics, and the conformance suite. You can skim sections 14 and 15 quickly, since they point to `honest-check` and `honest-test`.
3. Read `specs/02-code-quality/honest-design-architecture.md` (~385 lines) for the `.hd` declaration format, the four-column model, the intermediate representation (IR), and the reader. Every module below declares itself in `.hd`, so read this file first. Keep `methodology/declaration-review-cycle.md` (~277 lines) handy once you start writing `.hd` files; it explains how to reconcile a `.hd` file with its source code.
4. Read `specs/02-code-quality/honest-parse-architecture.md` (~51 lines) for the single tree-sitter parser boundary, the path-to-grammar orchestrator, the closed grammar set, and the pure tree helpers. It is short and grounds every parsing claim in the later specs.
5. Read `specs/02-code-quality/honest-check-architecture.md` (~1,649 lines) for the rule catalog (60 rules enforced at `Declared`, 61 with opt-in `HC-R006`, and 70 cataloged in `specs/rules.json` including `Formal`-tier and test-time rules) along with each rule's detection algorithm. Read section 9.4 (*Adoption Levels*) first if you want to see how teams adopt rules incrementally.
6. Read `specs/02-code-quality/honest-test-architecture.md` (~1,096 lines) for live exhaustive test generation, runtime honesty monitors, mutation adequacy, and 100% coverage rules.
7. Read `specs/honest-conformance-suite.md` (~796 lines) for the cross-language conformance laws by module.
8. Read `specs/finite-testability.md` (~94 lines) for the shared testability predicate used by both `honest-check` (as a gate) and Slop Audit (as a measurement tool). It is short and defines what "finitely testable" means for both tools.
9. Read the remaining code-quality specs in build order: `honest-errors` (243), `honest-gherkin` (391), `honest-observe` (1,755), `honest-rca` (163), `honest-persist` (1,048), `honest-auth` (370), `honest-state` (136), and `honest-features` (390).
10. Read the application-production specs in build order: `honest-page` (459), `honest-DOM` (361), `honest-format` (252), `honest-components` (481), `honest-alerts` (748), the draft `honest-dispatch` (322), and `honest-boot` (87). Read sections 1 and 2 of `honest-alerts` before section 4 of `honest-page` to avoid forward references (see *Known defects still open* below).

You can skip `honest-estimate` (~201 lines) during a language port. It is standalone tooling reading the `.hd` IR, and no other module depends on it.

## Track 3: Writing application code (~1,000 lines)

Start here if you are writing application code under Honest Framework rather than building the toolchain itself:

1. Read `specs/02-code-quality/honest-code-principles.md` (~63 lines) for twenty everyday coding practices, and pair it with `python/honest-check/PRINCIPLES-COVERAGE.md` to see which rules enforce each practice.
2. Read `specs/GLOSSARY.md` (~90 lines) for plain-English definitions of the core terms.
3. Read sections 4.2, 5, 7, and 9.4 of `specs/02-code-quality/honest-check-architecture.md` to see which rules fire on application code, how they map to each language, how you document suppressions, and what each adoption tier enforces.
4. Read `methodology/contract-testing.md` (~152 lines) and `methodology/root-cause-analysis.md` (~43 lines) for practical guides on contract tests and evidence-based debugging.
5. Read `articles/honest-type-magic-article.md` (~256 lines) for the declarative HTML attribute syntax, and `articles/honest-testing-article.md` (~218 lines) for how generated live tests replace hand-written boilerplate.

## Track 4: Reviewing the research (~1,100 lines)

Read these documents if you are reviewing the methodology, empirical claims, or conformance audit:

1. Read `specs/research-protocol.md` (~264 lines) for the study design, instrumentation, and arm's-length team requirements.
2. Read `specs/finite-testability.md` (~94 lines), focusing on section 5 (how the gate differs from the measurement tool) and section 9 (governance and independence).
3. Read *Conformance Levels* and the appendix in `specs/honest-conformance-suite.md` covering laws requiring verification outside property-based tests.
4. Read section 9.6 of `specs/02-code-quality/honest-test-architecture.md` on source mutation adequacy.
5. Read `docs/notes/SPEC-CONFORMANCE-AUDIT.md` (~148 lines) to compare built packages against their specs module by module.
6. Read `docs/notes/INSTRUMENT_CONE_SYNTHESIS.md` (~87 lines), an exploratory epistemic note marked as a placeholder on its first line.

## Document key

The tables below summarize every document in the repository, its approximate line count, what it decides, and what you should read beforehand. We mark the authoritative source for each topic as **Canonical**.

### Root

| Document | Lines | What it decides | Assumes |
|---|---|---|---|
| `specs/READING-ORDER.md` | this file | Lists the four reading tracks, the document key, and open documentation discrepancies. | nothing |
| `README.md` | ~175 | Gives the front-door overview, 60-second gate reproduction, repo map, trade-offs, and limits. | nothing |
| `docs/notes/SPEC-CONFORMANCE-AUDIT.md` | 148 | Compares built code against specs per module (snapshot as of July 8, 2026). | the module specs |
| `docs/notes/PLAN-GENX-SUBSUMPTION.md` | 55 | Tracks the migration plan; `honest-format` landed while other genX spokes remain unstarted. | `honest-format` |
| `articles/integration-test-challenge.md` | 150 | Describes the public verification challenge opening at milestone M2 (bounties depend on grant funding). | the verification gate |
| `docs/notes/INSTRUMENT_CONE_SYNTHESIS.md` | 87 | Serves as a draft placeholder (noted on line 1) sketching the epistemic argument rather than a formal spec. | nothing |

### Principles and methodology

| Document | Lines | What it decides | Assumes |
|---|---|---|---|
| `specs/02-code-quality/honest-code-principles.md` | 63 | **Canonical.** Lists twenty daily coding practices for Honest Code. | nothing |
| `principles/poka-yoke.md` | 173 | Explains why we ship a rule only when it eliminates a named category of bug. | nothing |
| `methodology/contract-testing.md` | 152 | Shows how to map user journeys to functions and write meaningful contract tests. | the glossary |
| `methodology/root-cause-analysis.md` | 43 | Applies apophatic reasoning to debugging by attesting what evidence rules out. | the framework spec on apophasis |
| `methodology/declaration-review-cycle.md` | 277 | Defines the propose-review-remediate loop keeping a module's `.hd` declaration aligned with its code. | `honest-design` |

### Framework tier

| Document | Lines | What it decides | Assumes |
|---|---|---|---|
| `specs/GLOSSARY.md` | ~90 | **Canonical.** Defines every coined term used in the specs in plain English. | nothing |
| `specs/01-framework/honest-framework-spec.md` | 1,042 | **Canonical** for the vision, apophasis, verification model, build order, architecture overview, naming conventions, and HTML attribute prefix registry; also covers `honest-py`, `honest-js`, and `honest-rails`. | the glossary |
| `specs/01-framework/honest-formal-method.md` | 106 | **Canonical** for the formal $(V, A, R)$ specification, TCB, inference rules, and `FormalAttestation` bounds. | the glossary |
| `specs/finite-testability.md` | 94 | **Canonical.** Defines the finite-testability predicate shared by `honest-check` and Slop Audit, its verdicts, and governance boundaries. | nothing |
| `specs/honest-conformance-suite.md` | 796 | **Canonical** for the cross-language conformance laws by module, with property-based test skeletons. | `honest-type` §1–§11 |
| `specs/research-protocol.md` | 264 | Defines the empirical study design and the mapping to function points. | the conformance suite |
| `specs/01-framework/event-modules-spec.md` | 303 | Proposes `honest-publish`, `honest-queue`, `honest-itil`, and `honest-forecast` (outside the current build order). | `honest-observe` |
| `specs/01-framework/event-modules-possibilities.md` | 157 | Captures exploratory design notes behind `event-modules-spec.md`. | `event-modules-spec.md` |
| `specs/features/*.feature` | 12,904 | Provides executable Gherkin specs across 23 feature files run directly by the BDD engine. | the corresponding module spec |

### Code-quality tier

| Document | Lines | What it decides | Assumes |
|---|---|---|---|
| `honest-type-architecture.md` | 1,491 | **Canonical** for `classify()`, composed types, `Maybe`, the manifest, state machines (§9), chains, and fault semantics. | the glossary |
| `honest-design-architecture.md` | 385 | **Canonical** for `.hd` syntax, the four-column model, the IR, and the declaration validator. | `honest-type` §1–§7 |
| `honest-parse-architecture.md` | 51 | **Canonical** for the single tree-sitter parser boundary, path-based grammar dispatch, closed grammar set, and pure tree helpers. | `honest-design` |
| `honest-check-architecture.md` | 1,649 | **Canonical** for the rule catalog, invocation surfaces, suppression policy, and adoption levels (`Structural` through `Formal`). | `honest-type`, `honest-design` |
| `honest-test-architecture.md` | 1,096 | **Canonical** for exhaustive test generation, live honesty monitors, mutation adequacy, and 100% coverage checks. | `honest-check`, `honest-gherkin` |
| `honest-gherkin-architecture.md` | 391 | **Canonical** for the pure BDD execution engine `honest-test` runs on. | `honest-type` |
| `honest-errors-architecture.md` | 243 | **Canonical** for normalizing browser errors and server exceptions into one `ExceptionReport`, policy dispatch, and rate limiting. | `honest-type` |
| `honest-observe-architecture.md` | 1,755 | **Canonical** for the append-only event envelope, pure projections, OpenTelemetry export, browser instrumentation, and threshold feedback. | `honest-type`, `honest-errors` |
| `honest-rca-architecture.md` | 163 | **Canonical** for the causal IR, fixpoint traversal, and apophatic root-cause attestation. | `honest-observe`, `methodology/root-cause-analysis` |
| `honest-persist-architecture.md` | 1,048 | **Canonical** for schema-as-data, pure diff migrations, query data structures, pooling, and the forbidden-patterns list (§10). | `honest-type`, `honest-observe` |
| `honest-auth-architecture.md` | 370 | **Canonical** for the `AuthProvider` contract and boundary actor resolution (authorization stays in ordinary business logic). | `honest-type` |
| `honest-state-architecture.md` | 136 | **Canonical** for the six kinds of state and the single-mutator law (state-machine mechanics live in `honest-type` §9). | `honest-type`, `honest-DOM` |
| `honest-features-architecture.md` | 390 | **Canonical** for bounded feature-flag vocabularies, handler tables, and A/B middleware. | `honest-type`, `honest-check`, `honest-test`, `honest-observe` |
| `honest-estimate-architecture.md` | 201 | Estimates size, cost, and duration from the `.hd` IR (standalone tooling outside the build order). | `honest-design` |

### Application-production tier

| Document | Lines | What it decides | Assumes |
|---|---|---|---|
| `honest-page-architecture.md` | 459 | **Canonical** for the six required page surfaces, bootstrap sequence, token set, and route map. | `honest-type`, `honest-alerts` §1–§2 |
| `honest-DOM-architecture.md` | 361 | **Canonical** for DATAOS (`collect()`, `apply()`, `observe()`). | `honest-state` §1 |
| `honest-format-architecture.md` | 252 | **Canonical** for the `hf-*` attribute grammar, format vocabulary, and declared manifest checked by `HC-REF004`. | `honest-DOM` |
| `honest-components-architecture.md` | 481 | **Canonical** for atoms, molecules, organisms, and the CSS namespace contract. | `honest-page`, `honest-format` |
| `honest-alerts-architecture.md` | 748 | **Canonical** for actors, mailbox projections, routing tables, and `send_and_wait()`. | `honest-observe`, `honest-persist`, `honest-auth` |
| [`honest-dispatch-architecture.md`](03-application-production/honest-dispatch-architecture.md) | 322 | **Draft** contract for delivery packets, channel adapters, and typed delivery outcomes. | `honest-alerts` |
| `honest-boot-architecture.md` | 87 | **Canonical** for the client bootloader — the last and shortest spec in the build order. | `honest-DOM`, `honest-format`, `honest-components` |

### Articles and implementation notes

| Document | Lines | What it covers |
|---|---|---|
| `articles/honest-advantages.md` | 152 | Compares what Honest Framework enforces against mainstream frameworks. |
| `articles/honest-testing-article.md` | 218 | Explains how generated live tests replace hand-written test suites. |
| `articles/honest-type-magic-article.md` | 256 | Explains the unordered declarative attribute syntax. |
| `python/README.md` | ~110 | Summarizes the Python packages, their status, and the gate commands. |
| `python/GLOSSARY.md` | 109 | Defines Python-specific terms to read after `specs/GLOSSARY.md`. |
| `python/CONTRIBUTING.md` | ~100 | Explains contributor rules, package internals, and the pre-commit gates. |
| `python/honest-check/README.md` | 102 | Shows how to run `honest-check`. |
| `python/honest-check/COMPLIANCE-AUDIT.md` | 27 | Audits `honest-check` against its own rules. |
| `python/honest-check/PRINCIPLES-COVERAGE.md` | 40 | Maps each of the 20 principles to its enforcing rules. |
| `javascript/README.md` | ~55 | Documents the four built client-tier JS packages (`honest-dom`, `honest-boot`, `honest-format`, `honest-components`) and the JS seed roadmap. |
| `ruby/README.md` | ~45 | Outlines the Phase 2 Ruby bootstrapping roadmap (no Ruby packages built yet). |
| `python/tree-sitter-honest-hd/README.md`, `python/tree-sitter-honest-jinja/README.md` | 5, 5 | Provides minimal stubs for the custom tree-sitter grammars. |

## Known defects still open

We still track several documentation discrepancies below because they require either a maintainer decision or a fresh audit pass:

- **The conformance suite and research protocol disagree on law counts.** `specs/honest-conformance-suite.md` defines 45 laws across 7 modules (Core 21, Full +16, Complete +8), whereas `specs/research-protocol.md` counts 50 laws across 12 modules (Core 20, Full 42, Complete 50) and bases its appendix estimate on 50. A maintainer needs to decide which count is canonical.
- **`docs/notes/SPEC-CONFORMANCE-AUDIT.md` contradicts itself between its summary table and detail notes.** Its summary table marks `honest-persist` as `SPEC-COMPLETE` while the detail notes call it `SUBSET (SQLite/Turso substantial; Postgres non-functional)`. Its table marks `honest-DOM` complete for observable logic while the detail notes call it `SUBSET (~45% of Full)`. Its table lists `honest-features` at 10 of 10 functions while the detail heading says 9 of 9, and `honest-design` and `honest-rca` have table rows without detail notes. We need to re-audit those four packages to reconcile the file.
- **`docs/notes/SPEC-CONFORMANCE-AUDIT.md` reports stale rule and module counts.** Its `honest-check` row counts 36 rules against 60 currently enforced at `Declared` (70 cataloged in `specs/rules.json`), and its summary scores 15 modules against the broader workspace build order.
- **`PRINCIPLES-COVERAGE.md` lags on Principle 14, and we have not yet automated Principle 19.** `HC-P015` (and `HC-P019` for `dict.get` defaults) now enforces Principle 14 (*No Implicit Defaults*), though `PRINCIPLES-COVERAGE.md` still marks it unenforced. We still have no automated rule for Principle 19 (*Atomic Test-and-Set Over Check-Then-Act*).
- **`honest-page` and `honest-alerts` reference each other.** The build order puts `page → type` and `alerts → errors, observe, persist, state, auth` with no edge between them, yet `honest-page-architecture.md` §2–§4 requires three `honest-alerts` surfaces and SSE wiring while the framework spec mounts alerts into page. Read `honest-alerts` §1–§2 before `honest-page` §4 to avoid forward references.
- **Five modules still lack `.feature` files.** `specs/features/` covers most modules across 23 `.feature` files, while `honest-design`, `honest-DOM`, `honest-format`, `honest-components`, and `honest-boot` have none yet.
- **`principles/poka-yoke.md` points to `AGENTS.md`, which does not exist in this repository.**
- **`honest-estimate` sits outside the build order.** Its spec places it downstream of `honest-design` as authoring tooling, so we should either add it to the build order in `honest-framework-spec.md` or state explicitly that it stays outside it.
