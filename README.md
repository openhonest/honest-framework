# Honest Framework

**Strict subtractive architecture + live exhaustive verification for Python and JavaScript.**

Honest Framework is a working verification toolchain (`honest-check`, `honest-test`, `mutate.py`, and 21 Python packages totaling ~19,000+ lines of implementation code, plus 4 JavaScript packages, Apache-2.0) built around one design bet: instead of trying to verify arbitrary imperative code after it is written, restrict business-logic modules to **pure, one-way pipelines and closed decision tables** bound to `.hd` contracts so live verification can **execute every declared path on closed domains automatically** and fail the gate on any surviving source mutant.

It is **not a linter and not a static analyzer**. Structural rules (`honest-check`) and live execution (`honest-test` + `mutate.py`) work as one coupled gate — especially useful for keeping LLM-generated code from smuggling hidden state, silent fallbacks, or untestable branches past a passing test suite.

---

## Real code, real `.hd` contract, real verification output

First, an excerpt of a real `.hd` module contract ([`python/honest-type/honest-type.hd`](python/honest-type/honest-type.hd)) declaring zero I/O and closed finite vocabularies (never plain open `str`):

```hd
module honest-type
  layer foundation
  inputs  = { }
  outputs = { }

  set recognizer_kinds = { "set", "insensitive", "predicate" }
  vocabulary RecognizerKind = { recognizer_kinds }

  set fault_categories = { "client", "server" }
  vocabulary Category = { fault_categories }
```

Second, a closed-domain state machine built with [`honest_type.state_machine`](python/honest-type/src/honest_type/state_machine.py) — zero classes, zero `if`/`match`, immutable transition table (`MappingProxyType`), and an explicit verbose `Fault` on every undeclared `(state, event)` pair (zero silent fallbacks):

```python
from honest_type.state_machine import state_machine, transition
from honest_test.machines import (
    test_valid_transitions,
    test_invalid_transitions,
    test_adversarial_state_machine,
)

order = state_machine(
    states={"draft", "submitted", "approved", "rejected"},
    events={"submit", "approve", "reject", "cancel"},
    transitions={
        ("draft", "submit"): "submitted",
        ("submitted", "approve"): "approved",
        ("submitted", "reject"): "rejected",
        ("draft", "cancel"): "rejected",
    },
    initial="draft",
    terminal=["approved", "rejected"],
)

transition(order, "draft", "submit")
# -> {'state': 'submitted'}

transition(order, "approved", "cancel")
# -> {'is_err': True, 'code': 'no_transition',
#     'message': 'No transition for (approved, cancel)',
#     'category': 'client', 'results': [],
#     'detail': {'state': 'approved', 'event': 'cancel'}}

# Exhaustively exercises all 4 x 4 = 16 (state, event) pairs + adversarial probes:
assert test_valid_transitions(order, transition) == []       # all 4 legal edges
assert test_invalid_transitions(order, transition) == []     # all 12 illegal pairs fault cleanly
assert test_adversarial_state_machine(order, transition) == []  # unknown states/events/terminal exits
```

Running the actual verification gates on `honest-type` itself (structural rules + portable conformance suite + behavioral laws + full source mutation adequacy):

```text
$ uv run --all-packages honest-check honest-type/src/honest_type/
honest-check: adoption level Declared — 58 of 58 rules enforced.
Found 0 errors, 0 warnings.

$ uv run --all-packages python honest-type/conformance/run_conformance.py
conformance: 94 passed, 0 failed, 94 total
HT laws: 74 passed, 0 failed, 74 total

$ uv run --all-packages python mutate.py type
mutate: honest-type — 455 caught, 8 set aside, 0 undeclared, 0 undecided of 463 mutants
mutate: every mutant is caught or declared equivalent — the suite is mutation-adequate.
```

---

## How the four pieces fit together

