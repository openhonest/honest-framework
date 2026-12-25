# honest-dispatch: Architecture Specification

**Version:** 0.1 (Draft) **Date:** December 11, 2026 **Status:** Draft **Author:** Adam Zachary Wasserman

---

## 1. Purpose and Scope

honest-dispatch is the **last-mile delivery layer** of the Honest Framework. It defines the package contract (`DeliveryPacket`), the transport contract (`ChannelAdapter`), and the delivery boundary (`deliver`, `deliver_plan`) moving a packaged message to its final destination—whether email, SMS, live DOM, console, Slack, webhook, MCP, or any future transport.

The framework does not hardcode delivery transports. Upstream modules decide *what* to send and *who* should receive it; honest-dispatch validates the package, routes it to the registered adapter for the named channel, enforces the delivery contract, and returns a typed outcome (`DeliveryReceipt | DispatchFault`).

### 1.1 The Requirement

> *Separate message packaging from transport delivery: upstream modules never speak a transport protocol, and channel adapters never make routing, lifecycle, or policy decisions.*

honest-dispatch applies the framework's *I/O-at-the-boundary* and *separation-of-concerns* rules to outbound delivery. An upstream module such as honest-alerts produces a pure delivery plan naming destinations as data and hands each `DeliveryPacket` to honest-dispatch. honest-dispatch validates the packet and recipient before touching the world, invokes the registered `ChannelAdapter` at the output boundary, and returns a canonical receipt or fault as data. To add a new transport (for example, an MCP tool/notification endpoint or PagerDuty), you register a new `ChannelAdapter` at startup without changing honest-alerts or honest-dispatch's core.

### 1.2 What honest-dispatch Owns

- The `DeliveryPacket`, `DeliveryReceipt`, and `DispatchFault` IR schemas
- The `ChannelAdapter` plugin interface
- Immutable registry of channel adapters (`empty_registry`, `register_channel`, `registered_channel`, `registered_channels`)
- Pre-I/O packet, channel, recipient, and payload validation
- The `deliver` and `deliver_plan` delivery boundaries
- The black-box `dispatch_honesty` verifier for `honest-test`

### 1.3 What honest-dispatch Does Not Own

- **Message semantics, routing tables, escalation rules, mailboxes, and message lifecycle:** **honest-alerts** owns these concerns. honest-dispatch delivers packets and never decides who should be notified, when to escalate, or when a message terminates.
- **Error normalization and display cadence:** **honest-errors** owns error normalization and display cadence.
- **Event log recording and audit trails:** **honest-observe** owns event logging and audit trails. The caller's orchestrator records delivery outcomes from the returned receipts and faults; honest-dispatch never emits directly to honest-observe.
- **Delivery queue persistence, scheduling, and retry loops:** **honest-persist** and the host scheduler own persistence, scheduling, and retries. honest-dispatch executes one explicit delivery attempt per packet and reports whether a fault is retryable; it never sleeps, polls, or retries silently.
- **Transport protocols, vendor SDKs, credentials, and wire formatting:** Each **channel adapter** owns its protocol, SDK, credentials, and wire formatting (SMTP, Twilio, Slack, HTTP webhooks, browser SSE/DOM, stdout/console, MCP servers, etc.) and declares the real external side it touches in its own `.hd` file.
- **Template rendering and locale formatting:** **honest-page**, **honest-format**, or the caller building `packet.payload` owns template rendering and locale formatting.

### 1.4 Which Bug Categories This Eliminates (Poka-Yoke)

