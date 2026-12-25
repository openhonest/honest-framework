# Finite-testability: the shared definition

We publish this v0.2 spec as a locked, tool-neutral, shared reference. Here we define the common finite-testability criterion used by both the Honest Framework gate (`honest-check` `HC-P018`, `honest-test` §4.8) and the Slop Audit meter (`L1.18` / `L1.19`). Both tools implement it independently and pass the same conformance vectors (`finite-testability-vectors.json`). Neither tool imports the other: Slop Audit **cites** this spec and **vendors** the vectors by case id.

Interim location note: this spec currently lives under `honest-framework/specs/` only because the Foundation repository is not yet initialized. Maintainers can relocate it to a neutral Foundation home without change; its current directory does not imply framework ownership.

## 1. The predicate

We classify a field `S` as **testability-neutral** iff the host's production decisions reaching `S` partition `S`'s domain into a statically-enumerable finite set of equivalence classes.

We measure **partition-count rather than value-count**: testability scales with how many equivalence classes the host's branches impose on `S`, rather than how many values `S` can hold. For example, `if count >= max` splits a 64-bit integer into two classes, so a counter compared only against constants stays cheap to test. By contrast, if the host uses `S` as an unbounded lookup key, the lookup creates an unbounded arm-space, so `S` fails the predicate.

The gate and the meter treat **observe-only state** as the degenerate neutral case with an empty reaching-set whenever an observer writes `S` and no production decision reads `S`.

## 2. Definitions

- We define a **production decision** as any site where the host uses a value to choose an action—a branch condition, a `match` or dispatch selector, an effect argument, a return value, or a call argument to a non-asserter.
- We define the **reaching-domain of S** as all distinct values of `S` able to reach a production decision.
- We define a **partition** as the equivalence classes imposed on the reaching-domain by production decisions (for example, `>= max` imposes two classes, while dispatching over a closed vocabulary imposes one class per member).
- We call `S` **observe-only** when `S` reaches no production decision (an empty reaching-set); an observer or boundary writes `S`, and only an asserter reads `S`.
- We call a call site's **target set bounded** when all callees it can invoke form a finite, statically-visible set. When a call site has an unbounded target set, the meter cannot compute the reaching-domain (§6).
- We say a reference to `S` is in **call-target position** when it serves directly as the callee of a call site (`S(...)`, `await S(...)`). In this position, the host invokes `S` to choose *what executes* without reading `S` as an operand in an arm selector.
- We define an **injected collaborator** as a field `S` bound once at construction or module setup whose every non-assignment reference appears in call-target position. The host never mutates `S`, never passes `S` as a bare argument, never returns `S` whole, and never reads `S` into a condition.

## 3. Verdicts

The gate and the meter assign every field `S` exactly one of three verdicts:

- **NEUTRAL** means `S`'s reaching partition forms a statically-enumerable finite set (or is empty), so `honest-test` can test `S` finitely.
- **PROMISCUOUS** means `S`'s reaching partition is *provably* unbounded (for example, a shared-write field reaching an unbounded-key dispatch), so the tool proves `S` is not finitely testable.
- **UNRESOLVED** means the tool cannot decide `S`'s reaching-set statically within the analysis scope (§6). The tool fails closed, counting `S` against testability while reporting `S` as *undetermined* rather than asserting `S` is promiscuous.

## 4. Operational rules

- The meter analyzes each **class or module as a whole** rather than one function at a time. Class methods contain all writers to instance fields and all self-branches, so the meter can enumerate them without a whole-program pass. At function scope everything escapes; at class scope most instance fields resolve.
- The meter treats **returns as outputs**: when a function returns `S`, the meter assigns `NEUTRAL` to `S` for that function because the caller owns covering the returned domain (compositional). Returned values never fail closed.
- The meter **fails closed to `UNRESOLVED`** only when the host passes `S` to an unbounded call target or hides the reaching-set behind reflective or dynamic access. When a shared-write field reaches an unbounded-partition decision, the meter proves `S` is `PROMISCUOUS` rather than unresolved.
- The meter treats **call-target position compositionally**, just like return position: when the host invokes `S(...)`, the call site never reads `S` to choose an arm. Instead of failing closed or guessing, the meter tracks what the call returns like any other returned value and inspects how the host uses it:
  - If the host returns or discards what `S(...)` returns, nothing partitions `S`'s domain, so the meter assigns `NEUTRAL` (`drives-a-decision = no`).
  - If the host branches on what `S(...)` returns, the host's finite arm count bounds the partition, so the meter assigns `NEUTRAL` (`drives-a-decision = yes`) because the host distinguishes only collaborator responses taking different arms.
  - If the host feeds what `S(...)` returns into an unbounded dispatch, the ordinary rules apply and the meter assigns `PROMISCUOUS`.

  The collaborator owns its own testability check when it runs, just as a caller owns a returned value's domain. We apply this clause to `S` alone; any **arguments** passed through `S(...)` still reach an unbounded target and stay `UNRESOLVED`, preserving §6's decidability precondition.
- The meter verifies **injected collaborator identity**: because the proof relies on `S` remaining the originally injected collaborator, three constructs defeat its premises and keep `S` `UNRESOLVED`:
  - **Not instance state:** the meter applies this clause only to fields with enumerable writers—fields of a class or struct bound at construction. Because any compilation unit can assign a module-level callable slot (such as a C function pointer or a module global), the meter cannot enumerate its writers and keeps it `UNRESOLVED`.
  - **Rebinding:** if the host assigns a call target in more than one place, it introduces runtime rebinding of dispatch (the construct rejected by `honest-test` §4.8), making the live callee depend on hidden history.
  - **Reaching in:** if the host writes through the slot (`S.attr = v`) or mutates `S` in place, the host depends on internal collaborator structure the meter cannot enumerate.

  Whenever the host uses `S` outside call-target position or outside these three constructs, the meter evaluates `S` under the ordinary rules.
