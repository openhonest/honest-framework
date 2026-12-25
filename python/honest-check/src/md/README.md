# honest-check — intent notes

`honest-check` enforces Honest Code structural contracts and `.hd` conformance, serving in the framework's toolchain alongside `honest-test`. It parses source files and `.hd` files with tree-sitter and reports structural violations without executing target code; `honest-test` and the runtime gates handle live verification (exhaustive closed-domain tests, 100% branch coverage, and mutation adequacy). Every diagnostic cites the rule it implements.

These notes explain why we shaped the implementation this way. You can find the formal contract in `specs/02-code-quality/honest-check-architecture.md` and local working notes in the gitignored `.agents.md`. We publish notes in this directory so programmers and agents can follow the design reasoning.

## Key subtleties

Every diagnostic carries a severity, and only `error` blocks a commit. `honest-check` reports `warning` and `info` diagnostics without failing the build. We usually introduce new rules as warnings while migrating existing code, then promote them to errors once the codebase is clean.

`specs/rules.json` holds the single authoritative catalogue of rules. Both the specification tables and the Python implementation must match it, and `rules-check.py` fails the build on any drift. It catches undeclared rules (emitted by code but absent from the catalogue) and phantom rules (listed in the catalogue but never emitted).

`adoption.py` defines adoption levels as named, closed sets of rules for a codebase. When you omit a rule from all levels, `honest-check` still runs it at `info` severity without blocking commits, so you must assign every blocking rule to a level.

`honest-check` enforces every rule it implements against its own source code.

## File Index

- [adding-a-rule.md](adding-a-rule.md) explains the four registration points and build order for adding a new rule, each verified by an automated gate.
