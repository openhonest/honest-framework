# The Honest Framework

## Specification Document

**Version:** 0.1 (Draft) **Date:** March 10, 2026 **Author:** Adam Zachary Wasserman

---

## Definition

The Honest Framework is an architectural standard for **correct-by-construction** code: it eliminates named categories of defect at their source, making them structurally impossible to express rather than detecting them after the fact. It replaces every defect-prone construct—classes carrying mutable state, inheritance, value-dispatch branching, hidden state, and unbounded I/O in business logic—with pure-function dispatch tables over closed, declared vocabularies, confining I/O to the boundary. We test each rule against one criterion: *which category of defect does it make impossible?*

The framework enforces this discipline mechanically by combining structural contract checks with live execution. The contract gate (`honest-check`) rejects any code able to represent an eliminated defect class, while `honest-test` executes the full bounded input space rather than sampling it. Because the standard stays language-agnostic, ordinary imperative languages—Python, TypeScript, Java, C#, and Ruby—gain these guarantees without a new language or extensive reskilling; programmers adopt the framework mainly by dropping a small set of defect-prone habits.

---

## Origin: One Observation

The Honest Framework began with a single observation: the browser already has a state store, called the DOM. Everything built on top of that observation belongs to the Honest Framework, while anything duplicating it fights the browser. Once I started looking for duplicate state, I saw it everywhere.

We call this founding principle DATAOS: DOM As The Authority On State. Rather than treating the DOM as the rendered output of a separate state manager, DATAOS treats the DOM itself as the user's state. With no parallel data model to keep in sync, the DOM directly holds the user's state.

Every popular frontend framework violates DATAOS. React builds a virtual DOM and a client state store, then synchronizes both with the real DOM—forcing three copies to agree. Redux adds a fourth layer while mixing separate concerns together. The React ecosystem spends immense effort solving a synchronization problem that DATAOS avoids by refusing to create a second copy. HTMX avoids it too: the server renders state directly into the DOM and HTMX transports the delta, keeping one copy at all times.

People who claim "HTMX can't handle sophisticated UI/UX" make a category error. When React programmers ask "where is the state store?", we point at the page: *you're looking at it*. The DOM holds the state, and the Honest Framework provides the architecture making that sufficient for any application.

---

## Vision

Mainstream web frameworks all build on **Big State**, which takes three forms:

- **Hidden state** makes behavior depend on `self`, lifecycle hooks, framework internals, or anything invisible at the call site—as in Spring beans, Django middleware, React component state, and Rails `before_action`.
- **Undifferentiated state** collapses transient UI state, server session state, domain state, and configuration into one mutable blob—as in Redux stores, Rails instance variables, and Angular services.
- **Multiple sources of truth** let the database say one thing, the cache another, and the client store a third—as in J2EE entity beans, client-side React state synced against a server, and ORMs with dirty-tracking identity maps.

J2EE and Spring turned hidden state into an enterprise standard. Rails made multiple sources of truth a convention, and Django inherited both. React elevated undifferentiated state into a core feature. None of them treated Big State as the underlying defect; they built on top of it.

To eliminate Big State, we created Honest Code, the second pillar of the Honest Framework.

**Mainstream frameworks commit these three defects by design; DATAOS and Honest Code eliminate all three.**

Every layer—HTTP boundary, type system, persistence, and UI—follows one discipline: pure functions accept and return plain data, and programmers keep mutable state only where they explicitly declare, own, and expose it. Hidden state, undifferentiated state, and duplicate truth disappear structurally.

For a worked example on the hardest case—the connection pool, normally a textbook source of hidden, shared, mutable state—see `honest-persist` §8.1.1. Programmers reuse the same structure everywhere: keep a pure decision in the middle, thread state through as a plain value, and isolate I/O behind one injected seam on the edge. Even a connection pool becomes readable, race-free, and testable against a real database without mocks.

---

## Apophasis: correctness attested by refusal

One method underlies the entire architecture: **apophasis**, or definition by negation (*via negativa*). The framework never asserts the positive claim "this program is correct," because no tool can prove all possible behaviors of a non-trivial system. Instead, it asserts a negative claim: "this program *cannot contain* defect category X." The toolchain can decide the absence of a named structural category from the code and bounded executions, and where it is decidable it is complete.

Because no tool can demonstrate universal correctness directly, the framework makes whole categories of incorrectness unrepresentable and attests their absence. Every module applies that move:

- **DATAOS** removes the parallel state model, eliminating synchronization bugs because no second copy exists to disagree.
- **Honest Code** removes Big State—hidden state, undifferentiated state, and duplicate truth—making those categories unrepresentable rather than merely discouraged.
- **`honest-check`** is complete on structural shape rules and *defaults to rejecting*, so no class statement can evade a rule forbidding classes. It attests what cannot slip through rather than guessing what might be safe.
- **The closed input boundary** refuses any unknowable input channel, and `honest-type` rejects catch-all recognizers so programmers cannot declare unbounded inputs.
- **Template-declared user state** specifies which elements hold user state, and the code generator emits deterministic output from those templates, so `honest-check` verifies user-state rules statically before execution.
- **Cross-artifact reference resolution** halts the gate on any unresolved reference, eliminating dangling links between templates, routes, styles, and declarations.
- **Mutation adequacy** blocks any code change that no test catches; any self-checking test surfaces immediately as an uncaught mutant.
- **Poka-yoke** applies apophasis to design, defining each capability by the defect category it makes structurally impossible (`principles/poka-yoke.md`).
- **`honest-rca`** applies apophasis to debugging: instead of asserting an unfalsifiable positive claim ("X is the root cause"), it attests that under a stated evidence set and method, no upstream cause was found (`methodology/root-cause-analysis.md`).

Every apophatic guarantee states its exact bound. `honest-check` is complete on limited input and best-effort (with explicit markings) on purity watch-lists. The parser closes the input boundary relative to the source files it reads, and `honest-rca` is complete relative to its declared evidence set and method. Positive claims hide their bounds and evade audit, whereas apophatic tools state their bounds explicitly: refuse the defect category, attest its absence, and publish the limit.

---

## The Third Pillar: Architecture-First IDE

The Honest Framework provides the foundation for **an IDE whose organizing unit is the architecture rather than the file**.

Mainstream IDEs treat files as the primary unit: the file tree serves as the navigator, tabs correspond to files, and "go to definition" jumps across files. Programmers scatter tests into one file, templates into another, and config into a third, leaving their mental model—"this module handles X, composed of these parts, bound to these routes"—nowhere in the tooling. They maintain that model in their heads and project it onto a flat filesystem on every edit.

The `.hd` file changes what the IDE can represent. Because `.hd` encodes the architecture in machine-readable form, the IDE treats it as ground truth and elevates a module into the first-class unit of editing. Every module bundles its functions, types, chains, dispatches, routes, templates, tests, and dependency diagram into synchronized views of one concept. When you focus on a module, the IDE opens all of its surfaces—prose, code, HTML, and diagram—in a linked workspace. When you click a chain in the diagram, the IDE scrolls every pane to the matching fragment across files. Generated tests and stubs disappear from the file tree because the build regenerates them on save, making the diagram the primary navigator and relegating the file tree to an internal detail.

History already showed the value of non-file IDE units: Smalltalk shipped a class browser because the class was the unit, and Lisp machines edited live images because the runtime was the unit. The Honest Framework makes the **architectural module** the unit and exposes it through an IDE experience file-centric tooling cannot match.

**One polymorphic core and pluggable per-language adapters** power the IDE through a single architectural engine shared across every language target. That core owns everything determined by `.hd`: parsing, the intermediate representation, `honest-check` rules, poka-yoke enforcement, diagram rendering, the dependency graph, the workspace view, module-as-unit navigation, Claude-skill orchestration, and MCP exposure.

Each target language—Python, JavaScript, Ruby, PHP, Elixir, Go—connects through a narrow adapter with four jobs: introspect a source tree into an IR of what the code declares, emit idiomatic stub code for an IR fragment at a target location, resolve a symbol to a file and line, and report side effects from boundary functions. Each adapter needs only a few hundred lines of language-specific AST and emission logic, staying ignorant of diagrams, `.hd` parsing, Claude skills, and LSP wire protocol.

We split core and adapters following the Neonto principle: production code stays idiomatic to each target language while every language shares one architectural model and tooling surface. Python and Ruby programmers opening their repositories get the same diagram, diagnostics, workspace panes, scaffolding commands, and Claude skills, differing only in the code their language adapter emits. The `.hd` file stays byte-identical across targets, `honest-check` flags the same architectural violations regardless of language, and the conformance laws (`honest-conformance-suite.md`) verify semantic equivalence across adapters.

**Our incremental delivery path** ships the polymorphic core plus a Python adapter over the Language Server Protocol (LSP) first. Thin extensions for VS Code and JetBrains add a live diagram preview, synchronized module workspace, scaffolding commands, and a Claude-driven intent panel on top of the LSP. Other editors—Neovim, Emacs, Zed, Sublime—get diagnostics, completions, go-to-definition, and quick-fixes through their standard LSP clients. Additional language adapters (JavaScript, Ruby, and others) bolt into the same core and reuse the same IDE surfaces on day one, giving every supported language and editor full access through one engine.

**We write the polymorphic core in Rust** and ship a statically linked, single-file binary per platform (`honest-lsp-macos-arm64`, `honest-lsp-linux-x64`, `honest-lsp-windows-x64.exe`). Teams can vendor binaries under `.honest/bin/` for reproducible, zero-install setups or let the editor extension download the pinned version on first run. Users need no Python, Node, or JVM runtime on their machine regardless of project language: a Ruby team never needs Python installed, and a Go team never needs Node.

Three practical constraints favor Rust. First, because `honest-framework` targets multiple languages, the tooling must not impose an external runtime tax on adopters; a static binary satisfies every team. Second, Rust's structs-plus-pure-functions style aligns directly with Honest Code's "no classes, match dispatch, data flowing through transformations" discipline, so the tooling's own source exemplifies the rules it enforces. Third, Rust already provides mature libraries for language tooling (`tower-lsp` for LSP, `chumsky` or `lalrpop` for grammars, `serde` for JSON-RPC, `notify` for filesystem watching, and `salsa` for incremental recomputation).

Authors may write per-language adapters in Rust alongside the core or in the target language via a stable FFI contract. The LSP core stays agnostic to how an adapter is written and speaks only the adapter contract.

**Our performance budget** keeps interaction immediate while the long-lived LSP hides startup latency (single-digit milliseconds warm, 20–50ms cold). The LSP targets under 20ms per keystroke diagnostic tick, under 200ms for an initial 20-module workspace scan, single-digit milliseconds for go-to-definition, hover, and completion against cached IR, and sub-millisecond LSP handling for MCP tool calls from Claude skills (leaving model latency as the sole bottleneck). The core achieves those targets on modern hardware through incremental salsa-style memoization instead of full re-parsing on every edit.

