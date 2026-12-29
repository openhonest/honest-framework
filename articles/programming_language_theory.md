# Honest Framework in Programming Language Theory

In the theory of programming languages, a language is an abstract specification, while compilers, interpreters, and virtual machines are implementations of it. By that standard, the Honest Framework is a **subtractive sublanguage embedded in a host language**. We package and ship it as a framework specification so programmers get language-level verification while keeping their existing runtime and library ecosystem.

---

## 1. Languages are specifications; runtimes are implementations

An abstract language specification defines three parts:

- **Syntax** defines the grammar of legal programs.
- **Static semantics** defines the well-formedness rules for types, scopes, declarations, and bindings.
- **Dynamic semantics** defines what legal programs do when they run.

Tools programmers install and execute—CPython, PyPy, V8, GCC, Clang, HotSpot, `rustc`—are **implementations** of those specifications rather than the languages themselves.

Real-world languages sit along a spectrum of how strictly teams separate a specification from its implementations:

- **Spec-first languages** (ISO C and C++, ECMAScript, Ada, Scheme, SQL, Standard ML) publish an independent standard to which multiple implementations conform.
- **Reference-implementation-first languages** (Python/CPython, Rust/`rustc`, Go/`gc`, Ruby/MRI) publish a language reference while one canonical runtime settles edge cases where the prose is silent.
- **Implementation-defined languages** (many early scripting languages and ad hoc DSLs) have no independent standard; the lone interpreter defines how programs behave.

The Honest Framework is **spec-first**. We treat the language-agnostic documents under `specs/` and the portable conformance suite as the source of truth. We verify the Python, JavaScript, and future host adapters against that specification, not the other way around.

---

## 2. Why Honest Framework is a host-embedded sublanguage

The Honest Framework defines all four layers of a verified sublanguage embedded inside a host language.

### Syntax (legal subset)

You build programs from `.hd` contract files, pure functions, finite one-way pipelines, declared boundary recognizers, and closed decision tables. Every decision table must end with an explicit `no_match` clause returning a verbose `Fault` naming the function, what you expected, and what arrived; silent fallbacks are forbidden. The legal subset excludes unconstrained control flow in the host language—such as `if`/`elif`/`else` value-dispatch, `match`, loops, classes carrying hidden state, and swallowed exceptions in business logic.

### Structural well-formedness (`honest-check`, `honest-design`)

`honest-check` and `honest-design` enforce structural rules mechanically before commit, rejecting any program stepping outside the legal subset. As described in `README.md`, `.hd` files declare roles, effects, faults, boundaries, and call graphs, and `honest-check` binds them 1-to-1 to the source AST.

### Execution semantics

At runtime, your code executes as deterministic, pure dataflow with explicit `Result`/`Fault` channels. You quarantine side effects and I/O at declared boundaries, where runtime recognizers hold live input to the declared domain.

### Live verification semantics (`honest-test` and conformance suites)

The Honest Framework is **not a static analyzer**: it pairs structural contract checks with **live execution**—contract tests, 100% branch coverage, mutation adequacy, and deliberate fault-injection (apophatic) runs. Because finite one-way pipelines and closed decision tables eliminate imperative combinatorial path explosion, `honest-test` executes **every declared path exhaustively** on closed domains ($\vdash_{\text{exhaust}}$). Whenever a domain stays open-ended (such as unbounded numbers or arbitrary strings), the runner honestly marks the function `BOUNDED_PROBED` instead of proved.

From a testing-theory perspective, you get two established disciplines in one tool:

- **Model-based testing (MBT):** The `.hd` contract acts as the behavioral model, bound mechanically to the source AST so it cannot drift, while `honest-test` replaces sampled traversal with exhaustive live execution on closed domains.
- **Property-based testing (PBT):** Declared vocabularies upgrade random input generation to complete case elimination on closed domains, while driving deterministic boundary, adversarial, purity, and mutation probes on open domains.

---

## 3. Precedent: subtractive sublanguages

The Honest Framework delegates primitive expressions, runtime execution, and standard libraries to the host language (Python, JavaScript, Ruby, and beyond) instead of building a standalone compiler or VM from scratch. In exchange, the framework takes over control flow, error handling, boundary contracts, and live verification.

In the theory of programming languages, scholars call this family **subtractive sublanguages**: strict, verifiable subsets carved out of an existing host language rather than invented outside it. Well-known precedents include:

- **SPARK** (carved out of Ada) removes features defeating formal analysis while staying valid Ada.
- **MISRA C** (carved out of C) forbids undefined and error-prone constructs so safety-critical C can be checked reliably.
- **Verified compiler subsets** (such as CompCert's Clight) restrict a host language to a clean core with tractable semantics.

The Honest Framework extends this subtractive tradition in a practical direction: instead of targeting interactive theorem provers (such as Coq, Agda, or Isabelle), we subtract the imperative features causing path explosion and hidden state, so `honest-test` can execute every closed-domain path live on ordinary application code.

---

## 4. Why we ship it as a framework specification

Even though the Honest Framework behaves formally as a host-embedded sublanguage, shipping it as a **framework specification** gives teams three practical advantages:

- You adopt **no new toolchain**, because programmers keep their host language, runtime, package manager, debugger, and web framework (Django, FastAPI, Rails, Node). You compile and host nothing new; your team turns on a strict discipline inside the stack you already run.
- You get **strong LLM fluency**, because modern coding models have orders of magnitude more training data in Python and JavaScript than in any bespoke formal language. When you embed the verifiable subset inside mainstream languages, LLMs write idiomatic host code while `honest-check` and `honest-test` enforce the rules structurally and verify behavior live.
- You keep **cross-language portability**, because we keep the spec host-independent and validate it with a portable conformance suite and bootstrapped build order, so every adapter enforces the same semantics across runtimes without fragmenting the standard.

Formally, the Honest Framework is a subtractive sublanguage; in day-to-day adoption, teams use it as a framework specification.
