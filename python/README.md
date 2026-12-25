# Honest Framework — Python reference implementation

**Honest Framework adds a verification discipline inside the web or backend framework you already use.**

Keep Rails, Django, FastAPI, or Spring for HTTP routing and persistence. Move your domain code out of stateful model classes and framework callbacks into plain pure functions and closed lookup tables, and let the verification gate enforce purity, live exhaustive path execution, 100% coverage, and source mutation adequacy on every commit. You audit flat tables instead of hidden callbacks, and your domain tests run without a database.

This directory holds the active Python reference packages for Honest Framework. We organize them as a `uv` workspace with one shared virtual environment and lockfile, where each `honest-<name>/` directory publishes independently and implements one specification module.

The docs under `../specs/` serve as the normative source of truth. We keep the flow one-way (**spec → implementation → conformance**): whenever Python code here disagrees with `../specs/`, we fix the Python package to match the spec.

## Two ways to read this directory

Most Python packages built so far form the **substrate** — the type system, declaration parser, structural checker, live test generator, and core infrastructure under the application tier. Pick the path matching your goal:

- **If you want to use Honest Framework in an app**, start with [`honest-check/README.md`](honest-check/README.md). The upper-layer UI packages (`components`, `dom`, `page`) live primarily in JavaScript or are still evolving, so `honest-check` is the main Python package you run directly on your codebase today.
- **If you want to contribute to the framework itself**, start with [`CONTRIBUTING.md`](CONTRIBUTING.md) to learn how we add rules, build modules, and run the gates.

## Core packages

The table below lists the core Tier 2 substrate packages and the first Tier 3 application package (`honest-alerts`). The workspace also includes companion packages such as `honest-design`, `honest-rca`, `honest-check_cli`, `honest-dispatch`, `honest-estimate`, `honest-mutation`, `honest-page`, and `honest-render`.

| Package | Role | Adopter-facing? |
|---|---|---|
| [`honest-check`](honest-check/) | `honest-check` forms the structural half of the honesty gate. It parses source through `honest-parse` (tree-sitter) and flags classes, `if`/`elif` dispatch chains, silent defaults, and boundary leaks, running alongside `honest-test`'s live execution and mutation checks. | Yes — you run it directly on your source tree. |
| [`honest-type`](honest-type/) | `honest-type` provides the pure lookup-table type system: recognizers, closed vocabularies, `classify()`, state machines, links, and chains. Higher-level modules build on it. | Mostly internal, though you can call `state_machine` and `classify` directly. |
| [`honest-utilities`](honest-utilities/) | `honest-utilities` holds shared helpers used by two or more modules when no single module owns them, including the generative law runner (`law`/`verify_laws`) and a strict environment-variable reader reporting every missing or invalid variable at once. | Internal plumbing. |
| [`honest-test`](honest-test/) | `honest-test` generates live exhaustive test runs from declared closed vocabularies (including adversarial near-miss inputs), runs runtime I/O and mutation monitors, and checks coverage and fault paths. | Runs automatically in your verification gate from your declarations. |
| [`honest-parse`](honest-parse/) | `honest-parse` wraps tree-sitter across all supported grammars so `honest-check` and `honest-test` read ASTs through one shared boundary. | Internal plumbing. |
| [`honest-persist`](honest-persist/) | `honest-persist` represents schemas, migrations, queries, and transactions as plain data so pure functions stay in the middle and database I/O lives at the boundary. It runs each transaction atomically, while your app coordinates concurrent overlapping writes. | Partly — you declare schemas; the diff and query engines run underneath. |
| [`honest-observe`](honest-observe/) | `honest-observe` builds observability on an append-only event log and pure fold projections. `emit` reaches the outside world (IDs, clock, sequence, log writer) only through an injected runtime, so `honest-observe` can store events via `honest-persist` without importing it. | Internal plumbing — boundaries emit events automatically. |
| [`honest-errors`](honest-errors/) | `honest-errors` normalizes raw browser and server errors into one `ExceptionReport` at its `capture` boundary, computes a pure `FailurePolicy` from the environment, and throttles duplicates using pure threaded state. `honest-observe` records the report and `honest-alerts` delivers notifications. | Internal plumbing — host hooks call `capture`. |
| [`honest-gherkin`](honest-gherkin/) | `honest-gherkin` parses `.feature` files, compiles step patterns, folds scenarios over an immutable context, and returns faults as data. Its only I/O boundary reads feature files and handles the CLI. | Internal plumbing — `honest-test` runs feature suites through it. |
| [`honest-auth`](honest-auth/) | `honest-auth` defines the `AuthProvider` contract, value registry, and boundary dispatch. It validates identity at the boundary and passes `actor` inward as data, while `HC-A001` and `HC-A002` stop pure code from trusting raw request input. | Partly — you supply a provider; dispatch runs underneath. |
| [`honest-state`](honest-state/) | `honest-state` defines the six kinds of state and the single-mutator law (one mutator per declared state kind). Runtime mechanics live in the owning modules (DATAOS in `honest-DOM` for UI state; `honest-type` state machines for domain transitions). | Defines the rules enforced by `honest-check`. |
| [`honest-features`](honest-features/) | `honest-features` provides bounded feature flags with a closed vocabulary, threaded flag state, and HMAC-signed toggles. `HC-HF001` and `HC-HF002` verify every call site uses a declared flag and every handler table covers all declared states. | Partly — you declare `FEATURES` and handler tables; the engine runs underneath. |
| [`honest-alerts`](honest-alerts/) | `honest-alerts` implements the first Tier 3 application module: actor messaging, mailbox projections over the event log, table-driven routing, a stateless supervisor, lifecycle state machine, `send`/`send_and_wait`, DOM surfaces, and the observability event catalog. Delivery and persistence run through an injected runtime. | Partly — you call `send` and render surfaces; routing runs underneath. |