- The meter treats **declared closed-set dynamic access as bounded**: when the host calls `getattr`, `setattr`, or `import` with a name drawn from a *declared closed set* (a vocabulary, watch-list, or enum), the callee set remains bounded and the meter assigns `NEUTRAL`. Only an *unbounded* name argument triggers a violation, drawing the line between bounded and unbounded rather than static and dynamic.

## 5. Two forces, one predicate: the gate/meter asymmetry

The two tools enforce the same predicate differently because they have different evidence:

- **The gate** (Honest Framework, declaration-aware) requires local provability and rejects non-conforming code: `honest-check` requires closed-set dispatch (`HC-P001`), `honest-type` requires declared Sets, and `HC-P018` requires bounded call targets. Programmers mark observe-only instrumentation explicitly by **declaration**—via a role, a boundary marker, or `# honest: disable <rule> <reason>`—never by guesswork. By forbidding constructs that create unbounded reaching-domains, the gate establishes finite-testability by construction without computing partitions.
- **The meter** (Slop Audit, declaration-agnostic) audits arbitrary repositories without requiring upfront declarations. It infers the reaching-domain from the AST, **fails closed to UNRESOLVED** wherever it lacks proof, and publishes that coverage gap (§7). Code receives a `NEUTRAL` verdict only when the meter can prove its reaching-domain locally, keeping the burden of proof on the code.

Both tools apply one shared definition using different evidence: the gate rejects non-conforming code, while the meter measures arbitrary repositories.

## 6. The decidability precondition

The meter cannot soundly compute the reaching-domain whenever dynamic dispatch, reflection, `getattr`/`import` on unbounded input, or monkeypatching obscure where `S` flows and what reads `S`. The gate rejects those exact constructs (`HC-P018` for unbounded call targets and `honest-test` §4.8 for runtime rebinding) because excluding them makes the partition **locally computable**. The gate enforces the decidability precondition upfront, while the meter fails closed on those constructs and names them.

## 7. Coverage disclosure (meter obligation)

Any meter auditing arbitrary code MUST publish its coverage beside the ratio so readers can inspect unanalyzed regions. The meter MUST report a **decomposable** matrix rather than a single scalar, because an aggregate figure such as "90% resolvable" can hide the fact that 100% of security-critical fields failed closed. Meters report this two-dimensional matrix per module and per finding-band:

|                | observe-only | drives-a-decision |
|----------------|--------------|-------------------|
| NEUTRAL        | count        | count             |
| PROMISCUOUS    | count        | count             |
| UNRESOLVED     | count        | **headline blind spot** |

The **UNRESOLVED-and-drives-a-decision** cell highlights the critical blind spot where the score is both consequential and only a lower bound. When a repository shows a low resolvable fraction, auditors treat that gap as a finding on its own: the code is too dynamic to measure completely, so the reported score acts only as a lower bound.

## 8. Conformance vectors

Both tools pass the same cases in `finite-testability-vectors.json` (the gate by construction and declaration, the meter by measurement). Below are the locked cases and expected verdicts:

| case id | verdict | drives a decision | reason |
|---|---|---|---|
| observe-only-recorder | NEUTRAL | no | empty reaching-set |
| value-indexed-cache | PROMISCUOUS | yes | reaching partition unbounded (unbounded key) |
| multi-writer-capped-counter | NEUTRAL | yes | domain {0..N}, two classes; writer-count irrelevant |
| raw-int-vs-constant | NEUTRAL | yes | partition = comparison count + 1 |
| single-writer-local-but-dynamic-dispatch | UNRESOLVED | yes | callee set unbounded; single-writer + local is not sufficient |
| invoked-only-collaborator | NEUTRAL | no | bound once and only ever invoked; the result is returned, so no decision partitions its domain |
| invoked-result-reaches-a-condition | NEUTRAL | yes | the host branches on what the collaborator returned; partition = the host's arm count |
| rebound-call-target | UNRESOLVED | yes | the invoked slot is assigned in more than one place: runtime rebinding of dispatch |
| collaborator-mutated-through-the-slot | UNRESOLVED | yes | the host writes through the slot, so S is not provably the value that was injected |
| module-level-invoked-slot | UNRESOLVED | yes | a module global holding a callable: any compilation unit can assign it, so no writer set is enumerable |
| returned-raw-value | NEUTRAL | n/a | compositional; the caller's concern |
| module-global-in-branch | PROMISCUOUS | yes | shared-write into an unbounded partition |
| pass-to-unknown-callee | UNRESOLVED | yes | reaching-set undecidable (the HC-P018 construct) |
| closed-set-dispatch | NEUTRAL | yes | partition = the closed Set's members, enumerable |
| bounded-enum-accumulator-driving-branch | NEUTRAL | yes | finite reaching-domain; drives behaviour yet stays bounded |

## 9. Governance and independence

- Both tools follow **cite-and-vendor** independence: neither tool imports the other. Slop Audit cites §1 as its definition and vendors §8's vectors by case id, while the framework's `HC-P018` and `honest-test` §4.8 cite this spec.
- Under **supersession**, the partition-count model (§1) replaces any prior scalar mutable-state ratio. On a re-run, a meter should report the pre-partition scalar alongside the three-verdict distribution.
- Under **pre-registration**, authors must pre-register any new measured indicator built on this spec rather than folding it into a frozen indicator.
- For **relocatability**, maintainers treat this spec and its vectors as a standalone artifact intended for a neutral Foundation home.
