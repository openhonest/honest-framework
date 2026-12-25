# Honest Framework: Formal Method Specification

**Status:** Active (Normative — `Formal` Tier)  
**Author:** Adam Zachary Wasserman  
**Applies to:** Honest Framework (`honest-design`, `honest-check`, `honest-test`, `honest-parse`, `honest-type`, `honest-conformance-suite`)

---

## 1. Purpose and Claim

The Honest Framework is a **bounded-domain**[^1], **apophatic**[^2] **formal method**[^3] for ordinary imperative languages (Python, JavaScript/TypeScript, Ruby, Go, Rust, Java). It turns a module's `.hd`[^4] declaration into a **machine-checked behavioral type** and uses finite-domain exhaustive execution as a **deductive proof of totality and behavioural conformance**, without requiring a specialized proof language or symbolic-logic notation.

Following the framework's apophatic discipline, we define the formal system $(V, A, R)$, the Trusted Computing Base (TCB), the exact properties proved when the `Formal` gate passes, and the exact boundary of what remains unproved.

---

## 2. The Formal System $(V, A, R)$

### 2.1 Bounded Vocabulary ($V$)

The bounded vocabulary $V$ serves two coupled purposes—one **methodological** and one **formal**:

- **Methodological purpose:** It expresses domain intent directly at the contract level (module data boundaries, closed categories, pure functions, allowed external world sides, and declared faults) in a **human-readable and AI-writable** notation. Its small, closed keyword grammar avoids obscure proof-tactic syntax. Before any host code is written, `honest-design.validate` (`honest-design-architecture.md` §6) checks architectural and behavioral well-formedness: role permissions, one-way four-column topology, pure-function isolation, handle opacity, closed I/O surfaces and world-side kinds, pure-only `store` caches, non-swallowed fault bubbling, `awaited` propagation, and typed dispatch projections. Whenever a declaration breaks a rule, `honest-design.validate` returns a structured fault naming the broken rule and its repair, so AI coding assistants can draft and fix contracts in a deterministic loop while programmers and domain reviewers audit intent directly at the `.hd` boundary.
- **Formal purpose:** It makes mechanical verification **decidable**. By replacing imperative conditionals and unbounded control flow with **finite, closed control flow** (explicit `chain`s, closed-set dispatches, finite state transitions, and declared fault paths) while excluding open-ended `any` types and arbitrary predicates, $V$ guarantees that declaration well-formedness ($\vdash_{\text{hd}}$) terminates deterministically. It also ensures every `.hd` file acts as a machine-checkable behavioral type for static inhabitation ($\vdash_{\text{check}}$) and closed `Set` inputs yield finite domains for exhaustive proof ($\vdash_{\text{exhaust}}$).

Concretely, the formal checker draws every construct it reasons over from four closed, machine-readable sources:

- **Declaration syntax (`.hd`):** The human-readable, AI-writable contract grammar owned by `honest-parse` (`tree-sitter-honest-hd`) and folded into the canonical language-agnostic IR (`honest-design-architecture.md` §4). Comparable in surface complexity to Gherkin, it uses indentation-scoped plain keywords with typed signatures, closed `set`s, `chain`s, finite dispatches, and `side_effect` clauses to impose finite control flow without imperative conditionals or symbolic logic. Because it states *what* a module commits to rather than *how* it computes, the same `.hd` file serves as the human-auditable domain specification, a low-friction generation target for AI coding assistants, and the formal type term checked against host source code.
- **Closed architectural enumerations:**
  - **Roles (four ordered columns):** `{boundary_in, reader, orchestrator, fn, boundary_out}` partition every function in a module into four left-to-right columns: **Column 1** (`boundary_in`, `reader`: external input doors and world reads), **Column 2** (`orchestrator`: chain composition, dispatch, and single-mutator `store` coordination), **Column 3** (`fn`: pure, side-effect-free computation), and **Column 4** (`boundary_out`: terminal writes and emissions to the outside world).
  - Layers: `LAYERS = [foundation, correctness, data, domain, application, ui, tooling]`.
  - World-side kinds[^5]: `KIND_FAMILIES` (`honest-design-architecture.md` §6).
  - Type algebra: scalars (`str`, `int`, `float`, `bool`, `void`), closed `Set` vocabularies, closed records (`{field: type, ...}`), unions (`A | B`), generics (`list<T>`, `dict<K,V>`, `set<T>`, `Callable<...>`), absence (`NOTHING` / `Absent`), opaque `handle`, and explicitly bounded `foreign "<source>"`. (`any` is forbidden at the `Formal` tier.)
- **Closed host grammars:** The extension-to-grammar table owned by `honest-parse`.
- **Closed runtime data:** Versioned per-language **Pure Kernel** allowlists (`pure_kernel.<lang>.json`) and **Effect-Primitive Maps** (`effect_map.<lang>.json`).