| Decision | Bug category made impossible |
|---|---|
| Upstream modules hand off a `DeliveryPacket` rather than calling transport libraries | Transport SDKs, SMTP/Twilio/Slack config, and wire formats leaking into `honest-alerts` or business chains |
| Channel names are open keys resolved against an explicit startup registry, with no built-in default channel | Hardcoded channel enums that go stale, or unregistered channels silently falling back to console/no-op |
| Duplicate channel registration fails loudly (`already_registered`) | Load-order-dependent transport hijacking when two plugins claim the same channel name |
| `recipient_recognizer` and `payload_contract` run purely before `adapter.send` | Malformed addresses, missing subjects, or invalid payloads causing opaque third-party network failures |
| Every delivery returns `DeliveryReceipt \| DispatchFault` as a bare union, and `deliver_plan` preserves every outcome in order | Swallowed transport errors, silent partial batch failures, or exceptions crashing multi-channel delivery mid-loop |
| `adapter_error` is reserved by the framework for adapter contract violations | A broken adapter returning `None`, wrong shapes, or raw exceptions and masquerading as a clean delivery or client error |
| Every adapter supplies `test_fixture_generator` for `dispatch_honesty` | Untestable last-mile transports whose failure modes are discovered only in production |

---

## 2. The Delivery IR

All IR records are plain data structures (`TypedDict` or map) without classes or methods.

### 2.1 `DeliveryPacket`

```
DeliveryPacket = {
    delivery_id: String,        # unique idempotency key for this delivery item
    message_id:  String,        # upstream message or correlation identifier
    channel:     String,        # registered channel name (e.g. "email", "sms", "dom", "console", "slack", "webhook", "mcp")
    recipient:   Value,         # destination address/target validated by the channel's recipient_recognizer
    payload:     dict,          # structured content for the destination, validated by payload_contract
    metadata:    dict,          # explicit caller-supplied context (e.g. request_id, route_id, tenant_id); never read from globals
}
```

Every field is required and none has an implicit default. `delivery_id` is passed to the adapter so external transports that support idempotency keys can prevent duplicate sends on caller-driven retries.

### 2.2 `DeliveryReceipt`

```
RECEIPT_STATUSES = { "delivered", "accepted" }    # closed set

DeliveryReceipt = {
    delivery_id:  String,             # echoes packet.delivery_id
    message_id:   String,             # echoes packet.message_id
    channel:      String,             # echoes packet.channel
    status:       ReceiptStatus,      # member of RECEIPT_STATUSES
    delivered_at: String,             # ISO-8601 UTC timestamp recorded at the boundary
    external_ref: String | Absent,    # provider message ID, HTTP response ref, MCP call ID, or Absent
}
```

- **`delivered`** means the transport confirmed final handoff synchronously (for example, console write, local DOM push, synchronous webhook 2xx, or confirmed MCP call).
- **`accepted`** means an asynchronous external relay accepted responsibility for final delivery (for example, an SMTP MTA or SMS gateway returning a queue ID in `external_ref`).

A `DeliveryReceipt` never carries `is_err: true`.

### 2.3 `DispatchFault`

A `DispatchFault` is the six-field `Fault` of `honest-type-architecture.md` §13.2 with two additional required fields (`dispatch_category` and `retryable`):

```
DISPATCH_CATEGORIES = {
    "unknown_channel",      # no adapter registered for packet.channel
    "invalid_packet",       # packet fails DeliveryPacket structural validation
    "invalid_recipient",    # recipient rejected by adapter.recipient_recognizer
    "invalid_payload",      # payload rejected by adapter.payload_contract
    "unreachable",          # transport endpoint could not be reached
    "rejected",             # destination refused the message permanently (4xx, bounced, invalid target)
    "rate_limited",         # destination throttled the request
    "timeout",              # transport did not answer within its configured bound
    "adapter_error",        # framework-reserved: adapter broke its contract or raised unexpectedly
}

DispatchFault = {
    is_err:            Boolean,           # always true
    code:              String,
    message:           String,
    category:          "client" | "server",
    results:           [value | Fault],   # empty list for a single-packet fault
    detail:            dict,              # includes channel and delivery_id when known
    dispatch_category: DispatchCategory,  # member of DISPATCH_CATEGORIES
    retryable:         Boolean,           # explicit retryability classification (§2.4)
}
```

