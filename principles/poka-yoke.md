# Poka-Yoke as the Velocity Principle

Use this guide to evaluate proposed framework changes; formal rules live in the specs. Contributors, spec reviewers, and AI agents working in this repository can start here when deciding whether a new feature justifies its complexity.

---

## The thesis

Honest Code speeds up delivery by removing whole classes of bugs from the programming model. Whenever a framework makes a bug class **structurally unreachable**, programmers never spend time guarding against, debugging, or patching it. Traditional productivity baselines come from stacks where programmers must still defend against every one of those failures, whereas Honest Code rules them out up front.

Poka-yoke turns the framework's apophatic method into everyday design (see the framework spec, "Apophasis: correctness attested by refusal"). Honest Framework combines structural contract checks with live execution—exhaustive path execution on closed domains, 100% branch coverage, live mutation adequacy, and runtime monitors—so the suite proves entire failure modes cannot happen. Before you add a feature, ask which bug class you want to make structurally impossible.

Because programmers stop paying the tax on those eliminated defect classes, steady-state throughput in Honest Code should exceed industry baselines roughly in proportion to the bug classes we close. Teams can test and measure that claim directly against published baselines.

---

## The three-multiplier stack

Programmers using Honest Code currently sustain 250+ FP/month (measured from GitHub commit history). Three factors stack together to produce that pace:

1. **AI-pair pacing (the visible factor):** AI agents with the full specification in context write working code much faster than solo programmers working unaided. Industry benchmarks for AI-assisted programming focus almost entirely on this layer.
2. **Architecture fluency and clear constraints (the human factor):** Programmers who know the architecture well give AI models exact constraints and get working code on the first draft instead of iterating through multiple rewrites. Standard productivity tools rarely measure this skill, though commit graphs reveal it through low rework and high first-pass approval rates.
3. **Framework guardrails / poka-yoke (the structural factor):** Honest Code refuses to represent entire defect classes, so those bugs never enter the repository. Capers Jones's baselines never captured this layer because his teams worked in Java, J2EE, and Spring, where none of these guardrails exist.

Disciplined programmers can use the first two factors in any language. Honest Code uniquely gives you the third, and we can expand it with every design decision we make.

---

## Empirical anchor: the paradigm-comparison experiment

We are testing this three-multiplier thesis empirically in **Paper B (Paradigm AI Compatibility)**, preregistered under the DBSYG four-paper research program (OSF DOI 10.17605/OSF.IO/DBSYG). The study measures how code shape affects AI accuracy across programming paradigms.

We structured the benchmark as follows:

- We wrote 25 programming problems (`public/tests/01-tax-calculation` through `25-config-resolver`, plus `sanity-check`), each with Gherkin scenarios and pytest suites.
- We implemented 5 paradigm variants for every problem:
  - **P1** uses pure functions, TypedDicts, and dispatch-table polymorphism (Honest Code).
  - **P2** uses frozen dataclasses (immutable, object-oriented).
  - **P3** uses classes without inheritance (encapsulation).
  - **P4** uses classical inheritance (OO hierarchies).
  - **P5** uses mixins and abstract base classes (maximum class complexity).
- We ran 3 AI models on every variant: Claude, Gemini, and GPT-4.
- We tracked first-attempt convergence rate, final pass rate, attempts to convergence, and failing test count per scenario.

Here is representative early data from Task 01 (tax calculation):

| Paradigm | Claude | Gemini | GPT-4 | Converged first-try |
|---|---|---|---|---|
| P1 pure functions | 1.00 | 0.91 | 0.67 | 1/3 |
| P2 frozen dataclasses | 0.97 | 0.00 | 0.82 | 0/3 |
| P3 classes no inheritance | 0.97 | 0.00 | 0.52 | 0/3 |
| P4 inheritance | 1.00 | 0.00 | 0.76 | 0/3 |
| P5 mixins + ABC | 0.97 | 0.85 | 0.03 | 0/3 |

On Task 01, Gemini drops to 0% on P2, P3, and P4, and GPT-4 drops to 3% on P5. Claude performs well across most tiers, yet converges on the first try only under P1 and P4.

For delivery speed, these early numbers show how strongly AI accuracy depends on code shape. AI models produce correct Honest Code far more reliably than they produce correct class-heavy code. Productivity numbers measured for AI pair programming on Java or Spring therefore give only a lower bound on what the same models achieve in Honest Code.

