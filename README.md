# Honest Framework

**Automated finite-domain verification for ordinary Python and JavaScript code.**

Most formal methods try to prove arbitrary imperative code *after* it is written, which forces specialist theorem provers (Lean, Rocq) or separate modeling languages (TLA+). Honest Framework takes the opposite bet — the same subtractive bet as SPARK Ada and MISRA C: constrain application logic into pure, one-way pipelines and closed decision tables bound to `.hd` contracts so live verification can **execute every declared path on closed domains automatically**, without proof-assistant math.

It is **not a linter and not a static checker**. It couples structural contract enforcement (`.hd` declarations, `honest-check`, `honest-design`) with **live execution** (`honest-test`, conformance laws, 100% branch coverage, source mutation adequacy, and deliberate fault-injection runs) plus runtime boundary enforcement. Keep the host language and web stack you already run — Django, FastAPI, Rails, Node — and prevent AI-generated or human code from introducing untestable branching and hidden state.

---

## How it works: shrink the state space by construction, then exhaust it live

Ordinary imperative code explodes combinatorially, so static linters only inspect syntax, type checkers erase at runtime, and test suites (including property-based testing) can only sample.

Honest Framework closes that gap in four coupled steps:

1. **Subtract path explosion.** Pure modules forbid stateful classes, `if`/`elif`/`else` value-dispatch, `match`, loops over control choices, off-boundary I/O, and swallowed exceptions. Control flow is expressed as **finite, one-way pipelines** and **closed decision tables**. Every decision table ends with an explicit `no_match` clause returning a verbose `Fault` (naming what was expected, what was received, and the function) — never a silent fallback.
2. **Bind code 1-to-1 to a `.hd` contract (`honest-check`, `honest-design`).** Every module declares its closed vocabularies, record types, roles (`boundary_in`, `reader`, `orchestrator`, `fn`, `boundary_out`), side effects, faults, and call graph in a `.hd` file. `honest-check` enforces 58 structural rules against the source AST so the model and implementation cannot drift.
3. **Execute every declared path live (`honest-test` + `mutate.py`).** Because pure functions have no hidden state or I/O and control inputs are closed finite sets, live execution runs **every declared path exhaustively** on closed domains. Open-ended strings or numbers are never disguised as proved: they receive deterministic boundary, adversarial, and unicode-confusable probes and are reported explicitly as `BOUNDED_PROBED`. Surviving source mutants fail the gate unless formally declared equivalent.
4. **Enforce the live edge at runtime.** Unlike compile-time provers that erase proofs before deployment, boundary recognizers hold live production inputs to the same declared domain contracts, and `honest-observe` ties runtime events back to the verified functions.

---

## What it looks like in practice

Below is a real module from this repository: [`python/honest-errors/`](python/honest-errors/), the error-normalization and display-cadence core.

### 1. Closed vocabularies and dispatch tables (`python/honest-errors/honest-errors.hd`)

```hd
module honest-errors
  layer domain
  inputs  = { "honest-persist" : "persisted CadenceState" }
  outputs = { "honest-persist" : "updated CadenceState" }

  set response_modes = { "returned", "acknowledged" }
  vocabulary ResponseMode = { response_modes }

  set preset_names = { "silent", "acknowledge", "report_back", "notify" }
  vocabulary PresetName = { preset_names }

  set environments = { "development", "production", "test" }
  vocabulary Environment = { environments }

  dispatch normalize_by_source = {
    "js" -> classify_js_payload,
    "py" -> classify_py_payload
  }
  dispatch presets = {
    "silent"      -> preset_silent,
    "acknowledge" -> preset_acknowledge,
    "report_back" -> preset_report_back,
    "notify"      -> preset_notify
  }
```

### 2. Zero-`if` closed decision table with explicit verbose `no_match` (`python/honest-errors/src/honest_errors/__init__.py`)

```python
PAYLOAD_SOURCES = frozenset({"js", "py"})
PRESET_NAMES = frozenset({"silent", "acknowledge", "report_back", "notify"})

normalize_by_source = {"js": classify_js_payload, "py": classify_py_payload}

def normalize(source, payload, environment, timestamp):
    def unknown_source(_payload, _environment, _timestamp):
        accepted = sorted(normalize_by_source)
        return {
            "code": "unknown_source",
            "message": f"source {source!r} matched no normalizer; "
                       f"accepted sources are {accepted}",
        }

    handler = read_or(normalize_by_source, source, lambda: unknown_source)
    return handler(payload, environment, timestamp)
```

> **Closed vs. open domains — stated honestly:** Closed vocabularies (`PresetName`, `ResponseMode`, `Environment`, `Severity`, `PayloadSource`) are enumerated across every inhabitant. Where a function also accepts open-ended input (such as a free-text error message or timestamp string), `honest-test` runs deterministic boundary and adversarial probes and marks that function `BOUNDED_PROBED` — never `PROVED`.

### 3. Live verification (structural gate + conformance laws + generative runner)

```text
$ uv run --all-packages honest-check honest-errors/src/honest_errors/__init__.py
honest-check: adoption level Declared — 58 of 58 rules enforced.
Found 0 errors, 0 warnings.

$ uv run --all-packages python honest-errors/conformance/run_conformance.py
conformance: 24 passed, 0 failed, 24 total
laws: 8 law-functions clean, 0 failures

$ uv run --all-packages python honest-test/conformance/run_conformance.py
...
honest-test conformance: 62 passed, 0 failed, 62 total
```

