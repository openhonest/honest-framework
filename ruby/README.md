# Honest Framework — Ruby reference implementation

This directory is the planned home of the Ruby packages for Honest Framework, designed to ship as a Rails-friendly gem. Read the normative docs in [`../specs/`](../specs/) and the active reference packages in [`../python/`](../python/).

## Status

We have not built any Ruby packages yet. We plan to start Ruby in Phase 2 of the language roadmap once the Python and JavaScript packages stabilize. The roadmap below outlines how we will bootstrap the Ruby port.

## Bootstrapping the Ruby implementation

Read **[Bootstrapping a New Language Implementation](../specs/01-framework/honest-framework-spec.md#bootstrapping-a-new-language-implementation)** in the Tier 1 spec first. We stand up the verification gate before the modules it certifies, moving strictly in dependency order so every Ruby module enters the repository already verified.

### Build order (dependency DAG)

```text
parse                       shared parsing boundary wrapping tree-sitter (no framework deps)
type                        pure lookup-table type system (no framework deps)
check      → parse          structural verification gate
test       → parse, type    live exhaustive and generative verifier
persist    → type           schema-first persistence
```

Start with `parse`, because `check` and `test` both depend on it. Ruby already has a tree-sitter grammar, so you can build `parse` as a thin wrapper over Ruby's tree-sitter bindings. Every other package reads ASTs through `parse` instead of calling tree-sitter directly.

### The seed-then-gate phases

1. **Seed `parse` first.** Verify the wrapper with the gem's chosen test framework against the parser-boundary laws: node-text round-trip, complete pre-order walk, 1-based line/column positions, exact syntax-error detection, determinism, closed language vocabulary, and text decoding.
2. **Seed `check` second.** Implement the structural rules and run them on `check`'s own source until clean. Because `honest-check` matches tree-sitter node shapes, once you register the Ruby grammar in `parse`, the shared rule shapes gate `.rb` files directly.
3. **Seed `test` third.** Implement the exhaustive and generative test builders and verify their own laws live.
4. **Gate every remaining module.** Merge each new module — and re-verify the seeds — only after it clears both the structural gate and live conformance.

### Conformance artifacts per module

- **Portable contract (`conformance/suite.json`):** Every Ruby module must pass the exact language-independent `suite.json` files carried by the Python modules (`../python/honest-*/conformance/suite.json`) without forking or reformatting them.
- **Generative law proofs (`laws_*` specs):** A Ruby harness drives each module's declarations through the Ruby generators and checks laws across the generated input space, covering predicates, procs, composed types, fake I/O boundaries, and malformed inputs beyond static JSON cases.

### Coverage and completeness

The gate enforces **100% line and branch coverage** and fails on any unexecuted branch, because an unreached line signals dead code or unspecified behavior. Exercise every entry point directly in tests instead of excluding files from coverage reports.

## Invariants

- Match the normative specs in [`../specs/`](../specs/) alongside the Python packages.
- Use idiomatic Ruby (modules, blocks, symbols, frozen hashes) while keeping every architectural primitive (`recognizer`, `vocabulary`, `binding`, `manifest`, `link`, `chain`) free of mutable instance state on classes: represent domain data as plain data and behavior as pure functions over it.
- Return faults as plain data everywhere inside pure code (catching exceptions only at declared boundaries), replace `case`/`if` value-dispatch chains with closed hash lookup tables ending in an explicit `no_match` clause returning a verbose `Fault`, and keep all I/O at declared boundaries.
