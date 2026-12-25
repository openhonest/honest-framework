# Glossary — Honest Framework

We write the specifications in plain English wherever possible. We introduce a specialized term only when a paraphrase would blur an exact technical distinction, and we define every such term below.

This glossary covers two groups of terms: names we coin for Honest Framework concepts, and standard computing terms we keep because they are shorter and clearer than repeating a paraphrase across the specs.

---

## Framework terms

| Term | Plain meaning |
|---|---|
| **manifest** | A manifest holds a flat dictionary of named values (`{name: value}`) flowing through a request. Each function in the pipeline receives the manifest and returns an updated copy or a fault. |
| **recognizer** | A recognizer inspects a single raw input value and either assigns it to a named kind or reports no match. |
| **vocabulary** | A vocabulary lists the closed, named set of kinds your app declares through its recognizers, fixing every input shape your app accepts. |
| **link** | A link is one function in a request pipeline: it takes the manifest and returns an updated manifest or a fault. You mark a link as a boundary only when it touches the outside world. |
| **chain** | A chain runs an ordered list of links over the manifest and stops at the first fault. Because a chain exposes the same input/output shape as a link, you can nest chains cleanly. |
| **guard** | A guard is an ordinary early-return precondition a programmer writes inside a link before a write — standard business logic rather than special framework syntax. |
| **fault** | A fault carries a reported problem as plain data (`{code, message, who-is-at-fault, detail}`) instead of raising an exception. Only the outer boundary catches exceptions and converts them. |
| **rejection** | A rejection records an external input a boundary could not recognize or place. The boundary passes it as ordinary data in the manifest so your declared input policy can decide how to respond. |
| **`.hd`** | A `.hd` file declares a module's architecture as language-independent data — its types, functions, columns, chains, boundaries, side effects, and routes — so tools verify source code against it and render diagrams from it. |
| **column** | A column places a function into one of four structural zones: input boundary, orchestrators, pure functions, or output boundary. You assign the column by declaring the function's role. |
| **4-column diagram** | A 4-column diagram draws a module left to right across its four zones: input boundary → orchestrators → pure functions → output boundary. |
| **intermediate representation (IR)** | The `.hd` reader produces this plain-data structure from a `.hd` file. The validator, diagram renderer, and `honest-check` all read the IR instead of parsing `.hd` text directly. |
| **static renderer** | The static renderer draws a 4-column diagram from a `.hd` IR. It only renders an existing `.hd` file, while interactive visual editing lives in the commercial authoring tool. |
| **slot** | A slot names the manifest key under which `classify()` stores a recognized value. |
| **binding** | A binding maps each recognized kind to its target slot in the manifest. |
| **boundary** | A boundary forms the outer edge of a module and is the only place a function may touch the outside world (HTTP input, output, clock, or database). Every function inside the boundary stays pure. |
| **pure (function)** | A pure function always returns the same output for the same inputs and neither reads nor modifies anything outside its parameters. |
| **mutator** | A mutator is the single function allowed to update a given piece of state. You declare one mutator per state kind so you can trace and verify every update. |
| **role** | A role labels what a function does (`recognizer`, `helper`, `link`, `orchestrator`, or `boundary`). `honest-check` checks the function body against its role, and `honest-test` picks the live test strategy from it. |
| **supervisory function** | A supervisory function (an orchestrator or chain) wires modules together and passes data along rather than computing values itself. `honest-test` checks its joins instead of enumerating domain values. |
| **event log** | The event log appends every domain event in order and serves as the single source of truth from which pure folds derive projections. |
| **projection** | A projection computes a derived view (such as a dashboard, count, or timeline) from the event log via a pure fold function instead of storing a duplicate primary copy. |
| **aggregate** | An aggregate groups related events under one entity (such as one order or one account). `honest-observe` numbers events in each aggregate monotonically. |
| **orphan** | An orphan is a function with no declared role that no roled function calls. Because `honest-test` cannot reach it, `honest-check` flags it (`HC-R001`). |
| **poka-yoke** | Poka-yoke guides every framework rule: we ship a constraint only when it prevents a specific, named category of bug (for example, banning `dict.get(key, default)` so a typo cannot silently return a default value). |
| **Set** | A `Set` lists a finite, explicit set of allowed values for a kind so `honest-test` can execute every value exhaustively. We capitalize it to distinguish it from a general Python or mathematical set. |
| **state machine** | A state machine stores a plain-data lookup table mapping each `(state, event)` pair to the next state. `transition()` looks up the next state purely and returns an explicit `no_transition` fault for any unlisted pair. |
| **transition** | A transition is one row of a state machine pairing `(state, event)` with the next state. |
| **Verification First** | Verification First orders the build so you stand up the verification gate before the modules it governs, keeping unverified code out of the repository from day one. |
| **conformance** | Conformance means a package passes the standard's shared verification bar. Every language implementation must pass the same language-independent `suite.json` cases. |
| **Big State** | Big State refers to hidden mutable state, unowned globals, or duplicate copies of the same truth (such as caching DOM values in a JavaScript variable drifting out of sync with the page). Honest Framework rules out these patterns structurally and at runtime. |
| **DATAOS** | DATAOS ("DOM As The Authority On State") keeps UI state inside the rendered DOM instead of duplicating it in client-side JavaScript memory. |
| **atom / molecule / organism** | These three tiers organize UI components: an atom renders one primitive (a button or input), a molecule combines atoms into a labeled unit, and an organism forms a self-contained page section talking to the server. |
| **tenant** | A tenant represents one customer organization in a shared deployment, letting you scope data and routing per customer. |
| **subscriber** | In pub-sub messaging, a subscriber registers to receive every message matching a topic. |

