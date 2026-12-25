# honest-format: Architecture Specification

**Version:** 0.1 (Draft) **Date:** July 12, 2026 **Status:** Active **Author:** Adam Zachary Wasserman

---

## 1. Purpose and Scope

honest-format renders a raw value to a display string from a declarative attribute. You attach the value and format name to an HTML element, and the module supplies the formatter. Programmers never call a formatter imperatively, so two call sites never format the same kind of value in conflicting ways.

honest-format succeeds genX's `fmtx` (FormatX) and `smartx` (SmartX), with genX serving as the reference of record. Whenever this spec disagrees with genX on an observable result, we correct the spec to match genX's proven, field-tested behaviour. We make only two exceptions, corresponding to the two defects recorded in Section 9, which our reference module fixes.

### 1.1 What honest-format Owns

- The closed **format vocabulary** — the set of format names (`currency`, `date`, `phone`, …) an element may request, and the names for input conversions (`cents`, `unix`, …) you may declare (Section 5).
- The **pure formatter contract**: `format(type, value, opts) → string`, total over the vocabulary (Section 6).
- The **attribute grammar**: `hf-format`, sibling option attributes, and `hf-raw` as the processed marker and source of truth (Section 4).
- The **auto-detection** behaviour (`hf-format="smart"`): maps a value to a detected type through a confidence-scored pattern table (Section 7).
- The **DOM binding contract**: `scan`, `formatElement`, `unformatElement`, and the re-scan predicate handling swapped-in content (Section 8).
- The **declared vocabulary manifest** used by honest-check to resolve attribute values (Section 5.4, HC-REF004).

### 1.2 What honest-format Does Not Own

- **State authority:** honest-DOM owns `collect`, `apply`, and `observe`; honest-format runs during scanning and holds no state.
- **Observer lifecycle:** honest-format subscribes to honest-DOM's shared observer bridge instead of opening its own `MutationObserver`.
- **Telemetry transport:** On low-confidence auto-detection, honest-format emits an event to honest-observe instead of embedding an HTTP client inside the formatter (Section 7.3).
- **Locale data:** honest-format passes a locale string to the browser's `Intl` API and ships no locale tables.
- **UI structure or styling:** honest-components owns markup structure and CSS styling.

### 1.3 Reference Implementation

We implement the reference module in JavaScript by rebuilding genX's `fmtx.js` and `smartx.js` to pass all five gates (honest-check clean, 100 % line+branch coverage, mutation-adequate, portable value oracle, feature bijection). We treat the genX source at `~/dev/genX/src/fmtx.js` and `~/dev/genX/src/smartx.js` as a read-only behavioural reference and never copy a file unrebuilt. Because discriminant `switch`/`if-elif` chains violate HC-P001, our module replaces genX's `switch` blocks with dict-dispatch tables (Section 6.1).

---

## 2. The bug class this eliminates

When programmers format values imperatively, formatting runs only where someone remembered to call a formatter with matching options. Silent bugs follow: a missed call site leaves a raw value on screen, two disagreeing call sites render `$1,234.5` in one table and `$1,234.50` in another, and a missing post-swap hook leaves `31210137967` unformatted in a swapped-in row. When you declare `hf-format="currency"` directly on the element, you eliminate imperative call sites and remove missed or inconsistent formatting.

Because you declare formats in markup, the gate verifies them before commit. If a programmer mistypes `hf-format="curency"`, no formatter matches and the element would render raw as a dead reference. Before any page runs, the gate resolves every `hf-format` value against the declared vocabulary (Section 5.4, HC-REF004) and rejects unknown names. Declarative attributes remove imperative wiring bugs, and the closed vocabulary lets the gate catch every bad reference.

---

## 3. Design shape

honest-format separates a pure core from a thin DOM boundary:

- **Pure core:** `format(type, value, opts)` and `detect(value)` are pure functions of their inputs. They return deterministic strings for identical inputs and options, touch no DOM, and read no clock except when a format depends on the current instant (Section 6.4).
- **Dispatch tables:** Format names select formatters from a dispatch table, and input-conversion names select converters from a dispatch table, eliminating discriminant `switch` statements.
- **DOM boundary:** The binding layer isolates all impure operations—reading element attributes, writing display text, and subscribing to the observer (Section 8).

---

## 4. The Attribute Grammar

You opt an element into formatting by adding `hf-format`. Its attribute text names the format, sibling `hf-*` attributes supply options, and `hf-raw` holds (and records after first format) the raw source text.

```html
<span hf-format="currency" hf-currency="USD" hf-decimals="2">1299.99</span>
<!-- renders: $1,299.99 -->
```

### 4.1 The canonical notation, and the notations the bootloader also accepts