## The honesty gate

To pass the full gate, your code must clear both structural checks (`honest-check`) and live behavioral checks (`honest-test` and `mutate.py`). `honest-check` rejects stateful classes, `if`/`elif`/`else` value-dispatch chains, silent fallback defaults, I/O outside boundaries, and swallowed exceptions, while `honest-test` executes closed domains exhaustively and `mutate.py` catches surviving source mutants.

A pre-commit hook runs the gate on every commit so violating Python code never enters the repository. Enable it once per clone from the repository root:

```sh
./bootstrap.sh
```

The bootstrap script wires git to `.githooks/`, checks that `uv` is installed, and syncs the workspace. You can safely run it more than once. See the [repository README](../README.md) for the end-to-end gate example.

## Conformance and live behavioral verification

We verify every package live in three complementary ways, and all three must pass:

- **Portable contract suites (`<module>/conformance/suite.json`)** hold language-independent input/output cases serving as the cross-language test of record. Python, JavaScript, and Ruby packages must all pass the exact same JSON cases.
- **Generative law proofs (`<module>/conformance/laws_*.py`)** drive each module's declarations through `honest-test` generators and check algebraic and behavioral laws across the generated input space, covering predicates, composed types, fault paths, fake I/O boundaries, and malformed inputs.
- **Value oracles (`value_case` entries in `suite.json`, run by `value-check.py`)** pair known-good `(input, expected)` outputs with generative laws to check exact return values. Every public function either passes its value oracle or carries an explicit documented exemption.

The `coverage-all.sh` script enforces **100% line and branch coverage** alongside the value-oracle run. Any unexecuted line signals dead code or unspecified behavior, and the script fails until you resolve it.

Keep **100% coverage** separate from **spec completeness**: 100% coverage confirms that every line written in a package is structurally honest, executed, and value-checked, whereas spec completeness asks whether we have built every requirement from `../specs/` yet. You can reach 100% coverage on a module while an optional driver or CLI from its spec is still pending. The table below tracks spec completeness per package.

## Where each package stands

We have built every package's pure decision core and verified it against the gates. Packages differ mainly in how much of their outer surface (CLIs, active runtime drivers, and cross-module hooks) we have wired up:

| Package | Spec surface |
|---|---|
| `honest-parse`, `honest-errors`, `honest-type`, `honest-check`, `honest-features`, `honest-design`, `honest-rca` | Spec-complete with no significant in-scope gaps. |
| `honest-gherkin` | Spec-complete for the current milestone; the spec defers `Scenario Outline`, `Background` execution, data tables, and `Rule:`. |
| `honest-persist`, `honest-auth` | Substantially complete with one bounded gap each: `honest-persist` still needs the Turso remote DDL migration path, and `honest-auth` still needs the no-domain-mutation conformance probe and end-to-end conformance suite. |
| `honest-observe` | Event-log writers, pure projection core, config file reader, pure loader, and dev toggle resolvers are built. We still need to add CLI tooling, emitter config wiring, standalone bootstrap, and default threshold-projection records. |
| `honest-test` | **Complete conformance level.** Ships the generation engine, live honesty monitors, state-machine and mutation adequacy, the §11 orchestrating runner (`runner.py` + `cli.py`), §7 component-isolation tests (`component_isolation.py`), §6 persistence contract tests against real in-memory SQLite (`persist_contract.py`), §9.2 deliberate fault-path generation (`fault_paths.py`), and the BDD runner. |
| `honest-alerts` | Pure schema and decision core are complete; we still need to build the active runtime drivers (escalation, TTL expiry, SSE live surface, and channel handlers). |
| `honest-state` | State taxonomy and single-mutator predicates are complete. `honest-check` already enforces `HC-P004`, `HC-P016`, and `HC-ST001`, while `HC-ST002` (DOM-as-single-store) connects to `honest-DOM`'s DATAOS manifest. |
| `honest-utilities` | Extracted shared module holding the law runner and environment-variable reader. It passes `honest-check`, declaration crossing, feature bijection (15 scenarios), and conformance (21 suite cases + 4 law probes), and awaits integration into the 100% coverage gate script. |

We have built every code-quality module in the build order in Python, including `honest-rca`. The client-side application tier (`DOM`, `format`, `components`, `boot`) lives in [`../javascript/`](../javascript/). You can read detailed per-package docs under [`../specs/`](../specs/).

## Running the gates

Run all Python commands through `uv` from the workspace root (`python/`):

```sh
# Run one module's conformance suite (suite.json contract + generative laws)
uv run --package honest-check python honest-check/conformance/run_conformance.py

# Run structural checks on a source path
uv run honest-check <path-to-source>

# Workspace gate scripts
./check-all.sh        # structural checks across all modules
./test-all.sh         # every module's conformance suite (suite.json + laws)
./coverage-all.sh     # conformance + 100% line/branch coverage gate
./check-affected.sh   # structural checks on staged modules only
./test-affected.sh    # conformance for staged modules and their dependents

# The pre-commit hook runs check-affected and coverage-all so every commit
# passes structural checks, live conformance suites, and 100% coverage.
```

## License

We release code under Apache-2.0 and documentation content under CC-BY-NC-4.0.
