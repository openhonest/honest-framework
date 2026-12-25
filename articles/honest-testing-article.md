# The Testing Harness That Writes Itself

## Why bounded vocabularies make exhaustive live verification practical—and why the "compile time vs. runtime" debate misses a third option

For thirty years, programmers have treated one idea as settled wisdom:

*It is better to catch an error at compile time than at runtime.*

Teams cite that rule to justify TypeScript, tolerate Java's verbosity, and close almost every conference talk criticizing dynamic languages—usually with a slide showing a production `TypeError` followed by "a compiler would have caught this."

Everyone wants to catch bugs before shipping to production. The flaw sits in an unexamined assumption buried inside that slogan.

---

## The hidden assumption

When programmers debate "compile time vs. runtime," they usually assume only two options exist:

1. A compiler checks your code symbolically before it runs.
2. You ship the code and discover type errors when production crashes.

People often treat "checked before deployment" and "checked by a compiler" as synonyms, even though a compiler is only one way to verify code before it runs.

Compilers became the default tool because class-based object-oriented languages left no other choice. Once a language includes inheritance hierarchies, unconstrained generics, interface implementations, wildcards, and method overloading, the space of possible type states grows unbounded. You need a compiler's symbolic constraint solver because you could never enumerate every valid input and run it.

When you bound your data domains instead, you can verify your code in a much simpler way.

---

## Bounded vocabularies change the math

The Honest Framework's type layer, `honest-type`, does not use classes. Instead, you declare types as **vocabularies**: tables of finite sets for closed domains and pure predicate functions for open patterns.

```python
format_vocab = vocabulary({
    "format_name":   {"currency", "number", "percent", "date", "phone"},
    "currency_code": {"USD", "EUR", "GBP", "JPY", "CAD"},
    "style_name":    {"short", "medium", "long", "full"},
})
```

In this snippet, `format_name` has 5 members, `currency_code` has 5 members (150 in production), and `style_name` has 4 members. Together, they define exactly `5 * 5 * 4 = 100` valid combinations.

You do not need type inference or a constraint solver to test 100 combinations; three nested loops run all of them in a few milliseconds. Even at production scale (`5 * 150 * 4 = 3,000`), the runner executes every single valid combination against your real code in a fraction of a second. Unlike random fuzzing or sampled property-based testing, `honest-test` executes **every valid input combination** on closed domains on every run.

---

## The vocabulary acts as the test specification

OpenAPI (originally Swagger) changed API tooling by letting teams derive documentation, client SDKs, mock servers, and request checks from one schema. `honest-test` applies that same idea to application pipelines.

In an Honest Framework app, you already declare three tables to wire your code together:

- For **vocabularies**, you list the finite sets and predicate functions classifying incoming tokens.
- For **bindings**, you map each classified type to a named key (slot) in the input dictionary passed down a pipeline.
- For **chains**, you compose pure functions (`@link` steps) into one-way pipelines.

From those existing declarations, `honest-test` generates and runs five kinds of live checks automatically:

- For **exhaustive valid inputs**, the runner feeds every combination of every bounded vocabulary through every pipeline accepting it.
- For **adversarial invalid inputs**, the runner generates near-misses, off-by-one strings, type confusions, empty strings, and malformed tokens, and confirms your code rejects all of them.
- For **purity checks**, the runner calls each pure function twice with identical inputs to confirm deterministic output, while its monitor watches for global reads, in-place mutations, file I/O, or network calls.
- For **chain contracts**, the runner passes every valid output from step *N* directly into step *N+1* to confirm nothing crashes, silently drops a key, or mutates shared state.
- For **idempotency checks**, the runner executes each pure chain twice with the same input dictionary and verifies identical outputs, catching hidden state source-only checks miss.

Because the runner derives every test directly from your vocabularies and pipelines, the test suite stays in sync with your code automatically.

---

## Three checkpoints driven by one set of tables

The Honest Framework pairs pre-commit structural contract checks with live exhaustive tests and live runtime checks, all driven by one set of tables.

### Checkpoint 1: Pre-commit structural contracts (`honest-check`)

Before you commit, `honest-check` parses your source AST, collects your vocabulary and chain declarations, and checks set intersections between adjacent steps. If step A can output `{currency_code, integer}` while step B only accepts `{currency_code, style_name}`, the intersection `{currency_code}` leaves `integer` unhandled, and `honest-check` rejects the commit in milliseconds.

### Checkpoint 2: Exhaustive live test execution (`honest-test`)

Next, `honest-test` executes every bounded combination against your live functions, verifying purity, idempotency, chain handoffs, and adversarial rejections:

```
format_pipeline (3 links)
  Vocabulary: format_name(5) × currency_code(150) × style_name(4)
  Permutations: 3,000
  Running.............. 3,000/3,000 PASS
  Purity: 3/3 links verified pure
  Idempotency: PASS
  Rejections: 847 adversarial inputs, 847 rejected
```

On closed domains, the runner executes every valid combination rather than sampling a subset.

### Checkpoint 3: Production boundaries (`honest-type`)

At runtime, `honest-type` uses the exact same vocabulary sets, predicate functions, and binding tables to classify or reject every incoming value across HTTP parameters, DOM attributes, and pipeline inputs.

