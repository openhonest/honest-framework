# Honest Framework

**Honest Framework is a Python and JavaScript verification toolchain (~19,000 LOC, Apache-2.0). It enforces pure business-logic modules, executes every closed-domain path live, and fails the gate when source mutants survive.**

> **Note on documentation:** We are actively developing the reference packages, and we AI-drafted several of the deeper files in `specs/` while the design moved quickly. We are revising those files by hand now. If any prose feels stiff or lags behind the code, trust the running checks and conformance suites first, and open an issue when a doc disagrees with them.

Honest Framework stops AI-generated and human code from smuggling hidden state, silent fallbacks, or untested branches past a passing test suite. The toolchain pairs 60 structural contract checks (`honest-check`) with live exhaustive execution (`honest-test`), runtime I/O and input-mutation monitors (`io_monitor`, `detect_mutation`), 100% line-and-branch coverage, and source mutation testing (`mutate.py`).

---

## 1. What passes `ruff`, `mypy`, and unit tests — and gets caught here

Consider a typical LLM-written Python billing helper. It passes type checking and unit tests cleanly, yet it hides four silent failure modes: mutable instance state (`self.last_tier`), a swallowed `except Exception` returning `0.0`, an ambient `os.environ` read inside pure code, and a silent `RATES.get(tier, 0.0)` fallback treating a typo like `"enterprize"` as `"free"`:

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

When you run `honest-check`, the tool rejects all four mechanically before commit:

```text
$ uv run --all-packages honest-check pricing.py
honest-check: adoption level Declared — 60 of 60 rules enforced.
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

You write domain code as plain pure functions, finite one-way pipelines, and closed lookup tables (`MappingProxyType` / `frozenset`) bound 1-to-1 to a `.hd` module contract. Every lookup or dispatch table ends in an explicit `no_match` clause and returns a verbose `Fault` dict naming what the function expected, what it received, and where the mismatch occurred, eliminating silent defaults.

The example below comes from [`python/honest-type/src/honest_type/state_machine.py`](python/honest-type/src/honest_type/state_machine.py) paired with [`python/honest-test/src/honest_test/machines.py`](python/honest-test/src/honest_test/machines.py):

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

Every module also carries a `.hd` file declaring its closed vocabularies, roles (`boundary_in`, `reader`, `orchestrator`, `fn`, `boundary_out`), side effects, faults, and call graph. Here is an excerpt from [`python/honest-type/honest-type.hd`](python/honest-type/honest-type.hd):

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

Run the standalone 5-minute example in [`examples/quickstart/`](examples/quickstart/README.md) (`bash examples/quickstart/run_quickstart.sh`) to see `honest-design`, 60/60 `honest-check`, 100% branch coverage, and 100% live source mutation run on the passing counterpart to `DiscountCalculator`, or run the full gate directly on `honest-type`:

```sh
git clone https://github.com/openhonest/honest-framework.git
cd honest-framework/python
uv sync --all-packages

uv run --all-packages honest-check honest-type/src/honest_type/
uv run --all-packages python honest-type/conformance/run_conformance.py
uv run --all-packages python mutate.py type
```

You should see this output:

```text
honest-check: adoption level Declared — 60 of 60 rules enforced.
Found 0 errors, 0 warnings.

conformance: 94 passed, 0 failed, 94 total
HT laws: 74 passed, 0 failed, 74 total

