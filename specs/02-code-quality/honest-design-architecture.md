# honest-design: Architecture Specification

**Version:** 0.1 (Draft) | **Date:** November 2026 | **Status:** Active | **Author:** Adam Zachary Wasserman

---

## 1. Purpose and Scope

`honest-design` defines the `.hd` format for declaring module architecture and provides the read path converting a `.hd` file into checkable data and a deterministic diagram. In a `.hd` file, you declare a module's types, functions and roles, orchestration chains, I/O boundaries, routes, and rendered surfaces independently of host language.

The read path runs four ordered stages over a `.hd` file and returns two outputs: a normalized IR and a list of validation faults.

1. **Parser:** `honest-parse` converts `.hd` text into a syntax tree and reports malformed syntax.
2. **Reader:** The reader walks the syntax tree and builds the language-agnostic IR as plain records holding types, chains, boundaries, and each declared function in named fields. Every downstream tool reads this IR directly.
3. **Validator:** The validator checks the IR against architectural rules and returns structured faults explaining each violation and its fix; an empty fault list confirms a clean module.
4. **Renderer:** The renderer reads the same IR to draw the four-column diagram (inputs on the left, orchestrators, pure functions in the middle, outputs on the right), keeping the diagram strictly consistent with the `.hd` file.

All four stages only read `.hd` input; the renderer draws a view of the IR rather than a separate artifact.

`honest-design` prevents **architectural drift**, where implemented code diverges silently from its intended module layout. Without a machine-readable `.hd` file, a pure function can acquire hidden I/O, an orchestrator can grow unstated branches, or a helper can go unreachable without any tool noticing. When programmers author `.hd` files explicitly, `honest-design` parses them into IR and `honest-check`'s conformance tier verifies source code against them. Programmers always author `.hd` files explicitly instead of reverse-engineering them from code.

Teams use `.hd` as authoring tooling when building the framework and its applications. Adopters never ship `.hd` as a runtime dependency; projects without `.hd` files simply skip conformance-tier checks.

### 1.1 What honest-design defines

`honest-design` provides four components:

- **The `.hd` format (§3, §2):** This spec defines the normative `.hd` grammar and semantics; every `.hd` producer conforms to it.
- **The reader (§5):** The reader parses `.hd` through `honest-parse`'s tree-sitter grammar and folds the parse tree into the normalized, language-agnostic IR (§4).
- **The validator (§6):** The validator checks well-formedness and architectural invariants over the IR for `honest-check`'s conformance tier.
- **The static renderer (§7):** The renderer converts IR into a deterministic, non-interactive four-column diagram.

### 1.2 Position in the build order

`honest-design` builds immediately after `honest-parse` and before `honest-type`:

```
parse                     the shared tree-sitter boundary (the one true leaf; hand-checked first)
design    → parse         the .hd layer: grammar, reader, validator, static renderer
type      → (nothing)     the type system — itself declared in .hd
...
```

See §11 for the full rationale. Because `honest-design` depends only on `honest-parse` (for parser machinery and the tree-sitter `.hd` grammar) and every subsequent module—including `honest-type`—declares its layout in `.hd`, `honest-design` builds ahead of them. We hand-author and hand-check the initial `.hd` files before the reader exists, just as we hand-check `honest-parse` first.

### 1.3 Reference implementation

We maintain the reference code in `python/honest-design/`, with the `tree-sitter-honest-hd` grammar hosted in `honest-parse`'s grammar table. Whenever `python/honest-design/` disagrees with this spec, this spec takes precedence.

---

## 2. The architectural model `.hd` expresses

Each `.hd` file describes a module laid out in **four columns**:

| Column | Contains | Declared as |
|---|---|---|
| 1. Input boundary | Routes, request intake, reads from outside the module | `boundary_in fn ... side_effect reads "..."` |
| 2. Orchestrators | Chains composing the pure pipeline and dispatching outputs | `orchestrator fn ... invokes ...` |
| 3. Pure functions | Pure transforms—recognizers, classifiers, folds | `fn ...` |
| 4. Output boundary | Writes to the outside world—responses, storage, events | `boundary_out fn ... side_effect writes "..."` |

Every declared function encodes its column through its **role keyword**: `boundary_in` (column 1), `reader` (column 1), `orchestrator` (column 2), `fn` (column 3), and `boundary_out` (column 4). Both the validator and `honest-check` enforce these roles: a pure `fn` performing I/O or an `orchestrator` bypassing boundaries fails the gate.

Each role has distinct `side_effect` rules. The validator emits `impure_pure_function` whenever a plain `fn` declares any `side_effect`. `boundary_in` and `boundary_out` name the external sides they read or write, and `reader` names the external source it pulls from (placing it in column 1). An `orchestrator` may declare `store:<name>`—and only an orchestrator may do so, because it holds step outputs between calls (§3.2, `store`). `honest-check`'s code-level rules handle any other side effects on orchestrators (§6).

Libraries publish pure import surfaces via explicit `entry` or `export` lines on plain `fn` declarations. The reader still parses the retired `edge` keyword so the validator can emit migration diagnostics (§6).

Alongside functions, `.hd` names the records moving between columns and the external sources read into them:

- A **type** defines the shape values must match: a record of named fields, a union of alternatives, or a closed vocabulary of strings (§3).
- A **data structure** is a named record type (such as a request, result, or row) reused across column signatures so every reader sees what passes between columns.
- A **source** is an external dependency pulled by a function instead of passed as an argument (such as a clock, database schema, file, or environment variable). Each `reader` names its source, and the orchestrator invokes the `reader`.

### Declared UI surfaces

A page contract specifies which UI surfaces it renders and in what order. Using a `surfaces` block makes that order explicit in `.hd` so `honest-check` can verify element IDs in rendered templates against the `.hd` file.

### One-way column flow

Requests enter at column 1, flow through orchestrators in column 2, pass through pure transforms in column 3, and leave through column 4. We enforce two directional invariants:

1. **An output boundary is a terminus:** A `boundary_out` may call pure helpers and other output boundaries, yet it may never invoke an orchestrator, a chain, or an input boundary. If column 4 called back into the interior, it would create cycles and break the finite-testability guarantee of a one-way pipeline.
2. **A pure function never reaches a boundary:** Column 3 calls neither column 1 nor column 4; a pure function invoking a boundary performs indirect I/O (the cross-call counterpart of `HC-P004`).

The validator emits `column_direction` for either forbidden call across direct `invokes` and invoked `dispatch` handlers. Because consecutive links in a `chain` are ordered steps run by an orchestrator, chain adjacency does not mean one link invokes the next. At the `Formal` adoption tier (`honest-formal-method.md`, `honest-check-architecture.md`), `HC-P004` closed-world Pure Kernel mode and `HC-R007` enforce non-reachability, transitive call-target closure, and exact call-graph bijection directly over host source code.

The four-column model is language-agnostic. Teams share the exact same byte-identical `.hd` file across Python, JavaScript, Ruby, PHP, Elixir, and Go (framework spec, "Same engine, same grammar, same files"); language adapters change only the code emitted into each column.

---

## 3. The `.hd` grammar

`.hd` is a declarative, indentation-scoped format. A **module file** declares one `module` and its parts, indented beneath it. Two **workspace files** sit above the modules and declare cross-cutting `rule`s and runtime `flow`s (§3.3). `#` begins a line comment. The grammar carries no control flow and no expressions beyond type references: `.hd` states structure, it does not compute.

### 3.1 A module file

```hd
module honest-type

  layer foundation
  version "1.4.0"
  note "the type layer: it recognizes tokens, composes vocabularies, and classifies input into a dispatch-ready manifest."

  # Living-spec examples, each bound to a chain.
  example classify_email of classify_pipeline = "classify_token('alice@example.com', vocab); recognizer 'email' matches; resolve_bindings maps 'email' to slot 'user_email'; ticket emitted."

  # Dispatch table: key -> handler.
  dispatch reject_emitters = { "rejection" -> emit_rejection, "fault" -> emit_fault }

  # Types: scalar aliases, generics, and records.
  type Recognizer = Callable<str, bool>
  type Ticket = {
    kind: str
    value: str
    slot: str
  }

  # Bounded recognizer sets (members optionally carry a description),
  # and vocabularies composed from them.
  set format_name = { "currency", "number", "percent", "date", "phone", "duration" }
  set order_state = { "pending" : "Awaiting payment.", "paid" : "Awaiting fulfilment." }
  vocabulary format_vocab = { format_name, currency_code, style_name }

  # Column 1 — input boundary: reads the outside world.
  boundary_in fn extract_http_tokens : (request: Request) -> list<str> side_effect reads "HTTP"

  # Column 2 — orchestrator: runs chains, invokes other declarations, and returns the faults they return.
  orchestrator fn classify_and_dispatch : (tokens: list<str>, vocab: Vocabulary) -> Manifest | Fault invokes classify_pipeline, classify

  # Column 3 — pure function.
  fn classify_token : (token: str, vocab: Vocabulary) -> Ticket

  # Column 4 — output boundary: writes the outside world.
  boundary_out fn emit_manifest : (manifest: Manifest) -> Response side_effect writes "memory"

  # Chain: ordered function composition.
  chain classify_pipeline = classify_token -> resolve_bindings
```

A module may also declare `route "METHOD /path" -> fn` (an input-boundary route binding) and `html_attr "attr" "description"` (a declared client-side attribute, e.g. `hs-event`).

### 3.2 Declaration reference

