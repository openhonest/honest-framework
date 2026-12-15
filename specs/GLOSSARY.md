# Glossary — the Honest Framework standard

The specifications prefer plain language. A technical term appears in them only where a plain phrase would lose needed precision, and **every such term is defined here, in plain words.** If a term is not in this list, it should not be in the specs; if it is in the specs, it must be here. This is the standard's register of earned vocabulary, maintained as the specs change.

Two kinds of term earn a place: words the framework coins for its own concepts (which a plain phrase cannot replace without losing the concept), and the few general computing terms that are genuinely shorter and clearer than their plain paraphrase. Everything else is written out in plain language in the text itself.

---

## Words the framework coins

| Term | Plain meaning |
|---|---|
| **manifest** | The flat bag of named values that flows through a request — `{name: value}`. The typed input every step receives and passes on. |
| **recognizer** | A rule that looks at one input value and says which named kind it is, or says it matches nothing. |
| **vocabulary** | The named set of kinds an application declares — its list of recognizers. The application's set of allowed shapes. |
| **link** | One step in handling a request: a function that takes the manifest and returns it changed, or returns a fault. Marked as a boundary step when it is allowed to touch the outside world. |
| **chain** | An ordered list of steps the manifest flows through, stopping at the first fault. A chain is itself a step, so chains nest. |
| **guard** | An ordinary early-return precondition a developer writes in a link before a write — plain code, the same as any other business rule. |
| **fault** | A reported problem, carried as plain data `{code, message, who-is-at-fault, detail}` — never thrown as an exception except at the outer edge. |
| **rejection** | An input that could not be recognized or placed, carried as data in the manifest — not an error that stops the program. |
| **`.hd`** | A module's architecture written down as data: its types, its functions and the column each belongs to, its chains, its boundaries, and its routes — in a form a machine can check and draw, independent of the language the module is written in. |
| **column** | Which of the four parts of a module a function belongs to: the input boundary, the orchestrators, the pure functions, or the output boundary. A function's role fixes its column. |
| **4-column diagram** | The framework's standard picture of a module, drawn left to right: input boundary, orchestrators, pure functions, output boundary. |
| **intermediate representation (IR)** | The plain-data form the `.hd` reader produces from an `.hd` file — the single value the validator, the diagram renderer, and honest-check all read, so none of them touches the grammar directly. |
| **static renderer** | The function that draws the 4-column diagram from the IR. It draws a given `.hd`; it does not let anyone draw *into* `.hd` (that is the commercial authoring surface). |
| **slot** | The name a recognized value is stored under in the manifest. |
| **binding** | The table that says which recognized kind goes into which slot. |
| **boundary** | The edge of the program, and the only place a step may touch the outside world (read input, write output, read the clock, use the database). Everything inside is pure. |
| **pure (function/step)** | Same input always gives the same output; it reads and writes nothing outside what it is handed. |
| **mutator** | The one piece of code allowed to change a given piece of state. The rule: every declared piece of state has exactly one. |
| **role** | The kind a function is declared as — recognizer, helper, link, orchestrator, or boundary. honest-check assigns it; honest-test picks a testing strategy from it. |
| **supervisory function** | A function that wires pieces together and passes data along (an orchestrator, or a chain) rather than computing anything itself — tested by checking its joins, not by listing its inputs. |
| **event log** | The append-only record of everything that happened — the single source of truth that projections are built from. |
| **projection** | A derived view computed from the event log by a pure function (a dashboard, a count, a timeline). Recomputed from events, never stored as primary data. |
| **aggregate** | The single thing a stream of events is grouped under (one order, one account); events for the same aggregate are numbered in order. |
| **orphan** | A function with no declared role that nothing with a role can reach — so the test generator cannot reach it either (flagged HC-R001). |
| **poka-yoke** | The guiding rule: every framework decision must make some named kind of bug impossible to even write, or it does not earn its place. |
| **Set** | A finite, written-out list of allowed values for a kind — so every value can be listed and tested in full. (Capitalized to mark the framework concept, distinct from a general set.) |
| **state machine** | A lookup table that says, for each current condition and each event, what the next condition is. Plain data; looking up the next condition is a pure step. |
| **transition** | One row of a state machine: a (condition, event) pair and the condition it leads to. |
| **Verification First** | The build order rule: the checker is built and turned on before the code it governs, so no code that fails the framework's own gate ever enters the repository. |
| **conformance** | Meeting the standard. A conformance suite is the shared set of input/output cases an implementation must pass to count as correct. |
| **Big State** (the thing the framework refuses) | Hidden state, undifferentiated state, and more than one source of truth — the failure modes the framework will not let you express. |
| **DATAOS** | "DOM As The Authority On State" — the page itself holds the user's state; there is no separate copy of it in client-side code. |
| **atom / molecule / organism** | The three component tiers: an atom is the smallest piece (a button, an input); a molecule composes atoms into one unit (a labelled field); an organism is a self-contained page section that talks to the server. |
| **tenant** | One customer organization in a shared deployment; data and addressing can be scoped to a tenant. |
| **subscriber** | In pub-sub messaging, something that registers to receive every message matching a topic. |