### 2.2 Axioms and Trusted Computing Base ($A$)

The formal guarantees depend on a declared, version-hashed **Trusted Computing Base (TCB)**:

1. **Host execution semantics:** The target language runtime or compiler (Python, JS/TS, Ruby, Go, Rust, Java) faithfully executes its defined semantics.
2. **Parser fidelity:** `honest-parse` and its tree-sitter grammars produce an accurate CST/AST and reject unparseable source (`HC-SYN`).
3. **Pure Kernel axiom:** Every primitive listed in `pure_kernel.<lang>.json` is total on well-typed inputs (or raises only on documented domain violations checked elsewhere), deterministic, side-effect-free, and does not mutate its arguments.
4. **Effect-Map axiom:** Every host I/O or non-deterministic primitive used inside a boundary is accurately classified in `effect_map.<lang>.json` (or declared in a project's audited `foreign_effects` table).
5. **External-world axiom:** Behavior past an external boundary "door" (OS, database engine, network peer, browser) is governed by the external system; the framework proves what crosses the door and tests boundaries against real drivers rather than mocks, never assuming an idealized model of the outside world.
6. **Structural axioms (enforced by gate):** Honest Code shape rules (no classes outside approved data/exception bases, no hidden mutable state, no unbounded call targets, no implicit defaults, single-mutator law, closed input boundaries).

### 2.3 Rules of Inference ($R$)

The toolchain verifies a module $M$ with declaration $D_M$ (`.hd` IR), source tree $S_M$, and behavioral oracle $O_M$ (`suite.json`, `.feature` files, conformance laws) using four mechanical judgment families:

1. **Declaration well-formedness ($\vdash_{\text{hd}} D_M \;\text{ok}$):**  
   `honest-design.validate(D_M)` (`honest-design-architecture.md` §6) produces zero faults, checking both grammar and the full set of architectural and behavioral contract invariants before inspecting host code:
   - **Closure & naming:** `honest-design.validate` enforces unique names within each declaration kind; checks that every chain link, `route`, `entry`, `env`, and `store` resolves to a declared symbol; checks valid closed `LAYERS`, `KIND_FAMILIES` (with mandatory names or `:given` on non-ambient kinds), and non-empty unique `surfaces`; requires a domain `note` on every function; and rejects `any` types at `Formal` (`untyped_any`).
   - **Role & boundary discipline:** A pure `fn` declares no `side_effect` and never names an opaque `handle` in its signature; boundaries match the closed `inputs`/`outputs` surface with no undeclared, unused, or side-less boundaries; a `store` caches only a plain `fn` and only an `orchestrator` accesses it.
   - **One-way four-column topology (a formal requirement):** Data flows strictly left to right—entering at Column 1 (`boundary_in`/`reader`), orchestrated in Column 2 (`orchestrator`), computed in Column 3 (`fn`), and terminating at Column 4 (`boundary_out`). Three formal properties depend directly on this one-way shape:
     1. *Closed entry surface for finite testability:* Nothing inside the module calls a `boundary_in` door, a `reader` invokes nothing and heads no chain, and every door hands input to exactly one `orchestrator` (never accepting a parameter a local `reader` already supplies). Because callers can reach the module's interior *only* through its declared Column 1 surface, closing that surface closes all reachable interior states.
     2. *Single-pass acyclicity:* `boundary_out` acts as a terminus (enforced on `.hd` by `column_direction` and over code by `HC-R007`); it may call pure functions or other output boundaries, never an orchestrator, chain, or input boundary. `honest-check` enforces this terminus so no output write or event can loop back into the interior and break bounded single-pass execution between arrival and departure.
     3. *Isolation of the pure core:* Column 3 (`fn`) sits strictly downstream of orchestration and upstream of output and reaches neither a boundary nor a reader, stopping indirect I/O from leaking into pure functions (`column_direction`, `HC-P004` closed-world, `HC-R007`).
   - **Behavioral propagation (no unexpected conditions, non-halting `NoMatch`, deliberate faults, async & projections):**
     1. *Total decision paths, non-halting `NoMatch`, and deliberate `Fault` bubbling (`honest-type-architecture.md` §12–§13.7):* Within declared decision logic, the framework allows **no unexpected conditions** and enforces one governing invariant: **"An unmatched input at a boundary or an unmatched key in a dispatch table reports what happened (what was expected and what arrived). A declared policy decides whether to halt."** Every input boundary converts unknown input into an explicit **rejection** carried as ordinary data (`_rejections`), routing it to the declared boundary `rejection_policy` table rather than crashing. Every dispatch table ends with a catch-all row returning a **non-halting generic `NoMatch` value**—ordinary typed data stating what was expected (`accepted`) and what arrived (`arrived`)—so the chain keeps running. When a function returns a **`Fault`** (a plain record marked by the reserved `is_err` field in a bare `T | Fault` union), it executes a **deliberate, declared policy decision** to halt the current chain (short-circuiting on `is_fault`), rather than signaling an accidental runtime surprise or automatic table miss. Because a `Fault` represents an intentional halt, `honest-design.validate` forbids silently dropping it (`fault_swallowed`) until a `boundary_in` or `boundary_out` discharges it at the edge via a boundary output lookup table or a code declared in `raises`. An interior pure `fn` or `orchestrator` never raises exceptions and never swallows a `Fault`; at the designated edge (`@catch_at_boundary`), the boundary adapter catches and translates external runtime exceptions (OS, network, hardware).
        - *Formal-system significance (totality and disjoint-effect invariant):* The formal system $(V, A, R)$ relies on separating non-halting `NoMatch` from short-circuiting `Fault` for three invariants. First, requiring every dispatch table to end in a `NoMatch` catch-all eliminates partial-function lookup crashes inside Column 3 (`fn`), preserving the totality premise ($f(x) \Downarrow v_x$) required by finite case elimination (§2.3 item 3). Second, reserving `is_err` exclusively for `Fault` keeps the value sum space (`B`, `NoMatch`, `rejection`) disjoint from the short-circuiting halt space (`Fault`), making static fault-bubbling (`fault_swallowed`, `HC-R009`) exact and decidable. Third, because `NoMatch` does not halt the chain, `HC-R010` statically requires every downstream consumer of `B | NoMatch` to discharge `NoMatch` explicitly (via a dispatch table or a declared policy converting it to `Fault`), preventing an unmatched key from crashing execution or silently corrupting downstream logic.
     2. *Async (`awaited`) propagation:* Any `awaited` callee forces its caller to be `awaited` along every call edge out to the door (`unawaited_caller`), preventing asynchronous work from silently detaching from the pipeline.
     3. *Typed dispatch projections (`from <field>`):* Every dispatch entry's `from` clause must name a real field of its caller's input and match the handler's single parameter type (`unknown_projection`, `projection_mismatch`), ensuring each branch states the exact slice of data it depends on.

2. **Static contract inhabitation ($D_M \vdash_{\text{check}}^{\text{Formal}} S_M : D_M$):**  
   `honest-check --adoption Formal` exits with zero errors and zero sound-rule suppressions:
   - `honest-check` verifies structural decidability (`HC-SYN`, `HC-P001`–`HC-P021`, `HC-SM01`–`HC-SM05`, `HC-ST001`–`HC-ST002`).
   - **Closed call-target & dispatch-table AST resolution (`HC-P018`, `HC-R007`):** Because Honest Code replaces imperative conditionals with first-order functions stored in dispatch tables and passed through chains or combinators, `honest-check` never treats indirect calls as opaque. At every call site, it traverses the AST resolution tree across dispatch-table entries, nested tables, chain links, and function-typed bindings down to each concrete terminus to prove that the reachable target set is **finite, immutable, and closed**. If `honest-check` cannot decide a branch's terminus statically, it marks the branch `UNRESOLVED` and fails closed (`HC-P018`); it then checks every concrete terminus transitively against the role, purity, immutability, directionality, effect, fault, and type rules below.
   - `honest-check` proves closed-world purity and parameter immutability for every `fn` (`HC-P004` closed-world, `HC-P021`).
   - `honest-check` verifies exact bidirectional symbol, arity, call-graph, and 4-column directionality agreement (`HC-REF005`–`HC-REF012`, `HC-R001`–`HC-R007`, `HC-OR001`).
   - `honest-check` enforces boundary effect-kind containment (`HC-R008`).
   - `honest-check` enforces fault, `raises`, and `emits` fidelity (`HC-R009`).
   - `honest-check` verifies structural type and handle-opacity conformance (`HC-R010`).

3. **Finite-domain exhaustive proof ($D_M, S_M \vdash_{\text{exhaust}} f \models P$):**  
   For every pure function $f$ whose input domain $D$ is mechanically complete and finite (`Set` vocabularies, `Maybe`, closed state machines):
   $$\frac{\text{Pure}(f) \qquad \forall x \in D,\; f(x) \Downarrow v_x \;\wedge\; P(x, v_x) = \text{true}}{\vdash \forall x \in D,\; f(x) \Downarrow \;\wedge\; P(x, f(x))}$$
   By running $f$ over every $x \in D$, `honest-test` proves both **totality** (termination without exception on every $x \in D$) and **oracle agreement** with the independent oracle $P$ under the declared TCB assumptions. `honest-test` classifies open domains as `BOUNDED_PROBED` rather than proved exhaustive. When a catch-all `NoMatch` branch receives an open `arrived` value, opaque passthrough may support a separate **parametric proof obligation**, whereas a single representative value with a prose comment never establishes `FINITE_EXHAUSTIVE` over open `arrived`. If `arrived` influences downstream behavior, the author must supply an explicit partition justification or `honest-test` classifies the function as `BOUNDED_PROBED`.

4. **Oracle adequacy ($D_M, S_M \vdash_{\text{mut}} O_M \;\text{adequate}$):**  
   The suite achieves 100% line and branch coverage, every mechanical mutant from the declared finite mutation inventory is either `caught` by $O_M$ or demonstrated `set_aside` with recorded proof of observational equivalence, and zero mutants remain `undecided` (`honest-test-architecture.md` §9.6). `honest-test` executes source-code mutations to establish suite and oracle adequacy **relative to the declared mutant inventory and exercised inputs** rather than proving correctness against unstated intent. Runs with altered assertions or expectations (test/oracle mutation) act as wiring controls outside the production mutation tally.

---

## 3. Soundness Statement and Explicit Bounds

Once the module satisfies all four judgments, the toolchain emits a reproducible **`FormalAttestation`** (`honest-test-architecture.md` §8.5.1), certifying:

- **Statically proved (for all possible executions, all inputs, within the declared TCB):** role assignment, four-column call-graph topology, exact `invokes`/seam call graph, pure-function purity and input immutability, boundary effect-kind containment, fault/`raises`/`emits` shape fidelity, structural record/union/`Set` typing, handle opacity, state-machine validity, single-mutator state isolation, and cross-artifact reference resolution.
- **Exhaustively proved (for all inputs in finite domains):** totality and behavioural correctness against the independent oracle for every `FINITE_EXHAUSTIVE` function and state machine.
- **Explicitly bounded (disclosed on `FormalAttestation.bound`, never claimed proved):**
  - semantics of external systems past declared `external_sides`,
  - dynamic host runtime escape hatches outside static AST visibility (e.g., runtime monkeypatching, uninspected C extensions, dynamic attribute injection outside the Pure Kernel / Effect-Map TCB),
  - universal functional postconditions over `open_predicates` (arbitrary predicates on infinite domains, verified by boundary/Fibonacci/adversarial probing + laws + mutation adequacy rather than exhaustive enumeration),
  - any function carrying an explicit `oracle_exemption` (verified by property laws + coverage + mutation adequacy),
  - any `set_aside` equivalent mutant,
  - the versioned TCB (`parser_version`, `checker_version`, `pure_kernel_hash`, `effect_map_hash`, `toolchain_cfg_hash`, `foreign_effects`).

---

[^1]: **Bounded-domain:** Every input space, dispatch table, state space, and call target driving program behavior closes to a finite, explicitly declared set (a `Set` vocabulary or finite equivalence partition) wherever possible, making exhaustive mechanical checking decidable. When a field accepts open-ended input (such as an unbounded string or arbitrary numeric predicate), the toolchain records that boundary explicitly on the attestation.
[^2]: **Apophatic:** Correctness attested by refusal (*via negativa*). Instead of asserting an unfalsifiable positive claim ("this program is correct for all imaginable behaviors"), the framework makes named defect categories structurally unrepresentable, proves their absence mechanically, and states the exact bound of what was checked (see `honest-framework-spec.md`, *Apophasis: correctness attested by refusal*).
[^3]: **Formal method:** Programmers follow a repeatable, tool-enforced workflow grounded in a formal system $(V, A, R)$—a bounded vocabulary ($V$), explicit axioms ($A$), and mechanical rules of inference ($R$)—where a deterministic verifier confirms that source modules inhabit their specifications rather than relying on convention or sampling.
[^4]: **`.hd` (Honest Design):** The language-agnostic architecture declaration format defined by `honest-design` (`honest-design-architecture.md`), stating a module's types, functions, four-column roles, side effects, faults, chains, dispatches, boundaries, and routes as machine-readable data.
[^5]: **World-side kinds (`KIND_FAMILIES`):** The closed vocabulary of external resources outside a module that a boundary function may read from or write to—grouped by family: **OS** (`clock`, `random`, `signal`, `env`, `process`, `file`), **console** (`stdin`, `stdout`, `stderr`, `argv`, `exit`), **persistence** (`database`, `cache`, `index`, `file`), **network** (`HTTP`, `socket`, `DNS`, `mail`), **API** (`API:<service>`), **messages** (`messages:<queue>`), **browser** (`DOM`, `localStorage`, `sessionStorage`, `cookies`, `history`, `clipboard`), **device** (`camera`, `microphone`, `screen`, `location`, `serial`), and **identity** (`keychain`, `secrets`, `token`). Bare kinds such as `clock` are ambient; named kinds such as `database:orders` or `file:design/data` identify a specific shared resource (using `:given` when supplied at runtime).
