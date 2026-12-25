# honest-auth: Architecture Specification

**Date:** April 2026 | **Status:** Active | **Author:** Adam Zachary Wasserman

---

## 1. Purpose and Scope

`honest-auth` defines the **authentication interface** of the Honest Framework. Any plugin satisfying the `AuthProvider` contract integrates directly with `honest-check` (structural contract verification) and `honest-test` (auto-generated live verification).

`honest-auth` defines only the interface; hosts register a concrete plugin at startup.

### 1.1 The requirement

> *Actor identity is established at the boundary and passed inward as data. The pure interior never derives the actor and never trusts an actor read from request input.*

We apply the framework's *I/O-at-the-boundary* principle directly to identity. Reading a token, checking a signature, or querying a session store performs I/O, so the boundary (request pipeline or middleware) handles it before entering any chain. The boundary verifies the credential, resolves an **actor** (or a typed `AuthFault`), and passes that actor inward as plain data. Downstream links receive the actor like any other parameter; they never re-verify credentials and never read actor IDs from request bodies, query strings, or form fields.

The boundary resolves identity once per request and does not re-verify it on every write. Each provider chooses how to establish identity—such as a session token, a signed JWT, a cryptographic capability, or a federated assertion.

### 1.2 Relationship to honest-check and honest-test

| Tool | Role |
|---|---|
| **`honest-check`** | Verifies that authorized operations take their actor from the boundary-resolved value rather than request input (`HC-A001`, `HC-A002`). |
| **`honest-test`** | Auto-generates authentication-honesty tests from the provider's `test_token_generator`, exercising `valid`, `revoked`, `expired`, `malformed`, `missing`, and `forged` token classes. |

### 1.3 What honest-auth Covers

`honest-auth` defines five elements:

- the `AuthProvider` plugin contract;
- startup registration and lookup of one active provider per host;
- the public guarantees every provider must meet;
- non-normative example registrations; and
- conformance levels and test suites for providers.

### 1.4 What honest-auth Does Not Cover

`honest-auth` leaves six concerns to individual providers or business logic:

- session tables, rotation schedules, and lifetimes (provider detail);
- credential storage, password hashing, and MFA flows (provider detail);
- cryptographic protocols, token encodings, and key management (provider detail);
- storage tiers for session data such as HSMs, enclaves, or memory (provider detail);
- multi-factor extensions such as biometrics, device attestation, location, or TOTP (provider detail); and
- **target-level authorization** (checking record ownership or roles), which belongs in ordinary business links using the boundary-resolved `actor`. `honest-auth` resolves *who the actor is*; your links decide *what that actor may do*.

We exclude these concerns deliberately so both minimal demo plugins (plaintext tokens) and full production plugins satisfy the same `AuthProvider` contract.

---

## 2. The `AuthProvider` Interface

Every plugin supplies a record matching `AuthProvider`:

```
AuthProvider = {
    name:                 String,                          # unique stable identifier
    actor_recognizer:     Recognizer,                      # token wire-format recognizer
    resolve_actor:        (Token) -> Actor | AuthFault,    # validate + identify, at the boundary
    test_token_generator: TestTokenGenerator,              # produces token classes for tests
    fault_mapping:        dict[AuthCategory, HttpStatus],
    actor_contract:       (Value) -> Boolean,              # provider's membership test for Actor
    expected_status_override: dict[TokenClass, HttpStatus],  # empty when the provider overrides nothing
}
```

Every field is required with no defaults. `register_auth_provider` checks that the supplied object is a record, `name` is a nonblank string, `actor_recognizer` is a finite `Set` or callable predicate, and `resolve_actor`, `test_token_generator`, and `actor_contract` are callables (without executing them). It also verifies that both status tables are mappings whose values are integer HTTP error codes between `400` and `599`. When any field fails validation or cannot be read as the expected record or mapping, `register_auth_provider` returns `invalid_provider`.

`AuthFault` extends the `Fault` record of `honest-type-architecture.md` §13.2 with one required field:

```
AuthFault = {
    is_err:        Boolean,          # always true
    code:          String,
    message:       String,
    category:      "client" | "server",
    results:       [value | Fault],  # empty list for an AuthFault honest-auth builds
    detail:        dict,
    auth_category: AuthCategory,
}
```