## General computing terms kept for brevity

| Term | Plain meaning |
|---|---|
| **idempotent** | Doing it a second time changes nothing more than doing it once. |
| **deterministic** | Always gives the same result for the same inputs — no randomness, no dependence on the time or outside state. |
| **fold** | The pure function at the heart of a projection: it takes the running result and one event and returns the new running result (also the name of that field). |
| **monotonic** | Only ever increases, never goes back down. |
| **heuristic** | Best-effort, a rule of thumb — catches the common cases but is not guaranteed to catch every one. |
| **bounded / unbounded** | Bounded = limited to a known, finite set of values, so every value can be listed and tested; unbounded (open-ended) = not. |
| **classify** | Two distinct jobs that unfortunately share the word. (1) *honest-type's classify* — recognizing an untrusted, open input into one of its declared kinds, at the server request boundary; this is the type system doing real recognition. (2) *the client's "classify"* — the bootloader parsing a declared `h*-` attribute's tokens (including the unordered "Type Magic" form) and dispatching each to its module, by matching against the closed vocabularies honest-type declares (used as data). The second is parse-and-dispatch of already-declared values, not recognition of untrusted input, and needs no honest-type engine on the client. When a spec says the bootloader "classifies," it means sense (2). |
| **closed** | Knowable and checkable in full before the code runs: every possible value can be listed and verified ahead of time, because its source is inspectable — the templates and serve code that generate the HTML, and, for `h*-` attributes, the CDN the checker is free to read. Closed is about knowability, not isolation: a closed system may still load its parts or reach the network at runtime; what makes it closed is that nothing about its inputs is hidden from a pre-commit check. (Distinct from the *closed test gate*: the reference implementation pulls in no unverified third-party code, so every branch in the gate is provable from the framework's own code.) |
| **enumerate** | List out every case, one by one (used when a set of values is finite, so the full list is possible). |
| **exhaustive** | Covering every case, not a sample. |
| **adversarial neighbours** | The near-miss inputs around a valid value (one character changed, a look-alike letter, an added control character) that a correct recognizer must reject. |
| **atomic / all-or-nothing** | A step that either happens completely or not at all; no other transaction ever sees it half-done. |
| **mutation adequacy** | A measure of a test suite, beyond coverage: change the source in small mechanical ways, one at a time from a fixed list (a comparison loosened, a number shifted by one, a line deleted), and require some test to fail on each change. A change no test catches is a line no test would notice was wrong — a gap coverage cannot show, because the unchanged line still ran. Measured only against a suite that already passes on the unchanged source. |
| **caught (change)** | A change to the source that makes at least one test fail — proof that some test would notice that mistake in the real code. (The mutation-testing literature calls this a *killed* mutant.) |
| **set-aside change** | A change that cannot alter any result, so no test could fail on it — listed by name with the reason it is harmless, kept distinct from a change nothing caught. Allowed only when the harmlessness is demonstrated, not merely asserted. (The literature calls this an *equivalent* mutant.) |
| **uncaught change** | A change that no test fails on and that was not set aside: a place where a mistake could slip through unnoticed. The gate stops on any. (The literature calls this a *surviving* mutant.) |

## Failure & Outcome Contrast Table *(Normative Vocabulary)*

> **Governing rule:** *"An unmatched input at a boundary or an unmatched key in a dispatch table reports what happened (what was expected and what arrived). A declared policy decides whether to halt."*

| Term | What it means | What happens next |
|---|---|---|
| **rejection** | A boundary could not classify external input. | Ordinary data goes to the declared input policy (`rejection_policy`). |
| **NoMatch** | A dispatch key matched no named row. | The final catch-all row returns `accepted` and `arrived`; the value travels as ordinary data and leaves the chain running. |
| **Fault** | A declared policy decided to halt. | The tagged `is_err` value short-circuits the chain and travels to the boundary. |
| **exception** | The host or runtime raised outside the declared decision logic. | The designated boundary translates it into the declared failure outcome (`@catch_at_boundary`). |

## Formal-Tier Terms

| Term | Plain meaning |
|---|---|
| **Pure Kernel** | The small, versioned, per-language allowlist of deterministic, side-effect-free host operations a pure `fn` is permitted to call at the `Formal` level — replacing an open-ended blacklist of forbidden I/O calls with a closed allowlist. |
| **Formal (adoption level)** | The strictest `honest-check` level, above `Declared`: every `.hd` proposition (role, closed-world purity, call graph, boundary effect kinds, faults/raises/emits, structural types) is proved statically with fail-closed semantics and zero soundness suppressions. |
| **FormalAttestation** | The reproducible, machine-generated proof record emitted when a module passes both `honest-check --adoption Formal` and `honest-test`, recording TCB digests, per-function domain class (`FINITE_EXHAUSTIVE` vs. `BOUNDED_PROBED`), totality, mutation adequacy, and the explicit `Bound`. |
| **Trusted Computing Base (TCB)** | The small, versioned set of components whose correctness the formal attestation rests on (host runtime, `honest-parse`, `honest-check`, Pure Kernel allowlist, effect-primitive map, toolchain configuration, and any declared `foreign_effects`). |