1. **Subtractive subset (`honest-check`, 58 rules).** Inside pure modules, `honest-check` forbids stateful classes, `if`/`elif`/`else` value-dispatch, `match`, control-flow loops, off-boundary I/O, swallowed exceptions, and silent defaults (`.get(k, default)`). Every decision table must end in an explicit `no_match` clause returning a verbose `Fault` naming what was expected, what was received, and the function.
2. **Enforced purity + 1-to-1 `.hd` binding (`honest-design`, `honest-check`).** Each module declares its closed vocabularies, roles (`boundary_in`, `reader`, `orchestrator`, `fn`, `boundary_out`), side effects, faults, and call graph in a `.hd` file. Purity in Python is not assumed — `honest-check` enforces a closed-world allowlisted Pure Kernel (`HC-P004`, `HC-P021`: no mutable module globals, no closures over mutable state, no non-allowlisted imports/builtins, no parameter mutation), backed by live I/O (`io_monitor`) and input-mutation (`detect_mutation`) monitors inside `honest-test`.
3. **Exhaustive live execution + mutation adequacy (`honest-test`, `mutate.py`).** On closed finite vocabularies, `honest-test` executes every declared combination live — finite case elimination, not random sampling. To prevent combinatorial blowup across multi-variable modules, narrow link signatures (`dispatch ... from <field>`) decompose products ($\prod |D_i|$) into per-link sums ($\sum |D_i|$) joined by verified chain seams; if a domain still exceeds the runner budget, `honest-test` fails closed (`undecided`) rather than silently sampling. On open-ended inputs (arbitrary strings, timestamps, unbounded numbers), `honest-test` runs deterministic boundary, adversarial, and unicode-confusable probes and labels those functions **`BOUNDED_PROBED` — never `PROVED`**. Surviving source mutants fail the gate unless formally declared equivalent in `mutants_setaside.json`.
4. **Runtime boundary enforcement.** Boundary recognizers validate live production inputs against the same declared vocabularies, and `honest-observe` records event lineage back to the verified functions.

---

## Why not `Enum` + `mypy` + `pytest.mark.parametrize` + `Pydantic` + `mutmut`?

That is the strongest practical alternative in Python, and for teams that want opt-in discipline on selected functions, it works well. Honest Framework exists for the four gaps that assembled stack leaves open — especially when AI agents write code:

| Gap | `Enum` + `mypy` + `pytest` + `Pydantic` + `mutmut` | Honest Framework |
|---|---|---|
| **Whole-module purity & hidden state** | `mypy` and `Pydantic` never stop a function from reading `os.environ`, `datetime.now()`, a global cache, or mutating inputs | Enforced structurally (`HC-P004` Pure Kernel + `HC-P021` immutability) and monitored live (`io_monitor`, `detect_mutation`) |
| **Opt-in drift vs. whole-module contract** | `pytest.mark.parametrize` and `assert_never` are opt-in per test/function; an LLM can add an unparametrized branch or silent `else` | `.hd` binds 1-to-1 to the source AST; `honest-check` rejects unmodeled branches, classes, and silent fallbacks across the whole module |
| **Open vs. closed honesty** | Easy to assume 100% line coverage means every domain case was covered | Closed finite vocabularies are executed exhaustively; open-ended strings/numbers are explicitly labeled `BOUNDED_PROBED` |
| **Coupled mutation & conformance gate** | Separate tools with separate configs; mutation testing rarely wired into the contract gate | Single pre-commit/CI gate combining `honest-check` + portable `suite.json` oracles + 100% branch coverage + `mutate.py` |

### Where it sits in formal methods

A formal method consists of three parts (Wing 1990; Clarke & Wing 1996): a specification language with defined semantics (`.hd`), an implementation, and a mechanical checker that establishes conformance between them. Formal verification has two classical branches: **symbolic/inductive theorem proving** (Lean, Rocq) over infinite domains, and **explicit-state verification** (SPIN, TLC for TLA+, Murphi), which proves finite state spaces by exhaustively exploring every reachable state.

