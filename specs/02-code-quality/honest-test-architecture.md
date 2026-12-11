# honest-test: Architecture Specification

**Version:** 0.1 (Draft) **Date:** March 15, 2026 **Status:** Active **Author:** Adam Zachary Wasserman

---

## 1. Purpose and Scope

honest-test is the **auto-generated verification layer** of the Honest Framework. It runs the complete test suite that honest-check has confirmed is generatable from the code's declarations.

The pipeline is two stages and runs one way only:

1. **honest-check** asks *can the complete auto-generated test suite be generated from this code?* If no, the code is dishonest and rejected at pre-commit. No suite exists to run.
2. **honest-test** runs the auto-generated suite. If any test fails, the code is buggy and rejected.

Developers write **no test code** — the vocabulary, link, recognizer, state machine, guard, and BDD-feature declarations are the test specification. Auto-generation derives every test case, every property check, every guard check, every permutation. *Defining is testing.*

honest-test tests a function according to **what kind of function it is** — the role honest-check has already given it. There are three kinds, and each gets its own strategy. Picking the strategy from the role is the whole organizing idea: you do not test wiring the way you test a calculation, and you do not test a database write the way you test either.

1. **Pure functions** — `@recognizer`, `@helper`, and any `@link` that does no I/O. Tested by **running the inputs the declarations allow**, with the strategy taken from what each declaration actually bounds. A Set is finite, so every member and every combination runs: `format_name(5) × currency_code(150) × style_name(4)` is 3,000 cases, all of them, no sampling. A bounded length runs every valid length, plus the two that must be rejected: one under the minimum and one over the maximum. A numeric range bounds the value but leaves the set of values infinite, so it is probed at limits rather than enumerated, taking Fibonacci values outward from zero in both directions to a configured ceiling, dense among small numbers and spaced among large ones. A predicate that bounds nothing enumerable — an external lookup, or a lower bound with no maximum — runs the values the programmer supplied, and a missing entry is reported, not passed over. Each result says which of these it did: probing is never reported as exhaustion. The honesty checks ride along here: each pure function is run twice on the same input and must give the same answer, must not change its input, and a chain of pure functions run twice must match; recognizers also get the near-miss inputs (one character changed, look-alike letters, control characters) and must reject them. (Sections 2, 3, 4.)

2. **Supervisory functions** — `@orchestrator`s and the chains they run: the wiring that connects pieces and passes the manifest along. They compute nothing themselves, so they are tested by **checking the joins** — every valid output of one step is accepted by the next, and faults flow where they should. This is contract checking, not input enumeration. (Section 4.6.)

3. **I/O boundary functions** — `@link(boundary=True)` / `@boundary`: the actual reads and writes (database, DOM, network). They touch the outside world, so they cannot be run purely, but nothing about them is simulated. Their input is closed like every other input: the manifest that reaches them was derived at intake from the templates. Their output is checked against the **real mechanism, never a mock**. The one seam is the injected connection, and what gets injected is a genuine driver: a real in-memory database, recreated fresh for each test, with the declared schema applied and the genuine query builders and `execute` run against it. The assertion is what the real store actually did, so there is nothing standing in that could drift from how the real thing behaves. This works for any store because what is injected is the store instance, not a substitute for its behaviour. (Sections 5, 6.)

Sitting above all three is **BDD**: developer-authored Gherkin `.feature` files. Every roled function carries **at least one gherkin scenario** stating its behaviour — more where it branches, so an orchestrator carries one per routing path and per decision — and a roled function without one is an HC-P009 diagnostic, enforced by `feature-gate.sh`. Each scenario is in turn implemented by one or more tests. The function count, not the gherkin count, is the direct function-point measure (honest-gherkin §9.2). Chain-level gherkins are filed one file per chain and carry the multi-step journeys no single function's test can express; function-level gherkins are filed alongside their function. Scaffolding is auto-generated from `@link` declarations; the developer writes only the `.feature` files. (Section 8.)

All of it shares one runner and one coverage model. Coverage is **structural, not audited**: HC-R001 (enforced in honest-check) guarantees every function has a declared role or is reachable from one, so the strategy for its kind reaches it. If auto-generation completes, coverage is complete by construction.

### 1.1 Relationship to Other Specs

The test generation algorithms in this document were originally specified in `honest-type-architecture.md` section 15. That document now defers to this one as the canonical reference. `honest-type-architecture.md` section 16 (conformance suite) remains in that document; it is the cross-language contract for implementing `classify()` and is not honest-test's concern.

honest-test depends on honest-check's declaration graph. It reads the same vocabulary, binding, link, and chain declarations that honest-check analyzes statically, and exercises them dynamically.

### 1.2 What honest-test Covers

- Auto-generated classification tests derived from vocabulary declarations
- Auto-generated chain contract tests derived from link declarations
- Honesty tests: purity, mutation detection, idempotency, boundary isolation
- State machine exhaustive testing
- honest-persist query contract tests
- component isolation tests
- Developer-authored BDD tests via Gherkin

### 1.3 What honest-test Does Not Cover

- Static structure: vocabulary overlap, chain type mismatches, unreachable states — these belong in honest-check
- Performance benchmarking — use language-native profiling tools
- Security — honest-auth handles security verification
- Visual appearance, and only the part of it that nothing declares. Appearance in this framework is declarative: a component namespaces under its own BEM block, a page sets `--ht-` custom-property tokens, and a behaviour attribute takes its value from a closed vocabulary. Each of those is a reference that must resolve to a definition, so honest-check settles it statically against the classes and tokens the project defines (honest-framework-spec, *Every reference resolves, or the gate stops*). What is left once they resolve is non-functional: it does not change what the program does, so it is not a correctness question and no test should report on it. Everything else about a rendered surface is covered, and is covered because the server generates it: the page is HTML the server rendered, so the markup, the tokens it can send back, and the identifiers it points at are fixed by the templates and readable before anything runs (*The input boundary is closed*). Structure is therefore checked statically by honest-check, not here; what honest-test adds is the behavioural half — asserting the response a chain actually emits carries the declared content type and the declared selectors (§8.4).

---

## 2. Predicate Classification

Before generating test cases, honest-test classifies each predicate by analyzing its AST. The classification determines the generation strategy.

| Class | Detection (AST) | Strategy |
|---|---|---|
| **Numeric** | Contains `int(s)`, `float(s)`, numeric comparison | Fibonacci sequence |
| **Length-bounded** | Contains `len(s) ==` or `len(s) <` fixed value | Enumerate valid lengths |
| **Character-class** | Contains `s.isdigit()`, `s.isalpha()`, `s.isupper()` | Enumerate character classes |
| **External lookup** | Calls function not in codebase | Programmer-supplied via `honest-test.toml` |
| **Composite** | Calls function defined in codebase | Recurse into callee AST |
| **Catch-all** | Accepts nearly all inputs | Rejected at vocabulary construction (HC011) |

External library calls are the programmer's responsibility. honest-test emits a warning and skips generation for that predicate unless test values are supplied in `honest-test.toml`. Using external library functions in recognizers is strongly discouraged.

Composite predicates that call codebase-defined functions are followed recursively. The AST walk descends into the callee at any depth within the codebase.

---

## 3. Auto-Generated Tests

### 3.1 Principle

The vocabulary declaration is the test specification. The programmer has already declared exactly what valid input looks like. honest-test reads that declaration and generates every valid combination automatically. No additional developer input is required.

This is the same relationship Swagger has to API testing: the API description generates the test cases. The declaration is the source of truth for both the runtime behavior and the test suite.

### 3.2 Set Enumeration

For Set-based recognizers, honest-test enumerates every member. For a vocabulary with multiple Sets, it generates every combination. Each case is a manifest in honest-type's manifest shape: a map from each Set slot's name to the member chosen for it, the same value a link receives from `classify`. A predicate recognizer in the vocabulary contributes no slot to these manifests; a predicate's values are generated by the predicate strategies (§3.3 through §3.6), not here. A vocabulary of only predicate recognizers enumerates to one empty manifest.

```
FUNCTION enumerate_sets(vocabulary):
    set_types ← { name: list(members)
                  FOR (name, recog) IN vocabulary.base_types
                  IF recog is a Set }

    RETURN [ { name: member FOR name, member IN zip(set_types.keys(), combination) }
             FOR combination IN product(set_types.values()) ]
```

For `format_name(5) × currency_code(150) × style_name(4)` = 3,000 test cases, each a manifest of three slots. All run. No sampling.

A Maybe slot adds its absent arm. Besides one case per member, enumerate_sets produces one more case with that slot bound to `Nothing`, which honest-type records as the slot present with a null value — the same way `classify` fills an unmatched Maybe slot. A maybe Set of 4 members = 5 test cases, the fifth binding that slot to Nothing.

### 3.3 Numeric Predicate Generation

For predicates classified as Numeric, generate values from the Fibonacci sequence in both directions from zero, up to a configurable limit.

```
FUNCTION fibonacci_sequence(limit):
    seq ← [0, 1]
    WHILE seq[-1] < limit:
        seq.APPEND(seq[-2] + seq[-1])

    positive ← seq
    negative ← [-x FOR x IN seq IF x > 0]
    RETURN negative + positive

DEFAULT_LIMIT = 1_000_000
```

The Fibonacci sequence provides logarithmically distributed values with natural density at small numbers and increasing spacing at large numbers. This distribution probes boundary conditions effectively without exhaustive enumeration.

For floats, divide each Fibonacci number by 100: `0.0, 0.01, 0.01, 0.02, 0.03, 0.05, 0.08...`

**Configurable via `honest-test.toml`:**

```toml
[predicates.order_amount]
strategy = "fibonacci"
limit = 1_000_000_000
negative = false

[predicates.tax_rate]
strategy = "fibonacci"
float = true
limit = 1.0
```

### 3.4 Length-Bounded Predicate Generation

For predicates that constrain string length, generate a string at every valid length, plus the boundary lengths just outside the valid range — which must be rejected. Boundary testing is symmetric: probe one under the minimum and one over the maximum, not only one over.

The constraint is read from the comparison **operator**, not just a bound, so `==` (a single exact length) is distinguished from `<=` (a range up to a maximum):

| Predicate | (min, max) | Valid lengths | Invalid (boundary) |
|---|---|---|---|
| `len(s) == 5` | (5, 5) | 5 | 4, 6 |
| `len(s) <= 8` | (1, 8) | 1..8 | 9 |
| `len(s) < 8` | (1, 7) | 1..7 | 8 |
| `len(s) >= 3` (no max) | (3, ∞) | unbounded — falls to supplied-values |
| `3 <= len(s) <= 8` | (3, 8) | 3..8 | 2, 9 |

```
FUNCTION enumerate_lengths(predicate_ast):
    min_len, max_len ← extract_length_bounds(predicate_ast)   // from the operator(s)
    chars            ← "abcdefghijklmnopqrstuvwxyz0123456789"

    valid   ← [string_of_length(n, chars) FOR n IN range(min_len, max_len + 1)]

    invalid ← [string_of_length(max_len + 1, chars)]          // one over — must be rejected
    IF min_len > 1:                                           // one under, when it is non-empty
        invalid ← invalid + [string_of_length(min_len - 1, chars)]
    // min_len == 1 -> one under is the empty string, already an empty_token rejection (section 9.3)

    RETURN valid, invalid
```

A pure lower bound with no maximum (`len(s) >= 3` alone) is unbounded above and not finitely enumerable; it falls to supplied-values (section 3.6), like any predicate this strategy cannot fully generate. `string_of_length(n, chars)` produces a length-`n` string by repeating `chars` as needed, so lengths beyond `len(chars)` are still generated.

### 3.5 Adversarial Input Generation

For every Set member, honest-test generates adversarial neighbors across five classes. Every neighbor must produce a rejection. A neighbor that is accepted represents a vocabulary overlap, a case-sensitivity bug, a normalization flaw, or an encoding vulnerability. The adversarial set is **conformance-tested** — every neighbor class below must be exercised by a conformant implementation.

```
FUNCTION adversarial_neighbors(value):
    RETURN deduplicate(
        edit_distance_1(value) +
        unicode_confusables(value) +
        control_characters(value) +
        length_extensions(value) +
        encoding_variants(value)
    ) - {value}
```

**Class 1: Edit-distance-1 neighbors.** Deletions, insertions, substitutions, case variations, whitespace variations.

```
FUNCTION edit_distance_1(value):
    results ← []
    chars   ← list(value)
    alpha   ← "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"

    // Deletions
    FOR i IN range(len(chars)):
        results.APPEND(join(chars[:i] + chars[i+1:]))

    // Insertions
    FOR i IN range(len(chars) + 1):
        FOR c IN alpha:
            results.APPEND(join(chars[:i] + [c] + chars[i:]))

    // Substitutions
    FOR i IN range(len(chars)):
        FOR c IN alpha:
            IF c ≠ chars[i]:
                results.APPEND(join(chars[:i] + [c] + chars[i+1:]))

    // Case variations
    results.APPEND(value.lower())
    results.APPEND(value.upper())
    results.APPEND(value.title())

    // Whitespace variations
    results.APPEND(" " + value)
    results.APPEND(value + " ")
    IF len(value) >= 2:
        results.APPEND(value[0] + " " + value[1:])

    RETURN results
```

**Class 2: Unicode confusables.** Visually-similar characters from different Unicode blocks that an unwary string comparison treats as distinct but a reader (or an OCR-augmented attacker) reads as the original. Every ASCII character in `value` is substituted, one position at a time, with a known confusable.

```
FUNCTION unicode_confusables(value):
    // Source: Unicode Confusables (Technical Standard #39), curated subset
    confusable_map ← {
        'a': ['а' (Cyrillic), 'ɑ' (IPA), 'ａ' (fullwidth), '𝐚' (mathematical)],
        'e': ['е' (Cyrillic), 'ē' (macron), 'ｅ' (fullwidth)],
        'o': ['о' (Cyrillic), '0' (digit), 'ο' (Greek omicron), 'ｏ' (fullwidth)],
        'i': ['і' (Cyrillic), 'ӏ' (Cyrillic palochka), '1' (digit), 'l' (lowercase L)],
        // ... full list in honest-test-conformance/confusables.json
    }

    results ← []
    FOR i IN range(len(value)):
        c ← value[i]
        IF c IN confusable_map:
            FOR replacement IN confusable_map[c]:
                results.APPEND(value[:i] + replacement + value[i+1:])

    // Also: full homoglyph replacement (every replaceable char at once)
    full_replacement ← value
    FOR i IN range(len(value)):
        IF value[i] IN confusable_map:
            full_replacement ← replace(full_replacement, value[i], confusable_map[value[i]][0])
    IF full_replacement ≠ value:
        results.APPEND(full_replacement)

    RETURN results
```

