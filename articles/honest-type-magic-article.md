# The Type System That Nobody Designed

## How removing stateful classes showed that pure validation tables already act as a type system

I did not start out trying to build a type system; I started out trying to keep my code honest.

Honest Code asks you to make every function's inputs, outputs, side effects, and state changes explicit. A reader should never have to hunt through a class to discover that one method silently mutates three fields on `self` and triggers an observer chain somewhere else in the codebase.

When you hold code to that standard, classes quickly get in the way. A class bundles mutable state behind `self` and lets any method read or change it in any order, so you cannot understand one method without reading the entire class. I stopped reaching for classes because every time I tried to write transparent code inside one, the class worked against me. When I switched to pure functions, plain dictionaries with named keys, one-way pipelines, and I/O isolated at the boundaries, my code became simpler to read, test, and reason about.

To my surprise, those exact structural choices also produced a working type system on their own.

---

## The problem that surfaced it

The Honest Framework ships a browser library attaching behavior to HTML tags through attributes. When you write `hf-format="currency"` and `hf-currency="USD"` on a `<span>`, the library formats the text inside it as US dollars without custom JavaScript. When each parameter has its own attribute name (`hf-format`, `hf-currency`, `hf-decimals`), the parser knows immediately which slot each value fills.

In real markup, however, a single compact attribute is often much cleaner:

```html
<span hf="currency USD 2">1299.99</span>
```

Here you have three space-separated tokens in one string, with no attribute names telling the parser which token fills which slot. In a compiled language with nominal types, the compiler can inspect the types of `"currency"`, `"USD"`, and `"2"` and bind them automatically—Java's Manifold project does this with adjacent expressions. In a browser attribute, however, you only receive a plain string.

Programmers usually reach for one of two ways to parse that string, and both have serious downsides:

- **Positional parsing:** You assume token 1 is always the format, token 2 is the currency, and token 3 is the decimal count. The parser breaks as soon as you omit an optional parameter or add a new one, and readers have to memorize argument order instead of reading self-identifying values.
- **Heuristic detection:** You run each token through regexes and guess with confidence scores, treating `"100"` as probably a number and maybe a year. Guessing introduces ambiguity, non-determinism, and fallback branches whenever scores are close.

Both approaches break the core rule of Honest Code: values should carry their own unambiguous meaning instead of relying on position or guesswork.

---

## Seeing validation tables as types

While working through that parsing snag, I realized my formatting library already contained everything I needed. I had already written finite sets of known values:

```javascript
const FORMAT_NAMES   = new Set(['currency', 'number', 'percent', 'date', 'phone'])
const CURRENCY_CODES = new Set(['USD', 'EUR', 'GBP', 'JPY', 'CAD'])
const STYLE_NAMES    = new Set(['short', 'medium', 'long', 'full'])
```

I had also written predicate functions for open-ended patterns:

```javascript
const isInteger = (s) => /^\d+$/.test(s)
const isBoolean = (s) => s === 'true' || s === 'false'
```

I had treated those sets and predicates as routine validation helpers, yet each one already behaves as a type declaration. `FORMAT_NAMES` states that a token has type `format_name` if and only if it belongs to that set. You express the exact same membership rule as `class FormatName` in Java, using a direct set lookup instead of class instantiation.

Any type system performs three jobs, and pure boolean recognizers handle all three:

- For **classification**, `CURRENCY_CODES.has("USD")` returns `true`, so the recognizer assigns `"USD"` to the `currency_code` category.
- For **legal bindings**, a binding table maps `currency_code` to the `currency` slot, telling the pipeline where to place the token in the input dictionary.
- For **deterministic rejection**, `CURRENCY_CODES.has("banana")` returns `false`. The recognizer never assigns a confidence score or falls back silently; it rejects unrecognized values cleanly every time.

I did not need a compiler, inline annotations, Pydantic, Zod, or TypeScript to resolve those tokens. The validation sets and predicates I had already written were already acting as a type system.

---

## Turning the pattern into a two-layer design

Once I saw how those pieces fit together, I split the design into two small layers.

