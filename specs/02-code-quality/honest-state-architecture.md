# honest-state: Architecture Specification

**Date:** June 2026 | **Status:** Active | **Author:** Adam Zachary Wasserman

---

`honest-state` defines the single-mutator law governing every kind of state in the framework, maps each kind to its single mutator and home module, and specifies the `honest-check` rules enforcing that law. Each home module specifies the mechanics of its own state kind without duplication here.

## 1. There Is No "The State"

We govern state management in the framework with two core rules:

1. **Partition state into distinct kinds:** Each kind needs its own store, ownership boundary, and lifecycle. The browser DOM stores individual user state, a shared store holds login and session records across horizontally scaled instances, and the database holds persisted domain records. When programmers lump these incompatible stores into one generic "state manager," they conflate unrelated ownership models.
2. **Bound mutation so we can verify every path:** When arbitrary code paths can mutate data from anywhere, the reachable state space grows beyond exhaustive verification. We enforce one invariant to keep that space bounded:

> **Every declared region of state has exactly one mutator** — one actor or code boundary allowed to modify it.

When you restrict each declared state region to a single mutator, you keep the transition surface small enough for exhaustive checking. This single law unifies boundary writes for stored records (`HC-ST001`), the DOM-as-single-store rule for user inputs (`HC-ST002`), checks on closure mutations (`HC-P016`), and module-global read restrictions (`HC-P004`).

### 1.1 The single-mutator law, precisely

We assign ownership to each **declared region of state** rather than to the whole physical store. A manifest (such as the DATAOS manifest) partitions one physical store into separate owned regions so multiple writers can operate without contention.

We permit a second writer on the same physical store **if and only if** it is:

- **honest**, meaning it declares every region it writes; and
- **disjoint**, meaning it never writes to a region owned by another writer.

Two honest, disjoint writers on one physical store never contend because they write to separate regions. Two writers sharing the *same* region always contend. Horizontal scaling across `N` instances preserves this law when you share the store behind one authoritative writer: **share the store, keep the writer singular.**

### 1.2 The taxonomy of state kinds

You must assign every mutable record to one row in this table, and each row names one mutator:

| Kind of state | Lives in | Single mutator |
|---|---|---|
| Individual user state | manifest-declared regions of the DOM | the user (any user-initiated action) |
| Server (SSE) state | non-declared regions of the DOM (alerts/notifications) | the server / alert source (`honest-alerts`) |
| Shared session / login | a shared store (scale-out) | the auth provider |
| Persisted domain state | the database | a declared `honest-persist` write boundary |
| Cache | at / preferably across an I/O boundary | refresh-from-source (only write) |
| Transient request state | the chain (the manifest), in-memory | a link's return value (functional threading) |
| Static config | process memory, frozen at startup | startup (then read-only) |
| Dynamic config (flags, A/B) | an external flag store | the flag service (app only reads) |
| Contended writes (db write / mutex / flag) | on the other side of a queue | the queue's single consumer |
| Conceptual record built across pure steps | held by the orchestrator in memory, persisted when it must survive a restart | the orchestrator (applies each pure step's return) |

Every row must pass one acceptance test: you must be able to name exactly one mutator. Whenever a candidate kind appears to need two mutators, you actually have either two distinct kinds of state or one mutable store plus a derived view. Using that test, we separated static config from dynamic config and classified non-declared DOM nodes as derived projections.

When multiple pure steps contribute to one conceptual record, **the orchestrator acts as its single mutator**. Because each pure function computes and returns without mutating arguments, the orchestrator becomes the sole place where that record updates as it invokes each step and applies each return (`honest-design-architecture.md`). Whenever the module must preserve that record across restarts, the orchestrator persists it in the module's home store instead of keeping it only in memory.

### 1.3 The DOM, fully decomposed

Only declared regions of the DOM hold mutable state. We partition the DOM into three roles:

- **Manifest-declared regions** hold **user state**, mutated solely by the user. A server round-trip (HTMX swap) and an in-browser JavaScript update are two mechanisms for that single user mutator.
- **Server/SSE-driven regions** hold **server state** (`honest-alerts`), mutated solely by the server or alert source. The server qualifies as a second DOM mutator because it declares what it writes and never touches a manifest slot.
- **All other DOM regions** act as **derived projections** of the two regions above, with no mutator of their own; the browser re-derives them rather than writing them directly.

Every DOM node is therefore either declared state with one mutator or a pure projection, leaving no unowned mutable corner.

---

## 2. Where Each Kind Lives

`honest-state` maps each kind of state to its home module, where the mechanics live. Two homes are **canonical and normative across every language and framework**:

- **User / on-screen state → DATAOS, in `honest-DOM`:** The browser DOM is the store, the user is the single mutator, and the DATAOS manifest names the owned subset. `honest-DOM-architecture.md` specifies the manifest and the `collect`/`apply`/`observe` primitives.
- **Domain transitions → an `honest-type` state machine:** Domain records moving through named lifecycle states (such as an order moving `pending → paid → shipped`) use a `state_machine` in `honest-type`, whose single mutator is the pure `transition(state, event)` function (`honest-type-architecture.md` §9). The database holds the persisted snapshot, updated through an `honest-persist` write boundary.
- **Server (SSE) state → `honest-alerts`:** The alert source acts as the single mutator and writes only to non-declared DOM regions (§1.3).
- **Shared session / login → a shared store:** All instances read the shared store while the auth provider serves as its single authoritative writer (`honest-auth-architecture.md`).
- **Persisted domain records, cache, transient request data, config, and contended writes:** Each kind lives in the home module named in §1.2 and updates only through its declared mutator.

`honest-state` defines no runtime primitives of its own. Use `honest-DOM` for `collect`/`apply`/`observe` and `honest-type` for `state_machine`/`transition`.

---

## 3. honest-check Integration — enforcing one mutator

`honest-check` enforces the single-mutator law through four rules, each blocking a distinct way an unauthorized second mutator can appear:

| Rule | What it stops |
|---|---|
| `HC-P004` (global-read clause) | module-level mutable globals read inside a non-boundary function |
| `HC-P016` | closures mutating captured variables via `nonlocal` |
| `HC-ST001` (boundary-write) | writes to persisted storage outside an I/O-boundary function (`honest-persist` itself is the boundary layer) |
| `HC-ST002` (DOM-as-single-store) | shadow copies of user state cached outside the manifest-declared DOM |

Because state machines use `honest-type` vocabularies, `honest-check` also applies the `HC-SM` rules to every `state_machine`:

| Rule | Description |
|---|---|
| `HC-SM01` | State referenced in the transition table is absent from the states vocabulary |
| `HC-SM02` | Event referenced in the transition table is absent from the events vocabulary |
| `HC-SM03` | State is unreachable (neither initial nor targeted by any transition) |
| `HC-SM04` | Non-terminal state has no outgoing transitions (dead state) |
| `HC-SM05` | Initial state is absent from the states vocabulary |

`honest-check` reuses its existing set-intersection and reachability routines (`honest-check-architecture.md`) to evaluate these `HC-SM` rules with no new engine machinery.

**`honest-check` verifies the DOM-as-single-store rule directly from source files and templates before execution.** Programmers declare user state explicitly in templates through the DATAOS manifest and its selectors, and template code generation is deterministic. `honest-check` parses templates alongside Python and JavaScript through `honest-parse`, reads the declared keys from the manifest, and flags any shadow copy stored elsewhere.

### 3.1 HC-ST001 detection, precisely

`HC-ST001` triggers whenever a non-boundary function invokes a persisted-state writer. It reuses `HC-P004`'s boundary classification and checks two sets:

- **Persisted-state writers:** `honest-check` collects every function in `honest-persist` declared with `side_effect writes "database"`. Whenever a file's imports resolve a call to one of those functions—through a module namespace, direct import, or local alias—`honest-check` classifies it as a persisted-state write. Unbound names and calls outside that set never trigger `HC-ST001`, and newly declared writers join the set automatically.
- **Boundary functions:** Following `HC-P004`, `honest-check` treats any function decorated with `@boundary` or `@link(boundary=True)` as a boundary. On the error path, `honest-check` also inspects the module's `.hd` file and clears findings inside any function marked `boundary_in`, `boundary_out`, or `reader`. Writes inside boundaries pass; writes inside interior functions fail `HC-ST001`. Module-scope writes outside any function do not fire, matching `HC-P004`.

`honest-persist` needs no special exemption. Its database writes live inside its own declared output boundaries, and local calls inside `honest-persist` never arrive via an import from `honest_persist`, so `HC-ST001` flags nothing there.

### 3.2 HC-ST002 detection, precisely

`HC-ST002` detects shadow copies of user state by targeting the pattern that creates them in Honest Framework code: caching the return value of `collect`. Whenever code calls `honest-dom`'s `collect(manifest)`, it reads fresh user state from the DOM. If you save that return value in a lasting binding, later reads see stale data that drifts from the page.

- **Firing pattern:** `HC-ST002` flags any JavaScript file binding `collect` output to a module-level variable (for example, `const state = collect(manifest)` or `export let rows = collect(manifest)`), because module bindings outlive the call and form a second store. `honest-check` resolves `collect` through the file's `honest-dom` import (`import { collect } from "honest-dom"` or an alias like `import { collect as read } from "honest-dom"`), ignoring unrelated functions named `collect`. Expressions wrapping the call at module top level—such as `collect(m)`, `collect(m).filter(keep)`, or `wrap(collect(m))`—all fire.
- **Permitted patterns:** Functions calling `collect` locally, handing the result directly to `send` or `apply`, and discarding it keep no shadow copy and pass cleanly. Unresolved module-level `collect` calls also pass, and `honest-check` runs `HC-ST002` only on JavaScript files because `collect` is a client-side primitive.
- **Activation status:** Until `honest-dom` ships and client code imports `collect`, `HC-ST002` emits no findings on existing framework code (just as `HC-REF004` stays quiet without an `honest-format` manifest). We test `HC-ST002` against planted violations today, and it activates automatically once application code imports `collect` from `honest-dom`. Framework adapters handle checking whether code copies `collect` output into host UI state (such as React `useState`), because core `honest-check` does not model third-party UI frameworks.

---

## 4. honest-test Integration

Because states and events are `honest-type` vocabularies, `honest-test` generates exhaustive tests automatically for every `honest-type` state machine. The test suite exercises every declared transition, verifies that every undeclared `(state, event)` pair returns a `no_transition` fault, tests adversarial neighbors of state and event names for `invalid_state` and `invalid_event` faults, and confirms terminal-state enforcement for every terminal state. Programmers supply only the machine definition, while `honest-check` enforces the cross-kind single-mutator law (§3).

---

## 5. Conformance

`honest-state` achieves conformance through the single-mutator law and its enforcement: every declared state kind names one mutator, and the `honest-check` rules in §3 block every unauthorized second mutator. Each home module conforms its own mechanics—DATAOS in `honest-DOM`, state machines in `honest-type`, and server alerts in `honest-alerts`.

The module's verification gate runs `python/honest-state/conformance/suite.json` as language-agnostic test data (inputs and expected outputs), so implementations in any language prove conformance against the same file. The suite verifies that each taxonomy row names one mutator, flags any non-disjoint or undeclared second mutator on a declared region, and confirms that every §3 `honest-check` rule fires on planted violations while passing valid code.
