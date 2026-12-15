# honest-alerts: Architecture Specification

**Version:** 0.1 (Draft) **Date:** March 15, 2026 **Status:** Active **Author:** Adam Zachary Wasserman

---

## 1. Purpose and Scope

honest-alerts is the message passing layer of the Honest Framework. It is not a notification widget. It is an actor model implementation on top of honest-state, honest-persist, and honest-observe.

The core principle: **messages pass between actors; no actor shares state with another**. A message is sent once, lands in a recipient's mailbox, and persists there until a declared termination condition is met. Delivery channels (DOM, email, SMS, webhook) are transports. The message is independent of the channel.

### 1.1 What honest-alerts Owns

- The `Message` schema and all sub-schemas
- The `Actor` identity model
- The `AlertRoute` routing table schema
- The supervisor: the pure function that plans delivery from routing table records
- The mailbox: a projection over honest-observe's event log
- The `send_and_wait()` coroutine primitive for request-reply chains
- Message lifecycle state machine

### 1.2 What honest-alerts Does Not Own

- Event log storage — honest-observe
- State machine execution — honest-state
- Authentication of actor identity — honest-auth
- Last-mile delivery, owned by **honest-dispatch**. This includes email, SMS, DOM and SSE, console, webhook, MCP and any other host-declared transport. honest-alerts hands off planned delivery records through that declared boundary. It neither defines the transport set nor binds providers or drivers.
- Rendering and styling visual surfaces
- Long-running process orchestration with complex suspension — honest-flow (forthcoming)

---

### 1.3 Python Unit 1 publication

The Python package `honest_alerts` lists exactly seven names in its literal `__all__`: the input doors `send`, `acknowledge`, and `register_message_type`, and the boundaryless exports `advance`, `mailbox`, `is_terminated`, and `alert_tables_schema`. Order is immaterial. Other existing package bindings remain available through explicit named imports.

## 2. Actors

An actor is anything in the system that can send or receive messages. Actors are identified by type and ID. There is no actor registry; actors are declared in routing table records.

### 2.1 Actor Types

**Human actors:**

| Type | Identity |
|---|---|
| `user` | Specific authenticated user by ID |
| `role` | Anyone currently holding a named role |
| `tenant` | All users in an organization |
| `admin` | All users with administrative access |
| `anonymous` | Unauthenticated visitor |

**Process actors:**

| Type | Identity |
|---|---|
| `chain` | A running chain instance by chain name + correlation ID |
| `state_machine` | A state machine instance by machine name + entity ID |
| `job` | A scheduled or triggered background job by job ID |
| `projection` | An honest-observe projection that has crossed a declared threshold |

**System actors:**

| Type | Identity |
|---|---|
| `framework` | honest-framework itself (startup, shutdown, health events) |
| `auth` | honest-auth (session expiry, security violation, login event) |
| `webhook_inbound` | An inbound webhook from an external system |

**Interface actors:**

| Type | Identity |
|---|---|
| `dom` | A specific user's live browser session (one per browser tab) |
| `email` | An email address |
| `sms` | A phone number |
| `webhook_outbound` | An external HTTP endpoint |
| `slack` | A Slack channel or DM |
| `teams` | A Microsoft Teams channel or chat |

### 2.2 Actor Identity Schema

```python
ActorRef = {
    "type":       String,    # one of the type values above
    "id":         String?,   # specific actor ID (null means "all of this type")
    "tenant_id":  String?,   # scopes resolution to a tenant
}
```

**Examples:**

```python
# Specific user
{ "type": "user", "id": "user_8f3a9c", "tenant_id": "acme_corp" }

# All managers in a tenant
{ "type": "role", "id": "manager", "tenant_id": "acme_corp" }

# All active DOM sessions (broadcast)
{ "type": "dom", "id": None }

# A specific chain instance waiting for a reply
{ "type": "chain", "id": "create_order:corr_9x2k" }

# External webhook
{ "type": "webhook_outbound", "id": "https://hooks.example.com/alert" }
```

---

## 3. The Message

A message is an immutable, typed record in honest-observe's event log. Every field that affects delivery, persistence, or lifecycle is declared in the message at send time. Nothing about message behavior is implicit.

### 3.1 Message Schema

```python
Message = {
    # Identity
    "message_id":      String,        # UUID v7 (time-ordered)
    "message_type":    String,        # dot-namespaced type: "approval.requested", "system.maintenance_notice"
    "message_version": String,        # schema version for this message type; a value from that type's declared closed set, passed by the caller, never defaulted implicitly

    # Routing
    "sender":          ActorRef,      # who sent this message
    "recipient":       ActorRef,      # who should receive it
    "channel":         String?,       # preferred host-declared delivery boundary, or null to follow routing

    # Content
    "subject_label_id": String,       # i18n label ID for message subject
    "body_label_id":   String?,       # i18n label ID for message body
    "payload":         dict,          # structured data specific to this message type

    # DOM surface (when channel includes "dom")
    "dom_surface":     String?,       # "banner" | "toast" | "modal" | "badge" | "inline"
    "dom_target":      String?,       # CSS selector for inline placement

    # Reply expectation
    "reply_required":  Boolean,       # True if sender is waiting for a reply
    "reply_options":   [ReplyOption]?, # declared response options (approve/reject/dismiss/snooze)
    "resume_token":    String?,       # chain resume token if reply_required=True

    # Lifecycle
    "termination":     TerminationSpec, # how and when this message ends
    "ack_scope":       String,        # "session" | "actor" | "broadcast"

    # Timestamps
    "sent_at":         Integer,       # epoch seconds (UTC)
}
```

`message_version` is an explicit bounded value, never an implicit default. Each `message_type` declares a closed set of schema versions it supports. The caller passes one member of that set on every send, and honest-alerts never substitutes a default when it is absent. A `message_version` that is missing, or that falls outside the declared closed set for its `message_type`, is a fault, not a value honest-alerts fills in.