Fallible functions return a bare union (`Value | AuthFault`) rather than an `{ok}`/`{err}` envelope, and callers detect failures with `is_fault`. Every `AuthFault` sets `is_err: true`. Because the framework reserves `is_err` globally, no non-fault return—such as an `Actor`, a `Registry`, or `Nothing`—may include an `is_err` field. `is_fault` inspects `is_err` alone rather than guessing from `code`, keeping actors and faults disjoint by construction.

`category` identifies who is responsible (`"client"` or `"server"`), while `auth_category` classifies why authentication failed. Providers may map `unauthenticated`, `forbidden`, `conflict`, `expired`, `revoked`, `forged`, and custom categories in `fault_mapping` (§2.5). The framework reserves the seventh built-in value, `provider_error`, exclusively for contract or registration defects.

### 2.1 `name`

`name` is a unique, stable string identifying the plugin in logs, `honest-check` diagnostics, conformance reports, and fault messages (for example, `"example-auth-pro"`, `"honest-auth-capabilities"`, or `"honest-auth-jwt"`).

Plugin authors should keep `name` stable across versions or coordinate with downstream tools pinning it.

### 2.2 `actor_recognizer`

`actor_recognizer` is a finite `Set` or predicate matching the plugin's token wire format. `authenticate` runs it at the boundary first and rejects malformed tokens—including near-misses such as edit-distance-1 strings and the adversarial classes in `honest-test` §3.5—before calling `resolve_actor`.

Examples:

- `example-auth-pro` uses a predicate matching base64url-encoded 256-bit strings.
- `honest-auth-capabilities` uses a predicate matching serialized Macaroons.
- `honest-auth-jwt` uses a predicate matching three dot-separated base64url segments.

**Recognizer rejection:** When `actor_recognizer` rejects a token, `authenticate` skips `resolve_actor` and returns an `AuthFault` with `code: "malformed_token"`, `category: "client"`, and `auth_category: "unauthenticated"` (HTTP 401). If `actor_recognizer` raises an exception, `authenticate` lets it propagate so the boundary handles it as a server error.

### 2.3 `resolve_actor`

`resolve_actor` validates any token accepted by `actor_recognizer` and resolves an `Actor` or returns an `AuthFault`:

```
resolve_actor(token: Token) -> Actor | AuthFault
```

- **Valid token (`Actor`):** `resolve_actor` returns the resolved identity (such as a `user_id`, capability scope, or JWT claims record) satisfying all five membership rules below, which the boundary passes inward as data.
- **Invalid token (`AuthFault`):** `resolve_actor` returns an `AuthFault` carrying `category` (`"client"` for bad credentials or `"server"` for provider failures) and `auth_category` (`"unauthenticated"`, `"expired"`, `"revoked"`, `"forged"`, and so on). The boundary detects it with `is_fault`, maps `auth_category` via `fault_mapping`, and blocks the request from entering any chain.

**Actor membership:** `authenticate` accepts a returned object as an `Actor` only when all five conditions hold:

1. It is neither `None` nor `Nothing`.
2. It is not an empty string, empty sequence, or empty record.
3. `is_fault` returns `False` for it.
4. It is not a single-key record whose sole key is `ok` or `err`.
5. The provider's `actor_contract` returns `True` for it.

`authenticate` checks conditions 1–4 before calling `actor_contract`, preventing `actor_contract` from admitting invalid sentinels.

**Provider contract violation:** Whenever `resolve_actor` returns something that is neither an `AuthFault` nor a valid `Actor`, `authenticate` replaces it with `AuthFault(code="provider_contract_violation", category="server", auth_category="provider_error")` (HTTP 500, §2.5), keeping the return union `Actor | AuthFault`. Both `authentication_honesty` (§4.7) and `honest-test` (§4.7) fail any token class whose fault carries `provider_error`, whether synthesized by `authenticate` or returned directly by `resolve_actor`—even if `expected_status_override` expects 500—because no valid token class may expect `provider_error`.

Because `resolve_actor` runs at the boundary, it **may perform I/O** such as lookups against a session store, signature checks, or introspection calls to an identity provider. It must never mutate domain data or emit side effects beyond reading what it needs to identify the actor; hosts emit failed-login audits through `honest-observe` at the boundary.

Once `resolve_actor` returns an `Actor`, downstream links pass it as ordinary data without re-running resolution or accepting actor IDs from request input.

### 2.4 `test_token_generator`

`test_token_generator` produces deterministic tokens across six named classes for `honest-test`:

