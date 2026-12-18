# Honest Framework in Programming Language Theory

**Summary.** Formally, a programming language is an abstract specification; compilers, interpreters, and runtimes are implementations of that specification. Under that definition, the Honest Framework is a **subtractive, host-embedded sublanguage specification** — intentionally delivered as a framework specification so practitioners get language-level verification guarantees at library adoption cost.

---

## 1. Languages are specifications; runtimes are implementations

A programming language consists of an abstract specification:

1. **Syntax** — the grammar of legal programs.
2. **Static semantics** — well-formedness rules for types, scopes, declarations, and bindings.
3. **Dynamic semantics** — what legal programs do when executed.

What engineers install and run — CPython, PyPy, V8, GCC, Clang, HotSpot, `rustc` — are **implementations** of those specifications, not the languages themselves.

Real-world languages sit on a spectrum of how cleanly the specification is separated from its implementations:

- **Spec-first languages** (ISO C and C++, ECMAScript, Ada, Scheme, SQL, Standard ML) publish an independent standard to which multiple implementations conform.
- **Reference-implementation-first languages** (Python/CPython, Rust/`rustc`, Go/`gc`, Ruby/MRI) publish a language reference, while one canonical implementation settles ambiguities where the prose is silent.
- **Implementation-defined languages** (many early scripting languages and ad hoc DSLs) have no independent specification; the behavior of the lone interpreter *is* the language.

The Honest Framework is **spec-first**. The language-agnostic specifications under `specs/` and the portable conformance suite are the source of truth. The Python, JavaScript, and future adapters are implementations checked against the specification, not the other way around.

---

## 2. Why Honest Framework is a host-embedded sublanguage

The Honest Framework does not merely offer helper functions or style advice. It defines all four planes of a verified sublanguage embedded inside a host language:

1. **Syntax (legal subset).** Programs are composed from `.hd` declarations, pure functions, finite one-way pipelines, declared boundary recognizers, and closed decision tables. Every decision table must end with an explicit `no_match` clause returning a verbose `Fault` (naming the function, what was expected, and what was received); silent fallbacks are forbidden. Unconstrained host control flow — `if`/`elif`/`else` value-dispatch, `match`, loops, classes carrying hidden state, and exception swallowing in business logic — is excluded from the legal subset.
2. **Structural well-formedness (`honest-check`, `honest-design`).** Structural obligations are enforced mechanically at commit time, rejecting programs outside the legal subset. As noted in `README.md`, `.hd` declarations act as rich types (declaring roles, effects, faults, boundaries, and call graph) that `honest-check` binds 1-to-1 to the source AST.
3. **Execution semantics.** Execution follows deterministic, pure dataflow with explicit `Result`/`Fault` channels. Side effects and I/O are quarantined to declared boundaries, where runtime boundary recognizers hold live input to the declared domain.
4. **Live verification semantics (`honest-test` and conformance suites).** The Honest Framework is **not a static checker**. It pairs structural contract enforcement with **live execution**: contract tests, 100% branch coverage, mutation adequacy, and deliberate fault-injection (apophatic) runs. By constraining control flow into finite, one-way pipelines and closed decision tables, it eliminates imperative combinatorial path explosion and executes **every declared path exhaustively** on closed domains ($\vdash_{\text{exhaust}}$). Where a domain remains open-ended (unbounded numerics or strings), the verifier honestly reports the function as `BOUNDED_PROBED` rather than proved.

From a testing-theory perspective, this single design also subsumes two established disciplines:

- **Model-based testing (MBT):** `.hd` is the behavioral model, bound mechanically to the source AST so it cannot drift, with exhaustive path execution replacing sampled traversal on closed domains.
- **Property-based testing (PBT):** Declared vocabularies upgrade random input generation to complete case elimination on closed domains, while driving deterministic boundary, adversarial, purity, and mutation probes on open domains.

---

## 3. Precedent: subtractive sublanguages

The only pieces the Honest Framework intentionally does *not* build from scratch are a standalone compiler, runtime, and standard library. It delegates primitive expression evaluation and execution to the host language (Python, JavaScript, Ruby, and beyond) while taking over control flow, error handling, boundary contracts, and verification semantics.

In programming language theory, this places the Honest Framework in the family of **subtractive sublanguages** — strict, verifiable subsets carved out of an existing host language rather than invented outside it. Historical precedents include:

- **SPARK** (carved out of Ada) — removes constructs that defeat formal analysis while staying valid Ada.
- **MISRA C** (carved out of C) — forbids undefined and error-prone subsets to make safety-critical C analyzable.
- **Verified compiler subsets** (such as CompCert's Clight) — restrict a host language to a clean core with tractable semantics.

The Honest Framework extends this subtractive tradition in a specific direction: instead of targeting proof-assistant theorem proving (Lean, Coq, Agda), it subtracts precisely the imperative features that cause path explosion and hidden state, making **exhaustive live path execution** tractable over ordinary application modules.

---

## 4. Why we deliver it as a framework specification

Even though the Honest Framework functions formally as a host-embedded sublanguage, positioning and shipping it as a **framework specification** is a deliberate engineering choice:

- **Zero toolchain cliff.** Practitioners keep their host language, runtime, package ecosystem, debugger, and web framework (Django, FastAPI, Rails, Node). Nothing new must be compiled or hosted; teams switch on a discipline inside what they already run.
- **LLM fluency.** Modern coding models have orders of magnitude more training data in Python and JavaScript than in any bespoke formal language. Embedding the formal subset inside mainstream host languages lets AI generate idiomatic host code that the framework then constrains structurally and verifies by live execution.
- **Cross-language portability.** Because the specification is host-independent and verified by a portable conformance suite and bootstrapped build order, each host implementation enforces the same semantics across runtimes without fragmenting the standard.

In short: **subtractive sublanguage in formal theory; framework specification in practice.**