Faults return as a bare union (`DeliveryReceipt | DispatchFault`), never wrapped in an `{ok}/{err}` envelope and never raised into pure callers. Callers recognize a failure exclusively with `is_fault` (`is_err: true`).

### 2.4 Retryability Contract

Retryability is declared explicitly as data so callers never infer it from free-text messages:

| `dispatch_category` | `category` | `retryable` | Meaning |
|---|---|---|---|
| `unknown_channel` | `server` | `false` | Channel has no registered adapter; configuration or wiring defect |
| `invalid_packet` | `client` | `false` | Caller passed a malformed `DeliveryPacket` |
| `invalid_recipient` | `client` | `false` | Recipient failed `recipient_recognizer`; retrying will fail identically |
| `invalid_payload` | `client` | `false` | Payload failed `payload_contract`; retrying will fail identically |
| `rejected` | `client` | `false` | Destination permanently refused the delivery |
| `unreachable` | `server` | `true` | Transient network or endpoint unavailability |
| `rate_limited` | `server` | `true` | Destination requested backoff |
| `timeout` | `server` | `true` | Transport exceeded its bound; caller may retry using the same `delivery_id` |
| `adapter_error` | `server` | `false` | Adapter violated its contract or raised an unhandled exception |

honest-dispatch sets `retryable` from this table and returns immediately. Any retry schedule or dead-letter policy belongs to the caller or host scheduler.

---

## 3. The `ChannelAdapter` Interface

Every transport plugin provides a plain record conforming to:

```
ChannelAdapter = {
    channel:                String,                                              # unique stable channel identifier
    recipient_recognizer:   Recognizer,                                          # honest-type recognizer for destination targets
    payload_contract:       (dict) -> Boolean,                                   # pure validator for required payload fields
    send:                   (DeliveryPacket) -> DeliveryReceipt | DispatchFault, # last-mile boundary execution
    test_fixture_generator: (FixtureClass, TestContext) -> DeliveryPacket,       # deterministic fixtures for dispatch_honesty
}
```

Every field is required and none has a default.

### 3.1 `channel`

`channel` holds a unique, non-empty, stable string naming the destination channel (for example, `"email"`, `"sms"`, `"dom"`, `"console"`, `"slack"`, `"webhook"`, `"mcp"`). honest-dispatch matches channel names exactly, with no case folding, aliasing, or silent fallback.

### 3.2 `recipient_recognizer`

`recipient_recognizer` is an honest-type Recognizer (Set or pure predicate) matching valid recipients for this channel. It runs purely before `send`. A rejected recipient produces `DispatchFault(code="invalid_recipient", category="client", dispatch_category="invalid_recipient", retryable=false)`, and `send` is **never called**. If the recognizer raises, the delivery boundary catches the contract failure and returns `adapter_error` rather than letting an untrusted predicate crash silently or impersonate a client error.

### 3.3 `payload_contract`

`payload_contract` is a pure predicate over `packet.payload` verifying that the fields this channel requires are present and well-shaped (for example, `subject` and `body` for email, `text` for console/SMS, `tool` or `notification` payload for MCP). When `payload_contract` returns `false`, `deliver()` returns `DispatchFault(code="invalid_payload", category="client", dispatch_category="invalid_payload", retryable=false)` and never calls `send`.

### 3.4 `send`

The single last-mile I/O boundary for the channel:

```
send(packet: DeliveryPacket) -> DeliveryReceipt | DispatchFault
```

