# Contributing to the Python reference implementation

This guide explains how we organize the Python packages, which rules every module obeys, and how you can add a new rule or module without breaking the verification gates. If you only want to run `honest-check` on your own codebase, read [`honest-check/README.md`](honest-check/README.md) instead.

## The guiding rule (poka-yoke)

We add a rule or capability only when it prevents a specific, named category of bug — for example, banning `dict.get(key, default)` so a typo cannot silently return a fallback rate, or banning classes in pure modules so hidden mutable instance state cannot leak between calls. Read `../principles/poka-yoke.md` before proposing a new rule, module, or abstraction.

## Specifications are the source of truth

We keep changes flowing one way (**spec → implementation → conformance**) across three tiers:

- `../specs/01-framework/` defines the language-agnostic Tier 1 framework; updates here apply to every language track.
- `../specs/02-code-quality/` defines the Tier 2 per-module specs (`type`, `check`, `test`, `features`, `state`, `persist`, `observe`, and peers).
- `../specs/03-application-production/` defines the Tier 3 application-layer specs (`dom`, `alerts`, `components`, `page`, `dispatch`, `boot`).

Whenever Python code behaves differently from `../specs/`, fix the Python package to match the spec. If the spec itself needs to change, update the spec first and then bring every affected language track into sync. Cite an indexed paper in `../../foundation/research-program-index.md` for every empirical claim.

## The framework obeys its own rules

Every package in `python/` must pass `honest-check`, live conformance tests, 100% line/branch coverage, and source mutation adequacy. Follow four core habits in Python code:

- **Use plain data and pure functions instead of classes.** `honest-check` permits only `TypedDict`, `Protocol`, and `Exception` subclasses. Store domain data in plain dicts or immutable mappings and write module-level pure functions so hidden mutable fields on `self` cannot accumulate across calls.
- **Use closed dispatch tables instead of `if`/`elif`/`else` chains.** Replace value-dispatch branches with lookup tables (`_RENDERERS`, `_CHECKERS`, `_LEVEL_ADDITIONS`) ending in an explicit `no_match` clause returning a verbose `Fault` dict whenever an unmatched key can arrive. Explicit tables eliminate silent fallbacks and let `honest-test` exercise every branch exhaustively.
- **Keep pure logic inside and I/O at the boundary.** Pure modules need no mocks or databases during tests. Keep argv, file reads, environment variables, stdout, and exception catching inside declared boundary modules such as `cli.py` and `boundary.py`.
- **Keep one mutator per kind of state.** Assign each declared kind of mutable state a single mutator so you can trace and verify every update. See `../specs/02-code-quality/honest-state-architecture.md`.

Use `# honest:` suppression directives strictly as an auditable record explaining *why* a specific line is exempt, always with a reason. Put every directive in a **real Python `#` comment**, never inside a docstring — Python parses docstrings as string literals, so `honest-check` ignores them and fails on the line you meant to suppress.

## Tree-sitter via `honest-parse` is the sole parser

Parse all source through `honest-parse` (our tree-sitter wrapper across all supported grammars) instead of Python's `ast` module, Lark, or regexes. Because every package shares one tree-sitter boundary, the same structural rules operate across Python, JavaScript, and future languages without rewriting parser logic per package.

## How a module is laid out

Each `honest-<name>/` directory is an independent `hatchling` package and a `uv` workspace member:

```text
honest-<name>/
  pyproject.toml                 # independently publishable package metadata
  src/honest_<name>/             # pure implementation passing honest-check
  conformance/
    suite.json                   # language-independent contract cases as data
    run_conformance.py           # runner that drives suite.json and generative laws
```

Keep contract cases as data in `suite.json` instead of scattering ad-hoc assertions across hand-coded test files. Each package's generic runner loads the JSON cases and checks outputs uniformly, while generative law probes (`laws_*.py` / `probe_*.py`) test invariants across generated input spaces.

## The pre-commit honesty gate

`.githooks/pre-commit` runs automatically whenever you stage Python files under `python/`:

1. `check-affected.sh` runs `honest-check` over every module with staged changes.
2. `test-affected.sh` runs the conformance suites of staged modules plus their transitive dependents, reading the dependency graph live from each `pyproject.toml`.

CI runs the full workspace equivalents (`check-all.sh`, `test-all.sh`, `coverage-all.sh`, and `mutate-all.sh`). Install the local hooks once per clone by running `../bootstrap.sh` from the repository root.

Prefix every commit message with a research-instrumentation tag followed by a colon (`spec:`, `design:`, `impl:`, `refactor:`, `test:`, `fix:`, `chore:`, or `docs:`). A `commit-msg` hook validates the prefix automatically.

## `honest-check` internals

Inside `python/honest-check/src/honest_check/`, we separate pure checking modules from file and CLI boundaries:

- `context.py` calls `honest-parse` to parse source files and assemble the per-file check context.
- `rules.py`, `io_rules.py`, `integration_rules.py`, `orchestration_rules.py`, `dispatch_guards.py`, `crossing.py`, `seams.py`, and `thin_doors.py` run pure structural, declaration-crossing, seam, and dispatch-guard checks and return `Diagnostic` records.
- `analysis.py`, `bindings.py`, `decorators.py`, `nodes.py`, and `role_graph.py` provide pure AST helpers, watch lists, and binding/role extractors.
- `diagnostics.py`, `suppression.py`, and `report.py` handle `Diagnostic` constructors, `# honest:` directives, adoption-level filtering (`Structural` through `Declared`), and pure output formatters (`human`, `json`, `github`, `junit`).
- `boundary.py`, `orchestrate.py`, and `cli.py` handle file discovery, config loading, orchestration, and the thin CLI entry point (`entry_point()`).

### Adding a rule

1. Implement the rule as a pure function over the parsed tree in `rules.py` (or the matching rule module), returning `Diagnostic` records and citing the spec rule ID in its docstring.
2. Register the rule in the checker's dispatch table and add its rule ID to the matching adoption-level set in `report.py` and `specs/rules.json`.
3. Add positive cases (source triggering the diagnostic) and counter-cases (valid source staying clean) to `honest-check/conformance/suite.json` plus any needed law or probe scripts.
4. Run `honest-check` on its own source, run conformance and coverage, and verify `mutate.py` leaves zero uncaught mutants.

Record any unautomated rules in [`honest-check/COMPLIANCE-AUDIT.md`](honest-check/COMPLIANCE-AUDIT.md) and update the principle-to-rule mapping in [`honest-check/PRINCIPLES-COVERAGE.md`](honest-check/PRINCIPLES-COVERAGE.md).

## `honest-type` internals

`honest-type` provides the pure lookup-table type system used by upper modules. You define recognizers as tagged data (`{"kind": "set" | "insensitive" | "predicate"}`). `vocabulary()` validates invariants at construction time (checking for reserved-word collisions and overlapping `Set` recognizers) and raises `VocabularyError` on invalid definitions. `classify()` runs in two passes: it classifies raw tokens first, and then resolves bindings, composed types, and `Maybe` slots. Its conformance suite covers both `construction` (vocabulary validation) and `classify` (token-to-manifest mapping), driven from data by `run_conformance.py`. Look up domain terms in [`GLOSSARY.md`](GLOSSARY.md) and [`../specs/GLOSSARY.md`](../specs/GLOSSARY.md).

## Adding a module

1. Create `honest-<name>/` with `pyproject.toml`, `src/honest_<name>/`, a `<name>.hd` declaration, and a `conformance/` directory; the `uv` workspace discovers it automatically via the `honest-*` glob.
2. Implement the module from its spec in `../specs/` using pure functions and explicit boundaries so it passes `honest-check`.
3. Add `conformance/suite.json` (cases as data) and `conformance/run_conformance.py`; the workspace gate scripts discover and run new modules automatically.
4. Update [`README.md`](README.md) and both glossaries.

## License

We release code under Apache-2.0 and documentation content under CC-BY-NC-4.0.