### Two Audiences, Two Views, One Engine

The IDE serves two distinct audiences as separate first-class experiences rather than as expert and novice modes of one UI.

**Framework-author view** serves contributors who build or extend the framework itself—adding a rule in `honest-check`, refactoring `honest-persist`, or creating a new module like `honest-queue`. Contributors see the full architecture: every `honest-*` module rendered in 4-column detail, plus every function, chain, dispatch, and cross-module dependency. The workspace diagram maps the framework's internal structure, and `honest-check` fires framework-internal audit rules (`HC-R001` role reachability, `HC002` intra-module chain type matching, and `HC-F*` cross-module surface rules). `honest-design` currently ships this view for core contributors.

**Application-programmer view** serves programmers building an application *on* the framework—for example, adding a `locations` module to a SaaS product or standing up an order-tracking system. Application programmers never see framework internals. Their workspace displays *their* modules (`locations`, `orders`, `customers`) as first-class citizens connected by their own dependencies. Framework capabilities they consume (persistence, alerts, forms, auth, components) appear as opaque *capability pills* labeled by function rather than 4-column internal diagrams. Calls into framework code appear inline where invoked, just as a Python programmer treats `json.dumps` as an ordinary function call rather than a graph node. Only application-facing `honest-check` rules fire—no classes, dispatch tables instead of `if`/`elif`, declared forms, and required tenant filters—while `.hd` files import capabilities ambiently and the LSP resolves them automatically.

**Both views share one engine, one grammar, and identical files:** the `.hd` grammar, parser, LSP, validator, and diagram renderer stay unified. They differ only in the presentation lens applied over identical IR and the rule-selection policy choosing which `honest-check` rules fire. When a repository's `pyproject.toml` lists `honest-framework` as a *dependency*, the IDE opens in application-programmer view; when the repository *is* `honest-framework`, the IDE opens in framework-author view, with an explicit config override when needed. One engine provides both lenses with zero tooling duplication.

**Game engines offer the closest precedent for this split:** Unity, Unreal, and Godot give engine programmers and game programmers completely different experiences inside one product. Application frameworks share that structure: a small group of authors maintains the capability layer while hundreds of thousands of application programmers build on top of it. Mainstream frameworks such as Django, Rails, and Spring never separated these two audiences, exposing internal machinery to every user and fueling the longstanding complaint of "too much framework, not enough app." The Honest Framework makes that audience split an explicit architectural commitment.

### The Skill Registry

Claude skills form the intent-driven layer on top of the LSP: multi-file operations invoked in natural language and dispatched through MCP to deterministic tooling. Each skill encodes a *codified architectural judgment* about a recurring framework choice—such as persistence backend selection, tenant isolation strategy, state-transition validity, or form handling—and translates a one-sentence intent into the matching `.hd` declarations, code, templates, and tests. Skills read authoritative workspace state through the LSP/MCP bridge and write files that the LSP immediately re-validates. Because `honest-check` verifies every output, any misclassified skill action produces a deterministic error rather than silent drift.

Below is the authoritative registry of framework skills. We specify each skill across four layers: classification axes, defaults per classification, clarifying questions when uncertain, and `honest-check` guardrails, ordered roughly by dependency with foundational skills first.

0. **Customize from capabilities** is the foundational meta-skill, invoked implicitly by every other skill in application-programmer view. It composes an application module from framework capabilities (persistence, alerts, forms, auth, components) without exposing framework internals. It declares capability dependencies in `.hd` as named surface references (e.g., `uses persistence.table(Location)`), resolves them to framework calls at emission time, and enforces that application code never reaches past the capability surface into framework internals.
1. **DATAOS classification** routes every new stateful datum in a module to exactly one of the six DATAOS owners (DOM-resident, session, `user_prefs`, tenant storage, configuration, or derived) without requiring the programmer to name the owner manually. The skill classifies across scope (request/session/user/tenant/global), lifecycle (ephemeral/persistent/configured/derived), writer (user/system/external), and coherence (source-of-truth/cache/view). `honest-check` enforces the guardrails: no `localStorage`/`sessionStorage`/`IndexedDB` in client JS, no Redux/Zustand/Recoil/Jotai/MobX/Context imports, no two writers to one state, explicit source-of-truth recognizers for derived state, and declared `hb-*`/`ha-*` attributes rather than hand-rolled `data-*` attributes for DOM-resident state.
2. **Persistence** defaults to Turso for low-write/high-read workloads and Postgres via queue for high-write workloads (using a queue placeholder until `honest-queue` is finalized). `honest-persist` excludes Redis as a persistence store and ships no Redis backend; teams may use Redis solely for ephemeral operational state shared across horizontally scaled instances (such as sessions), where losing the store logs a user out rather than losing records and every write is a single atomic command. The skill classifies on the durable properties in `honest-persist` §3.2.1 rather than vendor release specifics.
3. **Multi-tenancy** propagates tenant identity without polluting function signatures, applies a decision tree across row-level, schema-per-tenant, and database-per-tenant isolation, and relies on `honest-check` to reject any query missing a tenant filter.
4. **State machines** identifies recognizer sets modeling state machines, declares valid transitions via the `.hd` `transitions` primitive, enforces transition validity in `honest-check`, and emits events automatically on transition.
5. **Forms (genX pattern)** declares validation rules as `hf-*` attributes on inputs so the boundary parses each submission into a manifest, returns rejections as data, and renders invalid states through a pure function—with no form classes, validator methods, or ModelForms.
6. **Components** enforces the atoms/molecules/organisms boundary, promotion rules, CSS token flow, and the `hb-*`/`ha-*` attribute vocabulary per component.
7. **Tables** models column declarations as a vocabulary covering sort, filter, selection, row actions, column visibility, export, and pagination-aware selection, keeping all table state in the DOM (DATAOS) rather than in a client store.
8. **Value formatting (honest-format)** declares an element's format in one attribute (`hf-format="currency"`, `hf-format="date"`) paired with sibling option attributes (`hf-decimals`, `hf-currency`, `hf-date-format`), rendered at scan time by pure formatter tables. `honest-check` (`HC-REF004`) resolves every authored format against the closed vocabulary declared as data in `specs/03-application-production/honest-format-architecture.md`.
9. **a11y (genX pattern)** expands ARIA attributes from `hb-*` role declarations, attaches keyboard bindings automatically, and surfaces missing labels or contrast violations through `honest-check`.
10. **i18n (genX pattern)** marks translated strings with `hf-t` attributes, extracts resource bundles, diagnoses hardcoded strings, and maintains per-locale recognizer sets so every translation key stays bounded.
11. **Search and filtering** declares filter fields as a recognizer vocabulary, keeps filter state in the DOM, generates SQL from the filter manifest, and applies standard debounce defaults.
12. **Pagination** chooses between offset and cursor pagination, applies per-endpoint defaults, and generates HATEOAS-style navigation links.
13. **System notifications** handles server-originated SSE events raised off the request/response path (such as DB save failures, upstream unavailability, queue backpressure, or scheduled-job failures). Unlike in-chain faults (returned data) or pre-request validation errors (form rejections), the server may route a system notification to a user when a human choice is needed (e.g., "upstream X is down: proceed with cached data from 2 hours ago, retry, or cancel?"). In those cases the server attaches the choice set, `honest-alerts` returns the user's choice, and the server resumes the waiting task accordingly.
14. **User notifications** routes product-level in-app toasts, email digests, and push alerts through the planned `honest-notify` module, keeping them separate from system notifications.
15. **Progress indicators** streams progress via `honest-alerts` SSE for tasks expected to exceed ~400ms and binds updates automatically through `hb-progress` without manual wiring by the programmer.
16. **Network I/O / external API integration** configures authentication patterns, retry and backoff defaults, rate-limit handling via `honest-features`, fault sets enumerated from OpenAPI specs, caching policies, and timeout defaults.
17. **Authentication and authorization** handles session management, OAuth flows, role checks, boundary auth requirements (`boundary_in`), unauthorized fault declarations, bearer token storage, and rotation policies.
18. **Observability** decides when chain links emit events versus remaining silent, along with metric granularity, log levels, and trace context propagation.
19. **Error handling and alerting** routes faults to email, logs, retries, or silent drops based on severity classification and rate-limit defaults wired into `honest-errors`.
20. **Feature flags** introduces new capabilities behind flags, enforces graduation criteria, and tracks flag expiry through `honest-features`.
21. **Scheduled jobs / cron** declares jobs via a `schedule` primitive in `.hd`, manages execution placement, observes runs through `honest-observe`, routes failures through `honest-alerts`, and handles overlapping runs.
22. **File uploads** manages multipart parsing, content-type recognition, virus-scan boundaries, storage backend selection (local, S3, or Turso blob), and sync versus async processing.
23. **Webhook reception** enforces signature verification, idempotency via an event-id recognizer, replay protection, and sender-retry tolerance.
24. **Import / export / bulk ops** validates CSV and Excel imports as recognizer vocabularies, queues bulk writes, streams progress via `honest-alerts`, and enforces multi-tenancy throughout.
25. **Email delivery** separates transactional from marketing mail, dispatches by locale, handles unsubscribes and bounces, and records `sent` and `delivered` as distinct `honest-observe` events.
26. **PDF and report generation** sets server-side rendering patterns, template structure, and cache-versus-regenerate policies.
27. **Search indexing** models Turso FTS versus external search behind a boundary using a decision tree parallel to persistence.
28. **Caching (distinct from persistence)** governs memoization validity, invalidation rules, integration with `honest-features`, and cache-stampede prevention.
29. **Configuration** assigns each setting to `pyproject.toml`, environment variables, `honest-features` flags, or `honest-persist` config rows, and sets promotion rules between them.
30. **Migrations** coordinates schema diffs, data migrations, rollout phases, and compatibility windows.
31. **Testing** expands example blocks into exhaustive assertions, generates fixtures, seeds property tests, and enforces adequacy rules per chain.
32. **Refactors** automates structural refactors including splitting orchestrators, extracting pure functions, collapsing duplicate chains, normalizing dispatch tables, and extracting modules.
33. **Audit / compliance** implements GDPR export, right-to-delete workflows, audit trails, and boundary logging policies.
34. **Deployment** guides when to introduce a new service versus staying monolithic and specifies what may cross a process boundary.

Four of these skills (5, 8, 9, and 10—forms, value formatting, a11y, and i18n) share the **genX declarative-DOM-attribute pattern**: programmers declare behavior on HTML attributes (`hf-*`, `hb-*`, `ha-*`), a small client runtime expands them, `honest-check` verifies them structurally, and `honest-test` exercises them exhaustively from bounded vocabularies. The client follows DATAOS throughout: the DOM holds state, attributes declare behavior, the runtime stays thin, and no separate client store exists.

