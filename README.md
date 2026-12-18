# Honest Framework

**Bounded-domain formal verification for ordinary host languages.**

Honest Framework is a **language-independent architectural specification and live verification system** — not a linter, and not a static checker. It pairs structural contract enforcement (`.hd` declarations, `honest-check`, `honest-design`) with **live execution** (`honest-test`, conformance laws, 100% branch coverage, mutation adequacy, and apophatic fault-injection runs) and runtime boundary enforcement.

Keep the host language and web stack you already run — Python, JavaScript, Django, FastAPI, Rails, Node. Move business logic out of stateful models and unconstrained control flow into finite, one-way pipelines and closed decision tables, bind them 1-to-1 to human-readable `.hd` contracts, and let the verifier execute every declared path on closed domains.

Governed as an open standard by the [Open Honest Foundation](https://openhonest.org) alongside [Slop Audit](https://github.com/openhonest/slop-audit) and MÉTRON. Authored by **Adam Zachary Wasserman** ([ORCID](https://orcid.org/0009-0002-8865-6583), [OSF](https://osf.io/user/8t64r)).

---

## The core mechanism: why this is not a linter

Ordinary imperative code suffers from combinatorial path explosion and hidden state. Because the reachable state space is unbounded, static linters can only check syntax, type checkers erase at runtime, and test suites (even property-based ones) can only sample.

Honest Framework solves that by coupling **subtractive architecture** with **live exhaustive execution**:

1. **Subtract path explosion.** Pure modules forbid classes with hidden state, `if`/`elif`/`else` value-dispatch, `match`, loops over control choices, off-boundary I/O, and swallowed exceptions. Control flow is expressed as **finite, one-way pipelines** and **closed decision tables**. Every decision table ends with an explicit `no_match` clause that returns a verbose `Fault` (naming what was expected, what was received, and where it missed) — never a silent fallback.
2. **Bind code 1-to-1 to a `.hd` contract (`honest-check`, `honest-design`).** Every module declares its closed vocabularies, record types, roles (`boundary_in`, `reader`, `orchestrator`, `fn`, `boundary_out`), side effects, faults, and call graph in a `.hd` file. `honest-check` verifies the source AST against those 58 rules and rejects drift or unmodeled paths before any code lands.
3. **Execute every declared path live (`honest-test` + mutation adequacy).** Because every pure function is proven side-effect-free and every control vocabulary is closed and finite, live execution traverses **every declared path exhaustively** on closed domains ($\vdash_{\text{exhaust}}$). Open-ended numeric or string domains are never disguised as proved: they receive deterministic boundary, adversarial, unicode-confusable, and mutation probes and are reported honestly as `BOUNDED_PROBED`.
4. **Enforce the live edge at runtime.** Boundary recognizers hold live production inputs to the same declared domain contracts, and `honest-observe` ties runtime events directly back to the verified functions.

---

## What it looks like in practice

Below is a real module from this repository: [`python/honest-parse/`](python/honest-parse/), the framework's single tree-sitter parsing boundary.

### 1. The `.hd` contract (`python/honest-parse/honest-parse.hd`)

```hd
module honest-parse
  layer foundation
  inputs  = { "process:tree-sitter" : "the in-process parser library" }
  outputs = { }

  set grammars = { "python", "javascript", "ruby", "php", "go", "elixir",
                   "html", "jinja", "css", "hd" }
  vocabulary Language = { grammars }

  boundary_in  fn parse_source : (source: bytes, path: str) -> Tree | Fault
  reader       fn parse        : (source: bytes, language: Language) -> Tree | Fault
                                 side_effect reads "process:tree-sitter"
  orchestrator fn place_source : (source: bytes, path: str) -> Tree | Fault
                                 invokes language_of, parse, first_error_node, line_col
  fn           language_of     : (path: str) -> Language | Fault

  chain place = parse_source -> place_source
```

### 2. The pure closed table — zero `if`, zero silent fallbacks (`python/honest-parse/src/honest_parse/__init__.py`)

```python
_LANGUAGE_BY_SUFFIX = types.MappingProxyType({
    ".py": "python", ".js": "javascript", ".mjs": "javascript", ".cjs": "javascript",
    ".rb": "ruby", ".php": "php", ".go": "go", ".ex": "elixir", ".exs": "elixir",
    ".html": "html", ".htm": "html", ".jinja": "jinja", ".j2": "jinja",
    ".css": "css", ".hd": "hd",
})

def language_of(path: str):
    match = next(filter(lambda item: path.endswith(item[0]), _LANGUAGE_BY_SUFFIX.items()), None)
    return _pick(
        match is None,
        lambda: {
            "err": {
                "code": "unplaceable_extension",
                "message": f"no grammar is declared for the extension of {path!r}; the table carries "
                           f"{', '.join(sorted(_LANGUAGE_BY_SUFFIX))}",
                "category": "client",
                "detail": {"path": path},
            }
        },
        lambda: {"ok": match[1]},
    )
```

### 3. Live verification (structural gate + conformance laws + generative runner + mutation adequacy)

```text
$ uv run --all-packages honest-check honest-parse/src/honest_parse/__init__.py
honest-check: adoption level Declared — 58 of 58 rules enforced.
Found 0 errors, 0 warnings.

$ uv run --all-packages python honest-parse/conformance/run_conformance.py
conformance: 33 passed, 0 failed, 33 total
parse laws: 11 passed, 0 failed, 11 total

$ uv run --all-packages python honest-test/conformance/run_conformance.py
...
honest-test conformance: 62 passed, 0 failed, 62 total
```

Every module is gated by structural checks (`honest-check`), live behavioral conformance and law execution (`honest-test` / `run_conformance.py`), 100% line+branch coverage, and source mutation adequacy (`mutate.py` — surviving mutants fail the gate unless formally declared equivalent in `mutants_setaside.json`).

---

## How this compares to standard tools and theorem provers

A common question is: *"Why not just combine Ruff, mypy, and Hypothesis?"* Because none of those tools closes the control domain, proves purity across the call graph, binds an architectural model to the AST, or eliminates imperative path explosion — so even together they remain **static checks plus random sampling**.

| Capability | Ruff + mypy + Hypothesis | Lean / Rocq / TLA+ | Honest Framework |
|---|---|---|---|
| **Role** | AST linter + erased type checker + random PBT | Proof assistant / model checker (separate language) | Coupled structural contract + **live exhaustive verifier** in host languages |
| **Control-flow & state model** | Open imperative Python; hidden state & `if/match` allowed | Formal math / state specs | Subtractive subset: finite one-way pipelines, closed decision tables, zero silent fallbacks |
| **Purity & I/O containment** | Not enforced | Enforced in formal model; erased at FFI boundary | Enforced structurally by role (`boundary_in`, `reader`, `orchestrator`, `fn`, `boundary_out`) + monitored live |
| **Closed-domain proof** | Random sampling only (Hypothesis) | Symbolic proof / explicit-state model checking | **Exhaustive live path execution** ($\vdash_{\text{exhaust}}$) over every declared path |
| **Open-domain honesty** | Silent partial coverage | Manual inductive proof required | Explicitly reported as `BOUNDED_PROBED` with deterministic boundary & adversarial probes |
| **Oracle tautology check** | None built-in | Tautological specs prove trivially | **Mutation adequacy** (`mutate.py`): surviving mutants fail the gate |
| **Runtime boundary check** | Types erased at runtime | Proofs erased after extraction/compilation | Runtime boundary recognizers + `honest-observe` event lineage |
| **Host ecosystem** | Native Python | Requires proof-assistant authoring / extraction | Native Python & JS (Ruby planned); drop into Django, FastAPI, Rails, Node |

---

## The formal basis — and its honest bounds

Under the Curry-Howard view, a `.hd` declaration is a rich behavioral type (stating roles, closed domains, effects, faults, boundaries, and call graph), the module implementation is its inhabitant, and `honest-check` + `honest-test` discharge the structural and behavioral obligations together.

Why exhaustive execution on a closed domain is a **deductive proof** rather than empirical sampling: once structural verification proves a function $f$ is pure ($\text{Pure}(f)$, no hidden state, no I/O, no input mutation) and its input vocabulary $D$ is closed and finite, running $f(x)$ on every $x \in D$ against an independent, mutation-tested oracle $P$ is **finite case elimination** — the exact same inference rule Lean's `decide` tactic uses over a `Fintype`:

$$\frac{\text{Pure}(f) \qquad \forall x \in D,\; f(x) \Downarrow v_x \;\wedge\; P(x, v_x) = \text{true}}{\vdash \forall x \in D,\; f(x) \Downarrow \;\wedge\; P(x, f(x))}$$

This also subsumes both **model-based testing (MBT)** and **property-based testing (PBT)**:
- **Drift-free exhaustive MBT:** `.hd` is the behavioral model, checked 1-to-1 against the source AST so it cannot drift, with exhaustive path traversal replacing sampled traversal on closed domains.
- **Upgraded PBT:** Declared vocabularies replace random hand-written generators with complete case elimination on closed domains and deterministic boundary, adversarial, purity, and mutation probes on open domains.

**Stated bounds (what this does *not* claim):**
- **Infinite inductive domains:** Honest Framework does not prove universal theorems over unbounded $\mathbb{N}$, arbitrary inductive trees, cryptographic fields, or compiler preservation. Use Lean, Rocq, or TLA+ for those.
- **Open domains:** Functions taking unbounded strings or numerics are labeled `BOUNDED_PROBED`, never `PROVED`.
- **Trusted Computing Base (TCB):** Unlike Lean's small kernel, Honest Framework verifies relative to the host runtime (CPython/Node), `honest-parse`, and `honest-check` — the same runtime your application already trusts in production.

---

## Commit-time enforcement (the honesty gate)

Enable the local structural + behavioral pre-commit gates once per clone:

```sh
./bootstrap.sh
```

`bootstrap.sh` (idempotent) wires git to `.githooks/`, verifies `uv`, and syncs the workspace. On staged changes, the gate runs parser verification, `honest-check` (58 structural rules), conformance suites, 100% coverage, feature traceability, Slop Audit L1 checks, and file-scoped mutation adequacy.

Applications consuming the published packages do not need to run the framework's own conformance gates unless they opt into declaration-level checking.

---

## Repository structure

- [`specs/`](specs/) — Language-agnostic normative specifications (start with [`specs/READING-ORDER.md`](specs/READING-ORDER.md)):
  - [`specs/01-framework/`](specs/01-framework/) — core framework specification, event modules, and conformance suite
  - [`specs/02-code-quality/`](specs/02-code-quality/) — `honest-parse`, `honest-type`, `honest-design`, `honest-check`, `honest-test`, `honest-persist`, `honest-errors`, `honest-observe`, `honest-state`, `honest-estimate`, `honest-gherkin`
  - [`specs/03-application-production/`](specs/03-application-production/) — `honest-alerts`, `honest-boot`, `honest-format`, `honest-page`
- [`python/`](python/) — Python reference implementation (`uv` workspace, 21 packages: `honest-parse`, `honest-type`, `honest-design`, `honest-check`, `honest-check_cli`, `honest-test`, `honest-dispatch`, `honest-mutation`, `honest-persist`, `honest-errors`, `honest-observe`, `honest-alerts`, `honest-auth`, `honest-estimate`, `honest-features`, `honest-gherkin`, `honest-page`, `honest-rca`, `honest-render`, `honest-state`, `honest-utilities`, plus `mutate.py` and coverage/traceability gates)
- [`javascript/`](javascript/) — JavaScript reference implementation (`honest-boot`, `honest-components`, `honest-dom`, `honest-format`, plus `gate.sh`, `feature-gate.sh`, and `js_mutate.py`)
- [`ruby/`](ruby/) — Ruby Phase 2 bootstrapping on-ramp
- [`principles/`](principles/) — Foundational philosophy (`poka-yoke.md`, `honest-code-principles.md`)
- [`methodology/`](methodology/) — Contract testing, declaration review cycle, and apophatic root-cause analysis
- [`articles/`](articles/) — Canonical explanatory essays (`honest-advantages`, `honest-testing`, `honest-type-magic`, `finite-testability-explained`)
- [`INSTRUMENT_CONE_SYNTHESIS.md`](INSTRUMENT_CONE_SYNTHESIS.md) — Epistemic anchor linking the framework to measurement visibility
- [`integration-test-challenge.md`](integration-test-challenge.md) — Public unbreakable-todo-app verification challenge

---

## Companion standards under the Open Honest Foundation

- **[Slop Audit](https://github.com/openhonest/slop-audit)** — measurement instrument for software verifiability and code quality (try Layer 1 live at [try.slopaudit.org](https://try.slopaudit.org))

**Slop Audit is the same discipline pointed the other way.** Honest Framework governs how code is constructed so that every declared path on closed domains can be verified exhaustively. Slop Audit measures whether an existing codebase *can* be exhaustively verified — combining structural indicators (such as L1.18 mutable-state ratio, L1.19 finite decision space, and L1.20 order-independent tests) with live test and mutation runs. Code written to Honest Framework scores cleanly on Slop Audit because the audit measures the exact failure modes the framework removes.

---

## Documentation site & license

- Documentation & architecture explorer: [honestframework.software](https://honestframework.software) (source: [openhonest/honestframework-website](https://github.com/openhonest/honestframework-website))
- Code license: **Apache-2.0** ([`LICENSE`](LICENSE))
- Documentation license: **CC-BY-NC-4.0** ([`LICENSE-DOCS`](LICENSE-DOCS))