The canonical form uses sibling attributes: `hf-format` names the type, and you pass each option through its own `hf-<option>` attribute (`hf-decimals`, `hf-currency`, `hf-phone-format`). We adopt genX's mature **type-in-value** `fx-format` grammar (rebranded `fx-` → `hf-`), superseding the type-in-name form (`hf-money`, `hf-percent`) originally sketched in framework spec §116.

honest-format itself consumes one config shape and parses no alternative notations. The **bootloader** (honest-boot §4 step 3, §10) additionally accepts genX's colon notation, CSS-class notation, and JSON options, parsing each into that config using an ordered slot list declared by honest-format. The bootloader accepts Type Magic (unordered tokens) only for slots backed by a declared closed vocabulary. Because HC-REF004 resolves tokens across every accepted notation, the gate verifies templates regardless of which authoring form you choose.

### 4.2 The source value

honest-format reads the source in priority order: `hf-raw`, then `hf-value`, then the element's text content (or an input's `value`). On first format, the binding writes the resolved source into `hf-raw` and replaces the displayed text (or input value) with the formatted string. On subsequent runs, the binding reads `hf-raw` rather than the formatted display, keeping formatting idempotent (Section 8.2).

### 4.3 The option attributes

The binding reads option attributes as strings and coerces them by declared kind (integer for `hf-decimals`, boolean for `hf-binary` and `hf-thousands`, string otherwise). The parser converts kebab-case attribute names into camelCase option keys (`hf-phone-format` → `phoneFormat`). See Section 5.3 for per-type options.

### 4.4 `hf-raw` is the processed marker

The binding treats an element carrying `hf-format` without `hf-raw` as **unprocessed**, and treats it as **processed** once `hf-raw` is present. The binding relies on this DOM-visible predicate—rather than an in-memory "seen" set—to decide whether an element needs formatting (Section 8.3). Because newly swapped-in HTMX nodes lack `hf-raw`, the next scan picks them up automatically.

---

## 5. The Format Vocabulary

The vocabulary is closed. Every name below is a member; every other name is a dead reference (Section 2).

### 5.1 Format types

**Numeric** (formatters require a parseable number and return non-numeric text unchanged):

| Name | Renders |
|---|---|
| `number` | grouped decimal, `hf-decimals` places, `hf-thousands` grouping |
| `currency` | `Intl` currency in `hf-currency` (default USD), `hf-decimals` places |
| `percent` | value × 100 (unless input already a percentage), `hf-decimals` places (default 0), `%` suffix |
| `scientific` | exponential notation, `hf-decimals` places (default 2) |
| `accounting` | currency; negatives parenthesised `($1,234.00)` |
| `abbreviated` | magnitude-bucketed `K`/`M`/`B`/`T`, `hf-decimals` (default 1), `hf-prefix`/`hf-suffix`, `hf-threshold` |
| `compact` | `Intl` compact notation, long form under `hf-long`; falls back to `abbreviated` where unsupported |
| `millions` / `billions` / `trillions` | value scaled to that unit, unit letter suffix |
| `filesize` | `B`/`KB`/`MB`/… (decimal) or `B`/`KiB`/`MiB`/… under `hf-binary` |
| `duration` | seconds → `hf-duration-format` (`short`/`human`/`medium`/`long`/`compact`/`clock`) |
| `fraction` | nearest fraction, `hf-denominator` or best power-of-two denominator |

**Temporal** (formatters require a parseable date and return non-date text unchanged):

| Name | Renders |
|---|---|
| `date` | `hf-date-format` (`short`/`medium`/`long`/`full`/`iso`/`custom` with `hf-pattern`) |
| `time` | `hf-time-format` (`short`/`medium`/`long` and their `-24` variants); accepts a bare `HH:MM[:SS]` string |
| `datetime` | locale date-and-time |
| `relative` | "just now", "3 hours ago", "in 2 days" against the current instant |

**Text** (formatters operate on strings):

| Name | Renders |
|---|---|
| `uppercase` / `lowercase` / `capitalize` | case transforms |
| `trim` | surrounding whitespace removed |
| `truncate` | clipped to `hf-length` (default 50) with `hf-suffix` (default `…`) |

**Structured** (formatters operate on strings with masking enabled by default):

| Name | Renders |
|---|---|
| `phone` | `hf-phone-format` (`us`/`us-dash`/`us-dot`/`intl`); US 10-digit and `+1` 11-digit recognised, international normalised |
| `ssn` | masked `***-**-1234` by default; full form under `hf-mask="false"` |
| `creditcard` | masked `****-****-****-1234` by default; grouped full form under `hf-mask="false"` |

**Delegating**:

| Name | Renders |
|---|---|
| `smart` | type auto-detected from the value, then formatted (Section 7) |