Each skill ships as a folder containing a `SKILL.md` (natural-language trigger description for Claude) alongside the helper tooling it invokes through the LSP/MCP bridge. We distribute skills via a first-party plugin marketplace or per-project under `.claude/skills/`. With well-authored `SKILL.md` descriptions, skills operate transparently: programmers state their intent, Claude matches the skill, the skill runs, and the resulting diff appears for review. Programmers diagnose any misfire directly by inspecting `SKILL.md`.

**Our long-term trajectory leads to a standalone IDE** once synchronized multi-pane layouts, architectural navigation, and architecture-aware refactoring outgrow general-purpose editors. While a standalone IDE remains a post-MVP goal rather than an immediate deliverable, our thin-edge rollout validates the concept first: if the LSP-plus-plugin workflow already gives programmers the best way to work with `honest-framework` code, a standalone IDE makes sense; otherwise, a standalone shell would not rescue it.

**These IDE goals commit the framework to four constraints:** `.hd` must remain the authoritative architectural model—parseable, round-trippable to and from code, and stable enough for tooling to depend on; `honest-check`, the introspector, the generator, and the diagram renderer must share one engine so they never drift out of sync; Claude skills must operate as a first-class layer for intent-driven multi-file edits through an official plugin marketplace; and authors introducing any new architectural primitive into `honest-framework` must specify its IDE presentation up front—how it renders on the diagram, how the LSP surfaces it, how scaffolding creates it, and how a programmer navigates to and from it.

**We draw the open-versus-commercial line between reading and visual authoring:** the `.hd` format and every tool that *reads* it stay FOSS, whereas the tool that *authors it visually* is commercial. Concretely, the `.hd` grammar and semantics, the reference reader (parser → intermediate representation → validator), and the static renderer (intermediate representation → 4-column diagram) remain open under the framework's standard license tiers. The interactive design surface—where an architect draws the diagram and the tool emits `.hd` while enforcing boundary invariants at composition time—is our commercial product, protected by trademark, patent on the composition-interaction model, and a certification program. An open format and reader let external tools and AI agents consume `.hd`, increasing the value of the commercial visual producer.

Ultimately, every framework layer, Honest Code principle, and module capability contributes directly to the IDE's feature set.

---

## Origin

The Honest Framework began as a series of articles and papers describing a language-agnostic approach to web application design grounded in explicit, predictable language constructs. Those articles became the book *Honest Code*, centered on a simple discipline: **code should do what it says and say what it does.**

When I wrote the book, I realized most of the framework already existed. Across several independent repositories—a type system, a persistence layer, a component model, a client-side attribute library, a contract gate, and a test harness—the same principles kept reappearing even though I had built each repo in isolation.

The Honest Framework unifies those repositories around HTMX, a server-rendered DOM-as-state model, and the Honest Code principles from the book.

| Repository | What it was |
|---|---|
| declaro-persistum | Declarative persistence layer |
| declaro-observe | Server-sent event observation |
| genX | DOM attribute-driven JS behavior |
| domx | Declarative DOM manipulation |
| stateless | Client-side state elimination |
| Type Magic articles | Pure function table type system concept |

---

## The Patterns and the Implementations

The Honest Framework defines a set of language-agnostic patterns rather than a single monolithic codebase. Each module spec defines a core mechanism: classifying tokens, composing functions, binding types to HTTP, and structuring components without shared state. Every supported language gets its own complete, idiomatic library implementing every pattern. A Python programmer installs `honest-py` and gets the full stack; a Ruby programmer installs `honest-rails` and gets the full stack. Production code carries no shared cross-language runtime or hidden hub dependency—it ships as plain, idiomatic target-language code.

The **tooling** intentionally takes the opposite structure. One polymorphic engine—handling parsing, validation, intermediate representation, diagram rendering, LSP, MCP exposure, and skill orchestration—serves every language target through a narrow per-language adapter for AST introspection and idiomatic code emission. One tooling codebase supports N idiomatic runtimes. We adopt this split from the Neonto principle: every target language shares one architectural workflow while emitting idiomatic production code (see *The Third Pillar* above).

The spec defines what each language port must satisfy, and each port fulfills it idiomatically.

### The Patterns

| Pattern | What the programmer gets |
|---|---|
| **Honest Code** | The structural prerequisite for the rest of the framework. Two core practices enable everything downstream: **Dict-Lookup Polymorphism** replaces `if`/`elif`/`else` dispatch chains with lookup tables (`HANDLERS = {"email": send_email, "sms": send_sms}`), so you add a case by adding a row rather than altering control flow; **Typed Dicts Over Classes** replaces stateful classes with plain dicts (`User = TypedDict("User", {"email": str, "name": str})`), keeping data free of attached behavior. A codebase must follow both practices before `honest-type`, `honest-check`, and `honest-test` can operate on it. Honest Code is also structurally typed by default: every datum is a plain dict with declared keys, every dispatch table covers a finite set of known keys, and every function accepts and returns declared shapes, giving `honest-type` a complete structural type system already present in the code. |
| **honest-ui** | The declarative presentation layer. The server renders a raw value into an HTML element as text, and an `h*-` attribute supplies the presentation instruction inline: `<span hf="currency USD 2">1299.99</span>` tells the formatting module to render `$1,299.99` with no indirection, replacing dozens of lines of JavaScript with a single attribute. |
| **honest-type** | Turns Dict-Lookup Polymorphism and Typed Dicts into an explicit type system. A `Set` used for dispatch acts as a type declaration, and grouping them forms a vocabulary. By collecting existing tables into a vocabulary, adding a binding table naming each slot, and calling `classify()`, programmers map raw tokens directly to a named dict. Because most types in an Honest Code codebase are finite, enumerable `Set`s, the permutation space closes at definition time and `honest-test` generates every combination automatically. Predicates (`s.isdigit()`, UUID format checks) handle open-ended edge cases via boundary testing. The same tables drive both `honest-check` (pre-commit contract checking with zero inline annotations) and `honest-test` (exhaustive test execution with zero hand-written correctness tests). |
| **honest-check** | Pre-commit contract and structural checking without type annotations. Running like a compiler before code enters the repository, `honest-check` parses the AST, reads `honest-type` declaration tables, and verifies type compatibility across all possible input combinations—eliminating the need for mypy, Pyright, or inline type annotations. It also enforces Honest Code structural rules, reporting errors for severe violations and warnings for lesser ones. |
| **honest-test** | Automated exhaustive correctness testing. Just as Swagger generates docs and clients from an API definition, `honest-test` reads vocabulary declarations, generates every input combination, executes thousands of cases in milliseconds, and reports results. Programmers can still add BDD scenarios for behavioral requirements, while exhaustive correctness over declared vocabularies is covered automatically. |
| **honest-persist** | Declarative schema-first persistence. Programmers declare the schema as data, and the framework computes migrations automatically by diffing the declared schema against live database state—eliminating hand-written migration files, linear revision chains, and ORM sessions. One API supports PostgreSQL, SQLite, and Turso, converts Python `Literal` types into database enums automatically, and supports fluent, Django-style, Prisma-style, and pseudo-SQL queries (`select("id", "email", from_table="users", where="status = :s", params={"s": "active"})` for parameterized, schema-validated SQL). It also includes latency instrumentation, an optimistic write queue for high-latency backends, and bulk cross-database transfer. |
| **honest-observe** | An append-only accounting ledger for application state. Like accountants who add correcting entries instead of mutating past ones, `honest-observe` records every event immutably and derives state via SQL projections. Teams can query any historical point in time—such as a specific user's error rate at 3pm yesterday and the exact preceding event sequence—replay history, reconstruct prior state, and export to OpenTelemetry without global loggers, metric registries, or hidden counters. |

### The Implementations

| Layer | Python | Pure JS | React | Ruby | PHP | Elixir |
|---|---|---|---|---|---|---|
| **Server** | FastAPI | Hono / Fastify | Next.js | Rails / Sinatra | Laravel | Phoenix |
| **Templates** | Jinja2 | Nunjucks / eta | JSX / RSC | ERB | Blade | HEEx |
| **Frontend** | HTMX | HTMX | React (no HTMX) | HTMX | HTMX | HTMX |
| **DB** | honest-db | postgres.js † | postgres.js † | pg gem † | raw PDO † | Postgrex † |
| **Avoid** | SQLAlchemy | Drizzle, Knex, Prisma | Class components, Redux | ActiveRecord, Sequel | Eloquent, Query Builder | LiveView, Ecto schemas |

† `honest-persist` port candidate. Every language follows the same style: pure functions accept SQL strings and return typed dicts or structs, with no model objects.

**DB notes:**
- **PHP:** Raw PDO acts as a thin, explicit driver wrapper, though it lacks query safety conventions; a persistum port fills that gap.
- **Elixir:** Postgrex executes raw SQL with typed results, and `Ecto.Adapters.SQL.query` works as well; skip Ecto schemas while keeping the connection pool.
- **Pure JS / React:** `postgres.js` uses tagged template literals over raw SQL, making it the cleanest JavaScript database driver for this architecture.
- **Ruby:** Programmers using the `pg` gem directly get raw SQL; Sequel is cleaner than ActiveRecord but still hides state behind method chains.

Each language port realizes every pattern idiomatically. Unimplemented specs wait for ports, and standalone libraries without shared patterns remain isolated tools; together they form the Honest Framework.

---

## Comparison with Compiler-Enforced and Language-Level Purity

Pure-function guarantees appear across three enforcement tiers in practice, and we place the Honest Framework deliberately among them.

### Tier 1: Compiler-enforced purity (Haskell, Elm)

Haskell uses the `IO` monad to expose side effects at the type level. Any function without `IO` in its return type is provably pure by construction, because the compiler rejects I/O, state mutation, or global reads outside `IO`. Elm applies the same guarantee on the frontend, and dependently typed languages (Idris, Agda, Coq) go further by proving termination and totality.

These languages achieve the equivalent of `L1.18 = 0%` by definition through compiler enforcement. The tradeoff is adoption: Haskell, Elm, and dependently typed languages together account for fewer than 3% of programmer usage. Research on human logical reasoning (the Wason Selection Task; Wason 1966, Evans 2016) reflects this barrier: fewer than 10% of people solve basic conditional-logic problems correctly on a first attempt, and Tier 1 languages require sustained formal reasoning with no escape hatches.

### Tier 2: Language-level immutability, convention-enforced purity (Elixir, Clojure, F#, OCaml)

Elixir and Erlang keep data structures immutable at the language level so every transform returns a new copy. However, GenServer processes carry mutable state across calls, the BEAM actor model permits message passing, I/O, and ETS writes without type-level tracking, and the compiler does not stop a GenServer-heavy codebase from accumulating mutable state. Elixir teams maintain purity through cultural convention rather than compiler enforcement.

Clojure defaults to persistent immutable data structures while exposing atoms, refs, and agents as explicit mutation points available anywhere. F# and OCaml are functional-first yet allow mutable references (`ref` cells in OCaml, the `mutable` keyword in F#) without type-level separation.

All four languages discourage impurity without forbidding it. A disciplined Elixir codebase can approach `L1.18 = 0%`, whereas a GenServer-heavy one can exceed 40%; the language nudges rather than enforces.

