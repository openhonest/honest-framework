# honest-features: Architecture Specification

**Version:** 0.1 (Draft) **Date:** March 2026 **Status:** Active **Author:** Adam Zachary Wasserman

---

## 1. Purpose and Scope

honest-features is the feature flag subsystem of the Honest Framework. It provides runtime-togglable feature flags with no rebuild, no redeploy, and no environment variable mutation.

The core principle: a feature flag is a named state that routes execution to a handler. The flag vocabulary is static code. The flag state is ephemeral runtime data. The two concerns are fully separated.

### 1.1 What honest-features Solves

Conventional feature flags use environment variables. Changing a flag requires a process restart or a redeploy. Testing flag combinations requires environment manipulation that bleeds between test cases. The flag set is implicit — you must read the environment to know what exists.

honest-features eliminates all of these problems:

- Flags are declared in code as a vocabulary. The full set is always visible.
- State is ephemeral in-memory data, initialized from the declared initial values at startup.
- State changes happen via a single HMAC-protected API endpoint. No restart. No redeploy.
- Tests build a state value and pass it in. No environment manipulation, no shared mutable state between cases.

### 1.2 What honest-features Does Not Cover

- Persistent flag state across process restarts — state resets to the declared initial values on restart by design. Persistence belongs in honest-persist if required.
- User-level or tenant-level flag targeting — honest-features is process-level. Targeting logic belongs in application code above the flag layer.
- Audit logging of flag changes — emit to honest-observe; honest-features does not own observability.
- Authentication of the HMAC shared secret — key distribution is out of scope. The secret is loaded from configuration at startup.

### 1.3 Relationship to Other Specs

- **honest-type:** The flag vocabulary is a honest-type vocabulary. Flag names and states are Sets. honest-check can verify that every call site references a declared flag name and a declared state.
- **honest-check:** Provides rule HF001 (see §7): every `feature_state()` call site must reference a flag name declared in `FEATURES`.
- **honest-test:** Tests build a state value with `initial_state` and override the flags under test. Each case gets a fresh value, so there is nothing to reset between cases.
- **honest-observe:** honest-features builds event payloads as values. The application request boundary or orchestrator calls honest-observe to emit them. honest-observe owns the log.

---

## 2. The Flag Vocabulary

Flags are declared as a plain dict. The vocabulary is the complete, enumerable set of flags the application recognizes. It is declared once, in one place, at module scope.

| Flag | States | Initial value |
| --- | --- | --- |
| `new_checkout` | on, off | off |
| `dark_mode` | on, off | off |
| `pricing` | a, b, control | control |

### 2.1 Vocabulary Rules

Each entry in `FEATURES` must declare:

| Key | Type | Description |
|---|---|---|
| `states` | `set[str]` | The complete set of valid states for this flag. Must contain at least two members. |
| `initial_value` | `str` | The state the flag holds at process startup. Must be a member of `states`. It is the startup value, not a runtime fallback — nothing ever silently returns it, and it is read exactly once, by `initial_state`. |

No other keys are permitted at the vocabulary level. Metadata (owner, description, created date) belongs in a separate registry outside the runtime vocabulary.

`validate_vocabulary(features)` returns `ok(features)` when all entries are valid. Otherwise it returns one `invalid_vocabulary` client fault in the Result's error arm. The fault detail lists each offending flag name once, in vocabulary iteration order, even if one flag breaks more than one rule.

### 2.2 Vocabulary as honest-type Integration

The `states` set of each flag is a Set recognizer in the honest-type sense: finite, listable, testable in full. `feature_state()` returns a value that is guaranteed to be a member of the declared states set. Downstream handler tables are guaranteed to have a handler for every possible flag state.

---

## 3. Flag State as a Value