mutate: honest-type — 455 caught, 8 set aside, 0 undeclared, 0 undecided of 463 mutants
mutate: every mutant is caught or declared equivalent — the suite is mutation-adequate.
```

Four verification layers run across the workspace:

- **`honest-check` enforces 60 structural and purity rules at `Declared`.** It checks `.hd`-to-AST bijection (`HC-REF005`), bans stateful classes (`HC-P003`), `if`/`match` value-dispatch (`HC-P001`), swallowed exceptions (`HC-P002`), silent defaults like `.get(k, default)` (`HC-P019`), closures over mutable state (`HC-P016`), and non-allowlisted imports or I/O in pure functions (`HC-P004`). We specify parameter-mutation checking (`HC-P021`) for the stricter `Formal` tier, and `detect_mutation` already catches parameter mutation live.
- **`honest-test` executes closed finite vocabularies exhaustively and monitors runtime purity.** Because pipelines decompose checks per link, multi-variable products stay small, and `honest-test` fails closed as `undecided` whenever a domain exceeds budget. During live runs, `io_monitor` and `detect_mutation` catch hidden I/O or caller-argument mutation, while `honest-test` probes open-ended strings and numbers deterministically and labels those functions **`BOUNDED_PROBED`** rather than **`PROVED`**.
- **`mutate.py` enforces source mutation adequacy.** The runner applies mechanical edits to module source and fails the gate whenever a mutant survives without a documented equivalence entry in `mutants_setaside.json`. Pre-commit hooks run file-scoped `mutate-affected.sh` on staged files, and CI runs `mutate-all.sh`.
- **Boundary recognizers and `honest-observe` guard live production traffic.** Boundary recognizers validate live inputs against the same declared vocabularies, and `honest-observe` links runtime events back to module functions.

---

## 4. What is actually built in this repository

- **The Python workspace (`python/`) holds 23 packages (~20,000+ LOC across 130+ source files):** `honest-parse` (shared tree-sitter boundary across 10 grammars, including custom `.hd` and Jinja grammars), `honest-type`, `honest-design`, `honest-check`, `honest-check_cli`, `honest-test`, `honest-dispatch`, `honest-mutation`, `honest-persist`, `honest-errors`, `honest-observe`, `honest-alerts`, `honest-notify`, `honest-auth`, `honest-forms`, `honest-estimate`, `honest-features`, `honest-gherkin`, `honest-page`, `honest-rca`, `honest-render`, `honest-state`, and `honest-utilities`, plus `mutate.py` and coverage/traceability gates.
- **Portable conformance suites cover 472+ language-independent contract test cases** across 16+ `suite.json` files.
- **The JavaScript workspace (`javascript/`) holds 5 packages** (`honest-boot`, `honest-components` with 12 accessible `hc-*` primitives — `accordion`, `drawer`, `dropdown`, `inline-toggle`, `modal`, `notice-band`, `picker`, `popover`, `selection-bar`, `switch`, `tabs`, `tooltip` — `honest-a11y` for WCAG 2.1 AA / ARIA `ha-*` contracts, `honest-dom`, and `honest-format`), along with `gate.sh`, `feature-gate.sh`, and `js_mutate.py`.
- **The `specs/` directory holds the language-agnostic normative docs** (start with [`specs/READING-ORDER.md`](specs/READING-ORDER.md), and see [`specs/01-framework/honest-formal-method.md`](specs/01-framework/honest-formal-method.md) for the formal $(V, A, R)$ specification and `FormalAttestation` bounds), while `ruby/` outlines the Phase 2 Ruby bootstrapping roadmap.
- **The optional `./bootstrap.sh` script wires `.githooks/` for contributors.** If your app only imports the published packages, you do not need to install the repository's internal hooks.

---

## 5. Trade-offs, zero lock-in, and limits

- **Honest Framework enforces a strict subset by design.** Banning `if`, `match`, loops, and classes inside pure modules pushes against idiomatic OO Python on purpose. Teams get the most value when LLM coding agents generate flat lookup tables and `.hd` contracts while humans audit explicit tables and `Fault` clauses — fitting workflow state machines, compliance and financial rules, and core domain modules better than throwaway scripts.
- **You keep zero runtime lock-in.** You write plain stock Python or JavaScript (`frozenset`, `MappingProxyType`, dicts, and pure functions, with zero custom compiler, proprietary runtime, or framework base classes). If this repository vanished tomorrow, every module you wrote would keep running unmodified on stock CPython or Node, and you can turn off the gate with zero code changes.
- **Honest Framework leaves unbounded proofs to specialized tools.** It does not prove properties over unbounded integers or strings, arbitrary recursive trees, cryptography, or distributed concurrency and liveness; use Rocq, TLA+, or Hypothesis for those problems. The toolchain trusts the host runtime (CPython/Node), `honest-parse`, and `honest-check` rather than a minimal proof kernel.
- **Adam Zachary Wasserman maintains the project as primary author** ([ORCID](https://orcid.org/0009-0002-8865-6583), [Open Honest Foundation](https://openhonest.org)), and external adoption is still early.

---

## Links & licenses

- Read the documentation at [honestframework.software](https://honestframework.software).
- Try the companion measurement tool [Slop Audit](https://github.com/openhonest/slop-audit) ([try.slopaudit.org](https://try.slopaudit.org)).
- We release code under **Apache-2.0** ([`LICENSE`](LICENSE)) and documentation under **CC-BY-NC-4.0** ([`LICENSE-DOCS`](LICENSE-DOCS)).