### Tier 3: Framework-enforced purity (Honest Framework)

The Honest Framework targets mainstream languages—Python, TypeScript, Java, C#, Ruby, and PHP—where compilers provide zero purity enforcement and mutable state is the default. It establishes purity guarantees through three coordinated tools matching Tier 1's mathematical strength on bounded input spaces:

**`honest-check` (pre-commit structural contract gate)** runs before code enters the repository—at the workflow stage where compilers normally run, even in interpreted languages. Its *shape* rules (no hidden state, finite vocabularies, table-lookup dispatch instead of branching) are **complete** because they match AST structure directly and cannot be bypassed. Its outside-world and run-to-run *watch-lists* are best-effort and may miss an unlisted call, so `honest-test` backstops purity empirically (see *The Verification Model*).

**`honest-test` (exhaustive live execution)** enumerates *every* valid input combination for every function operating over finite vocabularies (Set-based recognizers) and executes all of them. It invokes each function twice on identical inputs to verify purity, monitors for hidden state reads, writes, external calls, and network access, snapshots inputs before and after each step to catch argument mutation, and runs every chain twice with the same manifest to confirm repeatability. It executes every valid input, output, and combination in full rather than sampling.

**`honest-type` (finite, enumerable input spaces)** uses Set-based recognizers to close an enumerable input space at declaration time. For example, `honest-test` executes all `5 formats × 150 currencies × 4 styles = 3,000 tests` in full rather than sampling, leaving no "unknown input" category for Set-based types. Open-ended recognizers (such as UUID format predicates) use boundary and edge testing instead, where the framework's guarantee is narrower than Tier 1's.

### What the Honest Framework proves vs. what Haskell proves

The two guarantees operate on different axes and neither subsumes the other:

| What is proved | Haskell | Honest Framework |
|---|---|---|
| **Type correctness** | Yes — the compiler proves the function's type signature is consistent with its body. "This function accepts an Int and returns a String." | Not directly — honest-check verifies chain-level type flow via set intersection, but individual function signatures are not compiler-checked. |
| **Purity** | Yes — omitting IO from the return type proves purity. | Yes, for bounded vocabularies — honest-test's double-invocation + instrumentation provides an exhaustive empirical proof of purity. For unbounded inputs, it is a strong heuristic rather than a proof. |
| **Behavioural correctness** | No — Haskell's types prove structural properties rather than checking the right output for every input; QuickCheck samples instead of exhausting. | Yes, for bounded vocabularies — `honest-test` executes every valid input and checks every output against spec, offering a stronger behavioral guarantee than Haskell. |

In practice, Haskell proves that code is *well-typed*, whereas the Honest Framework proves that code *produces the specified output for every input in its bounded vocabulary*. For enterprise auditors—who care whether code does what it claims—that behavioral guarantee is decisive.

### Why not just use Haskell?

Haskell serves roughly 3% of the programmer population and almost none of the enterprise installed base. The Honest Framework works in languages enterprises already deploy—Python, TypeScript, Java, C#, Ruby, and PHP—without requiring sustained formal-logic training. Programmers write familiar code in familiar languages with familiar libraries while tooling enforces purity behind the scenes. Instead of mastering monads, functors, applicatives, or higher-kinded types, they write pure functions and dispatch tables—patterns most working programmers already recognize.

Rather than porting Haskell into Python, the Honest Framework uses exhaustive execution over bounded input spaces as an alternative mechanism for achieving purity. That tradeoff narrows exhaustive guarantees to bounded vocabularies while extending adoption across every mainstream language.

---

## The Verification Model

The toolchain enforces correctness in two sequential stages in a fixed order.

**Stage one — `honest-check` (the structural contract gate):** Before code lands, `honest-check` verifies whether `honest-test` can derive the complete set of tests from the code's declarations, rejecting code at commit time if not. It runs at the same workflow point as a compiler, verifying that declarations make the code's runtime behavior fully enumerable rather than checking only type signatures.

**Stage two — `honest-test` (exhaustive test generation and execution):** Once code clears the gate, `honest-test` builds tests from the declarations and executes them. Under *defining is testing*, programmers write no boilerplate correctness tests, because `honest-check` already guaranteed that `honest-test` can enumerate and execute every path completely.

Code must clear the structural gate before `honest-test` verifies behavior. Consequently, teams build the gate before the modules it governs—starting with minimal `honest-check` atop the hand-verified shared parser so it can check its own source—and every subsequent module enters the repository only by passing it. **Under Verification First, no code failing the framework's own gate enters the repository.** See *Bootstrapping a New Language Implementation* below for the exact build order.

### What the gate actually guarantees

Code stays checkable when it accepts **limited input** and becomes uncheckable when its inputs are too numerous or open-ended to enumerate. The framework enforces bounded inputs structurally: every function receives a manifest sorted into declared kinds, `honest-test` enumerates every finite set of allowed values in full and probes every open-ended predicate at its boundaries, and `honest-type` rejects any catch-all recognizer when building a vocabulary. With limited inputs, `honest-test` enumerates and executes behavior in full.

Because `honest-check` enforces this guarantee on AST structure, it is **complete and defaults to rejecting**: unrecognized constructs cannot slip an unlimited input past the gate, just as no class block can evade a rule banning classes.

### Two kinds of rule

`honest-check` divides its rules by the strength of guarantee they provide:

- **Shape rules**—no classes, no hidden state, table-lookup dispatch instead of value-branching `if`/`elif`, faults returned as data rather than thrown, finite vocabularies, and every function reachable from a declared role—match AST shapes across every supported language. They are **complete and default to rejecting**, providing the limited-input guarantee above.
- **Watch-list rules**—spotting external I/O and non-deterministic calls by matching call names against a maintained list—address run-to-run repeatability rather than input boundedness. Because name lists can miss unlisted libraries or indirect calls, watch-list rules are best-effort and `honest-test` backstops them empirically by invoking every step twice on identical inputs and comparing outputs.

Thus `honest-check` is **complete on checkability** (limited input) and best-effort (with live-execution backstopping) on purity.

### Running a line is not the same as testing it

Executing every case proves that each line ran, yet does not prove that a test would fail if the line were wrong. If a test computes its expected output using the same code it tests, the test passes regardless of bugs while reporting 100% coverage.

`honest-test` closes this gap with two strict controls:

**Independent test oracles:** Every test must obtain its expected output from outside the code under test—written down explicitly, computed by a separate module, or loaded from the shared portable contract (`suite.json`)—never from the function under test.

**Mutation adequacy:** `honest-test` modifies source in small, mechanical ways drawn from a finite inventory—loosening `<` to `<=`, shifting a constant by one, flipping a condition, deleting a line—and runs each mutant against the full suite. Any surviving mutant exposes code that could break without failing a test. `honest-test` runs mutations only against a suite already passing on unchanged source (otherwise unrelated failures would falsely mark mutants as caught). Reviewers may set aside a mutant only after demonstrating observational equivalence and logging its name and reason—such as a redundant guard on a parser-guaranteed field, a trailing return matching the fallthrough value, or an order-preserving constant shift—never silently.

Together, independent oracles and mutation adequacy enforce each other: a self-checking test cannot fail when the code under test mutates, so it surfaces automatically as an uncaught mutant rather than relying on manual review. Coverage proves every line ran; these two controls prove that mistakes in those lines fail tests.

### One parser, and when in doubt it rejects

`honest-parse` reads all source with tree-sitter, the framework's sole parser family, letting the same structural rules run identically across Python, Rust, C, and other target languages. Because tree-sitter recovers from syntax errors by marking error nodes rather than aborting, `honest-check` halts at the first error node (`HC-SYN`) and never passes code it could not read completely.

### The input boundary is closed

Conventional web frameworks treat HTTP requests as open channels from arbitrary client JavaScript and validate defensively against an unknown input space. In the Honest Framework, the server renders the HTML page and HTMX sends only what the template's own attributes declare (`hx-post`, `hx-vals`, `hx-include`, and form fields). Because the programmer authored every template, `honest-parse` reads the complete set of intake tokens statically at build time. Client JavaScript offers no escape hatch either: `honest-parse` parses any programmer-authored JavaScript shaping a request alongside the templates and server code, keeping every input channel inspectable.

The input space therefore closes at definition time just like a Set-based vocabulary, leaving no "unknown input" category. `honest-check` **derives the chain intake contract directly** from the manifest `classify()` builds at intake (Layer 2 below) out of tokens sent by templates and client code targeting that route. External requests—third-party webhooks or partner systems—stay closed as well because a declared translator (`honest-observe` §8c) maps each known external shape into the canonical manifest. In both cases, `honest-check` knows every token reaching a chain's first link before running the application.

**Templates declare user state before runtime:** The same architecture governs what a page *holds*, not only what it *sends*. Templates explicitly declare which parts of the page constitute user state and how to read each slot via the DATAOS manifest and its selectors. Because the template generator is deterministic—identical templates always emit identical code—nothing about user state is discovered at runtime. `honest-check` verifies user-state rules, such as forbidding a second copy outside the DOM, directly against the templates at the gate without running the application.

### Every reference resolves, or the gate stops

A boundary covers everything a rendered surface *points at* as well as everything entering the server. Server-emitted HTML fragments, stylesheets, and behavioral attributes routinely reference identifiers defined elsewhere: an `hx-get` targeting a mounted route, an attribute value (`hf-format="currency"`) belonging to a closed client vocabulary, a CSS class defined in a stylesheet, or an included template. Checking only that an artifact contains a string proves it was emitted without proving its target exists; two isolated tests can both pass while a control points to a nonexistent target.

Because `honest-parse` reads templates, stylesheets, client scripts, and server routes together, `honest-check` resolves every cross-artifact identifier against its definition without launching a browser. `honest-check` blocks any unresolved reference immediately at the gate rather than waiting for slow, flaky end-to-end browser runs to stumble onto it.

**`honest-check` verifies architecture declarations the same way:** Each module lists its surface in `.hd` (`fn name : (params) -> result`), naming functions defined in host source. `HC-REF005` enforces bidirectional resolution—failing on any declared name missing from source (an unbuilt promise) or any public source function missing from `.hd` (undeclared surface). Teams enable `HC-REF005` as soon as the declaration layer exists (step 4 of *The build order* below) so `.hd` files never drift into decorative docs that silently narrow downstream checks such as role reachability, orchestrator discipline, output boundaries, and `awaited` propagation.

Whenever multiple hand-authored artifacts (markup, config, stylesheets) must stay aligned, teams should **generate them from a single owned declaration** so they cannot diverge. Cross-reference checks guard the boundary until every surface reaches single-source generation.

---

## Bootstrapping a New Language Implementation

After the Python reference implementation, each new language port is built **gate-first** in dependency order, standing up the structural contract gate before the modules it certifies. This concrete order implements the two-stage verification model above.

### The build order