| Form | Declares |
|---|---|
| `module <name>` | One module per file, serving as the unit of editing and diagramming. |
| `layer <name>` | The module's architectural tier (`foundation`, `correctness`, `tooling`, `domain`, and so on). |
| `version "<text>"` | An optional free-text label chosen by the author; `honest-design` preserves it verbatim without parsing or ordering it, and omits any hand-typed date because git history tracks modification dates reliably (§3.2.1). |
| `env <NAME> : <type>` | An environment variable read by the module. Write a union with `Absent` when the variable is optional so reading boundaries handle absence, or a bare type when required. Readers declare `side_effect reads "env:<NAME>"`. |
| `inputs = { "side" : "description", ... }` | Closed list of external sides the module reads (`HTTP`, `clock`, `file`, and so on). Any unlisted side named by a boundary triggers a fault; `env:` targets are closed by their own `env` declarations. |
| `outputs = { "side" : "description", ... }` | Closed list of external sides the module writes. `reads_writes` sides appear in both `inputs` and `outputs`. List `DOM` once here while `surfaces` enumerates its elements; `store:` targets stay outside because they belong to module memory. |
| `store <name> = <fn> "<why>"` | Inter-call cache holding outputs of a plain pure `<fn>` keyed by its arguments, so `<fn>` must be a plain `fn` and the string records the measured rationale. Only an `orchestrator` may declare `side_effect reads_writes "store:<name>"`. |
| `type <Name> = <expr>` | Named type alias, generic (`list<T>`, `dict<K,V>`, `set<T>`, `Callable<...>`), scalar (`str`, `int`, `bool`, `void`, `any`, `handle`), record (`{ field: type ... }`), or union (`Manifest \| Fault`). Reference types from other modules by name without redeclaring them. Use `handle` for opaque external handles (driver connections, file handles) passed through without inspection; use `any` only for genuinely undecided types (banned at the `Formal` tier). |
| `set <name> = { "a", ... }` | Closed set of string literals; optional descriptions follow `"member" : "description"`. |
| `surfaces <name> = [ "id" as <element>, ... ]` | Ordered list of UI surface IDs and elements rendered by the module, written with square brackets because order is normative. |
| `vocabulary <name> = { set, ... }` | Vocabulary composed from closed sets; `honest-test` builds exhaustive test spaces from its Cartesian product. |
| `type <Name> = foreign "<source>"` | Externally owned type whose fields this module does not copy (for example, tree-sitter syntax nodes returned by `honest-parse`). Foreign types skip field-card checks, allow consumer inspection unlike `handle`, and omit versions because lockfiles own dependency versions. |
| `dispatch <name> = { "k" -> handler, ... }` | Dict-dispatch table replacing `if`/`elif` chains. |
| `dispatch <name> = { "k" -> handler from <field>, ... }` | Dispatch table where optional per-entry `from <field>` narrows each handler's input to the specific field it reads. |
| `example <name> of <chain> = "..."` | Living-spec example bound to a chain. |
| `boundary_in fn <name> : (args) -> ret side_effect reads "<source>" [raises <faults>]` | Column 1 door invoked by the outside world and never called from inside the module. It invokes its orchestrator or heads a chain to it, and declares `raises` when it must abort startup. |
| `reader fn <name> : (args) -> ret side_effect reads "<source>"` | Column 1 program-initiated read (clock, file, or environment). Orchestrators invoke it; it invokes nothing and heads no chain. |
| `orchestrator fn <name> : (args) -> ret invokes <list>` | Column 2 coordinator that runs chains, names what it invokes, propagates `Fault` in its return union (`-> Manifest \| Fault`), and serves as the single mutator applying pure step returns (`honest-state-architecture.md` §1.2). |
| `fn <name> : (args) -> ret` | Column 3 pure transform that returns faults in its return union and never raises. |
| `boundary_out fn <name> : (args) -> ret side_effect writes "<sink>" [raises <faults>]` | Column 4 output boundary naming what it writes and any faults it throws. |
| `chain <name> = a -> b -> c` | Ordered pipeline of functions. |
| `expose <kind> <name>` | Live artifact exposed to `honest-test` (`kind` in `machine`, `schema`, `component`, `provider`, `gate`), resolved by the runner (`honest-test-architecture.md` §11.1). |
| `route "METHOD /path" -> fn` | HTTP route binding at an input boundary. |
| `entry "<callsite>" -> fn` | String-identified entry point (decorator, context manager, or middleware hook) targeting a function. |
| `entry "export <python_package>" -> fn` | Published Python input boundary or pure function in a boundaryless module. The package `__init__.py` must list `<fn>` in a literal `__all__` bound to a function defined in that distribution, establishing a public entry even without a workspace importer (unlike `import`, which requires an active importer). |
| `entry "internal <declaration>" -> fn` | Admits a named sibling declaration in the same distribution to call a plain pure `fn`; `honest-check` verifies shared distribution ownership and the qualified call. |
| `entry "import:<helper>" -> fn` | Admits conformance files within `<package>/conformance/` to call a module-level `boundary_in` owned by `<package>/conformance/<helper>.py` (`<helper>` must be a single module name; dotted names or paths stay unchecked host-loop forms). `honest-check` accepts the entry when another file in `<package>/conformance/` imports `<name>` via `from <helper> import <name>` (aliased or not) or re-imports a verified alias, rejecting relative imports, bare `import <helper>`, self-imports, or imports from `src/` or other packages. Production doors use `export` or `import <package>` instead. |
| `pure_call "<module>.<function>"` | Repeatable annotation for an in-process call to a plain side-effect-free `fn` in another boundaryless module. Any role may carry it; the reader preserves occurrences in source order in `Function.pure_calls` (omitted when unused), and `honest-check` resolves them across modules. |
| `html_attr "attr" "desc"` | Declared client-side HTML attribute. |
| `awaited` | Function annotation marking an async contract that callers must await; `awaited` propagates upward along every fault-carrying edge out to the door. |
| `note "..."` | Retained one-line description at module scope, trailing a `type`, `env`, `set`, `vocabulary`, `dispatch`, or `chain`, or among function annotations. Renderers display notes on system and module cards, while `#` comments stay in source and never enter the IR. |

