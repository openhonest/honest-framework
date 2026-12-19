# Honest Framework

**A Python and JavaScript verification toolchain (~19,000 LOC, Apache-2.0) that enforces pure business-logic modules, executes every closed-domain path live, and fails the gate on surviving source mutants.**

Built to stop AI-generated and human code from smuggling hidden state, silent fallbacks, or untested branches past a passing test suite. Not a linter and not a static analyzer: structural checks (`honest-check`, 58 rules) are paired with live exhaustive execution (`honest-test`), runtime I/O and input-mutation monitors (`io_monitor`, `detect_mutation`), 100% line+branch coverage, and source mutation testing (`mutate.py`).

---

## 1. What passes `ruff`, `mypy`, and unit tests — and gets caught here

Consider a typical LLM-written Python billing helper. It passes type checking and unit tests cleanly, yet contains four silent failure modes: hidden mutable instance state (`self.last_tier`), a swallowed `except Exception` returning `0.0`, an ambient `os.environ` read inside business logic, and a silent `RATES.get(tier, 0.0)` fallback that treats a typo like `"enterprize"` as `"free"`:

```python
import os

RATES = {"free": 0.0, "pro": 0.15, "enterprise": 0.30}

class DiscountCalculator:
    def __init__(self):
        self.last_tier = None

    def discount_for(self, tier: str, amount: float) -> float:
        self.last_tier = tier
        try:
            if os.environ.get("PROMO_ACTIVE") == "1":
                return amount * 0.5
            return amount * RATES.get(tier, 0.0)
        except Exception:
            return 0.0
```

Running `honest-check` rejects all four mechanically before commit:

```text
$ uv run --all-packages honest-check pricing.py
honest-check: adoption level Declared — 58 of 58 rules enforced.
pricing.py:12:13: error HC-P001
branch not expressed as a dispatch table
            if os.environ.get("PROMO_ACTIVE") == "1":
pricing.py:11:9: error HC-P002
exception caught in a non-boundary function
        try:
pricing.py:5:1: error HC-P003
class declaration (inheritance or bare class)
class DiscountCalculator:
pricing.py:14:29: error HC-P019
lookup with a fallback default serves an unknown key as a known one
            return amount * RATES.get(tier, 0.0)
Found 4 errors, 0 warnings.
```

---

## 2. What passing code looks like — and what runs live

Business logic is expressed as plain pure functions, finite one-way pipelines, and closed lookup tables (`MappingProxyType` / `frozenset`) bound 1-to-1 to a `.hd` module contract. Every lookup or dispatch table must end in an explicit `no_match` clause returning a verbose `Fault` dict naming what was expected and what was received — never a silent default.

Below is working code from [`python/honest-type/src/honest_type/state_machine.py`](python/honest-type/src/honest_type/state_machine.py) paired with [`python/honest-test/src/honest_test/machines.py`](python/honest-test/src/honest_test/machines.py):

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

# Exhaustively executes all 4 x 4 = 16 (state, event) pairs + out-of-vocabulary probes:
assert test_valid_transitions(order, transition) == []          # all 4 legal edges
assert test_invalid_transitions(order, transition) == []        # all 12 illegal pairs fault cleanly
assert test_adversarial_state_machine(order, transition) == []  # unknown states/events/terminal exits
```

Every module also carries a `.hd` file declaring its closed vocabularies, roles (`boundary_in`, `reader`, `orchestrator`, `fn`, `boundary_out`), side effects, faults, and call graph (excerpt from [`python/honest-type/honest-type.hd`](python/honest-type/honest-type.hd)):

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

---

## 3. Reproduce the full gate in 60 seconds

Clone this repo and run the structural, conformance, law, and source-mutation gates directly on `honest-type` (which is itself written in this subset):

```sh
git clone https://github.com/openhonest/honest-framework.git
cd honest-framework/python
uv sync --all-packages

uv run --all-packages honest-check honest-type/src/honest_type/
uv run --all-packages python honest-type/conformance/run_conformance.py
uv run --all-packages python mutate.py type
```

Actual output:

```text
honest-check: adoption level Declared — 58 of 58 rules enforced.
Found 0 errors, 0 warnings.

conformance: 94 passed, 0 failed, 94 total
HT laws: 74 passed, 0 failed, 74 total