Modules depend on each other strictly in one direction with no cycles. Build them in dependency order according to the graph below:

```
# Leaf — depends on nothing. The one true first module, hand-checked.
parse                                              the shared parser (wraps tree-sitter)

# The .hd architecture-declaration layer (the FOSS read path; authoring tooling, not an adopter
# runtime). Second only to parse: every module below it, type included, is declared in .hd.
design     → parse                                 the .hd language layer: the tree-sitter .hd
                                                   grammar, the reader (source -> IR), the validator,
                                                   and the static renderer (IR -> the 4-column
                                                   diagram). Comes right after parse and before type —
                                                   the framework's own modules are declared in .hd,
                                                   and honest-check's conformance tier reads its IR.
                                                   The reader and static renderer are FOSS; the
                                                   interactive design surface that *produces* .hd is
                                                   commercial (see "What is open and what is
                                                   commercial"). Never imposed on adopters.

# Leaf dependency-wise (depends on nothing), but declared in .hd, so it follows design.
type                                               the type system

# Code-quality tier
errors     → type                                  the error-policy leaf: normalizers,
                                                   behavior table, rate-limiter; no I/O
gherkin    → type                                  the BDD execution engine (parse a feature,
                                                   match steps against a registry, fold/run,
                                                   report); test runs on it
check      → parse, design                         the structural gate. The universal tier (shape
                                                   rules) needs only parse and fires with no .hd
                                                   present. The declaration tier (HC-REF005,
                                                   HC-R002, HC-R003) reads design's IR against the
                                                   source, so it lands once design exists.
test       → parse, type, gherkin                  builds and runs the tests; runs feature
                                                   files through the gherkin engine
observe    → type, errors                          the event log and projections;
                                                   composes errors' normalizers
rca        → parse, check, observe                 the causal-completeness solver (apophasis
                                                   for debugging): reads observe's event log
                                                   as the evidence set, grounds deterministic
                                                   causal edges in parse/check, traces to a
                                                   fixpoint, and attests the negative — no
                                                   upstream cause found under a stated E and M
persist    → type, observe                         schema/query/transaction boundaries
                                                   emit to the event log
auth       → type                                  authentication (boundary validation): the AuthProvider contract, a value registry, the boundary dispatch
state      → type                                  the kinds of state and the single-mutator law, as data (no primitives; the law is enforced by honest-check)
features   → type, check, test, observe            feature flags as a bounded vocabulary

# Application-production tier
page       → type                                   the host-page structural contract
DOM        → type, state, observe                   DOM-as-state (DATAOS) primitives
format     → type, DOM, observe                      declarative value formatting: pure
                                                    formatter/converter tables + a DOM
                                                    binding; a value's element declares how
                                                    it reads (hf-format), no imperative call
components → type, page, observe, format             atoms / molecules / organisms
alerts     → errors, observe, persist, state, auth  server-push notifications
boot       → DOM, format, components                the client bootloader and composition root: on
                                                    load it scans the declared h*- attributes, loads
                                                    and inits the owning module (DATAOS), rescans via
                                                    the shared observer (honest.bridge) on HTMX swaps,
                                                    and emits hf.browser.classify. Last in the order —
                                                    it wires together the modules it loads. It parses
                                                    and dispatches the declared attribute tokens against
                                                    the vocabulary (data) — what the "Attribute parsing
                                                    and dispatch" section below loosely calls "classify"
                                                    — which is NOT honest-type's input recognition, so
                                                    boot does not depend on honest-type.
```

Six rules determine this build order—one inside every module, and five ordering modules relative to each other:

- **Inside each module, programmers author `.hd` before code:** Within every module, teams work in order: **spec, then `.hd`, then a failing test, then code**. Because `honest-check` verifies code against `.hd`, programmers update `.hd` alongside every code change rather than backfilling later. `parse` is the sole one-time exception because the `.hd` reader does not exist until step 2 (`design`), when we declare `parse` immediately.
- **`design` comes second, right after `parse` and before `type`:** Because `.hd` parsing depends only on `parse` (its tree-sitter `.hd` grammar alongside template and CSS grammars), teams build `design` right after `parse`. Placing it before `type` lets every subsequent module declare its architecture in `.hd` from the start. `honest-check`'s **universal tier** needs only `parse` and runs without `.hd`, while its **conformance tier** (role reachability, orchestrator discipline, `HC-REF005`) reads `design`'s IR. `design` ships as repo authoring tooling and never enters adopter runtimes (see `../02-code-quality/honest-design-architecture.md`).
- **Leaves come first, then `errors`:** `parse` and `type` have no dependencies. `errors` depends only on `type` (returning faults as data in the shared `Result` shape), normalizing failures into one report, mapping behavior by environment, and throttling repeats. Because `observe` consumes its normalizers and `alerts` consumes its policy table and rate-limiter, `errors` must precede both.
- **`gherkin` precedes `test`:** `honest-gherkin` provides the BDD execution engine (feature parsing, step-registry matching, scenario folding, reporting) and depends only on `type`. `honest-test` builds on it by generating step scaffolding and supplying the standard step library (`honest-test` §8.1, `honest-gherkin` §1.3).
- **`observe` precedes `persist`:** Every persistence boundary (`execute`, `apply`, transactions) emits events through `observe`. Although `observe` persists its own events via a writer passed at the boundary, it never imports `persist`, keeping the dependency strictly one-way (`persist → observe`).
- **The application tier comes last, with `boot` final:** `page`, `DOM`, `format`, `components`, and `alerts` sit atop the code-quality tier, with `components` and `alerts` mounting into `page` and `format` bridging `DOM`'s shared observer and `components`' value rendering. `boot`—the client bootloader and composition root—comes last because it scans declared `h*-` attributes and loads, initializes, and rescans `DOM`, `format`, and `components`. Its client-side token dispatch matches already-declared attribute tokens against `honest-type` vocabularies used as data rather than invoking server-boundary input recognition, so `boot` does not depend on `honest-type` (see `../03-application-production/honest-boot-architecture.md`).

**`parse` is the true starting point:** Because `honest-check` depends on the parser, teams build and hand-verify `parse` first. Any target language lacking a tree-sitter grammar must add that grammar to `parse` first; no other module calls tree-sitter directly. `parse` also includes template and stylesheet grammars, because `honest-check` cannot resolve cross-artifact references (`hx-get` to routes, CSS classes to stylesheets, `{% include %}` to templates) until `parse` supplies those grammars.

### Build the un-checkable parts first, then turn the gate on

Four foundational modules cannot be verified by the machinery they implement until that machinery exists. Teams bootstrap them in order, verify them manually or with a minimal harness, and then turn on the full gate:

1. **Start `parse`:** Hand-verify `parse` against its core invariants: every node's text equals its source slice, traversal visits parents before children, lines and columns are 1-indexed, syntax errors report accurately, identical inputs produce identical outputs, only known languages are accepted, and text decodes cleanly.
2. **Start `design`:** Build the `.hd` grammar and reader, author `.hd` files for the framework's own modules, and hand-verify that `design` parses and validates every `.hd` file and matches every name defined in source.
3. **Start `check`:** Implement the shape rules and run `honest-check` over its own source until it passes cleanly, establishing the structural gate.
4. **Enable declaration-to-code checking before gating any other module:** Rule `HC-REF005` compares each module's `.hd` against its source functions and fails on any missing name in either direction or any parameter-count mismatch. Because it needs `parse`, `design`, and `check`, teams turn it on immediately at step 4 to verify `parse`, `design`, and `check` itself and prevent drift from the first commit. When the Python reference team deferred `HC-REF005`, `.hd` files drifted measurably: on 2026-10-02 across 16 modules (read via `honest-design`), `.hd` files listed 219 functions while Python source defined 1,086, leaving 132 exported functions and 46 exported types missing from `.hd`—including, in one module, the module's namesake function. When teams enable `HC-REF005` at step 4, every new language port enforces **spec → `.hd` → failing test → code** from day one.
5. **Start `test`:** Build the test generators and verify them against their own completeness rules (confirming that every declared finite set is fully enumerated).
6. **Gate everything else:** Every remaining module—and re-verification of the first four—lands only by clearing all six gates: `honest-check` shape rules, `.hd` conformance (`HC-REF005` and the declaration tier), behavioral conformance suites, 100% line and branch coverage, at least one Gherkin scenario per function (`HC-P009`), and mutation adequacy (every mutant caught or validly set aside).

### Two proofs per module

Every module carries two complementary proofs, and every language port must supply both:

- **The portable contract (`suite.json`):** This language-neutral file stores the module's input/output cases as plain data so the *same* file verifies every language port. Because it stays language-neutral data, it omits language-specific constructs such as live predicates, callbacks, or stand-in dependencies.
- **The host-language generated proof:** A target-language harness feeds the module's `.hd` and vocabulary tables through `honest-test`'s generators and verifies behavior across everything `suite.json` cannot express—predicates, throwing functions, composite types, boundary stubs, and malformed input.

The portable contract specifies what every port must satisfy, and the generated proof verifies the port's full codebase; neither replaces the other.

### What carries across languages

Teams porting the framework to a new language reuse most of the verification machinery instead of rebuilding from scratch:

- **Shared shape rules:** Because `honest-check`'s shape rules match AST patterns over tree-sitter, adding a language's tree-sitter grammar enables the existing shape rules immediately without rewriting them. Only watch-list rules need per-language call-name lists for external I/O and non-deterministic APIs.
- **Shared portable contracts:** Each new port runs the existing language-neutral `suite.json` files through a thin host-language loader without rewriting contract data.
- **Shared generator methods:** We specify full finite-set enumeration, near-miss generation, boundary sampling, and short-sequence walks once as plain data transforms so every port implements the same generator algorithms.

Each new language port therefore needs only its tree-sitter grammar, thin boundary wrappers (parser, OS/network edges, database drivers), language watch-lists, and host-language generated proof harness.

### Completeness is measured, not claimed

A generated proof is complete only when it exercises every line and branch of the module. **The gate requires 100% line and branch coverage as a concrete completeness check:** any uncovered line is either dead code to delete or undeclared behavior to specify. New language ports wire coverage into the commit gate alongside `honest-check`, covering CLI entry-point blocks by invoking the module as a program with no exclusions.

Because line coverage alone cannot prove that tests catch bugs (*Running a line is not the same as testing it* above), the commit gate also enforces mutation adequacy: every mechanical mutant from the fixed inventory must fail at least one test (or carry a demonstrated equivalence record). Code lands only when conformance suites pass, coverage reaches 100%, and zero undecided mutants survive.

---

## Architecture Overview