Numeric formatters preserve the reference's leading numeric-prefix parsing and require a finite number. When numeric or date parsing fails, the converter preserves the original input so non-numeric text never scales to zero or the Unix epoch. Bare time strings require in-range clock fields and accept a one-digit hour.

Whenever an input fails its family's parse guard (for example, non-numeric text passed to a numeric formatter or an unparseable date passed to a temporal formatter), the formatter returns the input **as its own string form**—never `NaN`, `Invalid Date`, `null`, or a thrown exception. Every conformant implementation enforces this normative total-fallback contract.

### 5.2 Input-conversion names (`hf-type`)

`hf-type` converts the source before formatting—cents to dollars, a Unix timestamp to a date, kilobytes to bytes—using its own closed vocabulary:

| Group | Names | Converts |
|---|---|---|
| Currency | `cents`, `pennies` | integer minor units → major (÷100) |
| Percentage | `decimal`, `fraction`, `percentage`, `percent` | pass through (the `percent` formatter reads the scale) |
| Date | `date`, `iso`, `iso8601` | string → Date |
| | `unix`, `timestamp`, `epoch` | seconds → Date (×1000) |
| | `milliseconds`, `ms` | millis → Date |
| Duration | `seconds`/`sec`, `minutes`/`min`, `hours`/`hr` | → seconds |
| Filesize | `bytes`/`b`, `kilobytes`/`kb`, `megabytes`/`mb`, `gigabytes`/`gb` | → bytes |
| Number | `number`/`float`/`double`, `integer`/`int` | parse (int floors) |
| Text | `string`/`text`/`str` | identity string |
| Boolean | `boolean`/`bool` | truthy-word recognition (`true`/`1`/`yes`/`on`) |
| Structured | `object`/`obj`/`json`, `array`/`arr` | JSON parse (invalid → original value, event emitted) |
| Empty | `null`, `undefined` | the null / undefined value |
| Identity | `auto` (or absent) | no conversion |

When an element specifies an unknown `hf-type`, `convert()` leaves the value unconverted and emits a diagnostic event (Section 7.3), preserving the same total-fallback discipline.

### 5.3 Options per type

Each formatter reads only the options it declares and ignores options belonging to other types. The reference `README` enumerates every per-type option (attribute name, key, coercion, default, owning types), and the build generates the vocabulary manifest (5.4) from that source. Every type accepts `hf-locale` (default `en-US`) and `hf-decimals` (default 2, overridden per type as noted in 5.1).

### 5.4 The declared vocabulary manifest

honest-format **declares** its vocabulary as data: the set of format types, the set of input types, and each type's allowed option attributes and enumerated option values (such as `hf-phone-format` and `hf-date-format`). `hf-currency` also forms a closed vocabulary backed by the platform's ICU ISO-4217 list (`Intl.supportedValuesOf("currency")`), allowing HC-REF004 to catch typos such as `hf-currency="US"` and backing honest-boot's currency recognizer (honest-boot §10). The build emits this manifest as a data artifact rather than scraping source code at check time. During verification, the gate reads the manifest and validates every authored `hf-*` attribute (HC-REF004): any unknown `hf-format`, unknown `hf-type`, or unlisted enumerated option (`hf-phone-format="uk"`) fails the gate. The manifest serves as the normative contract, and the validator never inspects internal dispatch keys directly.

---

## 6. The Formatter Contract

### 6.1 Dispatch

`format(type, value, opts)` selects a formatter from a table keyed by format name, and `convert(value, inputType)` selects a converter from a table keyed by input-type name. Both tables remain total in use because an absent key resolves to the fallback formatter (returning the string form) or identity converter while emitting a diagnostic event. You add a new format type by adding a table entry rather than a discriminant branch.

### 6.2 Purity

Every formatter is a pure function `(value, opts) → string`. No formatter reads the DOM, mutates its arguments, or performs I/O. The module applies pure numeric and temporal parse guards before dispatch.

### 6.3 Totality

`format()` returns a string for every input. When parsing fails, `format()` returns the string form of the converted value; when given an unknown type, it returns the string form and emits a diagnostic. When a caller passes a malformed currency code or invalid decimal precision to a format consuming that option, `format()` likewise falls back to the string form. Formatters accept integer precision from 0 through 100 and treat an explicit zero as distinct from an omitted option. No code path returns `null`, returns `undefined`, or throws.

### 6.4 The one clock read

`relative` and any "now"-relative defaults depend on the current instant. The DOM boundary injects that instant from the browser clock into the pure core as an explicit parameter (`value`, `options`, `now`). Because the pure core never reads a global clock directly, the test suite verifies `relative` against the value oracle without stubbing globals.

---

## 7. Auto-detection (`hf-format="smart"`)