- `send` runs at column 4 (`boundary_out`) and may perform the I/O its transport requires (SMTP, HTTP POST, SMS API, DOM/SSE push, stdout write, MCP client call). Each adapter's `.hd` declaration names the actual external side it touches (`mail:<host>`, `HTTP:<host>`, `stdout`, `DOM`, `API:<service>`, etc.).
- `send` must not mutate domain state, emit honest-observe events directly, or mutate `packet`.
- `send` returns a valid `DeliveryReceipt` (matching `packet.delivery_id`, `packet.message_id`, `packet.channel`, and a valid `RECEIPT_STATUSES` member) or a valid `DispatchFault` (with a `dispatch_category` other than `adapter_error`).
- **Adapter contract violation:** If `send` returns anything else (null, wrong shape, mismatched `delivery_id`/`channel`, unknown `status` or `dispatch_category`, an `{ok}/{err}` envelope, or an adapter-claimed `adapter_error`), or raises an unhandled exception, `deliver` replaces it with `DispatchFault(code="adapter_contract_violation" | "adapter_exception", category="server", dispatch_category="adapter_error", retryable=false)`.

### 3.5 `test_fixture_generator`

`test_fixture_generator` is a deterministic callable consumed by `dispatch_honesty` (§7) and `honest-test`:

```
FIXTURE_CLASSES = { "valid", "invalid_recipient", "invalid_payload", "unreachable", "rejected" }

test_fixture_generator(fixture_class: FixtureClass, context: TestContext) -> DeliveryPacket
```

| Fixture class | Description | Expected outcome |
|---|---|---|
| `valid` | A well-formed packet with a valid recipient and payload against the test transport | `DeliveryReceipt` (`delivered` or `accepted`) matching `packet` identifiers |
| `invalid_recipient` | A packet whose recipient violates `recipient_recognizer` | `DispatchFault` (`invalid_recipient`, `retryable: false`); `send` is not called |
| `invalid_payload` | A packet whose recipient is valid but payload violates `payload_contract` | `DispatchFault` (`invalid_payload`, `retryable: false`); `send` is not called |
| `unreachable` | A valid packet aimed at an unreachable test endpoint | `DispatchFault` (`unreachable` or `timeout`, `retryable: true`) |
| `rejected` | A valid packet permanently refused by the test destination | `DispatchFault` (`rejected`, `retryable: false`) |

### 3.6 Illustrative Channels (Non-Normative)

All last-mile destinations satisfy the exact same `ChannelAdapter` contract:

| Channel | Example `recipient` | `payload_contract` checks | Declared `.hd` world side |
|---|---|---|---|
| `console` | `"stdout"` or `"stderr"` | Non-empty formatted `text` | `writes "stdout"` / `writes "stderr"` |
| `email` | Valid RFC email address | `subject` and `body` strings | `writes "mail:<host>"` or `writes "mail:given"` |
| `sms` | E.164 phone number | Bounded `text` string | `writes "API:<sms-provider>"` |
| `dom` | DOM session / target descriptor | Rendered fragment or surface descriptor | `writes "DOM"` or `writes "HTTP:<host>"` |
| `webhook` | Allowed `https://` target URL | JSON-serializable body | `writes "HTTP:<host>"` or `writes "HTTP:given"` |
| `slack` | Channel ID or DM handle | Rendered blocks or `text` | `writes "API:slack"` |
| `mcp` | Target MCP peer / resource URI | Structured MCP notification or tool-call payload | `writes "API:mcp:<target>"` or `writes "HTTP:given"` |

---

## 4. Adapter Registration

Channels are registered at application startup before delivery begins. Following `honest-auth` §3 and `honest-gherkin`, the registry is an **immutable value**, never shared module state, so parallel tests and isolated application instances never collide.

```
empty_registry() -> Registry
register_channel(registry: Registry, adapter: ChannelAdapter) -> Registry | DispatchFault
registered_channel(registry: Registry, channel: String) -> ChannelAdapter | Nothing
registered_channels(registry: Registry) -> frozenset<String>
```

### 4.1 Registration Rules