### Layer 1: Vocabulary

Every pure function from `String -> Boolean` acts as a type recognizer, and you group them into a vocabulary. You use finite sets for closed domains and predicate functions for open ones:

```python
format_vocab = vocabulary({
    "format_name":   {"currency", "number", "percent", "date"},
    "currency_code": {"USD", "EUR", "GBP", "JPY", "CAD"},
    "style_name":    {"short", "medium", "long", "full"},
    "integer":       predicate(lambda s: s.isdigit()),
})
```

### Layer 2: Binding

You map classified type names to named keys (slots) in the **manifest**—the plain dictionary your downstream function receives—using a flat binding table:

```python
format_binding = binding({
    "format_name":   "format",
    "currency_code": "currency",
    "style_name":    "style",
    "integer":       "precision",
})
```

When you call `classify(["currency", "USD", "2"], format_vocab, format_binding)`, it returns:

```python
{"format": "currency", "currency": "USD", "precision": "2"}
```

Because the classifier inspects each token's value instead of its index, `["USD", "2", "currency"]` produces the exact same dictionary.

### Composed types for context-sensitive slots

Sometimes a token's meaning depends on what else arrived in the same input. For instance, you want an integer paired with `"currency"` to mean decimal places, while an integer paired with `"date"` might mean a year. If you build a separate pair-keyed side table for those cases, you add another moving part and risk breaking order independence. Instead, you express context directly inside the vocabulary with composed types.

A composed type matches when every required base type appears in the input and captures the value of one of them:

```python
format_vocab = vocabulary(
    base_types={
        "format_name":   {"currency", "number", "percent"},
        "currency_code": {"USD", "EUR", "GBP"},
        "integer":       predicate(lambda s: s.isdigit()),
    },
    composed_types=[
        composed("currency_precision",
            requires={"format_name": "currency"},
            captures="integer",
        ),
    ],
)

format_binding = binding({
    "format_name":        "format",
    "currency_code":      "currency",
    "integer":            "precision",      # default: integer → precision
    "currency_precision": "decimals",       # override: when currency, integer → decimals
})
```

Now `classify(["currency", "USD", "2"], format_vocab, format_binding)` returns:

```python
{"format": "currency", "currency": "USD", "decimals": "2"}
```

Notice `"precision"` does not appear in the output: because `currency_precision` captured the integer token, the classifier suppressed the base `"integer"` binding. If you pass `["number", "USD", "2"]` instead, `currency_precision` does not match, so the integer binds to `"precision": "2"` as usual.

To guarantee order independence, `classify` runs two passes. Pass one classifies every token against the base types, and pass two evaluates composed types against the complete token set before writing the final bindings. A token never changes meaning just because it appeared earlier or later in the string.

### Optional slots with `maybe`

When an input slot is optional, you wrap its target name in `maybe(...)` so the classifier still writes the key into the manifest with value `Nothing` whenever no matching token arrives. You can predict the exact manifest keys from the binding table alone:

```python
binding({
    "format_name":   "format",
    "currency_code": maybe("currency"),   # present as null if no currency token
    "integer":       maybe("precision"),  # present as null if no integer token
})
```

The snippets above use Python, and we are building matching idiomatic implementations for other dynamic languages. Statically typed languages already ship their own type systems, whereas dynamic languages share the exact same vocabulary, binding, and two-pass algorithm with APIs tailored to each language.

Vocabularies, composed types, `maybe` bindings, and two-pass classification do have a real learning curve, even for experienced programmers. To keep that overhead low, we are building a VS Code plugin that displays inline token classifications, visualizes pipelines, flags overlapping recognizers, and runs `honest-test` directly inside the editor.

Anywhere raw strings enter your app and validated, named fields must come out, these two layers work identically: the recognizer assigns each token a category, and the binder routes it into the manifest dictionary your downstream function receives. Either a token matches a declared recognizer or the boundary rejects it explicitly—with no confidence scores and no silent fallbacks.

---

## Why bounded sets beat open type algebras for verification