When we finish Experiment B across all 25 tasks, 5 paradigms, and 3 models, we will have reproducible data showing how paradigm choice shapes AI output quality—data pre-AI productivity studies could never gather.

Whenever Honest Framework removes a bug class, AI models can no longer accidentally emit that bug. Experiment B quantifies the cumulative payoff on generated code, and every guardrail we add gives the benchmark a new constraint to measure.

---

## The Capers Jones baseline caveat

Capers Jones's productivity benchmarks (10–20 FP/month for an average team, ~50 FP/month for an elite team) come mostly from Java, J2EE, and Spring projects. Programmers on those stacks routinely battle nine defect sources:

- Class hierarchies with inheritance introduce MRO ambiguity, fragile base classes, and diamond inheritance.
- Mutable-state encapsulation introduces hidden state, initialization-order bugs, and stale `self` references.
- ORM identity maps introduce stale entities, surprise cascade deletes, and transaction boundary leaks.
- Runtime dependency injection introduces circular injection, scope mismatches, and lifecycle ordering errors.
- Low-level synchronization primitives introduce deadlocks, livelocks, priority inversion, and race conditions.
- J2EE entity beans, Spring beans, and component scans introduce ambiguous autowiring and missing `@Component` annotations.
- `ApplicationContext` and servlet containers introduce container-lifecycle leaks and accidental static captures.
- `ExceptionMapper` and AOP cross-cutting advice introduce swallowed exceptions and misordered advice.
- Manual thread management introduces unchecked concurrent modification and `ThreadLocal` leaks.

Honest Code eliminates every one of these failure classes by removing the mechanisms behind them. Programmers writing Honest Code spend zero effort defending against these defects, whereas teams in the Capers Jones sample spent large portions of their schedule managing them.

When an Honest Code programmer hits 250 FP/month against a 15–50 FP/month Capers Jones elite benchmark, the stack itself explains the difference rather than superhuman speed.

---

## Poka-yoke as a first-class design metric

Before we accept any proposed feature, `honest-check` rule, or new tool, we ask one primary question:

> **Which category of bug does this make structurally impossible?**

If a proposal only adds convenience without closing a bug class, we rank it below work that removes a real class of defects.

Three practical guidelines follow when you review proposals:

- When you propose a new `HC` rule, name the defect class it removes. We rank purely stylistic lint rules lower unless they also block a real failure mode.
- When you propose a new tool or subsystem, name the defect class it eliminates. We prioritize tools that both speed up work and close a bug class over tools that only speed up routine tasks.
- When an AI agent proposes a feature, the agent must state the eliminated bug class explicitly because we load this guide into its workspace context.

---

## Current inventory — guardrails already embedded

Each row pairs an architectural guardrail with the bug class it removes.

| Guardrail / rule | Bug category eliminated |
|---|---|
| **No classes** (HC-P003) | Hidden state, inheritance diamonds, MRO ambiguity, ORM identity-map bugs |
| **Dict-lookup polymorphism** (HC-P001) | `if`/`elif`/`else` ordering bugs, silent fall-through, missing-case runtime errors |
| **Pure functions / I/O at boundary** (HC008, HC-P004) | Side-effect-at-a-distance, hidden clock/random reads, impure-helper contamination |
| **Flat composition over inheritance** | `super()` ambiguity, method override conflicts, deep-stack debugging |
| **DATAOS (DOM as authority on state)** | Client–server state-sync bugs, Redux/store drift, shadow-copy staleness |
| **SQL over application caches** | Cache invalidation bugs, read-your-own-writes violations |
| **Typed faults at the boundary** (HC-P002) | Exception swallowing, control-flow-via-raise, unchecked exception propagation |
| **Bounded vocabularies → exhaustive testing** | Unknown-input bugs, missed edge cases, sampled-testing blind spots |
| **Chain contracts** (HC001, HC002) | Interface mismatches between components, silently dropped fields |
| **Guarded mutations** (HC-P015 + honest-persist §7.5) | TOCTOU races, lost updates, stale-read-based writes |
| **State invariants + K-step sequences** (honest-test §5.4, §5.6) | Illegal state transitions, multi-step aggregate bugs, orphaned records |
| **Adversarial neighbour testing** (honest-test §3.6) | Near-miss injection, Unicode confusable attacks, control-character bypasses |
| **Actor-identity-in-guard** (honest-auth) | Session-revocation TOCTOU, stale-actor privilege escalation |
| **Orchestrator non-compose** (HC-OR001) | Dispatcher-of-dispatchers nesting, invisible wire-up, lost I/O accounting |
| **Function role declaration** (HC-R001) | Orphan code, coverage gaps, hidden entry points |
| **Non-determinism monitor watch list** (HC008 published list) | Clock, random, env-var, or I/O leaks inside pure functions |
| **Recognizer-reuse detection** (HC-P014) | Field-swap attacks, generic-type collisions across slots |
| **Serializable isolation in honest-persist** (§11 conformance) | Write skew, phantom reads, concurrent-write loss, inconsistent snapshots |