## General computing terms kept for brevity

| Term | Plain meaning |
|---|---|
| **idempotent** | An idempotent operation leaves the same final state whether you run it once or multiple times. |
| **deterministic** | A deterministic function always returns the same output for the same inputs, with no randomness, clock reads, or hidden external state. |
| **fold** | A fold function takes the running accumulator and one event and returns the next accumulator; projections use folds to build views from an event log. |
| **monotonic** | A monotonic value moves in only one direction (for example, sequence numbers increasing without ever going down). |
| **heuristic** | A heuristic applies a best-effort rule of thumb catching common cases without guaranteeing complete coverage. |
| **bounded / unbounded** | Bounded domains restrict inputs to a known finite set so `honest-test` executes every case exhaustively. Unbounded domains are open-ended (such as arbitrary strings or integers), so `honest-test` probes them deterministically and marks them `BOUNDED_PROBED`. |
| **classify** | The specs use `classify` in two distinct places. First, `honest-type`'s `classify()` recognizes untrusted external input into declared kinds at a server boundary. Second, `honest-boot` parses already-declared `h*-` HTML attribute tokens (including unordered "Type Magic" tokens) and dispatches them against closed vocabularies exported as data — no `honest-type` engine runs on the client. |
| **closed** | A closed system keeps all allowed inputs knowable before the code runs: `honest-check` can inspect templates, server code, and declared attribute vocabularies ahead of time. Closed describes knowability rather than network isolation, so a closed app may still call external services at runtime as long as its declared vocabularies stay visible pre-commit. (Separately, the reference repo's *closed test gate* avoids unverified third-party logic so every gate branch comes from verified framework code.) |
| **enumerate** | You enumerate a finite domain by listing every allowed value one by one. |
| **exhaustive** | An exhaustive test suite executes every declared case in a finite domain rather than sampling a subset. |
| **adversarial neighbours** | Adversarial neighbours are near-miss inputs around a valid value — such as a one-character typo, a look-alike letter, or an embedded control character — that a recognizer must reject cleanly. |
| **atomic / all-or-nothing** | An atomic write either finishes completely or leaves stored state untouched, so concurrent readers never see half-applied changes. |
| **mutation adequacy** | Mutation adequacy measures test quality beyond line and branch coverage. `mutate.py` makes one small mechanical edit to module source at a time (loosening a comparison, shifting a constant by one, or deleting a line) and requires at least one test to fail on each edit. When every test stays green after an edit, you have found a logic gap coverage alone misses. |
| **caught (change)** | A caught change makes at least one test fail, proving the test suite detects that mistake (known in academic papers as a *killed* mutant). |
| **set-aside change** | A set-aside change cannot alter observable behavior; you list it by name with a documented justification so it stays separate from real gaps (known in academic papers as an *equivalent* mutant). |
| **uncaught change** | An uncaught change breaks zero tests and carries no equivalence justification, so `mutate.py` fails the gate immediately (known in academic papers as a *surviving* mutant). |

## Failure & Outcome Contrast Table *(Normative Vocabulary)*

> **Governing rule:** *"An unmatched input at a boundary or an unmatched key in a dispatch table reports what happened (what was expected and what arrived). A declared policy decides whether to halt."*

| Term | What it means | What happens next |
|---|---|---|
| **rejection** | A boundary could not classify external input. | The boundary forwards the rejected value as ordinary data to `rejection_policy`. |
| **NoMatch** | A lookup or dispatch table key matched no named row. | The mandatory final `no_match` row returns what the table expected (`accepted`) and what arrived (`arrived`); the caller's declared policy decides whether to continue or halt. |
| **Fault** | A declared policy decided to halt. | The chain short-circuits on the tagged `is_err` value and returns it cleanly to the boundary. |
| **exception** | The host runtime raised an error outside declared decision tables. | The designated boundary catches and translates it via `@catch_at_boundary`. |

## Formal-Tier Terms

| Term | Plain meaning |
|---|---|
| **Pure Kernel** | The Pure Kernel lists the small, versioned, per-language allowlist of deterministic, side-effect-free host operations a pure `fn` may call at the `Formal` tier, replacing an open-ended blacklist of forbidden I/O functions. |
| **Formal (adoption level)** | `Formal` is the strictest `honest-check` tier, above `Declared`. `honest-check` verifies every `.hd` proposition (role, closed-world purity, call graph, boundary effect kinds, faults/raises/emits, and structural types) with fail-closed semantics and zero soundness suppressions, while `honest-test` pairs it with live exhaustive execution and mutation adequacy. |
| **FormalAttestation** | The toolchain emits a `FormalAttestation` proof record when a module passes both `honest-check --adoption Formal` and `honest-test`. The record captures TCB digests, per-function domain classes (`FINITE_EXHAUSTIVE` vs. `BOUNDED_PROBED`), totality, mutation adequacy, and the explicit `Bound`. |
| **Trusted Computing Base (TCB)** | The TCB lists the small, versioned components a `FormalAttestation` trusts: the host runtime, `honest-parse`, `honest-check`, the Pure Kernel allowlist, the effect-primitive map, toolchain configuration, and any declared `foreign_effects`. |
