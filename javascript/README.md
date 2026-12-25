# Honest Framework — JavaScript reference implementation

This directory holds the JavaScript packages for Honest Framework. You can read the normative docs in [`../specs/`](../specs/) and the full Python packages for the server in [`../python/`](../python/).

## Status

We have built and gated the client-side (application-production) tier. Because we have not yet built the native JavaScript bootstrapping seeds (`parse`, `type`, `check`, `test`), we gate the client packages through the shared workspace toolchain: `../python/honest-check` runs the JavaScript structural rules, `node --test` checks coverage, and the `javascript/*.py` harness runs the function-point, feature, and mutation gates against the Python workspace. Every package below passes `javascript/gate.sh` with clean `honest-check`, 100% line/branch/function coverage, portable conformance, one Gherkin scenario per function, and source mutation adequacy.

- **`honest-dom/` is built.** It implements the DOM-as-state contract (`collect`, `apply`, `observe`), the HTMX extension, browser observability (instrumentation, beacon send, shortcuts), and the state cache for reload recovery. It owns the DATAOS primitives so the DOM remains the sole copy of user state (`honest-state` §6.1). It covers 29 function points, 3 portable conformance cases, and a Playwright browser suite (`e2e/`) when Chromium is available.
- **`honest-boot/` is built.** It implements the bootloader pipeline for the browser (`scan → read → load → init → observe → emit`) and all declarative attribute notations, including the unordered Type Magic form. It covers 15 function points and a Playwright `e2e/` suite, with one open spec item (§10) to finalize the path of the declared attribute vocabulary.
- **`honest-format/` is built.** It implements value formatting in the browser: the format vocabulary, formatter contract, smart auto-detection, and DOM binding across 13 function points and 75 portable conformance cases.
- **`honest-components/` is partially built.** It implements and gates the behavior contract in the browser (§2.4, shared enhancement runtime with switch and accordion) and the namespace rules for CSS (§6, selector scoping, `style.json` ↔ CSS token bijection, and token-contract merge). We still need to build organism packaging and discovery (§5.1), namespace scanning at mount time, `honest-type` marshalling at the organism boundary (§7), and multi-target organism structure (§8).
- **`honest-state/` needs no separate JS package.** Its browser contract is DATAOS, which lives in `honest-dom/` above.

Until we build the native JavaScript seeds (`parse`, `type`, `check`, `test`) following the roadmap below, the shared toolchain keeps gating the client tier.

## Bootstrapping native JS seeds

Read **[Bootstrapping a New Language Implementation](../specs/01-framework/honest-framework-spec.md#bootstrapping-a-new-language-implementation)** in the Tier 1 spec first. We stand up the verifier before the modules it certifies, moving strictly in dependency order so every new module enters the repository already gated.

### Build order (dependency DAG)

```text
parse                       shared parsing boundary wrapping tree-sitter (no framework deps)
type                        pure lookup-table type system (no framework deps)
check      → parse          structural verification gate
test       → parse, type    live exhaustive and generative verifier
persist    → type           schema-first persistence
```

Start with `parse`, because `check` and `test` both depend on it. JavaScript already has a mature tree-sitter grammar, so you can build `parse` as a thin wrapper over tree-sitter's JavaScript bindings. Every other module reads ASTs through `parse` instead of touching tree-sitter directly.

### The seed-then-gate phases

1. **Seed `parse` first.** Hand-verify the wrapper with `node --test` against the parser-boundary laws: node-text round-trip, complete pre-order walk, 1-based line/column positions, exact syntax-error detection, determinism, closed language vocabulary, and UTF-8 decoding.
2. **Seed `check` second.** Implement the structural rules and run them on `check`'s own source until clean. Because `honest-check` matches tree-sitter node shapes, once you register the JavaScript grammar in `parse`, the shared rule shapes gate `.js`, `.mjs`, and `.cjs` files directly.
3. **Seed `test` third.** Implement the exhaustive and generative test builders and verify their own laws live.
4. **Gate every remaining module.** Merge each new module — and re-verify the seeds — only after it clears both the structural gate and live conformance.

### Conformance artifacts per module

- **Portable contract (`conformance/suite.json`):** `conformance/run.js` executes language-independent input/output cases. Every seed module shared with Python must reuse the exact `../python/honest-*/conformance/suite.json` files without forking or reformatting them, while client-only modules carry their own native `suite.json`.
- **Live adversarial and mutation suites verify behavior.** For the built client tier, `node --test` enforces 100% line/branch/function coverage, the feature gate checks a 1-to-1 bijection with Gherkin scenarios, and `js_mutate.py` runs source mutation checks over predicates, boundaries, and malformed inputs live. We plan to add a generative law harness matching Python's `laws_*.py` once the native JS seeds land.

### Coverage and completeness

The gate enforces **100% line and branch coverage** and fails on any unexecuted branch, because an unreached line signals dead code or unspecified behavior. Exercise every entry point directly in tests instead of excluding files from coverage reports.

## Invariants

- Match the normative specs in [`../specs/`](../specs/) alongside the Python packages.
- Write Honest Code in pure modules: use plain objects/maps and pure functions instead of classes, replace `if`/`else` value-dispatch chains with closed lookup tables handling unmatched keys explicitly, and isolate DOM or network I/O at declared boundaries.
- Favor declarative HTML attributes over imperative DOM manipulation, and keep UI state in the DOM as the single source of truth (DATAOS).
- Ship plain ES modules loading directly via `<script type="module">` with no bundler required.