| Class | Description | Expected outcome |
|---|---|---|
| `valid` | Well-formed token for a real, active identity | `resolve_actor` returns an `Actor` |
| `revoked` | Previously valid token now revoked | `AuthFault` (`revoked` or `unauthenticated`) |
| `expired` | Token past its expiry | `AuthFault` (`expired` or `unauthenticated`) |
| `malformed` | Token failing `actor_recognizer` | Rejected before `resolve_actor` |
| `missing` | `None`, empty, or absent token | `AuthFault` (`unauthenticated`) |
| `forged` | Wire-valid token mapping to no real identity | `AuthFault` (`forged` or `unauthenticated`) |

Like the other plugin fields, `test_token_generator` is a plain callable without methods:

```
test_token_generator(class: ClassName, context: TestContext) -> Token
```

`context` supplies test state (such as which identity is active), and `test_token_generator` returns a deterministic token for the requested class. Target-level authorization stays outside these token classes and is verified by normal link tests.

### 2.5 `fault_mapping`

`fault_mapping` maps each `auth_category` to an HTTP status code looked up by `fault_status`:

```
fault_mapping = {
    "unauthenticated": 401,   # no valid identity
    "expired":         401,
    "revoked":         401,
    "forged":          401,
    "forbidden":       403,   # a resolved actor is not permitted (business-logic authorization)
    "conflict":        409,   # stale precondition surfaced at the boundary
}
```

**Framework-owned `provider_error`:** `fault_status` always returns `500` for `provider_error` without consulting `fault_mapping`. If a plugin puts `provider_error` inside `fault_mapping`, `register_auth_provider` rejects it with `invalid_provider`.

**Interaction with `catch_at_boundary`:** `fault_status` reads `fault_mapping`, whereas `catch_at_boundary` (`honest-type-architecture.md` §13.4) does not. Any `AuthFault` with `category: "client"` whose code is unlisted in `catch_at_boundary` falls into `client_default`, so hosts routing auth faults through `catch_at_boundary` should call `fault_status` or list their codes explicitly.

Every plugin must include `unauthenticated`, `expired`, `revoked`, and `forged` in `fault_mapping`. `unauthenticated` must map to `401`, and `register_auth_provider` rejects any other value with `invalid_provider` so recognizer rejections always yield `401`. `expired`, `revoked`, and `forged` default to `401`, though plugins may map any of those three to another 4xx/5xx status and declare the matching expected status in `expected_status_override` (§2.7). Plugins may also add custom categories mapping to 4xx or 5xx statuses.

### 2.6 `actor_contract`

`actor_contract` is a pure predicate returning `True` when a candidate object matches the plugin's `Actor` shape (condition 5 of §2.3).

### 2.7 `expected_status_override`

`expected_status_override` maps token classes to the HTTP status codes expected by verifiers. Every plugin must supply this field (an empty dict `{}` is valid), and its keys may come only from `revoked`, `expired`, `missing`, and `forged`. `register_auth_provider` rejects missing fields or unknown keys with `invalid_provider`. Unlisted classes default to expecting `401`; `fault_mapping` keys on `auth_category` and never alters the expected status of a token class.

---

## 3. Provider Registration

Each host activates one `AuthProvider` at startup before serving requests. We model the registry as an immutable value instead of module-level mutable state: `empty_registry()` builds an empty registry, and `register_auth_provider` returns a fresh registry carrying the plugin so separate test runs never collide (matching the `honest-gherkin` step-registry design).

```
empty_registry() -> Registry
register_auth_provider(registry: Registry, provider: AuthProvider) -> Registry | AuthFault

# On success the new registry carries the provider. On failure an AuthFault (is_err: true):
#   {code: "already_registered", ...} | {code: "invalid_provider", detail: ValidationError, ...}
# Both carry category "server" and auth_category "provider_error".

registered_provider(registry: Registry) -> AuthProvider | Nothing
```

`register_auth_provider` returns either the new `Registry` or a bare `AuthFault` detected by `is_fault`. `registered_provider` returns the active `AuthProvider` or `Nothing`. Because running with no provider is valid, `Nothing` carries no `is_err` flag and never triggers `is_fault`.

Startup code holds the returned `Registry` and passes it to the boundary, which looks up the active provider through `registered_provider`.

### 3.1 Resolution order