Because a set has a known, finite size, you get a closed input space when you combine sets. With 150 `CURRENCY_CODES`, 4 `STYLE_NAMES`, and 5 `FORMAT_NAMES`, a three-token binding produces exactly `5 * 150 * 4 = 3,000` valid combinations. `honest-check` can verify that finite space structurally before commit, and `honest-test` can execute every combination live in milliseconds.

Class-based type systems move in the opposite direction. In Java, unconstrained generics (`List<T>`) and wildcards (`List<?>`, `List<? extends Foo>`) leave the space of possible type states unbounded, forcing the compiler to rely on complex symbolic reasoning.

With bounded vocabularies, you close the combination space the moment you write the tables. Before commit, `honest-check` walks every pipeline, collects the vocabulary tables at each step, and checks via set intersection that step *N+1* accepts every output step *N* can produce. In tests, `honest-test` executes every bounded combination live against your real code. At runtime, `honest-type` validates incoming tokens with the exact same tables.

Compare that with mainstream tools:

- **TypeScript** checks types during compilation, then erases them before your code runs, leaving a gap between build time and production.
- **Pydantic** validates fields when you construct objects at runtime, without a shared pre-commit contract check or exhaustive pipeline generator reading the same tables.

When you drive pre-commit contract checks, exhaustive live tests, and runtime boundary validation from the same lookup tables, you close that gap completely.

---

## Cheap validation lets every boundary be typed

If you only think of pure lookup tables as a type system, you miss a huge practical payoff: speed.

A set lookup runs in O(1) time, and a predicate is a single function call. Because the classifier costs almost nothing, you never have to trade safety for throughput by checking inputs only at the outer HTTP edge and trusting internal calls blindly. Contrast that with Pydantic's object instantiation, coercion, and error accumulation, or JSON Schema's recursive tree traversal.

Instead of scattering manual guards through individual functions, Honest Code builds classification and binding straight into the pipeline between steps:

```
raw tokens → classify → bind → dispatch → next function → classify → bind → ...
```

You declare a vocabulary for each pipeline link, and the pipeline runs classification and binding before invoking your code. A downstream function never sees an unclassified token because the pipeline physically stops invalid values before dispatch. Unlike advisory type annotations disappearing at runtime or manual checks someone can forget to call, the pipeline enforces the contract at every handoff.

---

## Hidden state is what makes dynamic code hard to verify

Looking back, when I insisted on explicit inputs, explicit outputs, and pure functions, I pushed classes out of my codebase and uncovered a type system with six useful traits:

- Runs the exact same vocabulary and binding tables for pre-commit checks, live exhaustive tests, and runtime validation
- Produces finite, exhaustively testable input spaces on closed domains
- Evaluates in O(1) set lookups with negligible runtime cost
- Requires no compiler, build step, or annotation syntax
- Works naturally across dynamic languages
- Composes cleanly by merging dictionaries

The usual industry line claims dynamic languages are unsafe because they lack static compilation, so teams must adopt a compiled type system to catch mistakes early. My experience with Honest Code points to a different culprit: hidden state, implicit mutation, and unbounded class hierarchies are what defeat early verification, not dynamic execution itself. When you write pure functions, pass plain dicts through one-way pipelines, and declare bounded sets, `honest-check` and `honest-test` catch contract errors in milliseconds.

---

## Where `honest-type` goes next

The Honest Framework packages this model as `honest-type`, shipping for Python and JavaScript first, with Ruby and PHP to follow. Across every supported language, you put the same recognizer and binding tables at every boundary in the stack—HTML attributes in the browser, HTTP parameters in middleware, inputs to a pipeline, and results from database queries.

When you check membership in a set, you ask the simplest possible question about types: does this token belong to this category? Classes, annotations, inheritance hierarchies, and generic constraints grew into elaborate machinery because teams tried to answer that question while tangling state and dispatch inside objects. Once you strip away stateful classes and keep domains explicit, simple sets and pure predicates give you the type safety you wanted from the start.

---

*These ideas are developed at length in [Honest Code](https://honestcode.software).*