The `new_message_id` reader obtains UTC Unix epoch milliseconds from the native clock and reads two and eight bytes from the native entropy source. It interprets the entropy samples as unsigned big-endian integers and passes the milliseconds and both integers to the pure `uuid7_from_parts` function. From most significant to least significant bit, the function places the low 48 bits of the milliseconds, version bits `0111`, the low 12 bits of the first sample, variant bits `10`, and the low 62 bits of the second sample. It returns lowercase canonical hyphenated UUID text ([RFC 9562 §5.7](https://www.rfc-editor.org/rfc/rfc9562.html#section-5.7)). The reader returns that text and continues to own all clock and entropy reads.

### 3.2 ReplyOption

```python
ReplyOption = {
    "option_id":    String,    # machine-readable identifier: "approve" | "reject" | "dismiss" | "snooze" | custom
    "label_id":     String,    # i18n label for the button/action
    "style":        String?,   # "primary" | "secondary" | "danger" | "warning"
    "payload":      dict?,     # additional data attached to this reply option
}
```

### 3.3 TerminationSpec

A message terminates when exactly one of these conditions is met:

```python
TerminationSpec = {
    "condition":    String,    # "ttl" | "acknowledged" | "event" | "never"

    # ttl: message expires after N seconds from sent_at
    "ttl_seconds":  Integer?,

    # acknowledged: message expires when ack_scope conditions are met
    # (no additional fields needed — ack_scope on the message determines when "acknowledged" is met)

    # event: message expires when a specific event type is appended to honest-observe
    "event_type":   String?,   # e.g., "system.maintenance_completed"
    "event_filter": dict?,     # optional payload conditions the event must match

    # never: message persists until explicitly deleted (admin use only)
}
```

### 3.4 Acknowledgment Scope

`ack_scope` declares when an acknowledgment counts as "done":

| Value | Meaning |
|---|---|
| `"session"` | Acknowledged by this specific DOM session only. Other sessions of the same user still see it. |
| `"actor"` | Acknowledged by the recipient actor. All sessions of that actor stop seeing it. |
| `"broadcast"` | Acknowledged by any one recipient. All recipients stop seeing it. |

**Example:** An upgrade banner sent to all DOM sessions with `ack_scope: "actor"` disappears for a user on all their devices once they dismiss it on any one device.

---

## 3b. Message-Type Registration

There is no framework-level set of message versions. Each registering application owns the set of versions for the message types it defines, and declares that set to honest-alerts before it sends any message of that type.

### 3b.1 register_message_type

`register_message_type` is a door. The registering application calls it with a dot-namespaced `message_type` and the closed set of `message_version` values that type supports:

```
register_message_type(message_type, message_versions) → Result
```

- `message_type`: String, dot-namespaced (for example `"approval.requested"`).
- `message_versions`: a non-empty closed set of String version values the application supports for that `message_type`.

honest-alerts persists the registration in a registered-types store it owns (a module-owned table on the same database as the alerts tables and the event log). The store holds one `RegisteredType` record per `message_type`:

```python
RegisteredType = {
    "message_type":     String,     # dot-namespaced message type
    "message_versions": [String],   # the closed set of versions this type supports
}
```

### 3b.2 Validation at send time

`run_send` reads the registration for the message's `message_type` from the registered-types store and validates the message's `message_version` against the registered set. A `message_type` that is not registered, or a `message_version` that is not a member of the registered set for its type, is a client `Fault` (`category: "client"`). honest-alerts never substitutes a default version and never carries a framework-level version set; the only authority for which versions exist is the registering application's declaration.

### 3b.3 Re-registration

Registering a `message_type` that is already registered is defined, and the rule turns on whether the arriving whole declaration matches the existing one. `run_register_message_type` reads the existing registration for the `message_type` before it writes.

- **Byte-identical whole declaration: a no-op success.** When the arriving declaration (the `message_type` and its `message_versions` set, taken whole) is byte-identical to the stored registration, re-registration changes nothing and the door returns success. Registering the same declaration twice is safe.
- **Any difference: a refused `Fault`.** When the arriving declaration differs from the stored one in any way, honest-alerts refuses it and writes nothing. The refusal is a client `Fault` (`category: "client"`), carried by return as data in the framework fault convention (honest-errors): a record with at least a `code` and a `message`, recognized by its own shape, never raised and never wrapped in an envelope. It is a refused-class fault, wrong in itself rather than a passing condition: sending the same differing declaration again fails the same way, so it is never retryable, and the `message` says what to do instead, which is to change the arriving declaration to match the stored one or to remove the existing registration first. Its `detail` names the existing declaration against the arriving one (both `message_type` values and both `message_versions` sets), so the caller sees exactly what differs.

---

## 4. The Mailbox

A mailbox is not a data structure. It is a projection over honest-observe's event log. An actor's mailbox is the answer to: "which messages addressed to me have not yet terminated?"

### 4.1 Mailbox Projection Algorithm

`mailbox` and `is_terminated` are pure projections over the `events` set handed to them as a parameter. honest-alerts never queries honest-observe's raw event log: per the honest-observe spec section 6, a projection is the only way to read the log and there is no raw query interface for application code. The caller selects the event set through an honest-observe projection and passes it in as `events`; `mailbox` and `is_terminated` fold over exactly those events and read nothing else.

`ActorRef` is pure identity: it carries no `session_id`. A session is never a field of the actor. `acknowledge` takes the acknowledging session as an explicit parameter and records it on the `alert.acknowledged` event as data; the ack event carries no scope word. The message's `ack_scope` (section 3.4), with its three values `session`, `actor`, and `broadcast`, is the only scope vocabulary, and the fold dispatches on it.

`mailbox` and `is_terminated` take `viewing_session`, an explicit `SessionId` or `NOTHING`, never a defaulted optional. A `SessionId` identifies one DOM session. `NOTHING` is the waiter view: a suspended `send_and_wait` belongs to no DOM session, so it passes `NOTHING`. Session-scoped termination compares an ack's acking session against `viewing_session`, and `NOTHING` never equals anything, so a session dismissal never ends a waiter. Actor-scoped and broadcast-scoped termination ignore `viewing_session` and terminate for every viewer, the waiter included. None of this reads a session off `ActorRef`.

For event termination, compare the candidate event's timestamp to the message's `sent_at` as UTC epoch microseconds. Accept a legacy integer epoch-second timestamp or the canonical Honest Observe UTC string `YYYY-MM-DDTHH:MM:SS.ffffffZ` (Honest Observe §2.1). Convert integer seconds, including `sent_at`, to microseconds and preserve all six fractional digits from the string. Equality qualifies. An absent, malformed, or unsupported timestamp, including a boolean, excludes only that candidate. The projection continues considering later candidates and keeps its existing event-type and payload filters, acknowledgment scopes, and mailbox ordering.

The input consists of honest-observe Event records. For an `alert.sent` event, its `payload` is the complete §3.1 Message. The Message's own `payload` is application data. The mailbox returns the pending Message records themselves, ordered by `sent_at` ascending. The event envelope and the Message's application payload are distinct from the returned Message.

A Message is eligible when its `sent_at` is at or before the observation time and its recipient matches the viewing actor. The recipient's type must match. A recipient ID of `NOTHING` covers all IDs of that type. A present recipient tenant limits delivery to that tenant, while `NOTHING` supplies no tenant restriction. A present recipient ID or tenant must match the corresponding value on the viewing actor.

A TTL ends the Message once the observation time is strictly later than `sent_at` plus the declared TTL. An event condition ends it when an event of the declared type matches any supplied payload filter and satisfies the timestamp rule above. A `never` condition leaves it pending. A termination condition outside the declaration is an `unknown_termination_condition` server Fault.

An acknowledgment must name the Message ID. For session scope it must name the viewing session, which must be present. For actor scope its acting ID must match the viewing actor ID. For broadcast scope any acknowledgment for the Message qualifies. An unknown acknowledgment scope returns `unknown_ack_scope` as a server Fault. The mailbox propagates a termination Fault instead of returning a partial list.

### 4.2 DOM Actor Mailbox

The DOM actor's mailbox is queried on every page load, every HTMX swap, and whenever honest-observe fires an `alert.*` event. The DOM actor renders all pending messages as visual surfaces.

The HTMX integration uses Server-Sent Events (SSE) to push mailbox updates in real time without polling:

```html
<div hx-ext="sse"
     sse-connect="/api/alerts/stream"
     sse-swap="alert:new">
    <!-- Pending messages rendered here -->
</div>
```

When a new `alert.sent` event is appended to the log for the current user, the SSE stream pushes the rendered HTML fragment. When an `alert.acknowledged` or `alert.expired` event fires, the DOM actor removes the corresponding surface.

---

## 5. The Routing Table

The routing table is a set of honest-persist records that declare how each message type is delivered. The supervisor reads the routing table and produces a delivery plan. There is no listener registry. No actor registers itself to receive messages. Routing is entirely table-driven.

### 5.1 AlertRoute Schema

```python
AlertRoute = {
    # Identity
    "route_id":       String,         # unique identifier

    # Matching
    "message_type":   String,         # which message type this route handles (supports wildcard: "system.*")
    "sender_type":    String?,        # optional: only match messages from this sender type

    # Delivery
    "channels":       [ChannelConfig], # how to deliver

    # Escalation
    "escalation":     EscalationRule?, # what happens if no ack within escalation_ttl

    # Priority
    "priority":       Integer,        # lower = higher priority; determines channel order
}

ChannelConfig = {
    "channel":        String,         # host-declared delivery boundary name
    "recipient_spec": ActorRef?,      # override recipient for this channel (e.g., always email the admin)
    "template_id":    String?,        # message template for this channel
    "delay_seconds":  Integer?,       # deliver after N seconds (0 = immediate)
}

EscalationRule = {
    "ttl_seconds":    Integer,        # escalate if no ack within this window
    "escalate_to":    ActorRef,       # forward to this actor on escalation
    "escalate_channel": String?,      # use this channel for escalation
    "escalation_message_type": String?, # override message type on escalation
}
```

### 5.2 Example Routes

```python
# System maintenance banner: sent to all DOM sessions, expires on maintenance_completed event
{
    "route_id":     "system_maintenance",
    "message_type": "system.maintenance_notice",
    "channels": [
        { "channel": "dom", "recipient_spec": { "type": "dom", "id": None } }
    ],
    "priority": 1,
}

# Approval request: DOM + email with 24h escalation to admin
{
    "route_id":     "approval_request",
    "message_type": "approval.requested",
    "channels": [
        { "channel": "dom" },
        { "channel": "email", "delay_seconds": 300 },  # email if not seen in 5 min
    ],
    "escalation": {
        "ttl_seconds":   86400,
        "escalate_to":   { "type": "role", "id": "admin" },
        "escalate_channel": "email",
    },
    "priority": 2,
}

# Security alert: immediate email + SMS, no DOM
{
    "route_id":     "security_alert",
    "message_type": "auth.security_violation",
    "channels": [
        { "channel": "email" },
        { "channel": "sms" },
    ],
    "priority": 1,
}
```

---

## 6. The Supervisor

The supervisor is a pure function. It takes a message and the routing table and produces a delivery plan. The send orchestrator executes the plan. It has no memory between invocations. It is stateless.

In unit 1, `supervise` returns a `DeliveryPlan` with an empty delivery list when no route matches. If the send otherwise succeeds, `run_send` commits the `alert.sent` event and returns `{ "delivered": 0 }`. The `alert.no_route` Fault arm is planned for a later unit.

### 6.1 Supervisor Algorithm

Routes match by message type and, when a sender type is declared on the route, by that sender type. The plan orders matching routes by ascending priority and retains each route's delivery order. Each planned delivery uses its declared recipient override when supplied and otherwise uses the Message recipient. Its scheduled time is the Message's send time plus any declared delay.

The send validates the assembled Message before obtaining a transaction. On success, its `delivered` count is the number of planned delivery rows committed with the `alert.sent` event. That count describes the recorded handoff and gives no last-mile completion guarantee.

`supervise` is pure: it reads the routing table and the message and returns a delivery plan without writing anything. The orchestrator `run_send` performs the writes, and it performs them atomically. `run_send` owns one transaction on the caller's connection: it acquires that transaction before its first write, writes the delivery rows, appends the `alert.sent` event on that same connection through honest-observe's `append_in_transaction` (section 3.3), which writes without committing, and commits once. The rows and the event commit together or roll back together, and on a Fault from either step `run_send` rolls back and returns the Fault. The event log and the alerts tables live in the same database, which is what makes one transaction across both possible. `alert.sent` is the read-path source of truth for the mailbox, not telemetry, so its append must share the fate of the delivery rows.

`conn` is a standard DB-API connection (PEP 249): the alerts-owned tables and the event log are reached through the same `conn`, and `run_send` writes the delivery rows then appends `alert.sent` on that one `conn` through `append_in_transaction` (which does not commit), then `run_send` commits once, so the two writes land together or not at all. A write that fails before the single commit, or a Fault from the append, leaves nothing committed: `run_send` rolls back and returns a Fault. The conformance tests exercise this against a real in-memory SQLite connection, both the clean path (one commit, rows and `alert.sent` both present) and the failed-append path (nothing committed, a Fault returned).

honest-alerts owns the transaction, and it owns only a transaction that it acquired itself. After the send has passed validation and planning, and before the first delivery write or the `alert.sent` append, `run_send` explicitly acquires one transaction on `conn` through a thin terminus boundary, `begin_send(conn)`. A commit mode that commits each write on its own is supported where an owned transaction can be established and explicitly ended: the send is then inside that transaction from the first write to the single commit. A commit mode that prevents the send from acquiring a transaction it exclusively owns yields `transaction_unavailable`, before any write, commit or rollback. `begin_send` reports one of three outcomes by value and never raises:

- Acquired: the transaction is owned by this send, and `run_send` proceeds to the writes.
- Caller-active: the connection already has a transaction in progress, in a commit mode that otherwise permits the send to own one. `run_send` returns a Fault code `transaction_active` (category client).
- Unavailable: an owned transaction cannot be established, including because the connection's commit mode prevents exclusive ownership, or its state cannot be determined. `run_send` returns a Fault code `transaction_unavailable` (category server) carrying the reason.

On `transaction_active` or `transaction_unavailable`, `run_send` writes no delivery row, appends no event, and invokes neither `commit_send` nor `rollback_send`. A caller's transaction, with its uncommitted work, is left exactly as it was.

`run_send` appends `alert.sent` through honest-observe's `append_in_transaction` (section 3.3), which joins the caller's open transaction and never commits or rolls back on its own, so the commit stays with honest-alerts. `run_send` does not operate the transaction directly: acquisition, commit and rollback are three thin terminus boundaries, `begin_send(conn)`, `commit_send(conn)` and `rollback_send(conn)`, each doing only its one operation and reporting a plain outcome by value, the way the write boundaries report their outcome; none builds a Fault and none raises. `commit_send` does not roll back. `run_send` invokes them. Each write step reports its outcome by value, so `run_send` never has to catch a raise:

- `write_delivery` returns `DeliveryWriteOk | DeliveryWriteFailed`, catching the database error at its own boundary. On a `DeliveryWriteFailed` (recognized by its arm), `run_send` invokes `rollback_send`, appends nothing, and returns a Fault code `delivery_write_failed` (category server).
- When `append_in_transaction` returns an honest-observe Fault, `run_send` invokes `rollback_send` and returns a Fault code `append_failed` (category server) whose `detail` carries honest-observe's own `code` and `detail` (including the `sequence_read` stage marker when the event-log sequence read is what failed), so the read-stage cause is not lost at the seam.
- On the clean path `run_send` invokes `commit_send`. If `commit_send` reports a failure, `run_send` invokes `rollback_send` and returns a Fault code `commit_failed` (category server) by value; a failed commit persists nothing, so no rows and no `alert.sent` are committed. A commit failure is never raised.

`rollback_send` reports success or failure by value, and a failure of the underlying rollback is contained inside it. When the rollback succeeds, `run_send` returns the triggering Fault unchanged. When the rollback fails, `run_send` returns a Fault that keeps the triggering Fault's `code`, `category`, `message` and `detail`, and adds `detail.rollback` carrying the rollback failure's reason, so both causes reach the caller. A failed rollback does not replace the triggering code and is never raised. After a failed rollback, `run_send` does not commit and makes no claim about the state of the connection's transaction: its writes are uncommitted, and the caller must not commit that connection.

Cancellation while the send owns a transaction and is awaiting the event append ends the owned transaction before cancellation propagates. When rollback itself fails, the cancellation carries the rollback reason and the caller must not commit that connection. A caller-owned transaction is outside this cleanup rule.

The delivery rows and the `alert.sent` append therefore commit together or not at all, and every failure travels back by value. (This replaces the earlier rows-then-append fallback through the emit seam, now that `append_in_transaction` has shipped.)

A Fault returned by honest-alerts follows the framework fault convention: it is a record carrying at least a `code` and a `message`, returned as an ordinary value and recognized by its own shape, never raised and never wrapped in an envelope (honest-errors). When a Fault carries `category`, `category` is a bounded value, never free text: it is one of the closed set honest-type defines in its Fault schema (section 13.2), `"client"` or `"server"`. honest-type treats a Fault with no `category` as itself a server error, so `category`, where present, is always one of those two declared values.

### 6.2 Delivery Handoff

A committed pending delivery becomes eligible for handoff to **honest-dispatch** at its scheduled time. The handoff carries the Message identity, recipient, declared transport name and delivery data. The host declares and binds the transport contract. honest-alerts does not select a driver or perform last-mile I/O.

The host calls `honest_alerts.delivery.deliver_pending(rows, messages, cutoff, registry, metadata)` with committed queue rows, their `alert.sent` Messages keyed by message ID, an epoch-seconds cutoff, a Dispatch registry and explicit host metadata. It attempts rows whose status is `pending` and whose `deliver_at` is at or before the cutoff, in the supplied order. Each packet uses the row's stable delivery ID, message ID, channel and resolved recipient, the matching Message's payload, and a copy of the host metadata with `route_id` supplied by the row. If any due row lacks a matching Message, the call returns `delivery_message_unavailable` before attempting the plan.

The return contains one ordered event record per attempted packet. Each record contains an `event_type` and `payload`. The payload correlates the delivery ID, message ID, route ID and channel. For `alert.delivered` it preserves the receipt's exact `status` (`delivered` or `accepted`), `delivered_at` and `external_ref`, with no failure cause. Both statuses complete the handoff. `accepted` records that an asynchronous relay took responsibility, while `delivered` records confirmed delivery. For `alert.delivery_failed` it records status `failed` and the full Dispatch Fault as `cause`, with no receipt timestamp or external reference.

The host owns publication of these event records. The handoff performs no queue updates. The unit-1 queue retains its seven columns from section 10b. Durably claiming work and recording completion and cause in the queue are staged for a later schema-migration unit. The host must prevent concurrent or repeated submission of the same completed handoff.

---

## 6b. Fault codes

Every Fault honest-alerts returns is built by `alerts_fault` and carries a `code`, a bounded `category` (`client` or `server`, honest-type section 13.2), a `message`, and a `detail`. The full set of codes, with the category and the condition that raises each:

| Code | Category | Raised when |
|---|---|---|
| `unregistered_message_type` | client | A send names a `message_type` that has no registration in the registered-types store. |
| `message_version_not_registered` | client | A send's `message_version` is not a member of the registered set for its `message_type`. |
| `missing_message_version` | client | A send carries no `message_version`. |
| `invalid_termination` | client | A message's `termination` has fields that do not match its declared `condition`. |
| `invalid_registration` | client | The arriving registration has a malformed message type or an empty version set. |
| `refused_registration` | client | `register_message_type` receives, for an already-registered `message_type`, a declaration that differs from the stored one. The `detail` names the existing declaration and the arriving one. A byte-identical declaration is a no-op success, not this Fault. |
| `registration_write_failed` | server | The registered-types store write fails during `run_register_message_type`. |
| `transaction_active` | client | `begin_send` reports that the connection already has a transaction in progress, in a commit mode that otherwise permits ownership. `run_send` returns before any write and leaves that transaction untouched. `detail.message_id` carries the message ID. |
| `transaction_unavailable` | server | `begin_send` reports that an owned transaction cannot be established, including because the connection's commit mode prevents exclusive ownership, or its state cannot be determined. `run_send` returns before any write, commit or rollback. `detail.message_id` carries the message ID and `detail.detail` the reason. |
| `delivery_message_unavailable` | server | A due delivery has no matching `alert.sent` Message. The Fault carries its delivery ID, expected message ID and the found message ID, if any. |
| `delivery_write_failed` | server | A `write_delivery` reports `DeliveryWriteFailed`; `run_send` rolls back through `rollback_send`, appends nothing, and returns this Fault, with `detail.detail` carrying the writer's reason. |
| `append_failed` | server | `run_send`'s `alert.sent` append through `append_in_transaction` returns an honest-observe Fault; `run_send` rolls back through `rollback_send` and returns this Fault, with no delivery rows committed. `detail.observe` and `detail.observe_detail` carry honest-observe's own `code` and `detail`, including the `sequence_read` stage marker when the event-log sequence read is the cause. |
| `commit_failed` | server | `commit_send` reports a failed commit; `run_send` rolls back through `rollback_send` and returns this Fault by value. A failed commit persists nothing, so no delivery rows and no `alert.sent` are committed. |
| `ack_append_failed` | server | `run_acknowledge`'s `alert.acknowledged` append fails. |
| `unknown_ack_scope` | server | The scope-termination dispatch receives an `ack_scope` the table does not carry. `ack_scope` is bounded at message-build time, so this can only be a program bug, never client input. |
| `unknown_termination_condition` | server | The termination-condition dispatch receives a condition outside its declaration. |
| `invalid_transition` | server | `advance` receives a `(state, event)` pair the lifecycle transition table does not declare. |

The pure registration validator reports the supplied `message_type` and `message_versions` in `invalid_registration` detail, and the full `existing` and `arriving` records in `refused_registration` detail. The message validator reports `message_type` for an unregistered type. Version faults carry `message_type` and `message_version`, which is the absence value for `missing_message_version` and the rejected version for `message_version_not_registered`. The lifecycle `invalid_transition` detail carries `state` and `event`. The acknowledgment-scope and termination-condition dispatch misses carry `accepted` for the declared alternatives and `arrived` for the unmatched value.

When `rollback_send` itself fails on the `delivery_write_failed`, `append_failed` or `commit_failed` path, the returned Fault keeps that code and carries the rollback failure's reason in `detail.rollback` (section 6.1). `detail.rollback` is absent when the rollback succeeds.

A `client` code marks input the caller can correct; a `server` code marks a program or infrastructure fault the caller cannot. honest-alerts returns every one of these as data, by return, never raised.

A successful `write_delivery` returns `{ok: true}` after inserting the row. It leaves the commit to the send transaction. On an `append_failed` Fault, `detail.message_id` is the generated message ID. On an `ack_append_failed` Fault, `detail.message_id` is the supplied message ID and `detail.observe` is the code of the append Fault returned by the emit seam.

The Alerts emit seam is a thin pass-through: honest-observe's emit returns a Fault by value on any failure (including a missing event-log table) and never raises past the seam, so the seam returns honest-observe's Event or Fault unchanged, building no fault and converting nothing.

## 7. Message Lifecycle State Machine

Every message instance has a lifecycle governed by this state machine:

```python
alert_lifecycle = state_machine(
    name    = "alert_lifecycle",
    states  = vocabulary({ "alert_state": {
        "created", "delivered", "read", "acknowledged",
        "actioned", "escalated", "expired", "failed"
    }}),
    events  = vocabulary({ "alert_event": {
        "deliver", "read", "acknowledge", "action",
        "escalate", "expire", "fail"
    }}),
    initial  = "created",
    terminal = ["acknowledged", "actioned", "expired", "failed"],
    transitions = {
        ("created",    "deliver"):    "delivered",
        ("created",    "fail"):       "failed",
        ("created",    "expire"):     "expired",
        ("delivered",  "read"):       "read",
        ("delivered",  "acknowledge"): "acknowledged",
        ("delivered",  "action"):     "actioned",
        ("delivered",  "escalate"):   "escalated",
        ("delivered",  "expire"):     "expired",
        ("read",       "acknowledge"): "acknowledged",
        ("read",       "action"):     "actioned",
        ("read",       "escalate"):   "escalated",
        ("read",       "expire"):     "expired",
        ("escalated",  "acknowledge"): "acknowledged",
        ("escalated",  "action"):     "actioned",
        ("escalated",  "expire"):     "expired",
    }
)
```

State transitions produce events in honest-observe: `alert.delivered`, `alert.read`, `alert.acknowledged`, `alert.actioned`, `alert.escalated`, `alert.expired`, `alert.failed`. These events feed back into the mailbox projection.

The pure helpers in `honest_alerts.lifecycle` take the current message state and explicit host-supplied evidence. `delivery_transition` selects `deliver` from the created state only after a confirmed delivery. Relay acceptance stops blind re-dispatch and preserves its external reference on the transport outcome, while the message state remains unchanged. `delivery_transition` selects `fail` only for a nonempty plan with every planned delivery terminally failed. Pending, accepted and retryable work keep the message open.

`escalation_deadline` adds the rule's window to `sent_at` if the origin is omitted or explicitly `sent`. An explicit `delivered` origin waits for a confirmed delivery time. `timed_transition` selects the next transition from explicit deadlines and an optional valid reply for that tick. At the expiry deadline a valid reply or acknowledgment wins. Escalation is skipped on that expiry tick, and an unreplied message can expire once the clock strictly exceeds the deadline. After the expiry deadline, expiry takes precedence over escalation and replies arriving on the later tick. Escalation is selected from delivered or read.

`lifecycle_event` builds message-correlated event records for terminal delivery failure, expiry and escalation. These helpers return data for the host. Durable claim and finalization remain a later schema-migration unit. In that unit an explicit Alerts orchestrator owns one transaction on a host-supplied connection and append seam, committing or rolling back queue state and delivery outcome event publication together.

---

## 8. send() and send_and_wait()

### 8.1 send()

The primary send function. Fire and forget (with respect to the sender).

```
send(message_type, recipient, payload, opts, context, conn) → SendResult | Fault
```

`opts` is a closed bag of the `Message` fields the caller controls that are not already supplied by the explicit parameters. Every key it may carry is named below, with its type and allowed values drawn from the `Message` schema (section 3.1) and its sub-schemas. `opts` carries no other keys.

| opts key | Type | Allowed values |
|---|---|---|
| `message_version` | String | A member of the `message_type`'s declared closed set of schema versions (section 3.1). The caller passes it; it is never defaulted. |
| `subject_label_id` | String | An i18n label ID for the message subject. |
| `body_label_id` | String? | An i18n label ID for the message body, or null. |
| `channel` | String? | A host-declared delivery boundary name or null to use the routing table. |
| `dom_surface` | String? | `"banner"` \| `"toast"` \| `"modal"` \| `"badge"` \| `"inline"`, or null. |
| `dom_target` | String? | A CSS selector for inline placement, or null. |
| `reply_options` | [ReplyOption]? | A list of declared `ReplyOption` records (section 3.2), or null. |
| `termination` | TerminationSpec | A `TerminationSpec` (section 3.3) naming exactly one of `"ttl"` \| `"acknowledged"` \| `"event"` \| `"never"`. |
| `ack_scope` | String | `"session"` \| `"actor"` \| `"broadcast"` (section 3.4). |

`message_id`, `sender`, `sent_at`, `reply_required`, and `resume_token` are never passed in `opts`. `message_id` and `sent_at` are generated at send time, `sender` is taken from `context`, and `reply_required` with `resume_token` are set by the door that was called: `send()` leaves `reply_required` False, and `send_and_wait()` sets it True and generates the `resume_token` (section 8.3).

Register `order.placed` with version `"v1"` before calling this link. The host supplies `alerts_conn`, and the manifest includes the sender in `sender`.

```python
import honest_alerts
from honest_type import is_fault, link

@link(accepts=order_vocab, emits=order_vocab, boundary=True)
async def notify_order_placed(manifest):
    result = await honest_alerts.send(
        message_type = "order.placed",
        recipient    = { "type": "user", "id": manifest["customer_id"] },
        payload      = {
            "order_id":    manifest["order_id"],
            "total":       manifest["total"],
            "currency":    manifest["currency"],
        },
        opts = {
            "message_version": "v1",
            "dom_surface":  "toast",
            "termination":  { "condition": "ttl", "ttl_seconds": 10 },
            "ack_scope":    "session",
        },
        context = manifest,
        conn = alerts_conn,
    )
    return result if is_fault(result) else manifest
```

### 8.2 send_and_wait()

`send_and_wait` and its reply path are a later unit, not unit 1. Unit 1 declares no `send_and_wait` path: no `send_and_wait` or `run_send_and_wait` function, no reply-subscription reader, no `ReplyResult` or reply-status vocabulary, and no reply-event input side. This section describes the later unit; the paragraphs below stand as its specification.

Sends a message and suspends the coroutine until a reply arrives or the TTL expires. Uses the language's native `async/await` coroutine support. No thread is blocked.

```
send_and_wait(message_type, recipient, payload, opts, context) → Result
```

The result contains:
- `status`: `"replied"` | `"timeout"`
- `option_id`: which reply option the actor chose (if `status = "replied"`)
- `actor_id`: which actor replied
- `payload`: any additional payload attached to the reply

```python
@link(accepts=approval_vocab, emits=approval_vocab, boundary=True)
async def request_manager_approval(manifest):
    result = await honest_alerts.send_and_wait(
        message_type = "approval.requested",
        recipient    = { "type": "role", "id": "manager", "tenant_id": manifest["tenant_id"] },
        payload      = {
            "request_id":      manifest["request_id"],
            "request_summary": manifest["request_summary"],
            "requested_by":    manifest["user_id"],
        },
        opts = {
            "reply_options": [
                { "option_id": "approve", "label_id": "alerts.approve", "style": "primary" },
                { "option_id": "reject",  "label_id": "alerts.reject",  "style": "danger" },
            ],
            "termination": { "condition": "ttl", "ttl_seconds": 86400 },
            "dom_surface": "modal",
        },
        context = manifest,
    )

    IF result["status"] == "timeout":
        RETURN err({ code: "approval_timeout", category: "client" })

    IF result["option_id"] == "reject":
        RETURN err({
            code:     "approval_rejected",
            category: "client",
            message:  result["payload"].get("reason", "No reason given"),
        })

    RETURN ok({ **manifest, "approved_by": result["actor_id"] })
```

### 8.3 Request and Reply Contract

`send_and_wait()` sends a Message with `reply_required` set and a resume token. Its wait is limited by the declared termination TTL. On timeout it returns a successful result with status `timeout`. On a matching reply it returns a successful result with status `replied`, the reply's option ID and actor ID, and its reply payload.

honest-alerts does not import honest-observe for this. `send_and_wait` is handed an injected reply-subscription reader, declared in the honest-alerts module, that yields the matching `alert.replied` event (filtered by event type and `message_id`) or nothing on timeout. The host wires that reader to honest-observe's reply stream; honest-alerts only declares the reader and depends on its contract. When the matching event arrives the coroutine resumes, and no thread is held during the wait. The exact stream contract the host binds the reader to is owned by the send_and_wait unit, which is staged after unit 1.

---

## 9. DOM Actor Surfaces

When the recipient is a `dom` actor, the message is rendered as a visual surface on the live page. The surface type is declared on the message.

| Surface | Description | Default termination |
|---|---|---|
| `banner` | Full-width persistent bar at top of page | `"acknowledged"` or `"event"` |
| `toast` | Transient notification (bottom right) | `"ttl"` (default 5s) |
| `modal` | Blocking overlay requiring response | `"acknowledged"` |
| `badge` | Numeric count on a nav element | Persists until dismissed |
| `inline` | Rendered inside a specific `dom_target` element | `"acknowledged"` |

The DOM actor renders surfaces as HTMX fragments served from the honest-alerts endpoint. The surface HTML is server-rendered; no client-side component is needed.

### 9.1 Reply Handling from DOM

When a message has `reply_options`, the DOM surface renders action buttons. Clicking a button sends an HTMX request to the honest-alerts reply endpoint:

```
POST /api/alerts/{message_id}/reply
Body: { "option_id": "approve", "reply_payload": {} }
```

The reply endpoint:
1. Appends `alert.replied` to honest-observe with the option and actor
2. Appends `alert.acknowledged` for a standard reply, or `alert.actioned` when the chosen option explicitly declares a non-acknowledging action
3. Returns an empty fragment that HTMX uses to remove the surface from the DOM

The pure `reply_events` helper builds these two event records in order. The host supplies the validated option and its explicit acknowledgment or action intent. The option ID alone does not determine intent.

---

## 10. honest-observe Integration

All honest-alerts events flow through honest-observe. The complete event set:

| Event | When |
|---|---|
| `alert.sent` | Message created and queued for delivery |
| `alert.no_route` (planned) | A later unit will add a Fault for the empty routing match. |
| `alert.delivered` | Successfully delivered via a channel |
| `alert.delivery_failed` | Channel delivery failed |
| `alert.read` | DOM actor rendered the message (impression) |
| `alert.replied` | Recipient chose a reply option |
| `alert.acknowledged` | Message acknowledged (scope met) |
| `alert.actioned` | Message actioned (non-acknowledge response) |
| `alert.escalated` | Escalated due to TTL with no acknowledgment |
| `alert.expired` | TTL reached with no acknowledgment |
| `alert.failed` | Delivery failed across all channels |

The `alert.acknowledged` payload is an `AckPayload`, and its fields are named to match that record exactly: `message_id` (the acknowledged message), `actor` (an `ActorRef`, the acknowledging actor), `session` (the acknowledging session, a `SessionId` or `NOTHING`), `acknowledged_at` (the epoch-seconds time the acknowledgment happened), and `reply_payload` (any data attached to the acknowledgment, for example the chosen reply option's payload). The field is `actor`, carrying an `ActorRef`, never `actor_id`; and the field is `session`, never `session_id`. `acknowledged_at` is read at the boundary, by a reader on the input side, and passed in to the pure core; the pure core never calls `now()`. The payload carries no scope word (section 4.1).

These events are available for projections, dashboards, and further message triggers. An `alert.acknowledged` event can itself trigger another message send via an honest-observe projection rule.

---

## 10b. Alerts-owned tables in honest-persist

honest-alerts owns three tables, all in the same honest-persist database as the event log, so that `run_send` can write and append across both inside one transaction (section 6.1). The tables are `alert_routes` (the routing table, section 5), `alert_deliveries` (the delivery queue, section 6.2), and `alert_registered_types` (the message-type registry, section 3b). JSON columns hold the sub-records the schema types already define (`ChannelConfig`, `EscalationRule`, `ActorRef`, the version set), serialized as text, the way the event log holds `payload` as JSON.

```sql
CREATE TABLE alert_routes (
    route_id        TEXT        PRIMARY KEY,
    message_type    TEXT        NOT NULL,   -- supports a trailing wildcard, "system.*"
    sender_type     TEXT,                   -- nullable: match any sender type when null
    channels        TEXT        NOT NULL,   -- JSON, a list of ChannelConfig
    escalation      TEXT,                   -- JSON, an EscalationRule, nullable
    priority        INTEGER     NOT NULL,

    INDEX idx_alert_routes_type (message_type),
)

CREATE TABLE alert_deliveries (
    delivery_id     TEXT        PRIMARY KEY,
    message_id      TEXT        NOT NULL,
    route_id        TEXT        NOT NULL,
    channel         TEXT        NOT NULL,   -- host-declared delivery boundary name
    recipient       TEXT        NOT NULL,   -- JSON, an ActorRef
    deliver_at      INTEGER     NOT NULL,   -- epoch seconds (UTC)
    status          TEXT        NOT NULL,   -- "pending" | "delivered" | "failed"

    INDEX idx_alert_deliveries_due (status, deliver_at),
    INDEX idx_alert_deliveries_message (message_id),
)

CREATE TABLE alert_registered_types (
    message_type        TEXT    PRIMARY KEY,
    message_versions    TEXT    NOT NULL,   -- JSON, the closed set of version strings
)
```

Unlike the event log, these tables are not append-only: `alert_deliveries` has a mutable queue status, with durable claims and finalization staged for the schema-migration unit (section 6.2), and `alert_registered_types` accepts a byte-identical re-registration as a no-op (section 3b.3). honest-alerts exposes a pure schema-manifest function, the honest-alerts twin of honest-observe's `event_log_schema` (honest-observe section 10), that returns these three table manifests as data. It reads no world and takes no argument, because the schema is fixed, and it is reached by import so honest-persist's migration can create the tables from one declared shape. The unit-1 delivery table has the seven columns above. Completion time, external reference, failure cause and accepted-versus-delivered detail travel in the handoff outcomes and event payloads (section 6.2). The boundary and reader functions that touch each table read their columns and table name from this manifest rather than hardcoding them: `write_delivery` against `alert_deliveries`, `read_routes` against `alert_routes`, and `read_registered_type` and `write_registered_type` against `alert_registered_types`.

`run_send` writes the delivery rows to `alert_deliveries` and appends the `alert.sent` row to the event log through `append_in_transaction` on the one DB-API connection, inside the one transaction it acquired through `begin_send`, then commits once through `commit_send`: the rows and the `alert.sent` row commit together or roll back together, and on a Fault from any step (`DeliveryWriteFailed`, an honest-observe append Fault, or a failed `commit_send`) `run_send` rolls back through `rollback_send` and returns the Fault by value. A refused or failed acquisition returns its Fault with no write, commit or rollback (section 6.1).

---

## 11. Configuration

```toml
# honest-alerts.toml

[routing]
table = "alert_routes"         # honest-persist table for routing records
db_id = "primary"

[delivery]
table = "alert_deliveries"     # honest-persist table for delivery queue

[send_and_wait]
default_ttl_seconds = 3600     # 1 hour default for reply waits
```

---

Transport configuration, polling cadence and last-mile endpoints belong to honest-dispatch and its host bindings.

## 12. Conformance

### 12.1 Conformance Levels

| Level | Requirement |
|---|---|
| **Core** | `send()` with DOM channel; mailbox projection; message lifecycle state machine; `alert.*` events in honest-observe |
| **Full** | Core + `send_and_wait()` + escalation rules + routing table |
| **Complete** | Full + handoff across the host-declared transports + multi-recipient broadcast + threshold-triggered sends from honest-observe projections |

### 12.2 Conformance Suite

The conformance suite is `python/honest-alerts/conformance/suite.json`, beside the module and run by its gate. Test cases cover:

- `send()` produces a valid `alert.sent` event with correct envelope
- Mailbox projection returns correct pending messages at a given timestamp
- Termination conditions correctly filter messages from mailbox
- `ack_scope` correctly determines when acknowledgment terminates a message
- Escalation fires after TTL with no acknowledgment
- `send_and_wait()` resumes coroutine on reply event
- `send_and_wait()` returns timeout status when TTL expires with no reply
- DOM surfaces are rendered for pending messages on page load
- Reply endpoint appends correct events and removes DOM surface