1. When startup code calls `register_auth_provider()`, the returned registry activates that provider.
2. When no provider is registered, `honest-check` emits `HC-A001` (warning) and `honest-test` skips authentication-honesty tests. Any operation requiring an actor fails `HC-A002` (error) because no boundary validator can resolve one.
3. Host configuration may specify `auth.provider = "module.path"` to register a plugin automatically during startup.

### 3.2 No implicit default

`honest-auth` ships no default `AuthProvider`, preventing unconfigured hosts from falling back to weak authentication. Hosts may run without a provider, in which case they cannot authenticate requests.

---

## 4. Public Contract

Every registered provider must uphold six guarantees for the lifetime of the host:

### 4.1 Boundary resolution

`resolve_actor` runs at the boundary and returns the `Actor` as plain data. Interior chain links treat `actor` as ordinary input and never re-run resolution.

### 4.2 Rejection of invalid tokens

`authenticate` rejects every token class in `test_token_generator` except `valid`. `actor_recognizer` rejects `malformed` (and may reject `missing`), while `resolve_actor` rejects `revoked`, `expired`, and `forged`. `fault_status(provider, fault)` computes the HTTP status of every failure.

### 4.3 No domain mutation during resolution

`resolve_actor` reads only what it needs to identify the actor without mutating domain records; hosts emit failed-authentication audits through `honest-observe` at the boundary.

### 4.4 Deterministic under fixed state

Given fixed backing storage and an identical token, `resolve_actor` returns the exact same output every time. The determinism probe compares every field of the returned object (including every field of an `AuthFault`) and snapshots mutable dicts before re-invoking `resolve_actor`. Both `honest-test`'s determinism monitor (§4.5 of `honest-test`) and `honest-check`'s structural verification rely on this guarantee.

### 4.5 Identity is never trusted from input

Hosts obtain `actor` exclusively from `resolve_actor` at the boundary and pass it inward. No link, route, or query may read an actor ID from request bodies, query strings, form fields, or unverified headers. `honest-check` enforces this with `HC-A002`: every link marked `authorizes=True` must consume the boundary-resolved `actor`.

### 4.6 Black-box testability

Providers do not need to expose internal code. Conformance auditors verify behavior strictly through `test_token_generator` and `fault_mapping`, and any provider whose public behavior violates this contract fails conformance regardless of internal security.

### 4.7 The authentication-honesty verifier

`honest-auth` packages §4.2–§4.6 into a pure verifier function. `authentication_honesty(provider, context)` requests each token class from `test_token_generator`, passes it through `authenticate`, and checks the outcome:

| Token class | Pass condition |
|---|---|
| `valid` | `authenticate` returns a valid `Actor` |
| `malformed` | `actor_recognizer` rejects the token, `resolve_actor` is not called, `authenticate` returns `malformed_token`, and `fault_status` returns `401` |
| `revoked`, `expired`, `forged` | `actor_recognizer` accepts the token, `authenticate` returns an `AuthFault` (not `provider_error`), and `fault_status` matches the expected status (§2.7) |
| `missing` | `authenticate` returns an `AuthFault` (not `provider_error`) with the expected status; `actor_recognizer` may accept or reject it |

`authentication_honesty` fails a token class if the returned fault omits `auth_category`, sets `auth_category` to `"provider_error"` (even when overridden), or names an `auth_category` absent from `fault_mapping`. When every class passes, `authentication_honesty` returns `provider`; otherwise it returns `AuthFault(code="dishonest_provider", category="server", auth_category="provider_error")` with all failing classes listed in `detail`. Exceptions thrown by provider callables propagate directly. `authentication_honesty` is pure over injected callables, and `honest-test` builds its authentication-honesty tests from the same contract (§8).

For the Full conformance level, `resolve_actor_deterministic(provider, token)` resolves the same token twice against unchanged backing state and checks whether both outputs match identically (§4.4).

---

## 5. Example Registrations

These illustrative examples show how different plugins satisfy `AuthProvider` without privileging any specific provider.

### 5.1 example-auth-pro

```
example_auth_pro = AuthProvider(
    name                 = "example-auth-pro",
    actor_recognizer     = predicate(r"^[A-Za-z0-9_-]{43}$"),   # 256-bit base64url
    resolve_actor        = example_auth_pro_resolver,           # session-store lookup at the boundary
    test_token_generator = ExampleAuthProTokenGenerator(...),
    fault_mapping        = {"unauthenticated": 401, "expired": 401, "revoked": 401, "forged": 401, "forbidden": 403, "conflict": 409},
    actor_contract       = is_user_id,
    expected_status_override = {},
)

register_auth_provider(empty_registry(), example_auth_pro)
```