```
       ┌─────────────────────────────────────────────────────────┐
 │       The Patterns (language-agnostic spec)             |
 │                          │                              │
 │ leaves:  honest-parse  honest-type                      │
 │ quality: honest-errors  honest-check  honest-test        │
 │          honest-observe  honest-persist  honest-gherkin  │
 │          honest-auth  honest-state  honest-features      │
 │ app:     honest-page  honest-DOM  honest-components       │
 │          honest-alerts                                   │
 └──────────────────────────┬──────────────────────────────┘
               each language | implements all patterns
          ┌──────────────────┼──────────────────────┐
          │                  │                       │
  ┌───────▼──────┐  ┌────────▼──────┐  ┌────────────▼──────┐
  │  honest-py   │  │  honest-js    │  │  honest-rails     │
  │  (Python)    │  │  (Pure JS /   │  │  honest-laravel   │
  │  FastAPI     │  │   React)      │  │  honest-elixir    │
  └───────┬──────┘  └────────┬──────┘  └────────────┬──────┘
          │                  │                       │
          └──────────────────┼───────────────────────┘
                          all|server implementations share
                             │  the same client layer
                  ┌──────────▼──────────┐
                  │  honest-js          │
                  │  (Browser)          │
                  │                     │
                  │  h*- attributes → classify
                  │  HTMX       → request
                  │  domx       → observe
                  │  adapter    → React │
                  └─────────────────────┘
```

**Data flow (full request cycle):**

Every request in an honest-framework application passes through three instrumented layers in sequence: Frontend (`honest-DOM`), Middleware (`honest-py` intake and chain), and Database (`honest-persist`). Each layer follows its own specification and emits events to `honest-observe` automatically, so programmers write no manual instrumentation code at any layer.

---

**Layer 1: Frontend (outbound)** *Governed by: honest-DOM-architecture.md, honest-page-architecture.md*

When a user interacts with the page and DOM state changes, `domx` detects the change via its `MutationObserver` and emits `hf.dom.changed` to `honest-observe` via `sendBeacon()`. The event records which manifest slots changed and their new values. Because the browser keeps no copy of prior state, `honest-observe` computes the previous value from a projection over the event log.

When the interaction triggers an HTMX request, `domx` first calls `collect(appManifest)`, merges current DOM state into the request body as `_state`, and emits `hf.browser.request` (method, URL, trigger, target, and manifest keys) to `honest-observe`.

The `h*-` attributes on the triggering element declare presentation intent. At this stage they act as rendering instructions that the server honors in its returned fragment rather than classification tokens.

```
User interaction
  → domx: hf.dom.changed emitted  (keys changed, new values)
  → domx: collect(appManifest)    (DOM state merged into request body as _state)
  → HTMX: hf.browser.request emitted  (method, url, trigger, target)
  → HTTP request leaves browser
```

---

**Layer 2: Middleware (server boundary)** *Governed by: honest-framework-spec.md, honest-type-architecture.md, honest-check-architecture.md, honest-test-architecture.md*

When the request arrives at the server, the intake middleware intercepts it before any route handler runs and extracts tokens from path parameters, query parameters, and `_state` in the request body. On key collision, `_state` overrides query parameters and query parameters override path parameters, reflecting specificity of intent.

Next, `honest-type`'s `classify()` runs the merged token list through the application vocabulary, placing each token into a named slot or recording a rejection. It returns a typed manifest (a plain dict mapping slot names to values) and emits `hf.classify.completed` (token count, rejection count, and duration) to `honest-observe`.

The manifest then enters the function chain. Each `@link` function receives the manifest, performs pure computation, and returns an updated manifest. The `@link` decorator instruments every call automatically, emitting `hf.link.executed` with link name, chain name, input and output slots, duration, and result—so programmers write zero logging boilerplate.

When a boundary link calls `emit()` for a business event (`order.placed`, `user.registered`, and similar), the framework appends that event directly to the `honest-observe` log.

At the end of the request, `@catch_at_boundary` assembles `hf.request.canonical`, a single dense record containing HTTP method, path, status, caller identity, chain name, every executed link and result, total query count and duration, any fault code, and total duration. Incident responders read the entire request trace from that single record with zero joins.

```
HTTP request arrives
  → intake middleware: extract tokens (path + query + _state)
  → honest-type classify(): tokens → named manifest
      hf.classify.completed emitted
  → chain executes link by link:
      each @link: hf.link.executed emitted  (name, manifest in/out, duration, result)
      boundary links: business events emitted via emit()
  → @catch_at_boundary: hf.request.canonical emitted  (full request summary)
```

---

**Layer 3: Database** *Governed by: honest-persist-architecture.md*

Boundary links in the chain call `honest-persist`'s `execute()` to read or write data, making `execute()` the sole site where SQL runs. After execution, `execute()` emits `hf.persist.query` to `honest-observe` without blocking the return value, recording table, operation, row count, duration, `sql_hash`, full SQL (development mode only), and `request_id` (joining to the canonical event).

Programmers run migrations through `apply()`, where each DDL operation emits `hf.persist.migration` (table, operation, SQL executed, duration, and outcome) so the event log preserves full schema history.

Pool lifecycle events (exhausted, retry, error) emit `hf.persist.pool`, and write queue stalls emit `hf.persist.queue_stalled`, ensuring no database failure goes unreported.

The chain link then builds the server response: an HTML fragment carrying `h*-` attributes that instruct the browser how to render returned values.

```
Boundary link calls execute():
  → SQL runs against connection pool
  → hf.persist.query emitted  (table, op, rows, duration, sql_hash, request_id)
  → result returned to link as typed records (plain dicts)
  → link assembles HTML fragment with h*- attributes
  → fragment returned through chain to @catch_at_boundary
  → HTTP response leaves server
```

---

**Layer 1: Frontend (inbound)** *Governed by: honest-DOM-architecture.md*

When the HTTP response reaches the browser, HTMX swaps the fragment into its target element and `domx` emits `hf.browser.response` (status, target, round-trip duration, and `request_id`) to `honest-observe`, joining browser and server traces.

Because the swapped fragment carries `h*-` attributes, the `honest-ui` bootloader scans the new subtree, matches each attribute against the module vocabulary, and dispatches a typed configuration to the owning module. The bootloader emits `hf.browser.classify` per classified element while modules format `$1,299.99`, sort tables, and clear loading skeletons.

Finally, `domx` observes the DOM updates from both the swap and module execution, emits `hf.dom.changed`, updates the manifest, and leaves the page ready for the next user interaction.

```
HTTP response arrives
  → HTMX: fragment swapped into target element
  → domx: hf.browser.response emitted  (status, duration, request_id)
  → bootloader: scans new elements for h*- attributes
      hf.browser.classify emitted per element
      modules execute, DOM updated
  → domx: hf.dom.changed emitted  (manifest updated)
  → cycle ready
```

---

**Example: `honest-observe inspect` output for one request**

| timestamp | event | layer | description |
|---|---|---|---|
| 14:23:07.001 | `hf.dom.changed` | frontend | user changed filter |
| 14:23:07.003 | `hf.browser.request` | frontend | POST /api/items sent |
| 14:23:07.004 | `hf.classify.completed` | middleware | 3 tokens, 0 rejected |
| 14:23:07.005 | `hf.link.executed` ×1 | middleware | validate_filters ok |
| 14:23:07.006 | `hf.link.executed` ×2 | middleware | build_query ok |
| 14:23:07.007 | `hf.persist.query` ×1 | database | SELECT items 47 rows |
| 14:23:07.019 | `hf.link.executed` ×3 | middleware | format_response ok |
| 14:23:07.020 | `hf.request.canonical` | middleware | POST 200 16ms summary |
| 14:23:07.163 | `hf.browser.response` | frontend | 200 160ms #content |
| 14:23:07.165 | `hf.dom.changed` | frontend | #content-area swapped |
| 14:23:07.168 | `hf.browser.classify` ×12 | frontend | new elements typed |

A single `request_id` links every event in the sequence. Running `honest-observe inspect <request_id>` prints browser and server events interleaved by timestamp with total, server, network, and browser timing breakdowns—requiring zero programmer instrumentation or print statements.

**A note on performance:** Programmers who worry that built-in instrumentation slows code down overlook how much overhead the framework removes. Pure functions executing in memory with no hidden I/O suit modern CPUs well. Benchmarks at `honestcode.software` show that removing hidden state, synchronization layers, and ORMs speeds up execution rather than slowing it down. Even more valuable than speed are correctness and safety: a system where every boundary is typed, every function is pure, every input is classified before entering business logic, and every mutation is caught prevents the bug classes behind most production incidents. Visit `honestcode.software` for the benchmark evidence.

---

## Project 1: `honest-type`

`honest-type` is specified in full in `../02-code-quality/honest-type-architecture.md`, covering recognizers, vocabularies, binding tables, the two-pass `classify()` algorithm, composed types, `Maybe`, chain execution, fault and rejection semantics, and the cross-language conformance suite. Implementors can build a conformant `honest-type` from that document alone.

`honest-check` and `honest-test` grew out of `honest-type` and have their own specifications in `../02-code-quality/honest-check-architecture.md` and `../02-code-quality/honest-test-architecture.md`.

---

## Project 2: `honest-py`

### Purpose

`honest-py` is the Python server framework providing pure functions, typed boundaries, and declarative persistence. It sits inside FastAPI (or any ASGI server) as the application architecture rather than replacing the HTTP server itself.

### Component Map

| Component | Name | Absorbs | What It Does |
|---|---|---|---|
| Persistence | **honest.persist** | declaro-persistum | Pure functional SQL. Schema-first, state-diffing migrations, connection pools. No ORM. |
| Observability | **honest.emit** | declaro-observe | Event sourcing. Events as data, state as derived. Middleware integration. |
| Routing | **honest.routes** | (new) | Declarative route table with typed parameter binding via honest-type. |
| Request binding | **honest.intake** | (new) | HTTP request → token classification → manifest. The server-side chokepoint. |
| Function chains | **honest.chain** | (new, uses honest-type) | Pipeline composition with typed links. The core application pattern. |
| Error flow | **honest.fault** | (new) | Rejection propagation through chains. Typed exceptions at the boundary. |

### honest.routes: Declarative Routing

`honest.routes` models routes as a binding table: URL segments and query parameters enter as tokens, and recognizers classify them—applying Type Magic directly to HTTP.

```python
from honest.routes import routes
from honest_type import vocabulary, binding

# The route vocabulary
api_vocab = vocabulary({
    "resource":  {"users", "workspaces", "cards", "filters"},
    "action":    {"list", "create", "update", "delete", "search"},
    "uuid":      predicate(lambda s: len(s) == 36 and s[8] == "-"),
    "integer":   predicate(lambda s: s.isdigit()),
})

api_binding = binding({
    "resource": "resource",
    "action":   "action",
    "uuid":     "id",
    "integer":  "page",
})

app_routes = routes(
    vocab=api_vocab,
    bind=api_binding,
    handlers={
        ("users", "list"):    list_users,
        ("users", "create"):  create_user,
        ("cards", "search"):  search_cards,
    },
)
```

### honest.intake: Request Binding