All three checkpoints share one source of truth, so you get zero drift between what `honest-check` expects, what `honest-test` executes, and what `honest-type` enforces in production. A traditional compiler only checks your code symbolically at Checkpoint 1, and only as accurately as you annotate your types. The Honest Framework enforces all three layers from the same definitions, and as the sample output below shows, `honest-test` runs 4,678 generated test cases in 18ms.

---

## Why reason symbolically when you can count?

Compilers have to reason symbolically because mainstream class-based type systems are open-ended. Java combines unconstrained generics (`List<T>`), wildcards (`List<? extends Foo>`), inheritance hierarchies, reflection, and runtime casts. TypeScript adds conditional types, mapped types, template literal types, and discriminated unions. Together, those features create an effectively infinite space of type states.

Because you cannot enumerate an infinite space, a compiler has to solve constraints symbolically—a job so complex that TypeScript's type checker is one of the most intricate programs in the JavaScript ecosystem and still has soundness gaps.

Bounded vocabularies invert the math. When you define a set with 150 members, it has exactly 150 members, and a pipeline taking three set-typed inputs has exactly `N * M * K` combinations. Instead of reasoning symbolically about what might happen, `honest-test` feeds every combination into your real functions and observes what actually happens. You only lose exhaustive execution when class hierarchies make your input space unbounded; once you declare Honest Code vocabularies, the space becomes finite again.

---

## How open domains and predicates are handled

Some inputs cannot fit into a finite set and need an open-ended predicate recognizer:

```python
"integer": predicate(lambda s: s.isdigit())
```

Because the set of all digit strings is infinite, `honest-test` cannot enumerate every integer. Instead, the harness probes predicates systematically along their boundaries.

For integer predicates, `honest-test` generates a deterministic Fibonacci sequence starting at `0` up to either the framework default or a ceiling you configure. Fibonacci spacing covers small numbers densely while growing quickly enough to hit larger magnitudes where overflow, truncation, and formatting bugs tend to live. For floating-point predicates, the harness derives deterministic decimal values from the same sequence (`0`, `0.1`, `0.2`, `0.3`, `0.5`, `0.8`, `1.3`, and so on). Because the runner uses a deterministic series instead of random numbers, you get reproducible results on every run.

Alongside valid boundary values, the harness generates adversarial inputs: near-misses (`"12.5"`, `"12a"`, `"-1"`, `" 3"`), empty strings, type confusions (such as `"USD"`, which belongs to another recognizer and must fail here), and very long strings exposing length or buffer assumptions. If a near-miss accidentally passes a recognizer, the harness flags a bug before you commit.

`honest-test` reports predicate recognizers explicitly as boundary-tested rather than exhaustively proved. Whenever a domain is truly finite—say, integers from `0` to `10`—you should declare that bound as a set or a deterministic bounded generator so `honest-test` can execute every value and upgrade your guarantee from boundary coverage to exhaustive proof.

---

## Symbolic confidence vs. exhaustive execution

Programmers adopted static compilers because they wanted to catch bugs before production, not because they loved compilers for their own sake. They simply assumed only a compiler could check types ahead of time.

Bounded vocabularies break that assumption. `honest-check` catches structural contract mismatches before commit, `honest-test` executes every bounded path live while verifying purity and idempotency, and `honest-type` enforces the exact same rules in production.

While a compiler reasons symbolically over an unbounded type space to give you confidence, `honest-test` executes every case in a finite space directly against your live code.

---

## What a test run looks like

```
uv run python honest_test.py src/ --report

honest-test v0.1.0
Scanning src/ for chains...
Found 4 chains, 14 links, 8 vocabularies
Total bounded permutations: 4,248
Predicate recognizers: 3 (boundary-tested)

format_pipeline ............................. 3,000/3,000  PASS
create_user_pipeline ........................    24/24     PASS
search_pipeline .............................   720/720    PASS
admin_pipeline ..............................   504/504    PASS

Purity verification:
  12/14 links verified pure
  2 boundary functions (I/O detected, expected):
    → insert_user (database write)
    → send_notification (HTTP call)

Chain contracts:
  All outputs of link N accepted by link N+1 .... PASS

Rejection boundary:
  412 adversarial inputs generated
  412 correctly rejected ...................... PASS

Idempotency:
  All chains produce identical results on
  repeated invocation ........................... PASS

Mutation detection:
  No input manifests modified by any link ....... PASS

Coverage: 4,248 bounded + 18 boundary + 412 adversarial = 4,678 test cases
Time: 18ms
```

The harness generated all 4,678 test cases in this run directly from the vocabulary and pipeline declarations and ran them in 18ms on a three-year-old Mac Mini. The runner verified every bounded valid input, rejected every adversarial input, and confirmed each function was either pure or a declared I/O boundary—without a programmer writing a single test file by hand.

---

## Defining the domain defines the test suite

Once you declare your vocabularies as finite sets and explicit predicates, `honest-check` verifies pipeline compatibility before commit, `honest-test` executes every bounded combination live against your code, and `honest-type` enforces the same tables in production. When you keep your type space bounded, you catch contract and behavioral bugs the moment you declare your domains, without maintaining a hand-written test suite to mirror them.

---

*The companion article, "The Type System That Nobody Designed," describes how removing stateful classes revealed this vocabulary-based type system. These ideas are developed at length in [Honest Code](https://honestcode.software).*