Honest Framework belongs to the explicit-state branch, applied directly to executable pure host code so the model and implementation cannot drift. `honest-check` acts as a subset soundness/effect checker (analogous to SPARK's subset examiner, not a style linter), and `honest-test` + `mutate.py` discharge closed-domain obligations by live exhaustion and mutation adequacy. For unbounded inductive math, cryptographic algorithms, verified kernels, or distributed concurrency/liveness, use Lean, Rocq, or TLA+.

---

## Trade-offs, lock-in, and current status (read before adopting)

- **Ergonomics (AI-written, human-audited) & self-hosted proof of scale:** Banning `if`/`match`/loops/classes inside pure modules fights idiomatic OO Python on purpose. That trade-off shifts when AI coding agents generate the closed dispatch tables and `.hd` contracts deterministically while humans audit flat tables and explicit `Fault` clauses. Nor is it limited to toy rule engines: the entire ~19,000-LOC Python workspace itself (`honest-parse`, `honest-type`, `honest-check`, `honest-test`, `honest-persist`, `honest-observe`, `honest-errors`, `honest-alerts`, and sibling packages) is written in Honest Code and passes its own 58-rule gate.
- **Zero runtime lock-in:** Honest Code is plain stock Python and JavaScript — pure functions, `frozenset`, `MappingProxyType`, and dicts, with no custom compiler, no proprietary runtime, and no framework base classes. If this repository disappeared tomorrow, every module you wrote keeps running unmodified on stock CPython or Node, and disabling the gate requires zero code changes.
- **Explicit scope limits:** Does not prove properties over unbounded integers/strings, arbitrary recursive trees, or concurrent/distributed interleavings. Does not replace Hypothesis's random shrinking on complex recursive inputs. Verification is relative to the host runtime (CPython/Node), `honest-parse`, and `honest-check` (not a minimal proof kernel).
- **Early-stage, single-maintainer project:** Built and maintained under the [Open Honest Foundation](https://openhonest.org) by Adam Zachary Wasserman ([ORCID](https://orcid.org/0009-0002-8865-6583)). Today the repo ships active reference implementations in **Python** (21 packages, 16 portable `suite.json` suites, 470+ contract cases) and **JavaScript** (4 packages + gates + `js_mutate.py`), with **Ruby** as a planned Phase 2 on-ramp. Production adoption outside the author's own systems is still early.

---

## Running the gates locally

```sh
./bootstrap.sh
```

`bootstrap.sh` (idempotent) wires git hooks to `.githooks/`, verifies `uv`, and syncs the workspace. On staged Python/feature changes, the gate runs parser verification, `honest-check`, conformance suites, 100% coverage, feature traceability, and file-scoped mutation adequacy (`mutate-affected.sh` mutates only changed files to stay fast; whole-tree `mutate-all.sh` runs in CI).

Applications consuming the published packages do not need to run the framework's internal conformance gates unless they opt into declaration-level checking.

---

## Repository layout

- [`specs/`](specs/) — Language-agnostic normative specifications (start with [`specs/READING-ORDER.md`](specs/READING-ORDER.md))
- [`python/`](python/) — Python reference workspace (`uv`, 21 packages: `honest-parse`, `honest-type`, `honest-design`, `honest-check`, `honest-check_cli`, `honest-test`, `honest-dispatch`, `honest-mutation`, `honest-persist`, `honest-errors`, `honest-observe`, `honest-alerts`, `honest-auth`, `honest-estimate`, `honest-features`, `honest-gherkin`, `honest-page`, `honest-rca`, `honest-render`, `honest-state`, `honest-utilities`, plus `mutate.py` and coverage/traceability gates)
- [`javascript/`](javascript/) — JavaScript reference implementation (`honest-boot`, `honest-components`, `honest-dom`, `honest-format`, plus `gate.sh`, `feature-gate.sh`, and `js_mutate.py`)
- [`ruby/`](ruby/) — Ruby Phase 2 bootstrapping on-ramp
- [`principles/`](principles/), [`methodology/`](methodology/), [`articles/`](articles/) — Design rationale, contract testing, and explanatory essays

---

## Companion tools & licenses

- **Documentation site:** [honestframework.software](https://honestframework.software) (source: [openhonest/honestframework-website](https://github.com/openhonest/honestframework-website))
- **Companion measurement tool:** [Slop Audit](https://github.com/openhonest/slop-audit) ([try.slopaudit.org](https://try.slopaudit.org)) — measures whether an existing codebase is finitely testable (mutable-state ratio, decision space, order-independent tests, plus live test/mutation runs)
- **Licenses:** Code **Apache-2.0** ([`LICENSE`](LICENSE)) · Documentation **CC-BY-NC-4.0** ([`LICENSE-DOCS`](LICENSE-DOCS))