Flag state is ephemeral, and it is a **value**, not module state — the single mutator is the toggle endpoint (the "dynamic config" kind in honest-state's taxonomy). `initial_state` builds it from each flag's declared `initial_value`; the application's startup holds it and the toggle boundary updates it. Threading the state as a value is what keeps `feature_state` a pure lookup and lets honest-features pass its own gate (no hidden module mutable state, the auth/registry pattern).

`initial_state(features)` is the pure mapping from each declared name to its startup value. `feature_state(state, flag)` is the supplied state's value at that declared name. An unknown flag is an error, never a fallback.

`feature_state` is a pure lookup over the state value it is handed. No I/O. No side effects. No module global. It is the only interface downstream code uses to read flag state.

### 3.1 State Initialization

`initial_state(features)` copies each flag's declared `initial_value`. No environment variables, config files, or database are read — initialization is deterministic and requires no I/O. The application calls it once at startup and holds the returned value.

### 3.2 State Reset

There is no persistence: a fresh `initial_state(features)` is always the declared initial values, so a restarted process starts from a known state. Operators who want persistent flag state persist it externally and replay the toggles after startup.

---

## 4. The Handler Table Pattern

Downstream code never calls `if/else` on flag state. It uses a handler table: a dict mapping each possible flag state to a handler function. `feature_state()` returns the current state; the handler table dispatches to the correct handler. This is the dict-dispatch pattern from Honest Code applied to feature branching.

An on/off checkout flag selects the declared new handler for on and the declared legacy handler for off. Either handler receives the same manifest contract.

### 4.1 Handler Table Rules

- The handler table must declare a handler for every state in the flag's vocabulary. A missing state causes a `KeyError` at dispatch time, not a silent incorrect branch. This is intentional.
- Each handler is a pure function. It knows nothing about feature flags. It receives a manifest and returns a result.
- The handler table is declared at module scope, not constructed dynamically.

### 4.2 Multi-State Flags

Multi-state flags (A/B/control, tier pricing, etc.) require no special treatment. The handler table simply has more entries.

A pricing table has separate entries for a, b, and control. The current state selects the corresponding handler.

---

## 5. The Toggle API

A single endpoint accepts state changes for all flags. The endpoint is polymorphic over the vocabulary — it does not know which flag it is setting. Adding a new flag to `FEATURES` requires zero changes to the endpoint.

### 5.1 Endpoint

```
POST /hf/features/set
Content-Type: application/json

{
    "flag":      "new_checkout",
    "state":     "on",
    "timestamp": 1710000000,
    "signature": "<hmac_sha256>"
}
```

**Response on success (200):**

```json
{"flag": "new_checkout", "state": "on", "previous": "off"}
```

**Error responses:**

| Status | Condition |
|---|---|
| 400 | Flag not in `FEATURES` |
| 400 | State not in `FEATURES[flag]["states"]` |
| 400 | Timestamp missing or malformed |
| 403 | Signature invalid |
| 403 | Timestamp outside replay window |

### 5.2 HMAC Signature

The signature is HMAC-SHA256 over the message `"{flag}:{state}:{timestamp}"` using the shared secret.

**Why HMAC over the full payload, not a bearer token:**

A bearer token proves identity but not intent. An intercepted request carrying a valid token can be replayed with a different body. The HMAC signature covers flag, state, and timestamp together. A tampered body invalidates the signature. An intercepted and replayed request is rejected by the timestamp window. The shared secret never travels over the wire.

**Signature construction (caller):**

The signature is the hexadecimal HMAC-SHA256 digest of the UTF-8 bytes of the flag, state, and decimal integer timestamp joined by literal colons.

**Signature verification (server):**

Verification accepts only a timestamp whose absolute difference from the supplied clock reading is at most the supplied window, and a signature that matches the expected digest in constant time.

`now` is passed in — reading the clock is I/O and belongs at the boundary, so `verify_signature` stays a pure function the tests can drive at any instant. `window` is passed in for the same reason it is required rather than defaulted: a replay tolerance is a security decision, and a default would let a caller accept a 60-second window it never chose while hiding whether it chose or forgot (HC-P015). The boundary resolves it from config, commonly to 60 seconds, and passes it explicitly. Digest comparison is constant time.

honest-features ships these as **pure functions over the state value** — `initial_state`, `feature_state`, `validate_toggle` (the flag and state conditions), `apply_toggle`, `build_signature`, and `verify_signature`. The HTTP route below is an integration boundary: it holds the state value, reads the clock and the request, calls the pure functions, and emits the change event.

### 5.3 Toggle Boundary

The route is the integration boundary. It holds the threaded state value on the application (initialized once at startup with `initial_state(FEATURES)`), reads the clock and the request, calls the pure functions, and is the single mutator of the held value. It checks the raw timestamp before signature verification. The boundary preserves the raw timestamp type and gives missing and malformed timestamps the same response. The application loads `feature_toggle_window` from its replay-window configuration at startup.

| Request observation, in precedence order | Boundary response |
| --- | --- |
| Timestamp absent or other than an uncoerced integer, including Boolean, text, or fractional number | 400, `Timestamp must be an integer`. |
| Unknown flag or invalid state | 400 with the validation Fault's message. |
| Invalid signature or timestamp outside the configured window | 403, `Invalid or expired signature`. |
| Valid toggle | 200 with the flag, new state, and prior state (§5.1). The boundary replaces the held value once and emits the change event synchronously (§8.1). |

A refusal leaves the held value intact and emits no change event.

### 5.4 Secret Loading

The HMAC secret is loaded from a configuration record at startup. It is never read from an environment variable and never hardcoded.

The host supplies the configuration record named `honest_features_hmac_secret` as the shared secret bytes. The pure package never reads it.

### 5.5 Caller Utility

A CLI utility and importable helper are provided for constructing toggle requests:

The caller utility accepts the endpoint location, shared secret, flag, and desired state. It supplies its current integer timestamp, signs the request, and submits the §5.1 record. It returns the successful response payload and reports unsuccessful HTTP responses.

---

## 6. Testing Integration

Because the flag state is a value, tests build it and pass it in. No API calls. No environment manipulation. No shared state to reset.

### 6.1 State as a Test Input

A checkout test with an on state expects the new-handler result. A separate test with an independently constructed off state expects the legacy-handler result. Both supply the same manifest and compare the actual returned value.

### 6.2 No Reset Needed

Each test builds its own state value from `initial_state(FEATURES)`, so there is no shared mutable state to reset between cases.

### 6.3 Testing every combination

Because each flag's states are a finite Set, honest-test can list all combinations and generate a test case for each. For a flag with two states and a handler table with two handlers, honest-test generates two test cases automatically. For three flags each with two states, honest-test generates eight test cases. No test case is written by hand for correctness coverage — the combinations fall out of the vocabulary.

---

## 7. honest-check Integration

### Rule HF001: Undeclared Flag Reference

**Severity:** Error

Every `feature_state(state, "flag_name")` call site must reference a flag name declared as a key in `FEATURES`. A call referencing an undeclared flag is a programming error: it will raise `KeyError` at runtime.

honest-check walks the AST, finds all `feature_state(...)` calls, extracts the flag-name argument (the second positional), and verifies it is a key in the `FEATURES` dict in the same module or in the imported `features` module.

For example, an application that has no flag named `not_a_real_flag` receives HC-HF001 at a state lookup naming that flag.

### Rule HF002: Missing Handler Table Entry

**Severity:** Warning

A handler table keyed on `feature_state(state, "flag_name")` must contain an entry for every state declared in `FEATURES["flag_name"]["states"]`. A missing entry will raise `KeyError` at dispatch time when the flag enters that state.

---

## 8. honest-observe Integration

honest-features builds two event payload types. The application emits them through honest-observe.

### 8.1 State Change Event

Emitted synchronously by the toggle endpoint after a successful state change.

```json
{
    "event_type":    "hf.features.changed",
    "flag":          "new_checkout",
    "previous":      "off",
    "state":         "on",
    "timestamp":     1710000000,
    "requesting_ip": "10.0.0.1"
}
```

### 8.2 Evaluation Event

The application’s request boundary or orchestrator reads the request ID and calls the pure `feature_state(state, flag)` lookup. When a request ID is available, it passes the flag, returned state, and ID to `evaluated_event(flag, state, request_id)`. That pure builder returns the payload below, and the caller hands the payload to honest-observe for emission. A flag read outside a request emits no evaluation event.

Neither `feature_state` nor `evaluated_event` reads request context or performs I/O.

```json
{
    "event_type":  "hf.features.evaluated",
    "flag":        "new_checkout",
    "state":       "on",
    "request_id":  "req_abc123"
}
```

Evaluation events allow operators to correlate flag states with request outcomes in the unified event log.

---

## 9. A/B Testing Middleware

A/B testing is not a core honest-features concern. It is an optional middleware layer that sits above honest-features and uses its primitives. No changes to the honest-features spec are required to support A/B testing.

### 9.1 What A/B Testing Adds

honest-features already provides everything needed for the flag mechanism: a multi-state flag with two or more states, a handler table dispatching to variant implementations, and `hf.features.evaluated` payloads that the request integration emits through honest-observe to correlate flag state with request outcomes.

A/B testing adds three concerns on top:

- **Variant assignment:** routing a specific user or session to a specific variant the same way every time
- **Measurement:** correlating variant assignment with outcome metrics in the event log
- **Statistical analysis:** determining when a measured difference is significant

None of these belong in honest-features. All three are middleware concerns.

### 9.2 Flag Declaration

An A/B flag is a standard honest-features multi-state flag:

A checkout experiment can declare a, b, and control, with control as its initial value.

No special A/B vocabulary is needed. The states are the variants.

### 9.3 Variant Assignment Middleware

The middleware intercepts each request, extracts a stable identity (user ID, session ID, or anonymous token), and deterministically assigns a variant using consistent hashing. The same identity always receives the same variant for the duration of the experiment.

Variant assignment applies to HTTP requests before the handler. The host declares the experiment flags it manages and supplies a stable identity from a user, session, or anonymous token. For a flag and identity, the variant is determined by the unsigned SHA-256 digest of their colon-separated UTF-8 representation, modulo the state count, in the flag's sorted state list. Fixed inputs and vocabulary produce a stable variant. Assignment does not invoke the toggle endpoint.

### 9.4 Request-Scoped State

A/B variant assignment must not mutate the held flag value. The held value is process-level; variant assignment is request-level. The middleware stores assignments in request scope. A request-aware wrapper reads from request scope first, falling back to a `feature_state` lookup on the held value:

Request-aware lookup takes the request's assignment record as explicit input. A present assignment supplies that flag's value. An absent assignment uses `feature_state` on the process-held state. Assignments are isolated to the current request.

Request handlers use `feature_state_for_request()` instead of `feature_state()` when A/B middleware is active. Handler tables are unchanged.

### 9.5 Measurement via honest-observe

`hf.features.evaluated` already emits flag name, state, and request_id for every evaluation. The A/B middleware adds the identity and assignment to the event:

```json
{
    "event_type":   "hf.features.evaluated",
    "flag":         "checkout_flow",
    "state":        "b",
    "request_id":   "req_abc123",
    "ab_identity":  "user_8472",
    "ab_assigned":  true
}
```

Outcome events (conversion, error, duration) are emitted by the application and carry `request_id`. The unified event log joins variant assignment to outcome by `request_id`. No additional instrumentation is needed. The measurement layer is a query against data that is already there.

**Example query:** conversion rate by variant for `checkout_flow`:

For a conversion measurement, count distinct exposed request IDs per variant for the experiment flag with `ab_assigned: true`. Conversions are the distinct exposed IDs with a matching outcome event of the selected type, such as `checkout.completed`. Keep exposures that have no outcome in the denominator. The conversion percentage is one hundred times conversions divided by exposures; the illustrated report rounds to two decimal places. Query the published Observe read surface.

Statistical significance is computed outside the framework against the query results. The framework provides the data. Analysis is the operator's concern.

### 9.6 Experiment Lifecycle

| Phase | Action |
|---|---|
| **Start** | Register flag in `FEATURES`. Add the flag to the declared experiment set. Deploy. |
| **Running** | Middleware assigns variants. honest-observe accumulates evaluation and outcome events. |
| **Decision** | Query event log. Compute significance. Choose winning variant. |
| **Conclude** | Remove the flag from the declared experiment set. Call toggle API to set global state to winning variant. Remove losing handler from handler table in next release. |

The flag does not need to be removed immediately on conclusion. Removing the experiment assignment and setting the held state to the winner through the toggle API routes all traffic to the winner while the losing code path is cleaned up in the next release.

### 9.7 Integration Summary

A/B testing requires no changes to honest-features. It requires:

- A multi-state flag in `FEATURES` (standard)
- A declared request boundary that supplies experiment assignments
- `feature_state_for_request()` used in place of `feature_state()` in request handlers
- `ab_assigned: true` added to `hf.features.evaluated` events by the middleware
- A query against the honest-observe event log for measurement

All other honest-features behaviour — HMAC toggle API, handler tables, honest-check rules, honest-test fixtures — is unchanged.

---

## 10. Conformance

### 10.1 Conformance Levels

| Level | Requirement |
|---|---|
| **Core** | `FEATURES` vocabulary dict; flag state as a threaded value (`initial_state`); `feature_state()` lookup; HMAC-protected `/hf/features/set` endpoint with timestamp replay protection; handler table pattern at all flag dispatch points |
| **Full** | Core + honest-observe emission on state change and evaluation; tests build the state value with `initial_state` |
| **Complete** | Full + honest-check HF001 and HF002 rules; honest-test exhaustive combination generation from flag vocabulary |

### 10.2 Conformance Checks

A conformant implementation satisfies all of the following:

- `FEATURES` is declared at module scope as a plain dict with `states` (set) and `initial_value` (str) per entry
- The flag state is a value built by `initial_state(FEATURES)` with no I/O and held by the application — never a module global
- `feature_state(state, flag)` raises `KeyError` for undeclared flag names — not a silent default
- The toggle endpoint verifies HMAC signature with constant-time digest comparison
- The toggle endpoint enforces a timestamp replay window
- No call site uses `if/else` conditional on flag state — all dispatch is via handler tables
- No flag state is read from environment variables
- Handler tables declare an entry for every state in the corresponding flag's vocabulary

---

## 11. Reference Implementation

The Python reference implementation is the `honest-features` package at `python/honest-features/`. It ships pure functions only; the application supplies the `FEATURES` vocabulary, holds the state value, and wires the route.

The package publishes the nine functions listed in its `honest_features.__all__`. Its declaration records them as library exports so publication can be verified without a framework-internal importer. The only workspace dependency is Honest Type. `validate_vocabulary` and `validate_toggle` call its published pure `ok`, `err`, and `fault` constructors to return outcomes as data.

Key files:

| File | Purpose |
|---|---|
| `src/honest_features/vocabulary.py` | `validate_vocabulary`, `initial_state`, `feature_state` |
| `src/honest_features/toggle.py` | `validate_toggle`, `apply_toggle` |
| `src/honest_features/signature.py` | `build_signature`, `verify_signature` |
| `src/honest_features/events.py` | `changed_event`, `evaluated_event` |
| `routes/features.py` (application) | the toggle route — integration boundary holding the state value |
| `tools/feature_toggle.py` (application) | caller-side utility |