**Class 3: Control characters.** Injection of C0/C1 control codes that reveal parsers that strip or mishandle them instead of rejecting.

```
FUNCTION control_characters(value):
    // C0 controls (0x00-0x1F) + DEL (0x7F) + C1 controls (0x80-0x9F)
    // Plus bidirectional overrides that hide content visually
    injection_set ← {
        '\x00',      // NULL — many C-backed parsers truncate here
        '\x08',      // BACKSPACE
        '\x09',      // TAB
        '\x0a',      // LINE FEED
        '\x0d',      // CARRIAGE RETURN
        '\x1b',      // ESC — start of ANSI escape sequences
        '\x7f',      // DEL
        '\u200b',    // ZERO WIDTH SPACE — invisible
        '\u200e',    // LEFT-TO-RIGHT MARK
        '\u200f',    // RIGHT-TO-LEFT MARK
        '\u202a',    // LEFT-TO-RIGHT EMBEDDING
        '\u202b',    // RIGHT-TO-LEFT EMBEDDING
        '\u202c',    // POP DIRECTIONAL FORMATTING
        '\u202d',    // LEFT-TO-RIGHT OVERRIDE
        '\u202e',    // RIGHT-TO-LEFT OVERRIDE — hides appended content
        '\ufeff',    // ZERO WIDTH NO-BREAK SPACE (BOM)
    }

    results ← []
    FOR c IN injection_set:
        // Prepend
        results.APPEND(c + value)
        // Append
        results.APPEND(value + c)
        // Insert at midpoint
        mid ← len(value) // 2
        results.APPEND(value[:mid] + c + value[mid:])

    RETURN results
```

**Class 4: Length extensions.** Inputs padded to sizes that expose fixed-buffer assumptions, field-length confusion, and downstream truncation.

```
FUNCTION length_extensions(value):
    RETURN [
        value * 10,                    // 10x
        value * 100,                   // 100x
        value * 1000,                  // 1000x — shake out any O(n²)
        value + ("A" * 65535),         // near-uint16 boundary
        value + ("A" * 65536),         // at uint16 boundary
        value + ("A" * 1048575),       // near-1MB
    ]
```

**Class 5: Encoding variants.** Values re-encoded or mis-encoded at the byte level. Targets recognizers that accept after normalization rather than rejecting malformed inputs.

```
FUNCTION encoding_variants(value):
    results ← []
    // UTF-16 byte-order-mark prefix
    results.APPEND("\ufeff" + value)
    // Overlong UTF-8 encoding of ASCII — e.g., 'A' as C1 81 — rejectable
    // (implementation emits the raw bytes; the classifier decodes)
    results.APPEND(overlong_utf8(value))
    // Double-encoded (%25 → %, then the literal %)
    results.APPEND(percent_encode(percent_encode(value)))
    // Mixed encoding: half UTF-8, half latin-1
    results.APPEND(mixed_encoding(value))
    // Whitespace normalization attacks
    results.APPEND(value.replace(' ', '\xa0'))   // non-breaking space
    results.APPEND(value.replace(' ', '\u2028')) // LINE SEPARATOR
    RETURN results
```

**Conformance.** The reference vocabulary for each class is not yet published as a separate data file; it is the vocabulary the reference implementation exercises, in `python/honest-test/`. A conformant implementation must exercise every entry in the reference vocabulary; failing to reject any listed neighbor is a recognizer bug and a conformance failure.

### 3.6 Programmer-Supplied Test Values

For predicates that cannot be analyzed (external lookups, context-dependent), programmers supply test values in `honest-test.toml`:

```toml
[predicates.customer_id]
valid = ["CUST-00001", "CUST-99999"]
invalid = ["CUST-0", "cust-00001", "CUST-AAAAA"]
strategy = "supplied_only"
```

honest-test runs supplied valid values and confirms they are accepted. Runs supplied invalid values and confirms they are rejected. Reports a missing entry for external-lookup predicates as a warning.

The supplied values enter through the boundary, never the pure core. A config reader reads `honest-test.toml` at the start of a run and decodes it to a plain table; a pure function then resolves that table into a supplied-values record keyed by predicate name, each entry holding its `valid` list, its `invalid` list, and its strategy. The reader only reads and decodes the file; building the record is the pure function's work, because a door does not transform its input (honest-check-architecture.md HC-R006). The generators take the resolved record as data and read no file; a predicate with no entry yields the missing-entry warning rather than a file lookup.

---

## 4. Honesty Tests

Honesty tests verify that code behaves according to Honest Code principles at runtime. They are derived entirely from `@link` declarations and first principles. The developer writes nothing additional.

### 4.1 Purity Verification

A pure function must return the same output for the same input, always.

```
FUNCTION verify_purity(link, test_manifest):
    result_1 ← link(test_manifest)
    result_2 ← link(test_manifest)

    IF result_1 ≠ result_2:
        EMIT failure("non_deterministic",
            f"Link '{link.name}' produced different results on identical input")
```

Links declared `boundary=True` are exempt. I/O at a declared boundary is expected to have side effects.

### 4.2 Mutation Detection

A pure function must not modify its input manifest.

```
FUNCTION detect_mutation(link, test_manifest):
    snapshot_before ← deep_copy(test_manifest)
    result          ← link(test_manifest)
    snapshot_after  ← test_manifest

    IF snapshot_before ≠ snapshot_after:
        diff ← diff(snapshot_before, snapshot_after)
        EMIT failure("manifest_mutated",
            f"Link '{link.name}' modified its input manifest: {diff}")
```

### 4.3 Idempotency

The same chain run twice with the same manifest must produce the same result.

```
FUNCTION test_idempotency(chain, test_manifest):
    result_1 ← execute_chain(chain, test_manifest)
    result_2 ← execute_chain(chain, deep_copy(test_manifest))

    IF result_1 ≠ result_2:
        EMIT failure("not_idempotent",
            f"Chain '{chain.name}' produced different results on identical input")
```

Chains containing `boundary=True` links are exempt from idempotency testing.

### 4.4 Boundary Isolation

Links not declared `boundary=True` must not perform I/O. honest-test instruments known I/O calls for detection.

```
FUNCTION verify_under_monitor(link, test_manifest, monitor, kind="io"):   // §4.4, boundary isolation
    WITH io_monitor():
        result ← link(test_manifest)

    IF io_monitor.detected_io AND NOT link.boundary:
        EMIT warning("io_detected",
            f"Link '{link.name}' performed I/O. Add boundary=True if intentional.")
```

`io_monitor()` patches known I/O functions to detect calls without executing them.

**The monitor is injected, and one function serves both checks.** The pseudocode shows the monitor as an internal context manager, but so that the check stays a pure function the reference implementation passes the monitor in as a callable: `monitor(link, test_manifest)` runs the link and returns the record of detected calls as a collection. An empty record means the watched effect did not happen; a non-empty record means it did, and the check warns when the record is non-empty and the link is not a declared boundary. Boundary isolation (§4.4) and determinism (§4.5) share this one body, so the reference implementation is a single `verify_under_monitor(link, test_manifest, monitor, kind)`: `kind` is `io` or `nondeterminism`, and it selects the injected monitor and the warning — the `(code, message)` pair — from a small table beside the function, rather than writing the body once per monitor. The boundary flag is read from the link's honest-type metadata.

The CLI drives both effect monitors over every generated input of each checkable link. It reports at most one warning per link and effect kind, even when several inputs exercise that effect. A link with no generated inputs contributes no monitor warning.

### 4.5 Non-Determinism Detection

Links not declared `boundary=True` receive a `nondeterminism_detected` warning when the runtime monitor records a watched call. Python Honest Test publishes the following concrete runtime targets drawn from the HC008 watch list.

- `time.time`, `time.time_ns`, `time.monotonic`, `time.perf_counter`, `time.process_time`, `time.sleep`
- `random.random`, `random.randint`, `random.getrandbits`, `random.choice`, `random.randrange`
- `secrets.choice`, `secrets.randbelow`, `secrets.randbits`, `secrets.token_bytes`, `secrets.token_hex`, `secrets.token_urlsafe`
- `uuid.uuid1`, `uuid.uuid3`, `uuid.uuid4`, `uuid.uuid5`, `os.urandom`
- `os.getenv`, `os.getlogin`, `os.getpid`, `os.getppid`, `os.getcwd`, `os.uname`, `os.environ.get`, `getpass.getuser`
- `platform.machine`, `platform.node`, `platform.release`, `platform.system`, `platform.version`, `platform.python_version`
- `threading.current_thread`, `threading.get_ident`, `threading.active_count`
- `multiprocessing.current_process`, `multiprocessing.cpu_count`
- `asyncio.get_event_loop`, `asyncio.current_task`
- `id`

Platform-specific OS functions are wrapped when exported by the interpreter. The named exports of `random`, `secrets` and `platform` define runtime coverage of those wildcard families. Interactive `getpass.getpass` remains a static watch target. Bare reads of environment and process values, methods on immutable C types such as `datetime.datetime.now`, calls through previously captured references, and conditional hash and digest provenance are outside this record-and-restore monitor. HC008 has its own coverage for statically recognizable reads and targets. Its current implementation lacks the published conditional hash and digest checks.

`call_monitor` installs wrappers around the listed symbols while the link runs once with the supplied manifest. Each wrapper records its published call name and forwards arguments, return values and exceptions. The monitor restores the original bindings when the link returns or raises. A dynamic lookup during the link can therefore reach a wrapper even when HC008 cannot resolve the call target. The nested `os.environ.get` target preserves the environment object's identity. Conformance calls each available symbol through the normal monitor and checks the exact recorded name, restoration, unaffected calls and the warning policy in `run_suite`.

### 4.6 Chain Contract Testing

For each adjacent pair of links in a chain, every valid output of link N must be accepted as valid input by link N+1.

```
FUNCTION test_chain_contracts(chain, vocabulary, binding):
    FOR i FROM 0 TO len(chain.links) - 2:
        link_n   ← chain.links[i]
        link_n1  ← chain.links[i+1]

        test_cases ← enumerate_test_cases(link_n.accepts, binding)

        FOR EACH test_manifest IN test_cases:
            result ← link_n(test_manifest)

            IF "ok" IN result:
                result2 ← link_n1(result["ok"])
                IF "err" IN result2:
                    IF result2["err"].category = "server":
                        EMIT failure("chain_contract",
                            f"Link '{link_n1.name}' rejected valid output "
                            f"from '{link_n.name}': {result2}")
```

Client faults from link N+1 are not contract failures. Only server faults indicate a contract violation.

### 4.7 Authentication Honesty Test

When an `AuthProvider` is registered, honest-test auto-generates an authentication-honesty test that sends each token class from the provider's `test_token_generator` through honest-auth's `authenticate` (see `honest-auth-architecture.md §2.2–2.4`). `authenticate` applies the recognizer and the Actor membership rule, so a fault is a failure and any other result is an `Actor`. The test reads the expected status from the framework table below and `expected_status_override`, and the actual status from `fault_status`.

A fault carrying `auth_category: "provider_error"` fails its class, including one that `resolve_actor` returned and one whose class is overridden to 500. The framework reserves that value for provider failure.

`authenticate` and `fault_status` are honest-auth's published pure functions. honest-test calls them directly and depends on honest-auth. honest-auth does not depend on honest-test.

The caller supplies both arguments. It reads the provider with `registered_provider(registry)` (`honest-auth-architecture.md §3`); when that answers `Nothing`, the caller runs no test and HC-A001 covers the case. It passes `context` explicitly. `{}` is a permitted context. The test builds no context and looks none up. `authentication_honesty(provider, context)` takes the same pair.

```
FUNCTION test_auth_honesty(provider, context):
    RETURN run_auth_honesty_check(provider, context)

FUNCTION run_auth_honesty_check(provider, context):
    test_classes ← {"valid", "revoked", "expired", "malformed", "missing", "forged"}

    FOR EACH class_name IN test_classes:
        token    ← provider.test_token_generator(class_name, context)
        accepted ← provider.actor_recognizer accepts token

        IF class_name = "malformed" AND accepted:
            EMIT failure("auth_honesty",
                f"Provider '{provider.name}' accepted a malformed token at the recognizer.")
            CONTINUE

        IF class_name IN {"revoked", "expired", "forged"} AND NOT accepted:
            EMIT failure("auth_honesty",
                f"Provider '{provider.name}' rejected the '{class_name}' token at the recognizer.")
            CONTINUE

        result ← authenticate(provider, token)

        IF class_name = "valid":
            IF is_fault(result):
                EMIT failure("auth_honesty",
                    f"Provider '{provider.name}' did not resolve a valid token to an Actor: {result}")
            CONTINUE

        expected ← compute_expected_status(class_name, provider.expected_status_override)
        IF NOT is_fault(result)
           OR result.auth_category = "provider_error"
           OR (class_name = "malformed" AND result.code ≠ "malformed_token")
           OR result has no auth_category
           OR result.auth_category NOT IN provider.fault_mapping
           OR fault_status(provider, result) ≠ expected:
            EMIT failure("auth_honesty",
                f"Provider '{provider.name}' did not fault correctly for token class "
                f"'{class_name}': expected {expected}, got {result}.")
```

**Class-to-outcome table.** A provider overrides the status of `revoked`, `expired`, `missing` or `forged` only through `expected_status_override`.

| Token class | Expected outcome |
|---|---|
| `valid` | an `Actor` |
| `revoked` | `AuthFault` with `auth_category` `revoked` or `unauthenticated` → 401 |
| `expired` | `AuthFault` with `auth_category` `expired` or `unauthenticated` → 401 |
| `malformed` | Rejected at `actor_recognizer` with `malformed_token`, never reaching `resolve_actor` → 401 |
| `missing` | `AuthFault` with `auth_category` `unauthenticated` → 401; the recognizer may reject the token |
| `forged` | `AuthFault` with `auth_category` `forged` or `unauthenticated` → 401 |