- `register_channel()` validates that `adapter` supplies every required field of `ChannelAdapter`, that `channel` is a non-empty string, and that `channel` is not already registered in `registry`.
- When you pass a malformed adapter, `register_channel()` returns `DispatchFault(code="invalid_adapter", category="server", dispatch_category="adapter_error", retryable=false)`.
- When you register an existing channel name, `register_channel()` returns `DispatchFault(code="already_registered", category="server", dispatch_category="adapter_error", retryable=false)` and never overwrites the existing adapter silently.
- `registered_channel()` returns the `ChannelAdapter` or `Nothing` (bounded absence, not a fault).

### 4.2 No Implicit Default Channel

honest-dispatch ships **no default adapter** and performs **no fallback routing**. When you deliver to an unregistered channel, `deliver()` always returns `DispatchFault(code="unknown_channel", category="server", dispatch_category="unknown_channel", retryable=false)` naming the missing channel and the currently registered channel set.

---

## 5. The Delivery Boundary

### 5.1 Single-Packet Delivery: `deliver`

```
deliver(registry: Registry, packet: DeliveryPacket) -> DeliveryReceipt | DispatchFault
```

`deliver` enforces a strict, deterministic five-stage contract (every earlier stage gates all later stages — no I/O occurs unless stages 1–4 all pass):

| Stage | Check | Failure outcome |
|---|---|---|
| 1. Packet shape | `packet` is a mapping containing all six required `DeliveryPacket` fields with valid non-empty string identifiers (`delivery_id`, `message_id`, `channel`) and dict `payload`/`metadata` | `DispatchFault(code="invalid_packet", dispatch_category="invalid_packet", retryable=false)` |
| 2. Channel lookup | `registered_channel(registry, packet.channel)` resolves an adapter | `DispatchFault(code="unknown_channel", dispatch_category="unknown_channel", retryable=false)` |
| 3. Recipient validation | `adapter.recipient_recognizer` accepts `packet.recipient` | `DispatchFault(code="invalid_recipient", dispatch_category="invalid_recipient", retryable=false)` |
| 4. Payload validation | `adapter.payload_contract(packet.payload)` returns true | `DispatchFault(code="invalid_payload", dispatch_category="invalid_payload", retryable=false)` |
| 5. Transport handoff | Invoke `adapter.send(packet)` and verify the return satisfies the `DeliveryReceipt` or `DispatchFault` contract (§3.4) | Validated `DeliveryReceipt`, validated `DispatchFault`, or `DispatchFault(dispatch_category="adapter_error", retryable=false)` |

### 5.2 Plan Execution: `deliver_plan`

```
PlanOutcome = {
    outcomes:        list<DeliveryReceipt | DispatchFault>,   # 1-to-1 with input packets, preserving order
    delivered_count: Integer,
    failed_count:    Integer,
}

deliver_plan(registry: Registry, packets: list<DeliveryPacket>) -> PlanOutcome | DispatchFault
```

- `deliver_plan` validates that `packets` is a sequence (else returns `invalid_packet`), then executes `deliver(registry, packet)` for every packet in the plan independently.
- **Independent per-packet execution:** A fault on one channel (for example, SMS unreachable) never suppresses delivery on another channel (for example, console or email) and never disappears from the summary. Every packet produces exactly one entry in `outcomes` at its corresponding index, and `delivered_count + failed_count == len(packets)`.
- An empty plan (`[]`) is valid and returns `{ outcomes: [], delivered_count: 0, failed_count: 0 }`.

---

## 6. Composition with Sibling Modules

honest-dispatch depends only on **honest-type** (for `Fault` construction, `is_fault`, `Nothing`, and `Recognizer` execution). It does not depend on honest-alerts, honest-errors, honest-observe, honest-persist, or honest-page.