Write function signatures as `: (name: type, ...) -> ret`. `side_effect reads "X"`, `writes "X"`, or `reads_writes "X"` names an external side (`HTTP`, `DOM`, `filesystem`, `network`, `localStorage`, `stdout`, `database`, `env:<NAME>`, `store:<name>`, or another module such as `honest-observe`), and a function may list more than one. `invokes` lists every chain and function called by an orchestrator or boundary. `raises` lists bare (`no_transition`) or quoted (`"alert.delivery_failed"`) fault codes thrown by a `boundary_in` or `boundary_out`; any other role using `raises` triggers `raises_outside_boundary` because interior functions return faults as data. Adding `from <field>` on a dispatch entry narrows that handler's signature to the exact field it inspects.

### 3.2.1a A cross-module pure dependency

Modules couple to sibling workspace modules in two ways. When the callee performs I/O, you declare a side-effect seam (`reads "honest-parse.parse_source"`, §3.2). When you call a pure function owned by another module (for example, `honest-observe`'s emit path calling `honest-type.is_fault`), you declare a cross-module pure dependency instead of mislabeling it as I/O.

Annotate each calling function with `pure_call "<module>.<function>"` (§3.2). `honest-check` resolves `pure_call` targets across declarations (`HC-REF006`, `HC-REF007`) and accepts a resolved `pure_call` as satisfying the dependency in the package manifest under `HC-REF012`, matching how side-effect seams satisfy I/O dependencies. For instance, `honest-observe`'s `emit` and its three envelope builders carry `pure_call "honest-type.is_fault"` so `HC-REF012` verifies the dependency on `honest-type`.

You declare `pure_call` per call site rather than once at module scope, letting `HC-REF012` gather target modules from resolved function annotations without adding new module-level syntax. The `edge` role remains retired.

Under `HC-REF012`, `honest-check` verifies that every `pure_call` target exists, is a plain pure `fn` without side effects, and is published via a valid `entry` or `export`. Boundaryless libraries follow this exact same rule: having no I/O doors never exposes unexported internal helpers to external `pure_call` references.

To expose a pure `fn` solely to a sibling module inside the same distribution, add an `internal` entry naming the admitted declaration. The caller still writes the qualified `pure_call`, `honest-check` verifies shared distribution ownership, and no external distribution gains access.

### 3.2.1 A declaration's version, and why its date is not declared

You may add an optional `version` string (such as `"1.4.0"`), and `.hd` omits any date field. `honest-design` preserves `version` verbatim without parsing or ordering it, matching `note`. Because hand-typed dates go stale whenever someone edits a file and forgets to update the timestamp, tools read modification dates from git history—the last commit touching the `.hd` file plus a dirty marker for uncommitted edits—which the architecture explorer displays beside `version`.

### Ordered field provenance

While `invokes` declares reachability, a module can also declare named incoming execution paths as `ordered_path <name> = [read_page, assemble fills {title, html}, render from page.html]`. Each step names a function in the module in execution order. By default, a consumer requires every non-optional field of each local record in its parameters; adding `from <parameter>.<field>` narrows one record parameter to a single required field while leaving other parameters unchanged. Fields with a top-level `NOTHING` or `Absent` arm may be missing, and `any` fields do not affect sibling fields.

Every `boundary_in` or `reader` returning a local record supplies all of its fields. Any other producer can guarantee a full record with the step suffix `whole`, or guarantee specific fields with `fills {<field>, ...}` when its sole successful return arm is one local record (`Fault` ends the success path; multi-arm non-fault unions grant no automatic record proof). Each path starts empty, accumulates bindings in one slot per record type after each producer step, and must produce every required field before reaching the consumer. When multiple alternative paths reach a common consumer, the validator checks each path independently so every required field must be bound on every path.

The validator emits `missing_path_field` (with `consumer`, `record`, `field`, and `path` in `detail`), `invalid_ordered_path_step` (with `path` and `function`), and `duplicate_ordered_path` (with `path`). Modules omitting `ordered_path` keep their standard reachability checks and IR layout.

### 3.3 Workspace files

Two workspace-level files describe cross-module rules and runtime flows:

- **Rules (`rules.hd`):** `rule <ID> = "..."` states a global rule enforced by `honest-check`; `rule <ID> on <module> = "..."` scopes it to one module. Diagrams display the short statement while `honest-check-architecture.md` holds the full specification.
- **Flows (`flows.hd`):** `actor <name>` defines a non-module runtime participant (`browser`, `htmx`, `sse`) rendered as a pill node, and `flow <name> in <group> = a -> b -> c` records a runtime call sequence grouped under `browser`, `server`, `startup`, or `tooling`. Flows capture runtime call order rather than static type dependencies.

---

## 4. The intermediate representation (IR)

The reader folds the tree-sitter parse tree into a normalized, language-agnostic IR consumed by the validator, renderer, and `honest-check`'s conformance tier so no downstream tool touches tree-sitter nodes directly.

```
Module   = { name, layer, version, note, envs, stores, inputs, outputs, surface_declared, types, sets, vocabularies, dispatches,
             surfaces, functions, chains, exposes, examples, routes, entries, html_attrs }
             # exposes: [ { kind, name, note } ], the state machines, schemas, components, providers
             #   and gates the module presents to the honest-test runner (honest-test-architecture.md §11.1).
             # surfaces: [ { name, members } ], members [ { id, element } ] in declared order,
             #   because that order is the contract. Distinct from `surface_declared`, the boolean
             #   saying whether the module closed its world with an inputs/outputs block.
Env      = { name, type }         # type: a union with Absent when the variable may be missing
Store    = { name, fn, why }      # fn: the pure function whose answers are held, by its arguments
Function = { name, role, params, ret, side_effects, invokes, raises, column, note, awaited }
             # note: the declaration's note, "" when it has none; also on Module, TypeDecl, Env, SetDecl, Vocabulary, Dispatch, Chain
             # awaited: false when the word is absent. Absence alone cannot tell a function nobody awaits from one whose author had no word for it, so honest-check HC-R003 verifies it against the code: an async def declared without the word, or the word on a plain def, is a fault. The default is verified, not assumed.
             # role: "boundary_in" | "reader" | "orchestrator" | "fn" | "boundary_out"
             # params: [ { name, type } ] ; ret: type (possibly a union)
             # side_effects: [ { direction: "reads"|"writes"|"reads_writes", target } ]
             # invokes, raises: [ name ]
Chain    = { name, links }        # links: [function name], in order
Route    = { method, path, fn }
Example  = { name, chain, text }
```

Two workspace files fold into their own IR: `Rule = { id, module, statement }` (module is null for a global rule) and `Flow = { name, group, steps }` with `Actor = { name }` for the non-module participants.

The reader derives `column` directly from the role keyword: `boundary_in → 1`, `reader → 1`, `orchestrator → 2`, `fn → 3`, `boundary_out → 4`. It parses legacy `edge` at column 1 solely so the validator can reject the withdrawn role. Because the reader sets `column` once, the renderer and validator always agree on function placement, and the IR stays byte-stable across every target language.

---

## 5. The reader (source → IR)

The reader is pure over the parse tree; it performs I/O only when loading `.hd` files at the boundary, and runs parse, walk, and fold purely over inputs:

- **Parse:** The reader calls `honest_parse.parse(source, "hd")` using `tree-sitter-honest-hd` in `honest-parse`'s grammar table (§9.1) rather than touching tree-sitter directly.
- **Fold:** The reader walks the tree and builds the IR via dict-dispatch on node type, with one handler per declaration kind so you add new syntax by adding a handler row.
- **Faults as data:** On malformed `.hd` syntax, the reader returns a `Fault` in the shared `Result` shape. It preserves all syntactically valid type names for the workspace type resolver (§6).

The reader skips cross-module resolution and invariant checks so syntactically valid files still yield an IR that the validator can diagnose.

---

## 6. The validator

The validator is a pure function `Module (IR) → [fault]` where an empty list means a valid module. Its per-module pass enforces every invariant decidable from one module's IR (the `.hd` duals of `rules.hd`):

- **Chain links and entry targets:** Every chain link must name a declared function (`unknown_link`; dual of `HC001`), and every `route` and `entry` must target a declared function (`unknown_target`; input-boundary dual of `HC001`).
- **Unique names:** Every module must use unique names within each declaration kind—functions, types, sets, chains, vocabularies, and envs (`duplicate_name`; duals of `HC004`/`HC005`/`HC006`).
- **Fault propagation:** Callers must include `Fault` in their return union whenever a callee along `invokes`, an invoked `dispatch` handler, or a preceding `chain` link can return `Fault` (`fault_swallowed`). A caller invoking a dispatch table inherits every handler's return union because any arm may execute.
- **Closed layer vocabulary:** Each module must declare one `layer` from the closed ordered list `LAYERS`: `foundation`, `correctness`, `data`, `domain`, `application`, `ui`, `tooling` (any other word triggers `unknown_layer`). `correctness` holds verification, testing, declaration, BDD, and error-policy tools beneath the pure `foundation` substrate. System renderers draw layer bands in this exact top-to-bottom order.
- **Side strings vs. module seams (colon before dot):** The reader parses `side_effect` targets with colon taking precedence over dot:
  - A **colon** splits a side kind from a free-form target name (`env:DATABASE_URL`, `store:cache`, `file:design/data`, `HTTP:studio.local`), keeping everything after the first colon (dots, slashes, extra colons) inside the target name.
  - A **dot** in a colon-free target marks a cross-module seam (`reads "honest-parse.parse_source"`), which the reader splits into `module` and `door`.
  - For colon-qualified, dotless, or multi-dot targets, the reader sets both `module` and `door` to `""` (never `null`).
- **Terminology for external surfaces:** A **side** is an external resource a module reads or writes, a **kind** is the closed keyword before any colon, the **world** is all sides a module touches, a **door** is a callable `boundary_in`, and a **seam** is a declared call into another module's door. An **ambient** side (such as `clock` or `stdout`) lets multiple modules access it without coupling. **Families** group kinds for display, while modules always write a kind.
- **Closed side-kind vocabulary (`KIND_FAMILIES`) and `given`:** The validator enforces closed side kinds from `KIND_FAMILIES` alongside `LAYERS`, emitting `unknown_side_kind` for unknown kinds:
  - Modules write specific kinds rather than families so two modules touching `file:design/data` always match instead of splitting across `file:` and `persistence:`.
  - `HTTP` and `database` require a non-empty name (`side_name_required`), such as `HTTP:studio.local` or `database:mockument`.
  - When a target name is unknowable until runtime (passed via argument, connection handle, injection, or deployment), write `given` (`database:given`, `file:given`, `HTTP:given`). Two `given` sides never match under `HC-REF009`; any module knowing its concrete target at declaration time must name it explicitly rather than writing `given`.
  - **Family mapping (`KIND_FAMILIES`):** Renderers read `KIND_FAMILIES` to show full paths on system maps (`file:design/data` displays as `OS, persistence / file / design/data`). The one-to-many mapping assigns:
    - **OS:** `clock`, `random`, `signal`, `env`, `process`, `file`
    - **console:** `stdin`, `stdout`, `stderr`, `argv`, `exit`
    - **persistence:** `database`, `cache`, `index`, `file` (`file` belongs to both OS and persistence)
    - **network:** `HTTP`, `socket`, `DNS`, `mail` (HTTP sessions and SSE streams both use `HTTP:<host>`)
    - **API:** external third-party services (`API:stripe`)
    - **messages:** queues or logs read by another process (`messages:inbox`)
    - **browser:** `DOM`, `localStorage`, `sessionStorage`, `cookies`, `history`, `clipboard`
    - **device:** `camera`, `microphone`, `screen`, `location`, `serial`
    - **identity:** `keychain`, `secrets`, `token` (distinct from `env` because secret managers are called services rather than launch-time environment variables)
  - **Ambient vs. named coupling:** Bare kinds without `:name` are ambient and couple no modules. Named sides (`kind:name`, excluding `:given`) couple modules sharing the same name, which `HC-REF009` flags. Both the System Map and `HC-REF009` consume the shared coupling predicate from a boundaryless side-policy module in `honest-design` (re-exported by the validator for compatibility).
  - **Excluded names and initiation direction:** `KIND_FAMILIES` excludes `caller`, in-process libraries like `tree-sitter`, and inbound runtimes like `HTMX`. Place outbound resources pulled or pushed by the module (`reader`, `boundary_out`) in `side_effect`, and place inbound runtimes calling into the module on `entry` or `route` (such as `entry "htmx:afterSwap"`). System renderers point inbound caller arrows into the module and outbound side arrows outward to edge cards.
  - **Library examples:** `honest-persist` declares `database:given` and `honest-page` declares `HTTP:given` because both learn targets at runtime. `honest-alerts` declares every concrete side it touches (clock, random, `honest-persist` queue, `honest-observe` log, network channel) directly on its boundaries instead of hiding them inside a bundled runtime object. `honest-parse` touches no external side (tree-sitter is an in-process library) and publishes its pure surface imported via `honest-parse.parse_source` by `honest-design`, `honest-check`, and `honest-test` (which avoids `HC-REF010`'s single-caller fold warning).
- **Cross-module seam resolution:** Single-module `validate` inspects only local declarations; callers name a callee's door while callees never list callers. `honest-check` resolves workspace seams (`HC-REF*`) and reports two distinct errors: naming an undeclared door, or targeting a declared function other than a `boundary_in`.
- **Seam responsibility and `reach`:** When a function lists another module or door in `side_effect`, it declares only that it makes the call; the callee owns everything past its door rather than accumulating transitive writes onto the caller. For visibility, `reach` lists the sides a door touches directly and through seams alongside the count of unfollowed seams so missing files never look like zero reach. `reach` is purely informational—it produces no verdict, has no threshold, and runs outside any gate. When a matching module file is present, `reach` recognizes bare module seams without `.door` and fans across every door of that module (counted separately); writing `.door` identifies a seam unambiguously even without the target file in hand.
- **Boundary exception discharge:** Inside chains, pure helpers and orchestrators must return faults as data. Only `boundary_in` and `boundary_out` may throw exceptions and declare `raises`, which discharges `fault_swallowed` for their callees (for example, when a startup door must abort server boot).
- **Local `Fault` record shape:** Whenever a module defines and returns a local `Fault` type, it must be a record with at least two fields (`fault_shape`). Explicit `foreign` `Fault` types leave field shape checks to their named owner while still participating in `fault_swallowed`.
- **Honest-design fault format:** `honest-design` constructs every fault using the six-field record of `honest-type` §13.2 with an empty `results` list.
- **Async propagation (`awaited`):** Whenever a callee carries `awaited`, every caller reaching it via `invokes`, invoked `dispatch` handlers, or `chain` links must also carry `awaited` (`unawaited_caller`). A pure `fn` may carry `awaited` when awaiting injected callables (such as `honest-type`'s `execute_chain_async`) without breaking purity. `honest-check` `HC-R003` verifies that `.hd` `awaited` flags match `async def` definitions in code.
- **Opaque handle protection (`handle_read`):** No plain `fn` may name `handle` or a `handle` alias directly in its signature (`handle_read`). A pure `fn` may carry records enclosing a handle, while an `orchestrator` may name and bundle handles directly without letting pure helpers inspect them.
- **Closed boundary surface:** Every module containing boundaries must include `inputs` or `outputs` (even an empty `{ }`), or the validator emits `surface_undeclared`. Every read side must appear in `inputs`, every written side in `outputs`, and every `reads_writes` side in both (`surface_unknown`), while unused listed sides trigger `surface_unused`. Any `boundary_in` or `reader` reading nothing, or any `boundary_out` writing nothing, triggers `boundary_without_surface`. A `boundary_in` cannot accept a parameter whose type a local `reader` already returns (`door_takes_readable`).
- **Stores:** Every `store` must cache a plain `fn` (`store_of_impure`), every `store:<name>` target must name a declared store (`unknown_store`), and only an `orchestrator` may touch a store (`store_not_orchestrator`; a plain `fn` touching one already raises `impure_pure_function`).
- **Door and reader call discipline:** No internal `invokes` or non-initial chain link may call the module's own `boundary_in` (`door_called`), and no `reader` may invoke anything or head a chain (`reader_calls`).
- **Environment variables:** Every `side_effect reads "env:<NAME>"` must match a declared `env` (`unknown_env`).
- **Pure function isolation:** Plain `fn` declarations never carry `side_effect` (`impure_pure_function`). Only `boundary_in`, `boundary_out`, and `reader` name external sides, while `orchestrator` names `store:<name>` (with `honest-check` handling any other orchestrator side effects at code level).
- **Withdrawn `edge` role (`edge_role_withdrawn`):** The validator rejects `edge` with `edge_role_withdrawn` (category `server`, `detail.function` naming the offending function). Every valid function must be a boundary for external I/O, an orchestrator joining boundaries and pure helpers, or a pure `fn` called by an orchestrator or another pure `fn`. Migrate legacy `edge` items by moving multi-module helpers into a dedicated utility module, moving single-caller helpers into that caller as plain `fn`, and deleting unreferenced ones. The reader parses `edge` only to emit this diagnostic (alongside any legacy side-effect or handle-read faults).
- **Door-to-orchestrator hand-off (`door_orchestrator`):** Every `boundary_in` must hand input to exactly one `orchestrator`, either via direct `invokes` or by heading a chain to it (`door_orchestrator`). Boundaryless pure libraries omit doors and publish their pure API via explicit `entry` or `export` lines on plain `fn` declarations.
- **Required function notes (`missing_note`):** Every function must carry a non-empty `note` (`missing_note`) so downstream tools display its domain summary directly; the validator checks presence only.
- **Boundary input validation in `honest-design`:** `read_hd` rejects non-text input with `hd_source_not_text` and syntax-error trees with `hd_syntax_error`; `validate` rejects non-module documents with `not_a_module`.
- **UI surfaces (`duplicate_surface`, `empty_surfaces`):** Every surface ID in `surfaces` must be unique (`duplicate_surface`) and non-empty (`empty_surfaces`). `honest-check` verifies rendered templates against the declared sequence just as `HC-REF001` resolves actions against routes.
- **Dispatch projections (`unknown_projection`, `projection_mismatch`):** Every `from <field>` clause on a dispatch entry must name an existing field on the caller's input type (`unknown_projection`), and its handler must accept one parameter of that exact field type (`projection_mismatch`), locating the caller through `invokes`.
- **Formal-tier completeness (`untyped_any` and closed `fault`/`emits` clauses):** At the `Formal` adoption tier (`honest-formal-method.md`), any `type`, parameter, return type, or record field using `any` emits `untyped_any`—programmers must type external opaque objects as `handle` (if uninspected) or `foreign "<source>"` (bounded to boundaries). Every function constructing a `Fault` directly (not solely via pass-through) must declare its `fault` clauses with exact `code`, `category`, and closed `detail` keys (and emitted events with closed `payload` keys) so `HC-R009` can verify complete contracts.

The per-module pass deliberately defers three checks to wider scopes:

- **`unknown_type`:** The workspace type resolver owns cross-module type resolution; the reader preserves every type name for the workspace pass below.
- **`unreachable_role`:** Reachability spans dispatch handlers, boundary and orchestrator roots, cross-module calls, and helper chains omitted from `.hd`, so `honest-check` enforces it at code level via `HC-R001`.
- **Chain type-flow and orchestrator I/O splits:** Adjacent chain links often change shape (such as `list<T>` feeding a per-element `T` link), and some corpus orchestrators legitimately declare a `side_effect`; `honest-check`'s code-level rules verify both semantically.

The workspace type resolver resolves every named type in a module, including types nested inside compound generics or unions. It checks built-in names, local module types, explicit `foreign` types, and in-scope sibling types regardless of declaration order, matching names verbatim. `NOTHING` and `Absent` serve as the absence atoms.

The workspace caller passes each file's declaration identity and reachable scope to the resolver. Two files sharing a module name keep distinct identities; when multiple eligible nonlocal modules export the same type name, the resolver returns all candidate owners for disambiguation.

In a complete workspace scope, any undeclared non-built-in type emits `unknown_type` at the referencing site. In a partial scope, the resolver preserves unresolved names for a full-workspace run, letting the caller decide how to handle findings.

Run the workspace resolver via `uv run --project python --package honest-design python python/check-workspace-types.py python`, passing the directory holding the full inventory of declarations. The script reads `honest-*/honest-*.hd` and their package manifests, identifying each module by relative path in the workspace and ordinal. Each scope includes its own names, sibling modules in its distribution, and direct workspace dependencies from its manifest (excluding transitive or unrelated packages), plus the built-in scalars and generics in §4. The script prints JSON containing the resolver's three lists and exits `1` on unknown or ambiguous references, or `2` with a diagnostic on an absent, empty, unreadable, or unparsable inventory. Both per-module `validate` and the commit hook keep their existing entry points, and callers with partial inventories pass that flag directly to the pure resolver.

`honest-check`'s **conformance tier** consumes this IR and fault set to verify code against `.hd` files, whereas `honest-check`'s universal tier depends only on `honest-parse` and runs without `.hd`.

---

## 7. The static renderer (IR → the 4-column diagram)

`render(module)` is a pure, deterministic function `Module (IR) → Diagram` with no interaction, layout randomness, or external state. It places each function in its derived `column`, labels boundaries with their declared `side_effect` targets, and draws chains as directed edges between adjacent links. `Diagram` stores four columns of placed nodes plus chain edges—the canonical four-column view used by the repository explorer (framework spec, "Framework-author view"). Presentation layers serialize `Diagram` to SVG and overlay `flows.hd` runtime edges across `actor` and module nodes on top.

The renderer works strictly one way: it renders a `.hd` IR without modifying `.hd` files.

---

## 8. Relationship to other modules

- **`honest-parse`** hosts `tree-sitter-honest-hd` in its grammar table alongside Jinja and CSS (§9.1); `honest-design` reads exclusively through `honest-parse` as its sole upstream dependency.
- **`honest-check`** consumes `honest-design`'s IR in its conformance tier to verify code against `.hd` files; `honest-check`'s universal tier boots earlier on `honest-parse` alone.
- **`honest-type`** declares itself in `.hd`: its recognizers, vocabularies, and chains map directly to `set`, `vocabulary`, `type`, `fn`, and `chain`, while state machines use `type` records plus transition functions (as in `honest-state.hd`).
- **Framework modules** all ship `.hd` files authored spec-first, which downstream verification gates read directly.

---

## 9. Bootstrapping and grammar ownership

### 9.1 The tree-sitter `.hd` grammar

`honest-parse` owns every tree-sitter grammar in the framework, so we build and validate `tree-sitter-honest-hd` inside `honest-parse` using the same grammar-build recipe used for `tree-sitter-honest-jinja`. Adding `tree-sitter-honest-hd` to `honest-parse`'s grammar table is the prerequisite before `honest-design` can parse `.hd` files.

### 9.2 The seed

We hand-author and hand-check the `.hd` format and initial `.hd` files before the reader automates validation—mirroring how we hand-check `honest-parse` first. Modules stand up in four steps:

1. Build `honest-parse` (the shared tree-sitter boundary).
2. Add `tree-sitter-honest-hd` to `honest-parse`.
3. Build `honest-design`'s reader, IR, validator, and static renderer against `honest-parse`.
4. Author every subsequent module with its `.hd` file and verify it with `honest-check`'s conformance tier.

---

## 10. Conformance

`honest-design` must pass the same five gates as every framework module:

- **`honest-check` clean:** We write the reader, validator, and renderer as Honest Code using dict-dispatch folds, pure helpers, and I/O solely at the file-read boundary.
- **Full coverage:** The test suite achieves 100% line and branch coverage.
- **Portable value oracle:** `conformance/suite.json` pairs `.hd` inputs with expected IR and validator fault sets so any target-language implementation verifies against the same file.
- **Generative laws:** `conformance/laws_hd.py` verifies IR round-trip stability, fault-as-data on every malformed input class, and total column derivation across generated `.hd` inputs.
- **Feature coverage:** Every reader, validator, and renderer function has at least one Gherkin scenario (more where it branches).

---

## 11. The build-order decision

We place `honest-design` at **position 2, immediately after `honest-parse` and before `honest-type`**, for two reasons:

- **Dependency order:** `honest-design` depends only on `honest-parse` for tree-sitter parsing and its `.hd` grammar, and has no dependency on `honest-type`.
- **Architectural order:** Every subsequent module—including `honest-type`—declares its structure in `.hd` so `honest-check`'s conformance tier can verify code against `.hd` from the start.

While `honest-parse` builds first as the shared parser leaf, we author and check `.hd` declarations before module code so every module's architecture precedes its implementation.