The Python HTTP adapter binds request tokens against the application’s declared vocabulary, binding, and context before the handler runs. If `classify()` rejects any tokens, the adapter returns HTTP 400 with the rejection data; otherwise, it passes the typed manifest to the handler. See the [Page intake contract](../03-application-production/honest-page-architecture.md#103-intake-middleware-and-_state).

### honest.persist: Pure Functional SQL

`honest.persist` builds queries purely from declared schemas and typed values, isolating database execution at the I/O boundary behind an explicitly supplied connection or pool. SQL parameters travel separately from statement text, and migrations diff the declared schema against live database state to generate DDL automatically. See the [Persist architecture](../02-code-quality/honest-persist-architecture.md).

### honest.fault: Error Flow

Faults travel through a chain as returned data. Each fault carries the reserved `is_err` discriminator (always `true`) alongside required `code`, `message`, `category`, `results`, and `detail` fields, with human-readable `message` and structured `detail` describing the same facts. At the HTTP boundary, the adapter maps fault data to the matching error response (such as HTTP 400 or 422 for client faults), while successful values pass through normally. See [Type §13.2](../02-code-quality/honest-type-architecture.md).

### honest.chain: Function Composition

```python
from honest.chain import chain

# Each function in the chain is a pure function
# honest-type ensures type compatibility between links

create_user_pipeline = chain(
    validate_email,      # manifest → manifest | fault
    check_duplicate,     # manifest → manifest | fault
    hash_password,       # manifest → manifest
    insert_user,         # manifest → user_record
    format_response,     # user_record → response_dict
)

# The chain short-circuits on fault
result = await create_user_pipeline(manifest)
```

---

## Project 3: `honest-js`

### Purpose

`honest-js` is the browser framework delivering declarative UI behavior through HTML attributes, using the DOM as the single source of truth with typed attribute bindings from `honest-type`.

### Relationship to HTMX

`honest-js` **sits on top of HTMX** and complements it. HTMX owns the HTTP transport layer (`hx-get`, `hx-post`, `hx-target`, `hx-swap`, `hx-trigger`), fetching server-rendered HTML fragments and swapping them into the DOM without duplication from `honest-js`.

`honest-js` owns client-side behavior—formatting, accessibility, drag-and-drop, data binding, tables, loading states, and DOM state observation—through `h*-` attributes that compose cleanly with HTMX's `hx-` attributes on the same elements.

**A React adapter belongs to the community rather than core.** Because React controls its own rendering pipeline, a React adapter cannot sit directly on HTMX like the `h*-` modules; instead, it wraps `domx`'s DOM observation in React hooks (`useDomState`, `useDomValue`) so components read state directly from the DOM. Because it depends on React at runtime and would pull unverified third-party code into the framework's dependency-free test closure, `honest.react` remains a community contribution rather than a shipped or gated core component (`honest-DOM` §1.1, §4).

### Component Map

| Component | Name | Absorbs | Attribute Prefix | What It Does |
|---|---|---|---|---|
| DOM state | **honest.observe** | domx | (none) | Collect, apply, observe DOM state. Single MutationObserver. |
| Formatting | **honest.format** | genX fmtX | `hf-*` | Currency, dates, numbers, phones, relative time, percentages, file sizes. |
| Accessibility | **honest.access** (`honest-a11y`) | genX accX | `ha-*` | WCAG, ARIA attributes. |
| Loading | **honest.load** | genX loadX | `hl-*` | Skeletons, spinners, loading states. |
| Navigation | **honest.nav** | genX navX | `hn-*` | Client-side routing, URL management. |
| Drag & drop | **honest.drag** | genX dragX | `hd-*` | Drag sources, drop zones, visual feedback. |
| Data binding | **honest.bind** | genX bindX | `hb-*` | Reactive two-way data binding. |
| Smart detect | **honest.smart** | genX smartX | `hs-*` | Auto-detection formatting. |
| UI enhance | **honest.ui** | genX uiX | `hu-*` | UI enhancements. |
| React adapter (community) | honest.react | stateless | (none) | Community contribution, not shipped or gated: it carries React as a dependency, outside the framework's test closure. `useDomState`, `useDomValue`, `useDomArray`, `useDomMap` hooks over domx. |
| Bootloader | **honest.boot** | genX bootloader | (none) | Scans DOM for `h*-` attributes, lazy-loads modules on demand. |
| DOM bridge | **honest.bridge** | genX domx-bridge | (none) | Centralized MutationObserver shared by all modules. |

### honest-ui: The Type System in the Markup

`honest-ui` names the `h*-` attribute system as a whole—the browser layer where `honest-type` vocabularies appear directly in markup. Every `h*-` attribute on an HTML element acts as an inline type declaration at the point of use, eliminating separate schema files or out-of-band annotations. The element states its behavior right where it lives, putting Honest Code's rule ("code says what it does where it does it") directly into HTML.

### Attribute parsing and dispatch (the client's "classify")

Programmers author every `h*-` attribute string directly in HTML. The bootloader parses that string—including the unordered "Type Magic" shorthand below, distinguishing format, currency, and decimal precision—and dispatches tokens to the owning module by matching them against `honest-type`'s closed vocabularies (used as data). Client-side parsing and dispatch of authored attribute tokens is distinct from `honest-type`'s server-boundary `classify()`, which recognizes untrusted input over an open request channel; see the glossary entry for **classify**.

```html
<!-- The attribute value "currency USD 2" is three tokens -->
<span hf-format="currency" hf-currency="USD" hf-decimals="2">1299.99</span>

<!-- Or, with Type Magic, a single attribute with unordered tokens -->
<span hf="currency USD 2">1299.99</span>
```

The bootloader resolves both forms to the same format config and passes it to the owning module with decimal precision parsed as an integer. The declared HTML attribute forms the client input boundary (see the [Boot architecture](../03-application-production/honest-boot-architecture.md)).

### honest.observe: DOM State (from domx)

```javascript
import { collect, apply, observe, send, replay } from 'honest-js/observe'

// Collect state from DOM
const state = collect({
  username: { selector: '#username', read: 'value' },
  agreed:   { selector: '#tos',      read: 'checked' },
})

// Observe changes (single MutationObserver)
const unsub = observe(manifest, (newState) => {
  console.log('DOM changed:', newState)
})

// Send with cache-and-replay (page refresh recovery)
send('/api/submit', manifest)
replay() // on page load, re-sends cached request
```

### honest.react: React Bridge (from stateless)

```jsx
import { useDomState, useDomValue, useDomArray } from 'honest-js/react'

function FilterPanel() {
  const filters = useDomState({
    search:   { selector: '#search',   read: 'value' },
    category: { selector: '#category', read: 'value' },
    sort:     { selector: '#sort',     read: 'data:sort-dir' },
  })

  // filters updates automatically when DOM changes
  // No useState. No useEffect. No sync bugs.
  return <Results filters={filters} />
}
```

### Bootloader Architecture

On document readiness, `honest.boot` resolves declared `h*-` attributes against the local vocabulary, loads only the modules the page requires from its module registry, and passes each module its resolved configuration. `honest.boot` subscribes once to the shared observer provided by `honest-DOM`, rescans swapped or inserted subtrees, and reuses loaded module handles. See the [Boot architecture](../03-application-production/honest-boot-architecture.md).

---

## Rails Integration: `honest-rails`

`honest-rails` integrates `honest-type` into Rails through Rack middleware and ActiveSupport conventions.

### Rack Middleware (The Chokepoint)

The Rack adapter classifies request tokens against the configured vocabulary, binding, and context before controller execution. It returns HTTP 400 with a JSON rejection payload for rejected requests, and attaches a typed manifest to the request environment for accepted requests. The adapter follows the [Type architecture](../02-code-quality/honest-type-architecture.md) for recognition and binding.

### Railtie Integration

The Railtie registers the Rack adapter with the application’s declared vocabulary, binding, and context during application startup.

### Controller Integration

Controllers read the typed request manifest and compose controller-specific vocabularies and bindings with application declarations—for example, constraining card type to `note`, `reference`, or `bookmark`, priority to `low`, `medium`, `high`, or `critical`, and ID to the declared UUID recognizer. Persistence follows the framework’s explicit I/O boundary and the [Persist architecture](../02-code-quality/honest-persist-architecture.md).

---

## Naming Conventions

### Project Names

| Project | Gem/Package Name | Import Path |
|---|---|---|
| Core type system (Python) | `honest-type` | `from honest_type import ...` |
| Core type system (JS) | `honest-type` | `import { ... } from 'honest-type'` |
| Python framework | `honest-py` | `from honest.persist import ...` |
| JavaScript framework | `honest-js` | `import { ... } from 'honest-js'` |
| React bridge | `honest-js` (subpath) | `import { ... } from 'honest-js/react'` |
| Rails gem | `honest-rails` | `require 'honest'` |
| Checker | `honest-check` | CLI: `honest-check src/` |
| Testing harness | `honest-test` | CLI: `honest-test src/` |

### Internal Naming Rules

1. **No classes.** Programmers model everything as functions and plain dicts/objects; whenever a design calls for `class`, rewrite it as functions over data.
2. **Functions are verbs:** `classify`, `recognize`, `bind`, `chain`, `check`, `collect`, `observe`, `emit`, `query`, `migrate`.
3. **Data structures are nouns:** `vocabulary`, `binding`, `manifest`, `ticket`, `rejection`, `fault`, `link`, `token`.
4. **Composition uses `|` (pipe/merge):** `vocab_a | vocab_b` merges vocabularies, and `binding_a | binding_b` merges bindings.
5. **No abbreviations except established ones:** HTML attribute prefixes use established short forms such as `hf-` (honest format) and `hd-` (honest drag).
6. **Attribute prefixes are two letters:** Each prefix combines `h` with the first letter of its module name, unifying the existing genX convention under `h`.

### HTML Attribute Prefix Registry

| Prefix | Module | Example |
|---|---|---|
| `hf-` | honest.format | `<span hf-format="currency" hf-currency="USD">` |
| `ha-` | honest.access (`honest-a11y`) | `<button ha-label="Submit form">` |
| `hl-` | honest.load | `<div hl-skeleton="3 lines">` |
| `hn-` | honest.nav | `<a hn-route="/users">` |
| `hd-` | honest.drag | `<div hd-draggable="card">` |
| `hb-` | honest.bind | `<input hb-model="username">` |
| `hs-` | honest.smart | `<span hs-detect>42.5%</span>` |
| `hu-` | honest.ui | `<div hu-tooltip="Help text">` |

---

## What Needs To Be Built (Priority Order)

### Phase 1: Core (honest-type)

`honest-type` forms the foundation that every downstream module depends on:

1. **Recognizer engine:** Set membership and predicate evaluation in both Python and JavaScript.
2. **Vocabulary composition:** Merge operator (`|`) with conflict detection.
3. **Flat binding:** Type-to-slot resolution.
4. **Context-sensitive binding:** `(context_type, token_type)`-to-slot resolution.
5. **Manifest construction:** Token sequence mapping to a classified, bound manifest.
6. **Rejection handling:** Unrecognized tokens returned as data rather than exceptions.
7. **`honest-check`:** Chain validation via set intersection and structural contract checks.
8. **`honest-test` harness:** Exhaustive permutation testing, purity verification, chain contract testing, rejection boundary testing, and idempotency verification.
9. **Test suite for `honest-type` itself:** An exhaustive suite covering every permutation of every bounded vocabulary, demonstrating full testability of closed sets.

### Phase 2: Server (honest-py)

Phase 2 builds on the existing `declaro` libraries:

1. **`honest.intake`:** ASGI middleware for request classification at the server chokepoint.
2. **`honest.chain`:** Function composition with typed links and fault propagation.
3. **`honest.fault`:** Rejection and error flow as data through chains.
4. **`honest.routes`:** Declarative route tables backed by `honest-type` vocabularies.
5. **`honest.persist`:** Port of `declaro-persistum` under the new namespace.
6. **`honest.emit`:** Port of `declaro-observe` under the new namespace.

### Phase 3: Client (honest-js)

Phase 3 builds on the existing `genX`, `domx`, and `stateless` libraries:

1. **`honest.boot`:** Bootloader scanning for `h*-` prefixes.
2. **`honest.bridge`:** Centralized `MutationObserver` ported from `domx-bridge`.
3. **`honest.observe`:** DOM state collection and observation ported from `domx`.
4. **Attribute classification:** Bootloader integration matching declared attribute tokens against `honest-type` vocabularies before dispatching to modules.
5. **`honest.format`:** Port of `fmtX` with `honest-type` attribute binding.
6. **Remaining modules:** Port of each remaining `genX` module under its `h*-` prefix.
7. **`honest.react`:** Community port of `stateless` hooks backed by `honest.observe`.

### Phase 4: Rails (honest-rails)

Phase 4 begins once the core modules stabilize:

1. **Rack middleware:** `honest-type` classification in the request pipeline.
2. **Controller mixin:** `Honest::Typed` with `honest_vocab` and `honest_bind` DSL.
3. **View helpers:** Helpers emitting `h*-` attributes from server-side vocabularies.
4. **Generator:** `rails generate honest:vocabulary currencies` scaffolding.

---

## The Credibility Argument

The Honest Framework codifies practices validated at production scale across multiple complex applications.

Three works cover the philosophy, implementation, and theory in sequence:
1. ***Honest Code*** (published) dismantles the case for class-based stateful programming.
2. **The Honest Framework** (this specification) supplies the concrete replacement.
3. ***Type Magic*** (forthcoming) presents the formal theory explaining why it works.

---

## Key Differentiators vs. Existing Frameworks

| Concern | Django/Rails/Next.js | Honest Framework |
|---|---|---|
| Type system | Language-native or bolted-on (mypy, TS) | Pure function tables. Same mechanism everywhere. |
| Pre-commit checking | Separate tool, different semantics than runtime | Same predicate tables at pre-commit and runtime. Zero drift. |
| State management | Redux, Zustand, signals, etc. | DOM is the state. No sync layer. |
| Frontend behavior | JavaScript files | HTML attributes. No JS to write. |
| Persistence | ORM (ActiveRecord, SQLAlchemy) | Pure SQL, schema-first, state-diffing migrations. |
| Validation | Schema objects (Pydantic, Zod, ActiveModel) | Recognizer tables at every boundary. |
| Error handling | Exceptions everywhere | Faults as data through chains, exceptions only at boundary. |
| Architecture | MVC with classes | Function chains with typed links. |

---

## Related Work and Prior Art

Formulating pure function tables as a runtime and build-time type system appears novel across published literature. Researchers in adjacent fields have tackled related problems from different directions:

- **Predicate dispatch** (Ernst et al.) generalizes multiple dispatch via predicates inside statically typed languages.
- **Predicate subtyping** (PVS, Typed Racket) refines existing types rather than classifying raw input strings.
- **Qualified Types** (Mark Jones) attaches predicates to types in Haskell at compile time.
- **Intent detection and slot filling** (NLP) solves token classification probabilistically rather than deterministically.
- **Declarative Signals** (2024 browser proposals) move toward attribute-driven client behavior without a unified type system.
- **HTMX, Unpoly, and Turbo** pair server-rendered HTML with DOM swaps without a unified cross-boundary type model.

**The unoccupied thesis:** A `Set` checking membership shares the exact structure of a type declaration, a vocabulary of recognizers forms a type system, and a binding table maps recognized types to named slots. Together, they sort untyped inputs into typed slots without a compiler, inline type annotations, or probabilistic guessing. Stateful classes—rather than dynamic typing—block early type checking.

---

## Language Roadmap

Any language with `Set`s and first-class functions can implement `honest-type`. We prioritize languages by community size, fit with the thesis, and alignment with the book audience.

### Phase 1: Core (Build First)

| Language | Package | Why |
|---|---|---|
| **Python** | `honest-type`, `honest-py` | Home turf. FastAPI ecosystem. |
| **JavaScript** | `honest-type`, `honest-js` | Browser-side is mandatory. Also covers Node/Deno/Bun server. |

### Phase 2: Bolt-On (Major Frameworks)

| Language | Package | Why |
|---|---|---|
| **Ruby** | `honest-type`, `honest-rails` | Rails is the canonical bolt-on target. Rack middleware is a natural fit. Large legacy install base hungry for modernization. |

### Phase 3: Expand

| Language | Package | Why |
|---|---|---|
| **PHP** | `honest-type`, `honest-laravel` | Laravel is the Rails of PHP. Enormous install base. PHP 8+ has Sets and first-class callables. Community wants legitimacy: this gives it to them. |
| **Elixir** | `honest-type` | Already functional, already honest by default. Small community but the loudest evangelists. Would validate the thesis from the other direction. |

### Phase 4: Stretch

| Language | Package | Why |
|---|---|---|
| **Go** | `honest-type` | Not dynamic, but deliberately simple type system. Go programmers already use map lookups as dispatch tables. honest-type would feel native. |

### Languages to Skip

- **Java, Kotlin, C#, and Swift:** These static, class-oriented languages are the subject of the critique rather than the target audience for ports.
- **Rust:** Rust already provides a strong static type system, so no runtime type port is needed.
- **Lua:** Because tables are Lua's sole data structure, Lua already behaves like a pure function-table language and warrants a note in *Type Magic*.
- **Dart:** Dart is heavily class-oriented and closely tied to a single vendor ecosystem.

### Package Name Availability (All Verified March 2026)

| Registry | Names Checked | Status |
|---|---|---|
| PyPI | honest-type, honest-py, honest-check, honest-test | All available |
| npm | honest-type, honest-js, honest-check, honest-test | All available |
| RubyGems | honest-type, honest-rails, honest-check, honest-test | All available |
| Packagist (PHP) | TBD | Not yet checked |
| Hex (Elixir) | TBD | Not yet checked |

---

## Reference Materials

This repository includes two reference directories:

- `honestcode/`: Companion website for *Honest Code* (landing page, chapter evidence, and testimonials).
- `honest-code-traces/`: Execution traces for all 13 chapters across 12 languages (Python, JavaScript, TypeScript, Java, C#, Kotlin, Swift, PHP, Ruby, Dart, C++, and Go), including the Dockerfile, generation harness, and raw results powering `honestcode.software`.

---

## Companion Specifications

The companion specs below extend and detail the framework and are canonical where they supersede this overview. Every module in the build order appears below except `parse`, which we specify in this document and in `specs/features/honest-parse.feature`.

### Code Quality Axis

- **`honest-code-principles.md`** documents twenty daily programming practices distilling the code quality axis.
- **`honest-persist-architecture.md`** specifies the language-agnostic `honest-persist` architecture—algorithms, data structures, and conformance requirements—so implementors can build a conformant port from it alone.
- **`honest-type-architecture.md`** specifies `honest-type`, covering the `classify()` algorithm, composed types, `Maybe` bindings, chain execution, fault semantics, and the conformance suite.
- **`honest-check-architecture.md`** specifies the complete rule set for the structural contract gate, including CLI, LSP, startup integration, and all `HC` and `HC-P` rules with algorithms.
- **`honest-design-architecture.md`** specifies the `.hd` architecture-declaration language—grammar, four-column model, IR reader, validator, and static diagram renderer (second in the build order after `parse`).
- **`honest-errors-architecture.md`** specifies the error report IR, normalizers (used by `observe`), environment behavior policy table (used by `alerts`), rate limiter, and email-body formatter.
- **`honest-gherkin-architecture.md`** specifies the BDD execution engine powering `honest-test`, including source IR, pattern compilation, step registry, execution model, and fault vocabulary.
- **`honest-rca-architecture.md`** specifies the causal-completeness solver applying apophasis to debugging—causal IR, evidence hashing, edge construction, fixpoint traversal, and attestations making fabricated root causes unrepresentable.
- **`honest-auth-architecture.md`** specifies the `AuthProvider` contract, provider registration, and boundary actor resolution (authentication only; teams keep authorization in ordinary business logic).
- **`honest-features-architecture.md`** specifies feature flags as a bounded vocabulary, flag state as data, handler tables, toggle APIs, and A/B middleware.
- **`honest-estimate-architecture.md`** specifies size, cost, and duration estimation from the `.hd` surface across three separate dimensions (authoring tooling outside the runtime build order).
- **`honest-test-architecture.md`** specifies the test harness, including auto-generated exhaustive tests, honesty checks, BDD runner, state-machine testing, and coverage and mutation adequacy gates.
- **`honest-state-architecture.md`** specifies the six kinds of state, the single-mutator law, and each kind's owning module (user state lives in `honest-DOM`; state machines live in `honest-type`), without introducing standalone primitives.
- **`honest-observe-architecture.md`** specifies event sourcing, SQL projections, OpenTelemetry export, and Honest Framework semantic conventions.

### Application Production Axis

- **`honest-components-architecture.md`** specifies the three-tier component hierarchy (atoms, molecules, organisms), language-agnostic interface contracts, and the Neonto principle (one component package emitting idiomatic target-language code with no runtime abstraction layer).
- **`honest-page-architecture.md`** specifies the base page contract: six required surfaces, bootstrap sequence, `honest-alerts` SSE wiring, CSS custom property tokens, dark mode switching, Jinja2 blocks, and `honest-py` intake integration.
- **`honest-DOM-architecture.md`** specifies client-side DATAOS (`collect()`, `apply()`, `observe()`) with reference implementations in `domx` and `stateless`.
- **`honest-alerts-architecture.md`** specifies actor-model message passing, mailbox projections, and the `send_and_wait()` coroutine primitive.
- **`honest-format-architecture.md`** specifies declarative value formatting: `hf-*` attribute grammar, format vocabulary, formatter contract, and the vocabulary manifest that `HC-REF004` validates against.
- **`honest-boot-architecture.md`** specifies the client bootloader and composition root (last in the build order), which scans declared `h*-` attributes, initializes owning modules, and rescans on HTMX swaps.