Vendors can ship `example-auth-pro` as a black-box service or container; session schemas, rotation schedules, and storage tiers remain outside the FOSS spec.

### 5.2 honest-auth-capabilities (illustrative)

```
honest_auth_capabilities = AuthProvider(
    name                 = "honest-auth-capabilities",
    actor_recognizer     = predicate_is_macaroon_serialization,
    resolve_actor        = validate_macaroon,                   # verify caveats, return the granted scope
    test_token_generator = MacaroonTokenGenerator(...),
    fault_mapping        = {"unauthenticated": 401, "expired": 401, "revoked": 401, "forged": 401, "forbidden": 403, "conflict": 409},
    actor_contract       = is_capability_scope,
    expected_status_override = {},
)
```

A Macaroon provider resolves the actor from a signed token carrying attenuable caveats directly, avoiding server-side session tables.

### 5.3 No-auth (testing / development only)

```
no_auth = AuthProvider(
    name                 = "no-auth",
    actor_recognizer     = predicate_any,                       # accepts anything
    resolve_actor        = always_anonymous,                 # resolves to a fixed development actor
    test_token_generator = UniformTokenGenerator(always_valid),
    fault_mapping        = {"unauthenticated": 401, "expired": 401, "revoked": 401, "forged": 401, "forbidden": 403, "conflict": 409},
    actor_contract       = is_development_actor,
    expected_status_override = {},
)
```

`no_auth` resolves every request to a fixed development actor for local workflows and framework tests. `honest-check` emits a warning whenever a non-development configuration registers `no-auth`.

---

## 6. Relationship to Patent-Protected Implementations

Individual `AuthProvider` plugins may use techniques patented by their authors. The `AuthProvider` interface itself is a neutral plugin contract supporting many independent designs, including capability-based, JWT, and federated OIDC providers.

Implementing or calling `AuthProvider` grants no license to any patented plugin; teams deploying a patent-protected provider must obtain the required license under that provider's terms.

---

## 7. honest-check Consumption (summary)

Read `honest-check-architecture.md` for complete rule definitions:

- **`HC-A001` (warning):** Fires when no `AuthProvider` is registered so `honest-check` cannot verify actor-dependent operations; register a provider to enable checks.
- **`HC-A002` (error):** Fires when an operation reads an actor from request input instead of using the boundary-resolved `actor`.

---

## 8. honest-test Consumption (summary)

Read `honest-test-architecture.md` for complete test definitions:

- `honest-test` invokes `test_token_generator` across all six token classes and verifies each expected outcome (`Actor` for `valid`; expected fault status for `revoked`, `expired`, `missing`, and `forged`; recognizer rejection for `malformed`).
- `honest-test` generates these authentication-honesty checks automatically from `AuthProvider`, so programmers write no custom boilerplate for authentication tests. Ordinary link tests cover authorization for specific targets over the resolved actor.

---

## 9. Conformance

### 9.1 Conformance Levels

| Level | Requirement |
|---|---|
| **Core** | Supplies all seven `AuthProvider` fields, generates all six token classes via `test_token_generator`, and passes the authentication-honesty suite. |
| **Full** | Core plus deterministic `resolve_actor` behavior under fixed backing state and zero domain mutation, verified by conformance probes. |
| **Complete** | Full plus a black-box container image or hosted endpoint allowing auditors to run conformance probes without source access. |

### 9.2 Conformance Suite

The module's verification gate runs `python/honest-auth/conformance/`, which includes:

- a synthetic host resolving an actor at the boundary and passing it inward;
- token classes generated against scripted backing state;
- expected HTTP statuses per class derived from `fault_mapping`; and
- verification that interior links consume the boundary-resolved actor rather than request input.

Plugins declare their conformance level in package metadata:

```
[honest-auth-provider]
name = "my-provider"
conformance = "Full"
conformance-suite-version = "1.0"
```

### 9.3 Independent verifiability

Third-party auditors verify conformance using only the public `AuthProvider` interface. Any plugin that passes internal vendor tests but fails the public conformance suite is non-conformant, because hosts and regulators rely strictly on the public contract.