| Sibling | Boundary Contract |
|---|---|
| **honest-alerts** | Packages messages, evaluates routing rules into a delivery plan of `DeliveryPacket`s, and hands them off to honest-dispatch. Reads returned `DeliveryReceipt \| DispatchFault` values to advance the message lifecycle (`delivered` / `failed`). |
| **honest-errors** | Emits `DisplayAction` values when a failure cadence calls for notification; the host orchestrator maps them into `DeliveryPacket`s for honest-dispatch. |
| **honest-observe** | The host orchestrator records delivery events (such as `alert.delivered` or `alert.delivery_failed`) from `DeliveryReceipt` and `DispatchFault` values. honest-dispatch itself never writes to the event log. |
| **honest-persist** | Any durable outbox, delayed-delivery schedule, or retry queue lives outside honest-dispatch; callers pass `packet.delivery_id` as the idempotency key when retrying a `retryable: true` fault. |
| **honest-design / honest-check** | Each channel adapter is a declared `boundary_out` naming the concrete world side it touches; upstream callers declare a seam onto honest-dispatch without inheriting transport-specific side effects. |

---

## 7. The Dispatch-Honesty Verifier

Mirroring `honest-auth` §4.7, honest-dispatch ships an executable black-box verifier:

```
dispatch_honesty(adapter: ChannelAdapter, context: TestContext) -> VerificationReport
```

`dispatch_honesty` registers `adapter` into an empty registry, generates one packet per class in `FIXTURE_CLASSES` via `adapter.test_fixture_generator`, invokes `deliver`, and verifies every contract invariant:

1. **`valid`** produces a valid `DeliveryReceipt` whose `delivery_id`, `message_id`, and `channel` match the packet and whose `status` is in `RECEIPT_STATUSES`.
2. **`invalid_recipient`** produces `DispatchFault` with `dispatch_category: "invalid_recipient"`, `retryable: false`, and never invokes `adapter.send`.
3. **`invalid_payload`** produces `DispatchFault` with `dispatch_category: "invalid_payload"`, `retryable: false`, and never invokes `adapter.send`.
4. **`unreachable`** produces `DispatchFault` with `dispatch_category` in `{"unreachable", "timeout"}`, `retryable: true`, and never `adapter_error`.
5. **`rejected`** produces `DispatchFault` with `dispatch_category: "rejected"`, `retryable: false`, and never `adapter_error`.
6. **Zero `adapter_error` tolerance:** any fixture class producing `adapter_error` fails verification unconditionally.

---

## 8. Conformance Requirements

A spoke's honest-dispatch module is conformant if and only if:

1. **Pure value registry:** `empty_registry`, `register_channel`, `registered_channel`, and `registered_channels` hold no shared mutable global state; duplicate channel names fail loudly with `already_registered`, and malformed adapters fail loudly with `invalid_adapter`.
2. **No implicit default or silent fallback:** When a caller delivers to an unregistered channel, `deliver()` always returns `unknown_channel` (`retryable: false`) without invoking any fallback transport.
3. **Pre-I/O gating:** `deliver()` rejects `invalid_packet`, `unknown_channel`, `invalid_recipient`, and `invalid_payload` before calling `adapter.send`.
4. **Faults as data, bare union:** `deliver()` returns `DeliveryReceipt | DispatchFault` (never `{ok}/{err}`, never raising into pure callers), setting `is_err: true` on every fault and never on a receipt.
5. **Explicit retryability table:** Every `DispatchFault` carries a `dispatch_category` from `DISPATCH_CATEGORIES` and the exact `retryable` boolean defined in §2.4.
6. **Adapter contract enforcement:** `deliver()` converts any non-conforming return or unhandled exception from `adapter.send`, `recipient_recognizer`, or `payload_contract` into a framework-owned `adapter_error` fault (`retryable: false`).
7. **Complete plan accounting:** `deliver_plan()` executes every packet independently, preserves input order in `outcomes`, never swallows partial failures, and satisfies `delivered_count + failed_count == len(packets)`.
8. **Zero transport coupling in core:** honest-dispatch's core contains no hardcoded channel enum and no transport SDK imports; all transports enter exclusively through `ChannelAdapter` registration and pass `dispatch_honesty`.

The cross-tier test-of-record lives in `specs/honest-conformance-suite.md`.