Every module is gated by structural contract checks (`honest-check`), live behavioral conformance and law execution (`honest-test` / `run_conformance.py`), 100% line+branch coverage, and source mutation adequacy (`mutate.py` — surviving mutants fail the gate unless formally declared equivalent in `mutants_setaside.json`).

---

## How this compares to standard tools and theorem provers

A common question is: *"Why not just combine Ruff, mypy, and Hypothesis?"* Because none of those tools closes the control domain, proves purity across the call graph, binds an architectural model to the AST, or eliminates imperative path explosion — so even together they remain **static checks plus random sampling**.

| Capability | Ruff + mypy + Hypothesis | Lean / Rocq / TLA+ | Honest Framework |
|---|---|---|---|
| **Role** | AST linter + erased type checker + random PBT | Proof assistant / model checker (separate language) | Coupled structural contract + **live exhaustive verifier** in host languages |
| **Control-flow & state model** | Open imperative Python; hidden state & `if/match` allowed | Formal math / state specs | Subtractive subset: finite one-way pipelines, closed decision tables, zero silent fallbacks |
| **Purity & I/O containment** | Not enforced | Enforced in formal model; erased at FFI boundary | Enforced structurally by role (`boundary_in`, `reader`, `orchestrator`, `fn`, `boundary_out`) + monitored live |
| **Closed-domain proof** | Random sampling only (Hypothesis) | Symbolic proof / explicit-state model checking | **Exhaustive live path execution** over every declared path |
| **Open-domain honesty** | Silent partial coverage | Manual inductive proof required | Explicitly reported as `BOUNDED_PROBED` with deterministic boundary & adversarial probes |
| **Oracle tautology check** | None built-in | Tautological specs prove trivially | **Mutation adequacy** (`mutate.py`): surviving mutants fail the gate |
| **Runtime boundary check** | Types erased at runtime | Proofs erased after extraction/compilation | Runtime boundary recognizers + `honest-observe` event lineage |
| **Host ecosystem** | Native Python | Requires proof-assistant authoring / extraction | Native Python & JS (Ruby planned); drop into Django, FastAPI, Rails, Node |

---

## Formal basis — and explicit bounds

Once structural verification establishes that a function $f$ is pure ($\text{Pure}(f)$: no hidden state, no I/O, no input mutation) and its input vocabulary $D$ is closed and finite, executing $f(x)$ on every $x \in D$ against an independent, mutation-tested oracle $P$ is **finite case elimination** — the exact same deductive rule Lean's `decide` tactic uses over a `Fintype`:

$$\frac{\text{Pure}(f) \qquad \forall x \in D,\; f(x) \Downarrow v_x \;\wedge\; P(x, v_x) = \text{true}}{\vdash \forall x \in D,\; f(x) \Downarrow \;\wedge\; P(x, f(x))}$$

Under the Curry-Howard view, the `.hd` declaration is a rich behavioral type (roles, closed vocabularies, effects, faults, boundaries, and call graph) bound 1-to-1 to the source AST. In testing terms, this subsumes both **model-based testing (MBT)** (the model cannot drift from the AST, and finite pipelines make traversal exhaustive on closed domains) and **property-based testing (PBT)** (declared vocabularies replace hand-written random generators with complete case elimination on closed domains and deterministic boundary, adversarial, and mutation probes on open domains).

**Explicit bounds (what this does *not* claim):**
- **Infinite inductive domains & concurrency:** Honest Framework does not prove universal theorems over unbounded $\mathbb{N}$, arbitrary inductive trees, cryptographic fields, compiler preservation, or distributed concurrency/liveness. Use Lean, Rocq, or TLA+ for those.
- **Open domains:** Any function accepting unbounded strings or numerics is reported as `BOUNDED_PROBED`, never `PROVED`.
- **Trusted Computing Base (TCB):** Unlike Lean's small verified kernel, Honest Framework verifies relative to the host runtime (CPython/Node), `honest-parse`, and `honest-check` — the same runtime your application already trusts in production.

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
- [`articles/`](articles/) — Explanatory essays (`honest-advantages`, `honest-testing`, `honest-type-magic`, `finite-testability-explained`)
- [`INSTRUMENT_CONE_SYNTHESIS.md`](INSTRUMENT_CONE_SYNTHESIS.md) — Epistemic anchor linking the framework to measurement visibility
- [`integration-test-challenge.md`](integration-test-challenge.md) — Public unbreakable-todo-app verification challenge

---

## Governance & companion work

Maintained under the [Open Honest Foundation](https://openhonest.org) by **Adam Zachary Wasserman** ([ORCID](https://orcid.org/0009-0002-8865-6583), [OSF](https://osf.io/user/8t64r)).

- **[Slop Audit](https://github.com/openhonest/slop-audit)** — companion measurement instrument for software verifiability and code quality (try Layer 1 live at [try.slopaudit.org](https://try.slopaudit.org)). Honest Framework governs how code is written so closed domains can be verified exhaustively; Slop Audit measures whether an existing codebase *can* be verified exhaustively (mutable-state ratio, finite decision space, order-independent tests, plus live test and mutation runs).
- **Documentation & architecture explorer:** [honestframework.software](https://honestframework.software) (source: [openhonest/honestframework-website](https://github.com/openhonest/honestframework-website))
- **Licenses:** Code **Apache-2.0** ([`LICENSE`](LICENSE)) · Documentation **CC-BY-NC-4.0** ([`LICENSE-DOCS`](LICENSE-DOCS))