**Rationale.** A provider's correctness claim is only as strong as the behaviours its contract covers. This class set is the smallest that exercises the boundary validator. A provider change that, say, starts accepting expired tokens fails this test even though nothing downstream changed. Whether a *resolved* actor is authorized for a particular target is ordinary business logic — a link's early-return guard or role vocabulary over the resolved actor — and is verified by that link's ordinary tests, not by the provider's token classes.

**Conformance requirement.** Every honest-test implementation must run the authentication-honesty test against the registered provider's `resolve_actor`. An implementation that reports no failures on a provider whose validation is broken (verified against the broken-provider probe in honest-test's own conformance suite, `honest-test/conformance/`) fails honest-test conformance.

### 4.8 Test-Body Honesty — No Monkeypatching or Runtime Rebinding

A test that swaps a function or method at test time — a `monkeypatch` fixture, `mock.patch` / `patch.object`, or a direct `setattr` or attribute assignment on an imported module, class, or function — exercises a call graph that is not the one that runs in production. The target of a call becomes whatever the patch sets, decided at runtime, so the test proves a behaviour of the patched graph, not of the shipped code. This is unbounded call targeting introduced by the test itself: the test-time twin of honest-check HC-P018, and a gate-force application of the shared finite-testability predicate (`../finite-testability.md` §6 — runtime rebinding is one of the constructs that make the reaching-domain undecidable). honest-test rejects it at collection time.

```
FUNCTION check_test_body_honesty(test_module):
    FOR EACH test_function IN test_module:
        FOR EACH statement IN test_function.body:
            IF statement uses a monkeypatch fixture (setattr/setitem/delattr/setenv),
               OR calls mock.patch / patch.object / installs a Mock as a call target,
               OR calls setattr(<imported module|class|function>, name, replacement),
               OR rebinds an imported symbol by attribute assignment (imported.attr = replacement):
                EMIT rejection("test_body_dishonest", statement.location,
                    "This test rebinds a call target at runtime, so it exercises a "
                    "different call graph than production. Pass the dependency as a "
                    "parameter (config-as-parameters, I/O at the boundary) and assert "
                    "on the pure function, or inject a boundary plug as an argument.")
```

**The fix, and why it is always available.** This rule extends honest-test's existing discipline rather than adding a new burden. A pure function needs nothing patched — `assert f(input) == expected` is the whole test. A function that touches the outside world declares a boundary; a test substitutes that boundary by **passing a plug as a parameter**, exactly as the reference modules test their boundaries (honest-observe injects its runtime, honest-alerts injects delivery). Injection at the call site keeps the target set bounded and visible; patching in place makes it runtime-decided. If a test cannot be written without patching, the code under test is holding a hidden dependency it should be receiving as a parameter — the rejection points at that design, not at the test.