### 7.1 Detection

`detect(value) → { type, confidence }` matches the value against a table of typed patterns (`currency`, `percentage`, `phone`, `date`, `email`, `url`, `number`), each pairing a regular expression with a confidence score from 0 to 100. `detect()` picks the highest-confidence match above the threshold and behaves purely: identical inputs always produce identical results. You extend auto-detection by adding entries to the pattern table.

### 7.2 Delegation

Both `format("smart", value, options)` and declarative binding share the same delegation logic. `detect()` separates recognized currency markers and grouping separators from the amount before calling the currency formatter. The number delegate strips grouping before rendering and uses zero minimum and two maximum fraction digits when no precision is supplied, while the date delegate defaults to the medium style. Currency, number, date, and phone entries delegate to their existing formatters; percentages, email addresses, URLs, and plain text preserve their source text, matching SmartX.

### 7.3 Low-confidence diagnostic events

When the best match falls below the confidence threshold, honest-format **emits a diagnostic event** (recording the detected type, confidence score, and element location) to honest-observe. Rather than embedding an HTTP client, request queue, or rate limiter as genX's `smartx` did, honest-format sends telemetry through honest-observe so the detection core stays pure.

---

## 8. The DOM Binding Contract

### 8.1 Surfaces

The binding layer exposes the only three functions touching the DOM: `scan(root)` formats every unprocessed element under `root`, `formatElement(el)` formats a single element, and `unformatElement(el)` restores an element to its `hf-raw` source.

### 8.2 Idempotency

`formatElement()` reads the source per Section 4.2, computes the formatted string, and updates the display only when it differs from the current text, preventing re-format loops. `hf-raw` preserves the source across re-formats, and `unformatElement()` restores it.

### 8.3 The re-scan predicate (normative)

`scan(root)` formats exactly the unprocessed elements under `root` (those carrying `hf-format` without `hf-raw`, per Section 4.4). `scan()` MUST NOT consult any in-memory "already seen" set to decide whether to format an element. Consequently, content inserted after initial load (such as an HTMX swap or manual `insertAdjacentHTML`) formats on the next scan because newly inserted nodes lack `hf-raw`. Any in-memory marker surviving node replacement reproduces the defect in Section 9.2 and is prohibited.

### 8.4 Observation

The binding subscribes to honest-DOM's shared observer bridge for added nodes and `hf-*` attribute mutations, re-formatting each affected element without creating its own `MutationObserver`. On subscription, the binding runs one initial `scan(document)`.

---

## 9. Known-defect regressions

We recorded two defects against the genX reference. Our reference module fixes both, and every bug fix ships with its named regression test below.

### 9.1 `abbreviated` must honour explicit `hf-decimals`

`abbreviated` MUST format to the caller's `hf-decimals` when set (distinguishing an explicit `0` from an omitted option) and default to 1 only when omitted, matching `millions`, `billions`, and `trillions`. The regression test asserts `format('abbreviated', 915166064277, {decimals: 2, prefix: '$'}) === '$915.17B'`, `{decimals: 0}` renders `'$915B'`, and an omitted option renders `'$915.2B'` (fixed in genX and encoded here so the rebuild cannot regress).

### 9.2 `scan` must process content added after initial load

Per Section 8.3, `scan()` MUST re-process unprocessed nodes regardless of when they entered the DOM. In the regression test, after an initial `scan()` completes, the harness inserts `<span hf-format="abbreviated" hf-prefix="$" hf-decimals="2">31210137967</span>` and calls `scan()` again; the binding MUST render `$31.21B` and set `hf-raw`, while leaving a second element outside the scanned subtree unprocessed to verify subtree scoping.

---

## 10. Conformance

### 10.1 Conformance Levels

- **Level 1 — Formatter core:** `format()` and `convert()` are total over the declared vocabulary, pure, dispatch-table based, and match the reference-of-record outputs across the value oracle, while `detect()` is pure and threshold-correct.
- **Level 2 — Declared manifest:** The build emits the complete vocabulary manifest (5.4) as data so every format name, input-type name, and enumerated option accepted by the formatters appears in it (and nothing else), and HC-REF004 resolves against it.
- **Level 3 — DOM binding:** `scan()`, `formatElement()`, and `unformatElement()` honour the processed-marker predicate (8.3), remain idempotent (8.2), subscribe to the honest-DOM bridge (8.4), and pass both Section 9 regressions.

### 10.2 Conformance Suite

The cross-language test suite lives in the reference module and is registered in `specs/honest-conformance-suite.md`. It tests every format type against representative and boundary inputs (including each family's parse-failure fallback), every input-type conversion, all enumerated option sets, both Section 9 regressions, and manifest completeness (confirming every accepted name is declared and every declared name is accepted).