mutate: honest-type — 455 caught, 8 set aside, 0 undeclared, 0 undecided of 463 mutants
mutate: every mutant is caught or declared equivalent — the suite is mutation-adequate.
```

What runs across the workspace:

- **Structural & purity checks (`honest-check`, 58 rules):** Enforces `.hd`-to-AST bijection, bans stateful classes, `if`/`match` value-dispatch, control loops, swallowed exceptions, silent defaults (`.get(k, default)`), mutable module globals, non-allowlisted imports/builtins (`HC-P004`), and parameter mutation (`HC-P021`).
- **Live execution & monitoring (`honest-test`):** Executes every declared combination on closed finite vocabularies (decomposed per pipeline link so multi-variable products do not blow up; fails closed as `undecided` if a domain exceeds budget), runs `io_monitor` and `detect_mutation` live to catch hidden I/O or argument mutation, and probes open-ended strings/numbers deterministically while labeling those functions **`BOUNDED_PROBED` — never `PROVED`**.
- **Source mutation adequacy (`mutate.py`):** Mutates module source and fails the gate on any surviving mutant unless it is formally recorded as equivalent in `mutants_setaside.json`. File-scoped `mutate-affected.sh` runs on staged files in pre-commit; `mutate-all.sh` runs in CI.
- **Runtime boundary enforcement:** Boundary recognizers validate live production inputs against the same declared vocabularies, and `honest-observe` links runtime events back to module functions.

---

## 4. What is actually built in this repository

- **Python workspace (`python/`, 21 packages, ~19,000+ LOC across 122+ source files):** `honest-parse` (shared tree-sitter boundary across 10 grammars, including custom `.hd` and Jinja grammars), `honest-type`, `honest-design`, `honest-check`, `honest-check_cli`, `honest-test`, `honest-dispatch`, `honest-mutation`, `honest-persist`, `honest-errors`, `honest-observe`, `honest-alerts`, `honest-auth`, `honest-estimate`, `honest-features`, `honest-gherkin`, `honest-page`, `honest-rca`, `honest-render`, `honest-state`, `honest-utilities`, plus `mutate.py` and coverage/traceability gates.
- **Portable conformance suites:** 16 `suite.json` files containing 472 language-independent contract test cases.
- **JavaScript workspace (`javascript/`, 4 packages):** `honest-boot`, `honest-components`, `honest-dom`, `honest-format`, plus `gate.sh`, `feature-gate.sh`, and `js_mutate.py`.
- **Specifications (`specs/`):** Language-agnostic normative specs (start with [`specs/READING-ORDER.md`](specs/READING-ORDER.md); see [`specs/01-framework/honest-formal-method.md`](specs/01-framework/honest-formal-method.md) for the formal $(V, A, R)$ specification and `FormalAttestation` bounds) and a Ruby Phase 2 bootstrapping on-ramp (`ruby/`).
- **Local git hooks (`./bootstrap.sh`):** Optional idempotent setup wiring `.githooks/` for contributors. Applications using the published packages do not need to install the repo's internal hooks.

---

## 5. Trade-offs, zero lock-in, and limits

- **Strict subset by design:** Banning `if`, `match`, loops, and classes inside pure modules fights idiomatic OO Python on purpose. It works best where LLM coding agents generate the constrained tables and `.hd` contracts while humans audit flat tables and explicit `Fault` clauses — workflow state machines, compliance/financial rules, and core domain logic, not throwaway scripts.
- **Zero runtime lock-in:** Code written to these rules is plain stock Python or JavaScript (`frozenset`, `MappingProxyType`, dicts, pure functions — no custom compiler, no proprietary runtime, no framework base classes). If this repository vanished tomorrow, every module you wrote keeps running unmodified on stock CPython or Node, and turning off the gate requires zero code changes.
- **What this does not solve:** Does not prove properties over unbounded integers/strings, arbitrary recursive trees, cryptography, or distributed concurrency/liveness — use Lean, Rocq, TLA+, or Hypothesis for those. Verification relies on the host runtime (CPython/Node), `honest-parse`, and `honest-check`, not a minimal proof kernel.
- **Project stage:** Single primary maintainer (Adam Zachary Wasserman, [ORCID](https://orcid.org/0009-0002-8865-6583), [Open Honest Foundation](https://openhonest.org)); early external adoption.

---

## Links & licenses

- **Documentation:** [honestframework.software](https://honestframework.software)
- **Companion measurement tool:** [Slop Audit](https://github.com/openhonest/slop-audit) ([try.slopaudit.org](https://try.slopaudit.org))
- **Licenses:** Code **Apache-2.0** ([`LICENSE`](LICENSE)) · Documentation **CC-BY-NC-4.0** ([`LICENSE-DOCS`](LICENSE-DOCS))