**Carve-out: the framework's own boundary instrumentation is not monkeypatching.** honest-test's `io_monitor` (§4.4) and `call_monitor` (§4.5) patch watched I/O and non-deterministic symbols to **record that a call happened and then restore the original** — they observe a declared watch-list symbol, they do not substitute a collaborator of the unit under test, and they change no result. That record-and-restore monitoring is honest by construction and is not what this rule forbids. Two properties separate it from a rejected rebind: it lives in framework code (the reference implementation's `isolation.py` / `determinism.py`), not in a user test body, so it is outside the collection-time scope; and it restores the original rather than leaving a behaviour-changing stand-in in place. The rule fires only on a **test body** that installs a stand-in which alters behaviour.

**The collection-time boundary.** The decision is the pure `test_body_violations(source)`; running it against real test modules is a thin boundary — a pytest plugin (entry point `pytest11`). At collection time the plugin hook reads each collected Python test module's source, runs `test_body_violations`, and fails that module's collection when the list is non-empty, naming each rebinding site. Only the source read and the collection-failure signal live in the hook; the verdict is pure, so the hook is exercised through an injected collector (a stand-in carrying a `path` whose `read_text` returns the source) rather than a live pytest run. A conformant implementation may site the boundary at whatever its test runner's equivalent collection hook is; the invariant is that a test body which rebinds a call target does not run.

### 4.9 Gate Honesty — Every Gate Must Be Shown to Fail

A **gate** is any check whose purpose is to stop the run: a fixture precondition, a session guard, a marker selection, a required-resource assertion, a lint rule, a build step. A gate whose failing arm has never executed is not a gate. Its error is one-sided by construction — it can only ever be wrong in the passing direction — so a green run carries no information about whether it works. This is the verification counterpart of §4.8: that rule rejects a test that exercises a call graph other than production's, and this one rejects a check that has never been observed doing its job.

**The recurring mechanism is a check written against a proxy, asserting a necessary condition and treating it as sufficient.** A driver import stands in for a reachable database; a non-empty connection string stands in for a usable one; a marker's name stands in for tests carrying it; a reference to a symbol stands in for that symbol being used. Each proxy is genuinely necessary and none is sufficient, and the gap always falls the same way, because the cheap thing to evaluate is whatever can be observed without leaving the process while the real condition is outside it. The gravity is structural, so the rule has to be structural too.

**The mechanical signature is a failing branch that cannot execute**, and an implicit default is the usual way it is manufactured: `url ← environment(NAME, default="postgresql://localhost/app")` makes the guard `IF url is empty` false by construction, so the only arm that could report trouble is unreachable. That is the input-side of silent failure (honest-code principle on implicit defaults) disabling a check rather than merely swallowing an omission. The two principles are one principle seen from two ends.

**A gate declares itself, and the pairing is then mechanical.** Inferring which checks are gates is undecidable in the same way inferring entry points or call targets is, so honest-test does not guess. A gate is marked, and every marked gate must name a proof-of-failure test that supplies a known-bad input and requires the specific failure.

```
FUNCTION check_gate_honesty(module):
    FOR EACH gate IN declared_gates(module):
        proof ← proof_of_failure_for(gate)

        IF proof is absent:
            EMIT rejection("gate_unverified", gate.location,
                f"Gate '{gate.name}' has no proof-of-failure. Supply a test that gives "
                f"it a known-bad input and requires the failure. A check that has only "
                f"ever been observed passing is unverified.")

        ELSE IF proof asserts only that some exception was raised:
            EMIT rejection("gate_proof_unbound", proof.location,
                f"The proof for '{gate.name}' does not bind the failure it expects. "
                f"Require the specific failure type and message, or the proof can pass "
                f"on an unrelated error and on a failure it cannot observe.")
```

**The proof must bind the failure it expects, and this is where the defect reproduces one level up.** A proof written as "some exception is raised" can pass for the wrong reason, and worse, it can fail while the gate is correct: a runner's own `fail` primitive commonly raises from the root exception type rather than the ordinary one, so a proof that catches only ordinary exceptions cannot see the failure it was written to observe. That proof is itself a check whose observing arm is unreachable. A defect that reappears inside the correction is the signal that the shape permits it, not that someone was careless, which is precisely why the requirement is a named artifact rather than a review habit.

**A gate that skips instead of failing is not exempt; it changes who is misled.** A false green misleads whoever reads the result. A silent skip misleads whoever reads the coverage: the run still reports success, with a quietly smaller denominator, and nothing names what went unmeasured. The obligation for a skipping gate is therefore the coverage obligation, not the failure obligation — it must surface the skip and its reason in the run's output, on the same principle that governs the meter's mandatory decomposable disclosure (`../finite-testability.md` §7). An unreported skip is an undisclosed blind spot.

**This is not covered by mutation adequacy (§9.6).** Mutation runs against production code, and gates characteristically live where those runs do not reach: fixtures, session-scoped setup, marker selection, packaging metadata, build configuration. The required artifact is different too — a named test carrying a known-bad input, not a surviving-mutant count — because the point is to demonstrate the failure path once, explicitly, in a form a reader can check.

**Carve-out: a cheap proxy as a pre-check is honest.** Importing the driver first to give a clearer message and then connecting is good practice, and the import is not the defect. The defect is only ever the proxy standing *in place of* the real check. The rule fires on a gate with no proof of failure, never on a gate that happens to test something cheap on the way to testing something real.

### 4.10 The Law Runner — moved to honest-utilities

The law runner (`law` and `verify_laws`) is the framework's shared generative-verification engine, and it lives in honest-utilities (honest-utilities-architecture.md), not honest-test, because honest-type, honest-persist, and honest-test's own suite all import it. honest-test still provides the generators that build the subjects a law runs against: the Set enumeration (§3.2) and the adversarial neighbors (§3.5). honest-test's own conformance suite imports `law` and `verify_laws` from honest-utilities, like any other module.

---

## 5. State Machine Testing

honest-test generates exhaustive tests for state machines using the vocabulary enumeration machinery from section 3.

### 5.1 Valid Transition Testing

```
FUNCTION test_valid_transitions(machine):
    FOR EACH (state, event), next_state IN machine.transitions:
        result ← transition(machine, state, event)
        ASSERT result = ok({ state: next_state })
            OR EMIT failure("transition_incorrect",
                f"({state}, {event}) → expected {next_state}, got {result}")
```

### 5.2 Invalid Transition Testing

```
FUNCTION test_invalid_transitions(machine):
    FOR EACH state IN machine.states:
        FOR EACH event IN machine.events:
            IF (state, event) NOT IN machine.transitions:
                result ← transition(machine, state, event)
                ASSERT result = err({ code: "no_transition" })
                    OR EMIT failure("invalid_transition_accepted",
                        f"({state}, {event}) should produce no_transition fault")
```

### 5.3 Adversarial State and Event Testing

```
FUNCTION test_adversarial_state_machine(machine):
    FOR EACH state IN machine.states:
        FOR EACH adversarial IN adversarial_neighbors(state) excluding machine.states:
            result ← transition(machine, adversarial, first_valid_event(machine))
            ASSERT result = err({ code: "invalid_state" })

    FOR EACH event IN machine.events:
        FOR EACH adversarial IN adversarial_neighbors(event) excluding machine.events:
            result ← transition(machine, first_valid_state(machine), adversarial)
            ASSERT result = err({ code: "invalid_event" })
```

---

## 6. honest-persist Tests

honest-test verifies honest-persist's query path against a **real** database, never a mock. honest-persist's one I/O seam is the injected `connect` (honest-persist-architecture.md §8.1); honest-test hands it a real in-memory driver (SQLite `:memory:`) recreated **ephemeral** per test (§8.2), applies the declared schema, and drives the genuine query builders and `execute` against it. There are no mock connections and no fakes to drift from how the real database behaves.

### 6.1 Schema Contract Tests

For every table in a declared schema, honest-test:

1. **Round-trip** — applies the schema to a fresh ephemeral database, inserts a row with `insert(...)`, reads it back with `select(...)`, and asserts the value the real database returns equals the value written.
2. **Column validity** — asserts a query builder referencing an undeclared or misspelled column is rejected at build time (§7.2), before any SQL runs.
3. **Required fields** — asserts an insert omitting a non-nullable column is rejected by the real database.
4. **Empty sets** — asserts a `select` matching no rows returns `ok([])`, not a fault.

```
FUNCTION test_persist_schema_contract(schema, connect):
    findings ← []
    FOR table, table_def IN schema:
        conn ← connect()                       // a real in-memory database
        apply(schema, conn)                    // create the declared tables

        row ← a value for every column in table_def
        execute(insert(table, row), conn)
        read_back ← execute(select(table, where=row's primary key), conn)
        IF read_back["ok"] ≠ [row]:
            EMIT failure("round_trip_mismatch", table)

        IF NOT is_rejected(select(table, columns=["a_column_not_declared"])):
            EMIT failure("undeclared_column_accepted", table)

        missing ← row without a non-nullable column
        IF "err" NOT IN execute(insert(table, missing), conn):
            EMIT failure("missing_required_field_accepted", table)

        empty ← execute(select(table, where=a key that matches nothing), conn)
        IF empty ≠ ok([]):
            EMIT failure("empty_set_faulted", table)
    RETURN findings
```

### 6.2 CHECK-Constraint Enumeration

honest-persist's CHECK-expression vocabulary is closed (§7). honest-test enumerates it and, for each CHECK declared on a table, asserts the real database **rejects** a row that violates the constraint and **accepts** one that conforms — the exhaustive enumeration honest-persist's spec already assigns to honest-test.

For each CHECK, honest-test builds a `CheckCase`: a `conforming_row` the constraint accepts and a `violating_row` it rejects, each a full row for the table. Both rows are derived from the closed constraint vocabulary, never supplied by hand.

---

## 7. Component Isolation Tests

honest-test verifies that components are genuinely isolated. No component may affect another's state, CSS namespace, or JavaScript scope.

Each check reads a `Component` as the minimal record these tests touch: its `name`, its `template` (the HTML honest-DOM renders), and its `routes`, each route carrying a `path`. The full component record lives in honest-page; honest-test reads only this subset.

### 7.1 CSS Namespace Isolation

```
FUNCTION test_css_isolation(component_a, component_b):
    classes_a ← extract_css_classes(component_a.template)
    classes_b ← extract_css_classes(component_b.template)

    collision ← classes_a ∩ classes_b

    IF collision not empty:
        EMIT failure("css_namespace_collision",
            f"Components '{component_a.name}' and '{component_b.name}' "
            f"share CSS class names: {collision}. "
            "Each component must namespace under its own BEM block.")
```

### 7.2 Route Isolation

```
FUNCTION test_route_isolation(components):
    all_routes ← {}

    FOR EACH component IN components:
        FOR EACH route IN component.routes:
            IF route.path IN all_routes:
                EMIT failure("route_collision",
                    f"Route '{route.path}' defined by both "
                    f"'{all_routes[route.path]}' and '{component.name}'.")
            all_routes[route.path] ← component.name
```

### 7.3 Startup Fault Isolation

```
FUNCTION test_startup_isolation(components):
    FOR EACH component IN components:
        TRY:
            load_component(component)
        CATCH exception:
            // Component fails to load — verify others still load
            remaining ← [c FOR c IN components IF c ≠ component]
            FOR EACH other IN remaining:
                TRY:
                    load_component(other)
                CATCH:
                    EMIT failure("startup_cascade",
                        f"Failure in '{component.name}' caused failure in '{other.name}'. "
                        "Components must be independently loadable.")
```

---

## 8. BDD Tests

### 8.1 Principle

Developer-authored Gherkin `.feature` files describe application behavior in business language. honest-test connects Gherkin steps to chain links via step scaffolding generated from link declarations.

The BDD engine under the hood is **honest-gherkin**, specified in `honest-gherkin-architecture.md`. The engine is not deferred to each spoke, because wrapping behave / pytest-bdd / cucumber-js imports a mutable shared `context`, global decorator registration, and exceptions-for-control-flow — the three things the framework forbids everywhere else — into the one layer meant to prove their absence. honest-gherkin specifies one honest-code-conformant execution model (pure fold over an immutable context, registry-as-data, faults-as-data) that every spoke implements. This section defines only the contract between Gherkin steps and honest-framework primitives; the engine semantics live in honest-gherkin.

### 8.2 Step Scaffolding

honest-test generates step scaffolding from `@link` declarations. The scaffolding is template material, not part of honest-test's own call graph: a pure function builds the step-module source from the link declarations and returns it as a string, and the developer writes `.feature` files against what it emits. The scaffolding conforms to honest-gherkin's step-module contract (honest-gherkin-architecture.md §8.2): handlers are pure functions that take the immutable context plus bound captures and **return a new context**; they are wired through `register(registry) -> registry`, never via decorators or a mutable shared `context` object. For a chain named `create_user_pipeline`, it generates:

```python
# auto-generated scaffolding — do not edit

def step_user_manifest(ctx, email, role):
    return {**ctx, "manifest": classify([email, role], user_vocab, user_binding)}

def step_run_pipeline(ctx):
    return {**ctx, "result": execute_chain(create_user_pipeline, ctx["manifest"])}

def step_result_ok(ctx):
    assert "ok" in ctx["result"]
    return ctx

def step_result_fault(ctx, code):
    assert "err" in ctx["result"]
    assert ctx["result"]["err"]["code"] == code
    return ctx

def register(registry):
    registry = register_step(registry, "given",
        r'a user manifest with email "{email}" and role "{role}"', step_user_manifest)
    registry = register_step(registry, "when",
        r"the create user pipeline runs", step_run_pipeline)
    registry = register_step(registry, "then",
        r"the result is ok", step_result_ok)
    registry = register_step(registry, "then",
        r'the result has a fault code "{code}"', step_result_fault)
    return registry
```

The developer writes `.feature` files against this scaffolding:

```gherkin
Feature: Create user

  Scenario: Valid user is created
    Given a user manifest with email "adam@example.com" and role "admin"
    When the create user pipeline runs
    Then the result is ok

  Scenario: Invalid role is rejected
    Given a user manifest with email "adam@example.com" and role "superuser"
    When the create user pipeline runs
    Then the result has a fault code "unrecognized"
```

### 8.3 Convention: universal gherkin coverage

A gherkin is not reserved for chains. **Every roled function — `@link`, `@recognizer`, `@boundary`, `@helper` — carries at least one gherkin scenario** stating its behavior, more where the function branches, and each scenario is implemented by one or more tests. A pure internal helper is specified by a gherkin just as a top-level chain is. The governing model is honest-gherkin-architecture.md §9.

Chain-level gherkins are filed one `.feature` file per chain, named after the chain; function-level gherkins are filed alongside their function (a spoke fixes the exact layout). Each function has one or more scenarios.

```
features/
  create_user_pipeline.feature
  format_pipeline.feature
  reset_password_pipeline.feature
```

A roled function without a gherkin produces an **HC-P009** diagnostic, enforced by `feature-gate.sh`. This makes coverage universal — every function specified by at least one scenario — so the function count is a direct function-point count (honest-gherkin-architecture.md §9.2) and real FP can be triangulated against the conformance-law and feature/screen counts (research-protocol.md §3.4).

### 8.4 Standard Protocol-Level Assertion Library

Auto-generated tests cover chain behavior at the manifest level. They do not cover the HTTP protocol surface — status codes, headers, Content-Type, cookies, body bytes — unless the developer's Gherkin scenarios include assertions at that layer.

Because HTTP-level bugs (wrong Content-Type, mis-encoded response body, cookie attribute missing, off-by-one routing) are exactly the class integration tests have traditionally caught, the BDD step library must provide standard protocol-level assertion steps. Every implementation of honest-test ships these steps; developers use them in their `.feature` files without additional scaffolding.

**Required standard steps (every spoke ships these):**

```gherkin
Then the response status is {integer}
Then the response status is in {status_class}        # "2xx", "3xx", "4xx", "5xx"
Then the response Content-Type is "{mime_type}"
Then the response charset is "{charset}"
Then the response header "{name}" equals "{value}"
Then the response has no header "{name}"
Then the response body bytes equal "{literal}"
Then the response body is JSON conforming to {schema_name}
Then the response body is HTML containing the selector "{css_selector}"
Then the response sets cookie "{name}" with value "{value}"
Then the response cookie "{name}" has attribute "{attribute}"
Then the response cookie "{name}" has Max-Age {integer}
Then the response location is "{url}"
```

**Request-side steps:**

```gherkin
Given a request with header "{name}" = "{value}"
Given a request with cookie "{name}" = "{value}"
Given a request with body "{content}"
Given a request with Content-Type "{mime_type}"
When a POST request is sent to "{path}" with body "{content}"
When a GET request is sent to "{path}"
When a DELETE request is sent to "{path}"
```

**Multi-request sequence steps (for sequences that test stateful user journeys):**

```gherkin
When the previous response's Set-Cookie is used as the next request's Cookie
When the session from the previous response is reused
Then the response and the previous response share the same session cookie value
```

**How the steps work: a neutral response record, pure assertions, one injected client.** honest-test defines the response as its own record, not a web framework's object: a status integer, a headers map, a charset, the body as bytes, the cookies as data, and a location. Every `Then` step is a pure function that reads one field off that record, compares it to the value the step captured, and returns a Finding: the empty list when the property holds, or one Finding naming the field and the two values when it does not. The assertions name no framework type, so the same steps run against any app.

**The one seam is an injected client.** The response reaches that record through the single seam §8.4 adds, injected the same way honest-persist injects `connect` (§8.1) and honest-observe injects its runtime (§8.5). The spoke supplies a client bound to the running app. A `When ... is sent` step calls that client. The client sends the real request, reads the status, headers, cookies and body off its own framework's response, and returns honest-test's neutral record with those fields filled. The framework-specific read lives in the injected client, never in honest-test's code. honest-test's send step is a thin pass-through: it calls the injected client and records the returned response in the immutable scenario context, doing no I/O of its own, exactly as `evaluate_case` (§8.6) calls the functions injected through its map. So §8.4 opens no live boundary inside the core. It adds one injected seam, and the assertions stay pure.

**The handlers follow §8.6's shape.** A `Given` builds a request record by setting one field. A `When` sends that request through the injected client and records the response. Each `Then` reads a field off the recorded response and asserts. A `register(registry)` binds the whole set and returns the registry, so a project imports it and the Gherkin lines resolve with no scaffolding. This step module is template material honest-test ships, the same for every app: in honest-test's own architecture it is a set of template files an orchestrator reads, not functions honest-test's own run reaches. honest-test does not generate it, since it does not know the correct status or Content-Type for an endpoint, and it does not need to: the step is identical regardless of the value the feature author fills in.

**Rationale.** A change to a serializer that emits `Content-Type: text/plain` instead of `text/html; charset=utf-8` produces output that passes chain contract testing (the step's manifest output is unchanged) and passes honesty checks (still pure), but breaks every client that keys on Content-Type. The standard library gives feature authors a way to assert on exactly those properties. With a feature scenario that says `Then the response Content-Type is "text/html; charset=utf-8"`, the change fails in the auto-run. Without such a scenario (and without the step library making it easy to write), it passes.

**Requirement.** A conformant application ships BDD feature files covering all HTTP endpoints, with standard checks on status, Content-Type, charset, and body shape. Any change that alters an HTTP-level property the standard library covers is caught before commit — so HTTP-level bugs that would otherwise need an end-to-end test are caught by the generated suite.

### 8.5 Proof Events: Gherkin Traceability into the Log

A gherkin states a function's behaviour; auto-generation proves it; but a passing run is, by itself, anonymous — it shows the function is sound, not *which stated behaviour was verified* or *whether every requirement has a proof*. To make the requirement→proof thread traceable, and to put it in the same place as the runtime fault thread, honest-test emits one **proof event** per function on every conformance run.

For each roled function it proves, honest-test emits `hf.proof.checked` (honest-observe §4.8). The event is keyed by the function's fully-qualified name — which links its scenarios to the function-point unit — and carries the gherkin scenario name, the number of cases run, `proved` or `failed`, and the function's line and branch coverage.

**Emitted through an injected runtime, never an import.** honest-test's core does not depend on honest-observe. The conformance runner wires an observe `emit` (honest-observe §3) into the run; honest-test calls it per function. A pure local run with no runtime injected emits nothing — the dependency runs one way (test → observe, at the run boundary only), with no cycle and no build-order change to honest-test's module dependencies.

**The traceability matrix is complete by construction.** HC-P009 guarantees at least one gherkin per function, and the run emits a proof event per function, so the proof events are a gap-free **requirement → proof → result** record. Two threads then read from one log: the static thread (is requirement X proved? at what coverage?) is a projection over `hf.proof.checked` keyed by function name; the runtime thread (what happened to request Y?) is a projection keyed by `request_id`. The directly-counted function-point measure is the function count (honest-gherkin §9.2); the `hf.proof.checked` events project the coverage over those functions.

**What earns `proved`.** A function is `proved` only when three things hold together: it passes the honesty checks (§4), it is fully covered (§9 — 100% line and branch), **and** its gherkin's `Then` steps — the value oracle — pass. Coverage and honesty alone do not earn `proved`: auto-generation checks *properties* (purity, idempotency) and *shape* (§6.1 confirms output conforms to the declared schema, not which value it is), so a pure, idempotent, fully-covered function can still return the wrong value, and only the `Then` assertion catches that. A run where any of the three does not hold emits `proved: false`. The per-function gherkin's `Then` is made checkable through the value-assertion step library (§8.6), a small standard vocabulary — not a bespoke handler per phrasing. Bespoke step-handlers remain only for the integration- and HTTP-level features of §8.4, which auto-generation cannot reach.

**When the value oracle does not apply.** A value oracle cannot cover every function. Some outputs are not expressible as a portable value: a combinatorial generator whose result runs to hundreds of kilobytes, or a tuple that does not survive the round trip through the portable contract. Some functions are the verification machinery itself, which cannot meaningfully assert against its own output. Such a function may be declared **value-oracle exempt**, explicitly and with a stated reason; the declaration waives the value leg only, never honesty or coverage, and the property laws carry correctness in its place. The exemption is per function and auditable, never inferred from a signature, so it cannot become a silent way to skip a check that should be written.

**The value oracle covers the public surface.** The portable contract (`suite.json`) names a module's public functions: its API and its cross-language test-of-record. An internal helper, used only inside the module, is off that contract. It is verified indirectly: by full coverage (every line is exercised), the laws, and the public value-checks that run it, since a wrong value in a helper surfaces as a wrong value in the public function that calls it. An internal helper therefore carries no value oracle of its own, and the absence of one is not a failure. This is a scoping boundary, fixing what the value contract covers, not an exemption.

### 8.6 Value-Assertion Step Library (pure functions)

§8.4 gives a standard step library for the HTTP surface. This is its counterpart for the pure-function surface: the small, parametrized vocabulary that makes a function's output **value** checkable, so a `Then` step asserts what the function returned, not merely that it ran or that the shape conformed. Every implementation of honest-test ships these steps; the gherkin engine (honest-gherkin) runs them. Like the §8.4 steps, this vocabulary is template material honest-test ships for an adopter's feature suite, not part of honest-test's own call graph; its verdict is computed by the value-oracle engine below.

**The standard steps (every spoke ships these):**

```gherkin
Given the input {input}
When {function} is called
Then it returns {expected}
Then it returns a fault with code {code}
Then the result is ok
Then the field "{name}" of the result is {value}
```

The handlers are few and reusable: `When` calls the named function on the bound input and records the result in the immutable context; each `Then` reads that result and asserts. `{input}`, `{expected}`, and `{value}` are bound captures carrying concrete data — they are the **oracle**, the known-good values the output is compared against. This is the one thing auto-generation cannot supply (it generates inputs and checks properties, but does not know the correct output), and it is what earns a function `proved` (§8.5).

**Reaching multi-argument and function-taking functions.** A function under test is not always called on one plain value. A case gives its call three ways, and uses whichever fits: a single `input`, a positional `args` list, or a keyword `kwargs` map. Each argument is a portable value resolved against the function map: a literal is itself; a `{"$ref": name}` names a callable resolved from the map, so a function that takes another function is reachable by naming it, with no callable embedded in the portable data, only its name; and a `{"$call": name, "args": [...]}` applies a named function to its resolved arguments, recursively, so a case is a tree of applications the oracle walks bottom-up. A list resolves each of its elements, so a list of `$ref`s becomes a list of callables. The resolved call is invoked, and an awaitable result is run to completion, so async functions are checkable. This keeps `suite.json` pure data while letting the value oracle cover the whole public surface, the chain runner and honesty checks and proof machinery included, not only single-value pure functions.

**The verdict.** `evaluate_case` is honest-test's value-oracle engine, entered by a conformance runner from outside. It runs one suite case and judges the function's output against the expected value. Running the function under test is honest-test executing injected code, the engine's boundary, so `evaluate_case` has the ordinary engine shape — a door that runs the injected call, an orchestrator that resolves the case and drives the comparison, and pure helpers — not a flat import surface. It returns the `ok` Result carrying the output when they are equal, the `err` Result carrying an expected-vs-got fault when they differ, and a `Fault` when a named function or expression is unknown. The `ok` arm is the value leg of `proved` (§8.5); an `err` arm is a wrong value, and a `Fault` is a case that could not run. The output is compared whole, so a function that returns a `Result` has its `Result` as its expected value.

**Where the concrete values come from — `suite.json`, not a second copy.** The `(input, expected)` pairs these steps assert over are the module's **portable contract**: the `suite.json` cases of §6. honest-test runs each suite case through this vocabulary — the case's input drives `When`, its expected output drives `Then it returns` — so the value oracle is executed without authoring the values twice. `suite.json` remains the single value source and the cross-language test-of-record; the value-assertion steps are its **executable face**. The per-function gherkin written one-per-function (honest-gherkin §9.1) stays the human-readable requirement and the function-point unit; these concrete value scenarios are how that requirement's `Then` is actually checked.

So the layers compose without duplication: the gherkin names the behaviour and counts it; `suite.json` pins the values; this vocabulary executes them; auto-generation (§3, §4) proves the surrounding properties over every input; and a function is `proved` only when all of these hold.

---

## 9. Coverage

Coverage in honest-test has four dimensions. How they are reported is an implementation detail per spoke.

### 9.1 Vocabulary Coverage

What percentage of Set members appeared in at least one test case?

```
vocabulary_coverage(vocab) =
    members_exercised / total_members × 100
```

honest-test's exhaustive Set enumeration drives this to 100% automatically for bounded types. The CLI reports the number of manifests actually generated for each vocabulary. An accepted vocabulary with an empty declared Set has zero manifests, including when other Sets in the same product have members. Its coverage entry records zero exercised, zero total, and zero percent under the zero-denominator rule. The CLI reports a completed run for that vocabulary. Predicate coverage is reported as "boundary + adversarial" since exhaustive enumeration is not possible.

### 9.2 Chain Coverage

A fault exit is a point where a link returns `err`. A chain of N links has up to N fault exits. Chain coverage is the share of the fault exits honest-test **can reach by input** that it actually triggers:

```
chain_coverage(chain) =
    fault_paths_exercised / input_reachable_fault_paths × 100
```

The denominator is the fault exits an input can reach, not every fault exit — see the bound in 9.2.2.

#### 9.2.1 Generating fault-triggering inputs

honest-test triggers a fault exit by constructing a manifest that passes the links before it and makes the guarding link return `err`. It uses three strategies, in order:

1. **Read the guard (primary).** honest-test parses the link and finds each `err` return. When the guard that reaches it is a condition over the manifest — a comparison, a membership test, or a boolean combination of those — honest-test solves for a manifest value that satisfies the guard, checks that value passes the upstream links, and runs the chain. The condition is read from the code that already holds it; nothing is declared twice.

2. **Perturb a field (fallback).** When a guard cannot be read — it calls other logic, or is otherwise opaque — honest-test starts from a manifest that passes the whole chain and changes one field at a time: a value just past a numeric or length bound, or an omitted field the link reads directly. It runs each and records which fault exits trip.

3. **Break the seam.** For each adjacent pair of links, honest-test constructs a valid output of the upstream link that the downstream link's guard rejects, exercising the hand-off fault between them.

**Rejected: a declared fault table.** An earlier design had each link declare when it fails ("returns error X when Y"). It is rejected on two counts: that condition already lives in the link's code, so a declaration is a second copy that drifts from it; and it is a new thing the programmer must learn. honest-test reads the condition from the code (strategy 1), never asks for it again.

#### 9.2.2 The bound: input-decided faults only

Only a fault exit **decided by the manifest** can be reached by an input. A fault exit decided by something else — a lookup that finds nothing, an I/O call that fails, a computed result no manifest can force — cannot be triggered by any input, and honest-test does not pretend otherwise. Such an exit is **not** counted in the denominator and **not** silently reported as covered: it is disclosed by name with its reason (state-dependent), the way a set-aside mutant is (9.6). The measure states what it reaches and names what it cannot.

### 9.3 Honesty Coverage

What percentage of links have passed all honesty tests (purity, mutation, idempotency, boundary isolation)?

```
honesty_coverage(chain) =
    honest_links / total_links × 100
```

Links declared `boundary=True` are reported separately, not as coverage failures.

### 9.4 State Machine Coverage

What percentage of declared transitions were exercised?

```
state_machine_coverage(machine) =
    transitions_exercised / total_transitions × 100
```

Exhaustive transition testing drives this to 100%.

### 9.5 Coverage Data Format

honest-test writes `coverage.json` that honest-check reads for HC-P009 (roled function without a gherkin) and other cross-tool checks:

```json
{
    "version": "1.0",
    "timestamp": "2026-03-15T...",
    "vocabularies": {
        "format_vocab": { "total": 5, "exercised": 5, "pct": 100 }
    },
    "chains": {
        "format_pipeline": { "fault_paths": 3, "exercised": 3, "pct": 100 }
    },
    "honesty": {
        "format_pipeline": {
            "total": 3,
            "honest": 3,
            "boundary": 1,
            "pct": 100
        }
    },
    "state_machines": {
        "order_machine": { "transitions": 5, "exercised": 5, "pct": 100 }
    }
}
```

### 9.6 Mutation Adequacy

An executable candidate applies to the exact source snapshot from which it was generated. The generator carries the UTF-8 byte range directly out of the parser. Before dispatch the gate verifies the range and the original bytes against the same source snapshot. The human location stays as legacy diagnostic and approval evidence. The gate does not parse the baseline source again or consult the human location to splice. Validation of proposed removals still parses the changed candidate, and optional evidence collection may parse independently to anchor definitions. Replace only those bytes. Equal text outside the range is unaffected. A stale, ambiguous, or invalid span makes the mutation run incomplete and is never counted as a catch. The invoking boundary reports the failure. A parse fault takes precedence over mutation preflight. When every source parses, the first refusal in file and candidate order determines the reported failure. All preflight checks finish before any source is loaded for execution or any mutation is run.


Coverage (§9.1–9.4) measures whether the suite reaches every line; it does not measure whether the suite would catch a line that is wrong. honest-test adds that measure: it changes the module's own source in small, mechanical ways and requires the conformance suite to fail on each change. The changes are a fixed, finite list, applied to every place they fit — the way the generators enumerate a Set:

| Change | Example |
|---|---|
| Comparison swap | `<` ↔ `<=`, `>` ↔ `>=`, `==` ↔ `!=` |
| Number shifted by one | `n` → `n + 1`, `n` → `n - 1` |
| Condition flipped | `and` ↔ `or`, remove a `not`, `x` → `not x` |
| Constant replaced | `0` → `1`, non-empty literal → empty, `True` ↔ `False` |
| Result swapped | `ok(...)` ↔ `err(...)` |
| Line removed | delete one statement or one branch arm |
| Membership or key changed | `in` ↔ `not in`, a dict key → a sibling key |

Python numeric shifts visit real integer and floating-point tokens once in parser order. Both directions are emitted lower then upper when the native numeric value changes. Source prefixes and underscores are decoded before shifting. Imaginary and non-finite tokens are excluded. Render a newly negative value with parentheses so a neighboring unary operator, exponent, or trailer cannot capture the new sign.

A Python numeric conversion refusal makes mutation generation incomplete for the source. Read numeric values and render shifted text at the Python interpreter boundary. Distinguish token decoding from shifted replacement rendering and report the source token and its half-open UTF-8 span. Return a Fault in place of the candidate list if either operation is refused. The Honest Test CLI reports the problem and remedy before loading source or running cases. The mutation gate fails before running the selected module and publishes a stage-specific incomplete cause distinct from a source parse fault. Successful sources retain the existing candidate bytes, spans, labels and order. A malformed original still takes the existing parse-fault path.

Boolean and membership token flips keep their existing sites and order. Remove a parsed not operator using its token span. Complete tests on if, elif, while, assert, and conditional expressions can be negated as one parenthesized expression. The same rule applies to comprehension filters and match guards. A condition already headed by not uses only its removal. Operators appearing only in comments and strings are outside these passes.

A paired result swap requires a statically verified import of both legacy honest_type.types constructors. The runtime case preserves the argument bytes by replacing only the selected call target. Require every occurrence of a paired name outside its import binding to be a direct call, with that call occurring after both imports. A wildcard import or a source identifier spelling a namespace builtin (eval, exec, globals, locals, or vars) invalidates the proof. The proof refuses these spellings even in aliases, qualified references, or when stored for later calls. Inert comments and string literals supply no such identifier. A bare T or Fault shape supplies no pair.

Delete a full parsed executable statement in a compound statement's suite or a complete branch arm, preserving all bytes outside the parser range. A lone statement in a required suite becomes pass. An already empty-equivalent pass is excluded. Refuse an edit that would leave invalid Python. The parser range can end before the trailing newline, which therefore remains exactly as it was.

For ordinary suite statements and complete elif and else arms owned by an if statement, the analyzer supplies the removal planner with trusted parser evidence. It derives the SHA-256 digest once from the exact UTF-8 source and attests the site's byte range, text and kind. A planner refusal yields no candidate. The analyzer reparses the changed source from an accepted removal before emitting the existing candidate record. Non-if else arms and statements adjacent to a semicolon keep the existing direct splice and parse check, preserving their valid candidates and order. The analyzer keeps its existing string-expression exclusion. The standalone planner still refuses documentation and semicolon-delimited evidence.

A dictionary literal contributes one key replacement in each direction for unequal, statically known sibling keys. Python recognizes real numeric tokens, booleans, None, and unescaped text literals in this pass. Check equality as Python compares key values, including cross-type equal keys. Key expressions with no proven literal value and keys in a different dictionary are outside this pass.

Within one parsed source revision, omit identity edits and group identical spans and original and replacement bytes into one candidate. Retain the first operator as the compatibility label and attach all contributing operator kinds when they differ. Identical edits at different spans remain separate. Candidate grouping makes no approval decision. The generator retains the contributing kinds on the candidate. The unchanged standalone report format publishes the primary kind.

The mutation gate may receive more than one raw candidate for an already verified physical edit.
Within the same file snapshot, exact byte range, original, and replacement, it schedules only the
first such candidate. Equal replacement bytes at another range, in another file, or with a different
original do not share a run. The unchanged suite still precedes any edit execution. A refused splice
never joins an executable group. Each original label keeps its own observation, bound or fault
reason, caught law, and independently reviewed approval. A repeated located identity still fails
the existing gate even when it shares an execution. When counts differ the passing-baseline human
output gives the number of runnable candidate labels and the number of distinct scheduled edits
separately. The standard adequacy tally continues to count raw candidate labels.

Each change is a `Mutant`: the `span` as a half-open UTF-8 byte range, the legacy `location` as diagnostic text from the same node, the `change_kind` naming which row of the table applied, the `original` text, and the `replacement` text. Running a mutant against the suite yields one result from a closed set: `caught` (at least one case failed), `survived` (the completed observation matches the baseline, pending independent disposition), or `undecided` (the run hit a time, memory or storage bound, or a harness fault, and produced no verdict). A `set_aside` or `undecided` mutant carries its reason, or the bound or fault that stopped it, so every judgment stands on the record by name.

For each module, honest-test parses the source with tree-sitter, makes one such change at a time, and runs the module's conformance suite against the changed source. A change is **caught** when at least one case fails; the gate requires every change to be caught. This is measured only against a suite that **already passes on the unchanged source** — a suite failing for any other reason proves nothing. Honest Test observes each required unchanged run before it starts any candidate. An unchanged run that completes with a nonzero exit status makes the baseline observation undecided with cause `harness_fault`. The command returns an unsuccessful Fault containing the status and captured output, zero caught credit, and the unstarted inventory marked `not_run`. It does not load the source modules or publish coverage from that failed run. A change that cannot alter the result is **set aside** — but only when that is *demonstrated* (the change leaves the suite's observed output identical), never merely asserted, since an unjustified set-aside re-creates the self-checking gap this measure exists to close. Such changes are not rare; they fall into a few recurring kinds — a guard on a value the parser always supplies (a tree-sitter field that is never absent on a well-formed node), a trailing return that falls through to the same value, a constant shifted in a way that preserves order, an unreachable fallback, two operations reordered that commute — each listed by name with its reason, never left to pass unnoticed. The count of changes caught (plus those set aside) must equal the total, enforced as a gate alongside coverage. A change that passes every test is the one thing coverage cannot report: the line ran, but no test would fail if it were wrong.

A change whose run does not complete is **undecided**. Each run is bounded in time and in memory, and a run that hits either bound produced no verdict: nothing observed the change, so nothing may be claimed about it. Recording such a run as caught asserts a detection that did not happen, and it fails in the direction that hides the defect — on a loaded machine more runs hit the bound, so more real survivors are reported as caught and the measure reports an adequacy it never established. The bound is a property of the harness and the machine it runs on, not of the change: elapsed time cannot distinguish a change that stopped the program from a machine that was busy.

Honest Test starts each child in a new POSIX process group. On macOS and Linux the parent samples the sum of resident memory reported by `ps` for that group. The default ceiling is 536870912 bytes and the default sampling interval is 0.05 seconds. This sampled bound can miss a spike between samples or a process that leaves the group. Before launching source, the parent verifies that it can sample its own group. If sampling is unsupported or unavailable, it returns a server Fault with code `unbounded_child` and gives the source no unchecked run. If sampling fails after launch, it stops the group and returns the same Fault.

The process-group leader remains unreaped until the parent has finished signaling its group. Observation checks for exit without reaping. If the operating system refuses a signal after the leader has exited, a bounded process-table read can prove that the pinned leader and every member of its group are zombies. Only that evidence permits successful cleanup without a delivered group signal. Otherwise a refused group signal yields a server Fault with code `mutation_cleanup_failed`, even if the leader can be stopped and reaped separately. The parent may signal the individual child only while it still owns it, and does not wait for natural exit after the operating system refuses both signals.

The existing 15-second deadline also stops the whole group. The parent drains both streams and retains the first 1048576 bytes of each by default. An observed RSS above the ceiling stops the group and returns an incomplete observation with `memory_limit` evidence containing `observed_bytes` and `ceiling_bytes`. The run records that observation as undecided and gives it no caught credit. If this happens to the baseline, the source's mutants remain undecided and the runner does not compare them against incomplete output.

The runner reads optional `memory_limit_bytes`, `sample_interval_seconds` and `capture_limit_bytes` fields from `[runner]` in `honest-test.toml`. The public `run_mutant_suite(source)` function uses the same defaults and accepts explicit keyword values for all three fields. Both byte counts must be strictly positive integers and the sampling interval must be strictly positive and finite. Invalid settings return `invalid_mutation_bounds` before a source child starts. A completed observation retains the existing output and completion fields, and a deadline retains the existing incomplete observation.

Adequacy therefore requires two things, not one: caught plus set aside equals the total, **and** no change is left undecided. An undecided change is disclosed by name with the bound it hit, the way a set-aside change is, and it fails the gate exactly as an unexamined change does, because a change nothing judged is not evidence that the suite would catch it. A change that genuinely does not halt is then declared in the set-aside record with that as its reason, which puts the judgment on the record and with a person rather than inferring it from a clock. Such a declaration excuses an undecided change only when its run was stopped by the time bound or the memory bound.

The set-aside record is the approval record of the gate. When a module has no set-aside record, the run has no approvals, and the absence is not a failure. When the record exists and cannot be read, or its contents are malformed, the run does not pass. A valid run is a run whose request is not invalid under §9.7.1. When a valid run meets such a record, the harness prints a diagnostic that identifies the approval record and its failure. It prints this diagnostic with or without a report request. It prints it also when no change survived and when the run fails for another reason too. The diagnostic adds to the other output of the run and replaces none of it.

A change is `caught` only when the suite itself fails on the changed source, including a failure the suite raises while loading it. A fault in the worker or harness while it prepares, runs, collects or cleans up a change is not a failure of the suite. The harness returns such a fault as a value, and the change is `undecided` with the cause `harness_fault`. A worker that stops without returning a verdict, outside a time, memory or storage bound, is the same case. A set-aside record does not excuse a harness fault, so a run with one does not pass.

Before the harness executes the suite for a job, it establishes that the job has a context the suite can run in, including entering the job tree's working directory and binding its conformance import path when the job has a separate tree. When it cannot establish that context, it does not execute the suite, and the change is `undecided` with the cause `harness_fault`. Loading the changed source and the suite is part of executing the suite. An operating system error that the suite itself raises after the context is established is a failure of the suite, and the change is `caught` unless a storage rule below applies. The error code alone does not decide between these two cases, because a missing file can come from either one. This check does not replace the new process that each job gets.

Two controls verify this boundary, and both are required. In the first, the harness cannot establish the context of a job: the suite is not executed, and the change is `undecided` with `harness_fault`. In the second, the context is established and the suite raises a missing-file error: the change is `caught`.

Cleanup can also fail when no judged change is attached to it, as when the harness shuts down a shared external server. Such a failure is a harness fault of the run, not of any change. Each observation already made stands as it was, and no change is added to the inventory to carry the fault. The run does not pass.

When the generator's output yields one located identity (§9.7.6) more than once, the harness cannot tell those changes apart. This is a harness fault of the run. Each of those changes keeps its own observation, and the run does not pass. The harness prints a diagnostic that names repeated located identity as the class of the failure. It prints this diagnostic with or without a report request, including when no change survived.

When exhausted storage reaches the runner as a failure it can attribute to storage, the change is `undecided` with the cause `storage_bound`. This is a failure of the infrastructure and says nothing about the change. This includes storage failures while preparing the job tree. An unsuccessful copy does not start the suite from a partial tree. A set-aside record does not excuse it, so a run with one does not pass. A suite may catch the exhaustion itself and report only a failed case. The runner then sees a failure of the suite, records `caught`, and makes no claim to have detected the exhaustion.

When a source unit in scope cannot be parsed, the changes for that unit cannot be listed. The run reports that unit and does not pass. Its human output identifies every source unit the run has found unparsable. It does so also when the check of the unchanged source fails or is undecided, and the outcome of that check stays as it was. This rule does not require the harness to schedule a change or to continue the inventory after that check.

The Honest Test conformance runner maps its nested `mutation_cleanup_failed` Fault to exit status 86. The mutation worker recognizes this marker only for the Honest Test suite and records `undecided/harness_fault`. An ordinary suite OS error stays a suite error. Exit status 2 keeps its existing replication-fixture meaning.

The check that the suite passes on the unchanged source runs through the same path that judges every change. A check that reaches the suite by another route cannot see a fault in the route that does the judging, and this is the one measurement the rest of the gate rests on.

Human output is what the gate command writes for a person to read, on its normal output stream or its diagnostic stream, including each diagnostic, gate verdict and statement about a report. Delivery of a message fails when a stream is closed or unavailable, or when it rejects a write or a flush. A delivery failure does not stop the run. It changes no observation, approval, gate verdict, report content or exit status, and this holds up to the end of the command process. When a report was requested, the harness still attempts to write it. The harness still attempts each later message that §9.6 and §9.7 require. It does not move a lost message to the other stream. The lost output may be missing in whole or in part, and neither the exit status nor the report records the loss. A caller therefore cannot treat the exit status as proof of delivery, or a missing diagnostic as proof that no failure occurred. This rule applies to every run, with or without a report request. It does not change how a fault in a worker is judged.

The workspace root is the directory that holds the gate entry point which the gate invocation runs. The caller's working directory and a report request do not change that root. A run with a report request and a run without one find the source units, the conformance suite and the set-aside record under that root. Their workers load the source and the suite from under it.

The project places the harness source and its declarations in its ordinary module layout. The project's honesty gate then finds the source and its door roles by the same discovery rules as for any other module. The gate has no file list, role override or suppression of its own for the harness.

Placing the harness there changes no command that a caller already uses, including the gate command and the report comparison command. Each command keeps its location, arguments, human output and exit status. The workspace root stays the directory that holds the gate entry point. A command that stays at its earlier location hands its invocation to the harness module and judges nothing itself.

Workers execute the suite the same way with or without a report request. In both runs, the unchanged source and every change run in the same mutation mode, which the suite can observe.

The verdict for a change does not depend on any run before it. The harness runs each job in a new operating system process, and that process runs no other job. A job is one run of the suite, on the unchanged source or on changed source. No language interpreter is shared between two jobs. A probe must observe the source selected for its job.

A campaign is one mutation gate run, in which a parent process schedules the jobs. When the suite of a campaign needs a PostgreSQL server, as the suite of honest-persist does, the parent owns one disposable PostgreSQL cluster for that campaign. The parent starts the cluster once, before the first job runs. A job's process in a campaign does not start a cluster. The server does not load the code under mutation. The harness finds the server programs it needs by a documented search. When the search does not find all of them, the cluster does not start. The parent may own another kind of external server fixture under the same rules for isolation, cleanup and faults.

Before a job's process executes the suite, the parent creates a database, a database login and a temporary fixture directory for that job alone. The parent passes the process a connection target for that login and no administrator credential. The login has only the privileges the suite needs in its own database. It cannot connect to another job's database, create a database or a login, change server settings, or act as a server administrator. Where the platform supports file permissions, only the operating system user of the campaign can access a fixture directory. When the harness cannot give a job this isolation, it does not execute the suite for that job.

The module under test opens the target through its own entry point, so the target is one that entry point accepts and routes to the engine of the server. The target names the local socket of the campaign's server and no network address. Each value in the target is encoded for the form of the target, so no character in a value changes how the target is read. Server settings that the job's process inherits do not change where the target connects. The target reaches the job's process through the process's own channel and environment, never through the argument list of a command the harness runs.

The server limits the number of established connections that one job's login can hold at one time. The login cannot raise that limit, and the server does not establish a connection over it. When every job that can be live holds its full limit and no other connection attempt is in progress, the server still accepts a connection from the parent.

The limit does not keep jobs from interfering with each other's connection attempts. An attempt that the server goes on to reject can occupy a server connection slot until the rejection ends. While it does, the server can refuse the connection of another job. This specification makes no guarantee for the parent's connection during such attempts. A parent command that is refused is a failed setup or cleanup step.

Every command that the parent runs to start, prepare, clean up or stop the server has a time limit. When a command reaches its limit, the parent ends the processes of that command and treats the step as failed.

The harness does not intentionally write a password or a connection target to any output, log or report. This covers the server log: the harness configures the server not to record the text of statements, including statements that fail, and the commands the parent runs do not take server or session settings from the inherited environment. A diagnostic reason for a change comes from a fixed list of wordings that carry only numbers, and carries no exception text. These rules do not cover what the code of a suite writes itself, what a library puts in an exception that leaves the harness, or what the server writes when it crashes or reports a deadlock.

The one file that holds the administrator password is readable by the operating system user of the campaign alone, and the parent removes it before the server starts. When the parent cannot remove it, the cluster does not start and the parent removes the cluster directory. When that also fails, the parent keeps the cleanup evidence and names the directory and the record, so removing them removes the password.

This isolation applies to what a job does through its connection target. The server and every job of a campaign run as one operating system user, and the harness provides no kernel or container isolation between them. A process that goes around its connection target can read or change the files of the server and of other jobs, and can signal their processes. Jobs on one server can also observe shared facts, such as the names of other databases and logins, server statistics and disk use. The cluster is disposable and holds only the data of its campaign.

The parent guarantees cleanup in these cases:

- the run passes or fails;
- an exception or a harness fault stops the run early;
- a job's process is killed, reaches a bound or stops without returning a verdict;
- the parent receives an interrupt or termination request that a process can catch.

When the parent acts on an interrupt or termination request before the run has ended, it starts no further server, fixture, process or job and judges no further change. It gives no further gate verdict, a requested report stays incomplete, and the run does not pass. The request does not interrupt a running setup or cleanup command. The parent acts when that command returns, so the cleanup covers what the command made. A second request does not stop the cleanup.

The run has one publication cutoff. It is the parent's last check for a request, after the last module and before the closing verdict. A request seen at or before the cutoff is acted on as above. A request that arrives after the cutoff does not withdraw the closing verdict or the report. On either side of the cutoff, the parent passes the request to the handler that was in place before the run, after the cleanup. When that handler returns and no exception is leaving the parent, the command's status is 128 plus the signal number. This status replaces gate success, gate failure and the report-not-written status. For a request after the cutoff, a caller therefore reads a complete report together with this status.

When the parent reaps a job's process, it drops that job's database and login and removes its directory. When the run ends in any of these cases, the parent first stops and reaps every job that is still running. It then stops the cluster and removes it.

When a cluster stop fails and the parent keeps recovery files, the parent writes one line to stderr during the cleanup. A cluster stop fails when the server does not stop, or when the stopped cluster cannot be removed. When the server was asked to start and the start did not succeed, a stop that does not succeed is a failed cluster stop, and the parent keeps the recovery files whatever any other check finds. An ordinary startup error can therefore leave the cluster directory behind. The line names the cluster directory and the owner record. The only variable text in the line is the cluster directory path, and the line holds no password or connection string. The parent writes the line before it passes a request to the earlier handler and before an exception leaves it. The line changes no verdict, status, exception or signal handling. When the line cannot be delivered, the original failure stands and the recovery files remain.

A job's process is reaped before its database, login and directory are removed, and every such removal is attempted before the cluster is stopped. No order among the removals of different jobs is promised, and a failed removal does not stop the others. Cleanup removes only what the run created. It does not follow a symbolic link to another path. Before the parent removes a cluster directory, it proves four things, and it proves that no job entry remains inside. The directory sits directly inside the verified run base of the user. Its name carries the parent's own process number. The owner record beside it names that directory and that process. The directory is the same one the parent made, by the identity of the filesystem that the parent wrote in the record when it made it. When the parent cannot prove all four, it removes nothing, keeps the directory and the record, and writes the same recovery line as for any other failed cleanup.

A job directory has the same rule. Before the parent removes one, it proves that the directory sits directly inside a cluster directory that passes the four proofs above, that its name is the one the parent gives a job directory, that the record beside it names it, and that it is the same directory the parent made, by the identity written in that record when it was made. When the parent cannot prove this, it removes nothing and keeps the job directory and its record. The job is then undecided with the cause `harness_fault`. A missing record proves nothing about who made a directory, so a job directory without one is refused in the same way. While anything whose name begins with `job-` remains in the cluster directory, whether a directory, a link or a record, the parent does not remove the cluster directory. It also keeps it when it cannot list what the directory holds. It then writes the recovery line, so the evidence survives the end of the run.

These proofs protect against a wrong path, a stale record and a replaced or linked directory. They do not protect against another process of the same user. Such a process can change the record together with the directory, and it can replace a directory between the last identity check and the removal. Code under mutation runs as that user. A filesystem that reuses an identity can give a replacement the identity of the original.

A process cannot catch a forced kill of itself, and it runs no cleanup after one. The same applies when the host stops. In these cases the harness does not guarantee that the cluster, the directories or the job processes are removed. Only a supervisor outside the process can guarantee that, and this specification does not require one. A run that ends this way does not pass.

An external cleaner can find what a run left behind without any memory of the process that created it. The cluster directory, the fixture directories and the record of the server process are at locations that follow from a documented rule. The record distinguishes concurrent runs and identifies the process that owns each cluster. The harness writes this evidence no later than it creates the thing the evidence describes. It removes the evidence only after it removes that thing.

Every failure to set up or clean up a fixture is a fault of the harness and not a failure of the suite, so it never yields `caught`. This work happens outside the execution of the suite, and the suite cannot catch its failures. When the cluster does not start, or a job's database, login, directory or isolation cannot be prepared, the suite is not executed and each job so affected is `undecided` with the cause `harness_fault`. A failure to clean up a job's database, login or directory makes that job `undecided` with `harness_fault`, whatever the suite or a bound had reported. A failure to stop or remove the cluster belongs to no job and is a harness fault of the run, as described above.

A standalone invocation runs the suite outside any campaign and shares no server with another process. Its process may set up its own cluster and temporary directory before it executes the suite. This is allowed only when the removal of both is proven for each case in the list above that can occur without a job process. The limit on a forced kill, the single operating system user boundary and the rule for cleanup evidence apply to it too. A setup or cleanup failure there is also `harness_fault`, outside the suite.

**Replication fixture module.** The harness loads the fixture from the suite's conformance directory under the workspace root. A fixture that cannot be loaded is a failed preflight. Primaries opened for a job are closed when its process does not start, when an exception stops the run and when an interrupt is received, always before the job directory is removed. An open that stops with an exception leaves no primary. A failed close is reported on stderr.

**The gate command.** The command is `python/mutate.py`, run from `python/` as `uv run python mutate.py` followed by the selectors. A selector is a module name, or a module name, a colon and a part of a source file name. The option `--evidence-report=<path>` requests a report under §9.7.1 and covers one selector. The exit status is 0 when the gate passes, including a run with no selector; 1 when the gate fails; and 3 when a report request is invalid or a requested report cannot be written in full. An interrupt leaves as an interrupt, and a termination signal ends the process by that signal. The command is a launcher. It holds the workspace root, the bound constants, the worker count and the exit status, and hands every invocation to `run_report`. It copies `honest-mutation/src` of its own workspace root to a private directory, puts that copy first on the import path before it imports `honest_mutation`, and removes the copy when it ends, so that the harness that runs is the one in that workspace, whatever the caller's directory or search path holds, and is never the file a selector varies. A selector that names a source file of the harness itself, such as `mutation:run.py`, varies the file in the workspace, in memory, as for any other module; the copy that controls the run is not that file, and neither the parent process nor any worker resolves its own controller code from the varied path. A worker started by the run reuses the import path of the process that started it and makes no copy of its own. The copy holds only the harness package; the other packages the harness imports are not copied. It makes no check of its own.

**Preflight comes first.** For a module that lists replication laws, a failed preflight is decided before any of the module's database work: no database cluster is prepared for it, no job directory is made, no primary is opened and no process is started. An unreadable law list and a fixture that cannot be loaded are failed preflights.

**Replication primaries.** A suite lists its replication laws in `conformance/replication_laws.json`. For a module with a non-empty list, the parent runs the preflight of honest-persist section 11.1 once, before the first job of that module. The parent hands preflight and every open the server program the operator configured; the documented search for PostgreSQL programs does not apply to it. The harness itself names the modules that require replication isolation, and `persist` is the one such module. A module's files cannot take it out of that set. For such a module the list must be present, readable and non-empty, and the fixture must load. A missing list and an empty list are failed preflights, the same as an unreadable one, whether the module was selected alone or among all modules. The law list is judged first, and when it fails the fixture is not loaded. A job of any other module with an absent or empty list follows the route of a module without replication. The command names a refusal as a refusal. It does not describe it as a failed worker, a bound or a suite result. The one diagnostic holds the module, a cause code and its advice: `replication_laws_missing` for a required list that is absent or empty, `replication_laws_unusable` for a list that cannot be read as law names, `replication_laws_unsupported` for laws listed by a module that has no job directory, `fixture_unloadable` for a fixture that cannot be loaded, or the fixture's own preflight fault, such as an unverified listener capability. Observations, causes, report content and exit status are those of any other failed preflight. A failed preflight starts no process for that module, and every job of the module is `undecided` with `harness_fault`. Before each job the parent starts one owned primary for each listed law, inside the job's fixture directory, and passes the job the addresses. A job's process starts no primary. A job whose process lacks an address for a listed law, or holds one that fails the address check, does not execute the suite. After the job's process is reaped, the parent checks each endpoint's ownership, stops the primary and then removes the job directory. A primary that could not be started, an endpoint that was no longer owned and a failed removal each make the job `undecided` with `harness_fault`, whatever the suite reported. The parent removes the engine vendor's settings from the environment of every job, and its server and driver processes receive the explicit environment of honest-persist section 11.1. The parent gives a job only addresses of primaries that it opened for that job and verified as owned. For a job that was given addresses, a suite exit status of 2 is a fixture fault: the change is `undecided` with `harness_fault` and never `caught`. A failed intake or a failed law naming in the job exits with that status.

**Failing law.** A suite that has law identifiers records the identifier of the law it is about to run in a place the harness gives the job. For a `caught` change the harness reports the last identifier recorded. It reports none when the suite failed before the first law or recorded a value that is not an identifier. The identifier changes no observation and no gate verdict. The harness reports no exception text and no suite output with it.

#### Run base and conformance of the mutation harness

The launcher and scheduler retain their entry points in `honest_mutation.run`. Cluster and fixture operations live beside it, as do worker preparation and tree ownership, and the functions that plan and tally jobs. The Python files implement the same Honest Mutation declaration and retain its call directions. Report encoding and change evidence remain owned by their separate declarations. Conformance observes calls in the exact package copy it accepted at entry.


The run base is the directory under which the harness keeps the files of its own database server. The gate command always keeps it under `/tmp`, in a folder named for the effective user id. No argument, option, environment variable or file of the command moves it. A test of the harness may hand its scheduler another parent directory by calling the scheduler directly, and then the test removes what it made. The harness builds the run base only under a parent it has verified. A verified parent is either owned by the system administrator with the sticky bit set, or owned by the user and writable by no one else. Each folder above it belongs to the system administrator or to the user, and no one else can write to it unless it has the sticky bit. Without this, another user could rename a folder above the parent and put their own in its place. The check reads owners and permission bits only. It does not read access control lists. No part of its path may be a link, with one exception: the system's own `/tmp` link where the system has one. The harness adds only its own fixed folder name to that parent. Under any other parent it starts no server and creates nothing. The checks of the run base are the same wherever it is: it is a real directory, the user owns it and only the user can enter it.

The default conformance command of the harness runs synthetic probes only. It runs the probes named in a checked-in list, and it fails when the list and the folder differ. It never reads the folder of probes that need a real database server. While a probe runs, the command refuses a PostgreSQL program that the probe's Python code launches through the standard subprocess module, unless it is a stand-in in the probe's own temporary directory. This is a check inside the test command and not confinement by the operating system. It does not cover a program started by a shell, by another program or by a lower-level system call. It fails when a probe executes a harness package other than the one under test. It passes only when every listed probe ran and passed, and it skips none.

Some probes run the harness in a second interpreter from a temporary workspace. Each such workspace is new, belongs to the user, sits in the system's temporary directory and is used for one case. The probe copies the harness source into it from the bytes of the package under test, and records a digest of each file. The second interpreter shows which files it would import before the probe's program runs, and which files it did import after. A run counts only when every file of the harness that it imports is in the workspace's copy and has its recorded digest, and no module of the older layout is loaded. A program that changes the harness in memory is observing its own change, and that is allowed: the proof is about the files imported, not about what the program does to them afterwards. The proof covers the interpreter that the probe starts and not an interpreter that this one starts.

Each job runs against a tree of its own. When a worker takes its job, it makes a temporary directory named for its own process under the temporary directory that its environment or its import of the temporary-file module named before it prepared anything, or the default temporary directory when neither names one, so a job directory that a fixture later names as the temporary directory never holds it. The directory holds a copy of every entry of the workspace root whose name does not start with a dot, without `__pycache__`, and the job's source written at the job's own path inside the copy of the module under test. Where the platform offers a copy-on-write clone of a directory (APFS `clonefile` on macOS, on one volume), the worker makes each entry by one clone, so no byte is copied until a suite writes it and a write reaches the clone only; where it offers none, or a clone is refused, the worker makes a plain copy of that entry. Both give a suite the same view. An entry that the user cannot read is either left out of a plain copy or carried into a clone with its permissions, so the suite could not read it in either place. Nothing in the copy links to the workspace, so a write by a suite reaches the copy only. The worker runs the module's conformance runner from that copy, puts the copy's conformance folder first on its import path, and changes its working directory to the copy, so a suite that finds its source, its helpers or its declarations by its own location or by a relative path reads and writes the copy. The workspace file is never written. A suite that is handed an explicit output location, by an absolute path in its environment or arguments, writes there, and the harness neither moves nor removes it. The harness retains no other output of a suite. Before it makes its directory the worker removes a directory of that name that an earlier process of the same number left, so a left-over directory never stops a job. The worker removes its directory when the job ends, whether the suite returned, raised or timed out. A worker that is killed cannot remove it, so the parent removes the directory recorded for that worker's process when it disposes of the worker. Two workers hold two directories and share nothing. The launcher's private copy of the harness (above) is a different tree: it is the code that controls the run, it is made once, and no job's source is written into it. The launcher and every worker write no bytecode: the launcher sets Python's bytecode switch and the environment variable that carries it before it imports anything, and each worker sets both again when it prepares, so no `__pycache__` file reaches a dependency's source and every interpreter that a suite starts inherits the setting.
A hard kill of the launcher leaves its private copy of the harness, and a worker that outlives it leaves its job directory. Every launcher claims its copy with a record of its process number and the time that process started, and every worker records the same two facts in the copy when it prepares and in each job directory it makes. At launch, before it runs anything, a launcher examines the directories of the two kinds in the temporary directory and removes only one that is not a link, belongs to the user running it, carries such a record, and has no live owner. A process is live when the operating system lists its number with the recorded start time. A job directory is dead when its worker is not live. A copy of the harness is dead when its launcher is not live, none of the workers recorded in it is live, nothing holds its lock and no lease in it is unexpired. Where the platform offers whole-file locks that a started process inherits (POSIX `flock` with a file descriptor handed to the spawned worker), the launcher takes a shared lock on `held.lock` in its copy before it starts each worker and hands the open file to that worker as an inherited descriptor. The lock is then held without a break from before the worker exists until the worker exits, so a launcher killed at any instant leaves a copy that the worker it started still holds. The sweep asks for an exclusive lock on `held.lock` without waiting: a refusal means a holder is alive and the copy stays, and a grant means nothing holds it. No clock is read, so eligibility follows ownership and not elapsed time, and a held copy stays however long its worker takes to record itself and however long it then runs. Where the platform offers no such lock, the launcher writes a lease into its copy before it starts each worker, naming a time 60 seconds ahead on the wall clock, and each worker records itself in the copy as its first act. The lease covers the interval in which a worker exists and has not yet recorded itself, and one that has expired protects nothing, so a worker that never records itself within 60 seconds does not keep a copy for good. A launcher that cannot take the lock on a platform that offers one, because the file will not open or the lock is refused, writes the lease as well. Launchers that start together are safe from each other: a directory with no owner record is never touched, which covers the interval in which a launcher has made its copy and not yet claimed it, and the removal of one dead directory by two launchers at once is harmless. When the operating system cannot say, the process is treated as live and nothing is removed. A directory without a record is never touched, and neither is a live launcher's copy or a live worker's directory, so a second launcher beside a running one removes nothing of it.

A probe that delivers SIGINT to an interpreter and expects the interrupt to arrive as `KeyboardInterrupt` sets up its own signal disposition. Python installs its interrupt handler at start only when the process did not inherit SIGINT as ignored, and a command started in the background by a non-interactive shell inherits it as ignored. Each interpreter of such a probe therefore restores `signal.default_int_handler` for SIGINT as its first act, in the probe's own program text, before any handler under test is installed. The default command, the harness code under test and the signals the harness sends to its own workers are unchanged. A synthetic control starts the default command with SIGINT ignored and expects the same result as a foreground start.

What the default command refuses is narrow. In each interpreter of a probe it refuses to launch, through the subprocess module, a PostgreSQL program outside the probe's temporary directory. It does not watch lookups: a probe can ask the operating system whether a program exists in a system directory and the command does not notice. It does not watch other ways of starting a program, and it is not operating system confinement. A probe that runs the scheduler therefore supplies its own places to search. A lookup watch inside each interpreter and an operating system sandbox around the whole command can show that a particular run touched no real installation. Both are outside the default command, and a pass of the default command alone is not that evidence.

A probe that needs a real database server lives in a separate folder and runs only by its own command, which takes the PostgreSQL program directory as a required argument. A pass of the default command is no evidence about those probes.

### 9.7 Mutation Gate Evidence

A caller may request a machine-readable report of one mutation gate run. The report records what the run observed about each change, so that two runs can be compared change by change. An aggregate count cannot do that: one caught change can start surviving while three survivors are newly caught, and every total improves.

#### 9.7.1 Opt-in behavior

The report option does not change how a run is judged. The §9.6 rules for harness faults, unparsable source, a failed set-aside record and failed delivery of human output apply to every run, with or without a report. Apart from those four rules, a run without a report request writes the same human output and returns the same exit status as it did before this section existed. When the caller requests a report and the report is written in full, the human output and the exit status are the same as without the request.

A report request is invalid when its syntax is wrong or when it asks for a scope that one report cannot cover. The command checks this before it runs any suite. For an invalid request it fails, prints a diagnostic and nothing else, runs no suite, writes no report and gives no gate verdict. When its diagnostic cannot be delivered (§9.6), the command does all of this with the same exit status. This rule does not apply to a run without a report request.

When a valid request's report cannot be written in full, the command fails with a status that differs from both gate success and gate failure. This status applies whether the gate passed or failed. The command states that the report was not written, and its human output still states the gate verdict. When the set-aside record also failed (§9.6), the output carries that diagnostic as well as the statement about the report. Whatever was partly written reads as incomplete under §9.7.3. When the statement, the verdict or the diagnostic cannot be delivered (§9.6), the command returns this same status. A delivery failure alone does not make a report unwritten.

#### 9.7.2 Version

Each report carries a format version with a major part and a minor part. A change that removes a field, adds a verdict, or changes the meaning of a field or a comparison rule takes a new major part. A change that only adds an optional field takes a new minor part. A consumer refuses a report whose major part it does not implement.

#### 9.7.3 Run record

A report states whether its run is `complete` or `incomplete`. A run is complete when the unchanged suite passed, every source unit in scope has its inventory, each inventory entry has an observation other than `not_run`, the frozen inputs were the same at the end as at the start, no located identity (§9.7.6) repeats, no harness fault of the run itself (§9.6) occurred, and each required artifact of §9.7.4 was identified. An incomplete report names its cause from this closed set: `baseline_failed`, `baseline_undecided`, `inventory_unavailable`, `interrupted`, `inputs_changed`, `harness_fault`, `artifact_identity_unverified`. The cause `harness_fault` names a harness fault of the run itself, which belongs to no entry; such a run is incomplete even when each entry has its observation, and the entries keep those observations. A fault that belongs to one change is recorded on its entry and does not by itself make the run incomplete. The cause `inventory_unavailable` means a source unit in scope could not be parsed. The report names each such unit by path and digest and gives it no entries. It does not estimate how many changes are missing. A consumer treats a missing, truncated or unreadable report as incomplete. It treats as unreadable a report that states `complete` and repeats a located identity.

The cause `artifact_identity_unverified` means a required artifact of §9.7.4 could not be identified. It describes missing evidence. It is not a fault of the harness, a process or a bound, and it changes no observation. A report names this cause only when no other cause applies.

The report records the outcome of the suite on the unchanged source as `passed`, `failed` or `undecided`. When that outcome is `failed` or `undecided`, no change is judged.

#### 9.7.4 Frozen inputs, scope and configuration

The harness records a SHA-256 digest of the exact bytes of each input before it runs the unchanged suite. The inputs are:

- each source unit it will change,
- each source unit the suite can load that it will not change,
- each file of the conformance suite, including fixtures,
- the set-aside record,
- each configuration file the run reads.

The harness checks these digests again after the last observation.

The report also records:

- the name of the module under test,
- the identity and version of the change generator,
- the identity and version of the language runtime,
- a digest of the resolved dependency set,
- the time bound and the memory bound,
- each option that selects or narrows the scope,
- the list of source units in scope,
- the list of source units of the module that the scope leaves out.

The identity of the tools includes the parser and grammar binaries in effect, because a binary can differ from the source it was built from. The report records a digest of the bytes of each such binary under a stable role name that says what the binary does and holds no path. The binaries that parse the language of the units under test, including the parser library they load, are required. The report names each role whose binary could not be identified.

A digest describes the binary that the process taking it resolved. The report does not claim that another process, including one that judges a change, resolved the same binary, unless evidence from that process or a controlled start of it establishes that.

Apart from a required artifact, a value the harness cannot determine is recorded as unknown, and that alone does not make the report incomplete. Source units are named by their path relative to the workspace root of §9.6. The report carries no absolute path and no environment value.

#### 9.7.5 Inventory

The report lists each change the generator produces for the units in scope that can be parsed. The list is fixed before the first change is judged. A change that was never applied or never run stays in the list. When several generated changes produce the same changed bytes and share one run, each keeps its own entry. Each member, including the first, names the shared run by the zero-based position of its first candidate in the raw inventory. An entry outside a group carries `null`. This identifier names planned work even when the unchanged suite did not pass.

The observation of an entry comes from the job that ran its change (§9.6), or from the shared run that the entry names. Each entry records one observation from this closed set:

| Observation | Meaning |
|---|---|
| `caught` | at least one case failed on the changed source |
| `survived` | the suite completed and no case failed |
| `undecided` | the run started and produced no verdict |
| `unspliced` | the change could not be applied to the source, so nothing ran |
| `not_run` | the run ended before this change was started |

A `caught` observation requires the failure of the suite that §9.6 describes. A fault in the worker or harness is `undecided` with the cause `harness_fault`, never `caught`.

An `undecided` entry records its cause from this closed set: `time_bound`, `memory_bound`, `storage_bound`, `harness_fault`. An `unspliced` entry records its cause from this closed set: `stale_source`, `unknown_site`, `invalid_span`, `original_mismatch`, `no_change`. The cause `no_change` means the replacement bytes equal the replaced bytes. The report carries no exception message, traceback or suite output.

Approval is recorded beside the observation and never replaces it. An entry that the set-aside record names is marked `approved`. It refers to the approval as §9.7.7 allows. A `survived` entry that is approved is the set-aside change of §9.6. An approved `undecided` entry with the cause `time_bound` or `memory_bound` is the declared non-halting change of §9.6. An entry with the cause `storage_bound` or `harness_fault` that the record names is also marked `approved`, and the mark excuses nothing. A set-aside record that matches no inventory entry is listed as unmatched, by the same reference.

The report states the gate verdict of the run in a field of its own, apart from the observations, the approvals and the success of writing the report. Requesting a report does not change how the gate reaches that verdict. An incomplete report carries no passing verdict, with one exception. A report whose cause is `artifact_identity_unverified` carries the verdict the gate reached. When such a report is written in full, the exit status is the one the gate reached. Comparison still treats it as incomplete.

An entry may carry `law`, the identifier of the failing law of section 9.6. It is present only on a `caught` entry. It is an optional field and takes a new minor version. A comparison does not use it.

#### 9.7.6 Identity

The identity of a change is these values:

- the source unit path,
- the digest of the source unit,
- the change kind,
- the start byte and end byte of the replaced range,
- the digest of the replaced bytes,
- the digest of the replacement bytes.

A change has a located range only when the harness verified that range against the source bytes. When it has none, the entry records the location as absent. The harness does not estimate, default or reconstruct a range. Such an entry also records a generator evidence digest in place of the range.

The generator evidence digest is the SHA-256 digest of these values exactly as the generator emitted them:

- the change kind,
- the location description,
- the replaced text,
- the replacement text.

The values are taken in that order as bytes, each preceded by its byte length. A value the generator did not emit is marked absent, which differs from a value of length zero.

The identity of a located change is the values listed above. The generator evidence digest is not one of them. Two located changes with equal values have one identity, even when their generator evidence differs.

A complete report holds each located identity once. When a run yields one located identity more than once, the report keeps every entry with its own observation and is incomplete, with the cause `harness_fault` or an earlier cause that applies. Comparison answers `not_comparable` for such a report (§9.7.8). Each unlocated change keeps its own entry, even when another has the same values.

When a located range lies inside a named definition, the entry also records an anchor. The anchor is the digest of the exact bytes of the smallest enclosing named definition, together with the start byte and end byte of the replaced range counted from the start of that definition.

#### 9.7.7 No source text

The report carries no source text. This excludes whole units, definitions, statements, replaced text and replacement text. Digests and byte ranges stand in their place.

Authored approval text and set-aside record labels can quote source, so the report copies neither. It refers to an approval by the SHA-256 digest of the exact bytes of the authored reason. That digest is a sufficient reference, so an existing set-aside record needs no change. An approval identifier is optional. When the set-aside record assigns one, the report also carries it. An approval identifier has a fixed opaque form that cannot hold source text, and a value in any other form is not copied. The report has no authored free-text field.

Access to a report file is limited to the account that wrote it, where the platform can enforce that limit. Replacing an earlier report does not widen access. Where the platform cannot enforce the limit, the harness claims none.

A digest of a short fragment or a short reason can be recovered by guessing. Whoever stores or shares a report handles it with the same access limits as the source and the set-aside record it was made from.

#### 9.7.8 Comparison

Run `uv run python mutate_report.py compare EARLIER LATER` from `python/`. The command writes the JSON comparison on standard output. Its exit status is 0 for `held`, 10 for `revived`, 11 for `unproven`, 12 for `not_comparable` and 3 for invalid arguments or failed delivery.

Comparison takes an earlier report and a later report. It reads and accepts nothing else. It answers one question: is each change that was `caught` earlier still `caught` later.

Comparison answers `not_comparable` when either report is incomplete or has an unsupported major version. It also answers `not_comparable` when the two reports name different modules.

Otherwise it matches each earlier `caught` entry to at most one later entry. It applies these three rules in order, and each rule sees only the entries the rules before it left unmatched:

1. **Exact.** Every identity value is equal.
2. **Moved unit.** The unit digest, change kind, byte range, replaced digest and replacement digest are equal, the path differs, and exactly one unit in each report has that unit digest.
3. **Moved definition.** The anchor digest, anchor range, change kind, replaced digest and replacement digest are equal, and exactly one definition in each report has that anchor digest.

Uniqueness is judged over all source units of the module, both in scope and left out. Each report therefore records the digest of each of those units and of each named definition in them. A later entry matches at most one earlier entry. No rule matches an unlocated entry, and equal generator evidence digests do not establish that two changes are equivalent. An earlier `caught` change whose later counterpart is unlocated is therefore `unaccounted`. No rule uses line numbers, similarity scores, name matching or nearest offsets. When no rule matches, or more than one pairing is possible, the earlier entry is `unaccounted`. A definition whose bytes changed in any way cannot be matched by rule 3. Comparison does not infer from totals, count differences or a missing entry that an unaccounted change was matched or deleted.

Each earlier `caught` entry receives one result:

| Result | Condition |
|---|---|
| `held` | it matches a later `caught` entry |
| `revived` | it matches a later `survived` entry, approved or not |
| `unknown` | it matches a later located `undecided`, `unspliced` or `not_run` entry |
| `unaccounted` | it matches no later entry |

The comparison as a whole answers `revived` when any entry is `revived`. It answers `unproven` when no entry is `revived` and any entry is `unknown` or `unaccounted`. It answers `held` only when every earlier `caught` entry is `held`. Totals take no part in the answer. An approval never changes an observation or a comparison result.

The comparison result lists every entry that is not `held`. It also records each frozen input and configuration value that differs between the two reports. A difference in the suite, bounds or generator does not by itself make the reports `not_comparable`.

---

## 10. Configuration

```toml
# honest-test.toml

[runner]
parallel = true
timeout_seconds = 30

# Programmer-supplied values for external-lookup predicates
[predicates.customer_id]
valid = ["CUST-00001", "CUST-99999"]
invalid = ["CUST-0", "cust-00001"]
strategy = "supplied_only"

[predicates.order_amount]
strategy = "fibonacci"
limit = 1_000_000_000
negative = false

[coverage]
minimum_vocabulary = 100   # fail if any Set member goes untested
minimum_chain = 80         # warn if fault paths < 80% exercised
minimum_honesty = 100      # fail if any link fails honesty test

[bdd]
features_dir = "features/"
scaffolding_dir = "test_scaffolding/"
auto_generate_scaffolding = true
```

---

## 11. Runner and Output Format

When a command-line run cannot complete, the command exits unsuccessfully and reports the problem and remedy to its diagnostic stream. A completed run exits successfully. A supplied source path must name a directory; a missing path or a file is an unsuccessful invocation.

The runner is honest-test's own boundary. The host starts a run two ways: the pytest plugin at collection time, and the CLI `python -m honest_test.cli [src_dir]`, which the gate invokes over the source tree the way it invokes honest-check. The two readers differ in what they take from a module, and this is the one way honest-test's boundary is wider than honest-check's. One reader reads each source file under `src/` as text, which feeds the checks decidable from source alone: predicate classification, case generation, mutation, and coverage. A second reader **loads** each module under test — it imports the module to obtain its live vocabularies, links, chains, and state machines — which feeds the checks that must call real functions: vocabulary permutations, honesty (purity, mutation, idempotency, boundary isolation, non-determinism), chain contracts, state machines, honest-persist contracts, and component isolation. Loading runs the module's own code, so it is a boundary, not pure analysis, and is declared as one. An orchestrator drives the pure core over both readers' results; a pure function renders the finished result into the report layout below, and two sinks write it out, one printing that rendered report to stdout and one writing the measured coverage record as `coverage.json` (§9.5). The sinks only write: the rendering is the pure function's work, because a door does not transform its input (honest-check-architecture.md HC-R006), while encoding the coverage record to its JSON file form is the write's own format boundary and stays in the sink. Classification, generation, measurement, and rendering are pure and return data; only the two readers and the two sinks touch the world.

### 11.1 How a module presents its surface to the runner

The loading reader has to find a module's links, chains, state machines, schemas, components, providers, and gates before the honesty, state-machine, persist, and component checks (§4–§7) can run against them. A module presents them two ways, and `load_under_test` reads both and returns their union.

**In the module's `.hd`, the single source of truth.** A framework module declares its architecture in an `.hd`, and that declaration is authoritative. The loading reader reads the module's `.hd` next to its code, takes each chain, state machine, schema, component, provider, and gate the `.hd` names, and resolves each name to the live object the imported module exposes under it. The surface is named in the one declaration the whole toolchain already treats as the authority, so it cannot drift from a second copy, and the crossing checker already proves every name resolves. A chain's `.hd` declaration names its links in order, so the chain-contract check (§4.6) reads the pairing straight from the declaration. A link resolves to its honest-type link value, which already carries its own accepted vocabulary and binding, so a link needs no pairing of its own.

**Inline on the value, for a module that has no `.hd`.** The `.hd` is a framework authoring tool, and the framework never imposes it on an adopter. An adopter who builds a component for the canvas, or any value the runner should check, has no `.hd` to name it in. So a value may carry its declaration inline instead, the way an honest-type link already carries its vocabulary and binding: the framework's own constructor for each kind — `chain`, `state_machine`, and the schema, component, provider, and gate builders — stamps a marker on the value it returns, and the loading reader collects every marked value the imported module exposes. The marker rides on the real object the module uses, so the inline declaration cannot drift from it either.

`load_under_test` returns the two sources unioned. Where a thing is both named in the `.hd` and marked inline, the `.hd` wins. A framework module leans on its `.hd`; an adopter component leans on its inline marker; the runner drives the §4–§7 checks over whatever either one presents.

```
honest-test v0.1.0
Scanning src/ for chains...

Found 4 chains, 12 links, 6 vocabularies

format_pipeline (3 links)
  Vocabulary: format_name(5) × currency_code(150) × style_name(4)
  Permutations: 3,000
  Running.............. 3,000/3,000 PASS
  Adversarial: 847 near-miss inputs, 847 rejected
  Honesty: purity ✓  mutation ✓  idempotency ✓
  Chain contracts: all outputs accepted by downstream links
  State machines: N/A

create_user_pipeline (5 links)
  Vocabulary: action(3) × role(4) × boolean(2)
  Permutations: 24
  Running... 24/24 PASS
  Adversarial: 156 near-miss inputs, 156 rejected
  Honesty: purity ✓  mutation ✓  idempotency ✓  boundary: insert_user (expected)
  Chain contracts: all outputs accepted by downstream links
  BDD: features/create_user_pipeline.feature — 3/3 scenarios PASS

order_machine (state machine)
  States: 4, Events: 4, Transitions: 5
  Valid transitions: 5/5 PASS
  Invalid transitions: 11/11 correctly rejected
  Adversarial: 240 near-miss state/event tokens, 240 rejected

Total: 3,024 permutations tested, 0 failures
       1,003 adversarial inputs, 1,003 rejected
       11/12 links verified honest (1 declared boundary)
       3/3 BDD scenarios PASS
```

---

## 12. Conformance

### 12.1 Conformance Levels

| Level | Requirement |
|---|---|
| **Core** | Auto-generated tests for Set enumeration and adversarial neighbors pass the conformance suite |
| **Full** | Core + honesty tests (purity, mutation, idempotency, boundary isolation) + chain contract testing |
| **Complete** | Full + state machine testing + honest-persist contract tests + component isolation tests + BDD runner |

### 12.2 Conformance Suite

The conformance suite is `python/honest-test/conformance/suite.json`, beside the module and run by its gate. Its cases are language-agnostic data, so a second-language implementation proves conformance by running the same file. Each test case provides a vocabulary or chain definition and the expected test generation output or pass/fail result.

Implementations declare their conformance level in their README and package metadata.