Honest Framework enforces these guardrails up front so programmers never have to hunt for individual occurrences during review or debugging.

---

## Open frontiers

The current specs identify eight additional guardrails we have not yet built. Each one closes another defect class:

1. **Cross-module vocabulary bindings:** `honest-check` enforces `HC-P014` for recognizer reuse inside a single module, yet aliases shared across modules can still drift. When we add a `use module.vocabulary` syntax and verify it in `honest-check`, we eliminate *vocabulary skew* between modules sharing a set.
2. **Per-chain I/O budgets:** Chains can quietly accumulate extra database or network calls over time. When programmers declare `io_budget: { reads: N, writes: M, emits: K }` and `honest-check` enforces the ceiling, we stop *hidden fanout* before a chain silently grows to 10× its original I/O budget.
3. **Manifest-field provenance:** Link `N+2` in a pipeline can accidentally overwrite a manifest key written by link `N` and read by link `N+3`. When programmers declare per-key readers and writers and `honest-check` verifies them, we block accidental overwrites and make intentional updates explicit.
4. **Progress-closure for state machines:** `HC-SM04` already catches dead states, yet a reachable non-terminal state with no path to any terminal state creates a *livelock trap*. When we add `HC-SM07`, `honest-check` will reject machines with livelock traps so workflows cannot stall forever.
5. **Non-trivial mutation guards:** Programmers can write `transaction([guarded_mutation(target=..., guard=True, update=...)])`, which passes syntax checks while offering zero concurrency protection. Once we enable `HC-P018`, `honest-check` will reject trivially unconditional guards like literal `True` or bare `EXISTS(target)`.
6. **DSL-level classify checks:** `honest-design`'s visual editor (already scoped) can validate connector types while you draw a pipeline. Once we build it, the editor will catch mismatched types before anyone writes runtime code.
7. **Chain idempotency declarations:** Chains with boundary links can declare whether callers may retry them safely. `honest-check` can then require retry wrappers to target only chains marked idempotent, stopping double-charges and other unsafe retries.
8. **Cross-artifact reference checks:** Rendered templates, HTML, and configs routinely point to identifiers defined in other files—an `hx-get` pointing to a mounted route, a `class` expecting a stylesheet rule, a `{% include %}` naming a template, or an attribute keyed into client config. Shape tests check only whether the output contains the string, so two passing tests can still describe a control and a target that never connect. When `honest-check` resolves every emitted reference against its definition through the `HC-REF` rules (using the parser that already reads templates, styles, and routes), it catches dead references at the gate. The framework spec states this under its Verification Model ("Every reference resolves, or the gate stops"), and when we generate agreeing artifacts from one source declaration, those files can never disagree.

---

## Rule for framework decisions going forward

Before you approve a new feature, spec clause, lint rule, tool, or agent-authored PR, walk through four checks:

- **Name the category:** State which exact class of bug you are eliminating structurally.
- **Verify unreachability:** Confirm whether you make the bug impossible to express or only detect instances later through tests, runtime checks, or review.
- **Rank by categories eliminated:** When you choose between two proposals, prioritize the proposal that closes a bug class over one that only speeds up routine tasks.
- **Require a clear payoff:** If a proposal cannot name a bug class it removes, assign it low priority or reframe it until it justifies its added complexity.

---

## Why this document exists at root

We keep this guide at the repository root because contributors and agents rely on it across three workflows:

- `AGENTS.md` loads it so every agent entering the workspace applies the poka-yoke standard.
- Spec reviewers use it to check whether feature proposals name the bug class they close.
- Team leads cite it in velocity estimates to explain why Capers Jones baselines do not match Honest Code's stack.

Update this guide whenever we close a new bug class or turn an open frontier into shipped code.
