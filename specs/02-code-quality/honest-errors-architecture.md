# honest-errors: Architecture Specification

**Version:** 0.2 | **Status:** Active | **Author:** Adam Zachary Wasserman

---

## 1. Purpose and Scope

`honest-errors` is the Honest Framework's module for error cadence. It normalizes raw payloads (JavaScript errors from the browser or Python exceptions from the server) into one canonical `ExceptionReport` and runs the caller's declared cadence for that report. You specify four choices in that cadence: whether to respond, whether to return the report or a bare acknowledgement, whether to show it once or hold it for a fixed period, and whether to show it immediately or on a schedule. Downstream modules handle external I/O: `honest-observe` logs the report as an event, and `honest-alerts` delivers any due notification.

`honest-errors` owns three artifacts: the canonical report shape, the caller's cadence schema, and the persisted cadence store inside the module. A host hook catches a raw error and calls `capture` with the payload and a cadence. `capture` normalizes the payload, advances the module's persisted cadence store, and returns one `CaptureResult` carrying the report, the caller response, and any due display actions. `honest-observe` reads the report from `CaptureResult`, and `honest-alerts` delivers the due actions from it.

### 1.1 The abstract requirement

> *A failure becomes one canonical report. The caller declares, as data, how that failure is handled. honest-errors holds the resulting cadence as its own state, mutated in one place and persisted so a held or scheduled display survives a restart.*

`honest-errors` turns error handling into two data records: a normalized report and a persisted cadence declared by the caller. `honest-observe` and `honest-alerts` handle recording and delivery at their own boundaries.

### 1.2 The declarative surface

Instead of calling step functions or threading cadence records across calls, callers pass a raw payload and a declarative `Cadence` record to `capture`. `Cadence` is a **chain of typed action parameters**: we declare every supported action as a named, typed field carrying either a typed spec or an explicit `Absent` value. Because `Cadence` uses a closed, finite set of fields, programmers can inspect the `Cadence` type to see every action `honest-errors` offers, unlike an open, untyped action list.

Your `Cadence` answers four questions:

1. Should `honest-errors` return a response, or is normalizing and recording enough?
2. When you want a response, should `honest-errors` return the full report or a bare acknowledgement?
3. Should the UI show the alert once, or hold it for a fixed duration?
4. Should the UI show it immediately, or schedule it for later?

Questions 1 and 2 configure the **response**, and questions 3 and 4 configure the **display** duration and timing.

### 1.3 Which bug categories this eliminates (poka-yoke)

| Decision | Bug category made impossible |
|---|---|
| One `ExceptionReport`, two normalizers | Divergent error shapes between JS and server paths; downstream code branching on source |
| Callers declare cadence as typed action parameters | Handling logic drifting silently inside the module; environments silently receiving no policy |
| Each action parameter carries an explicit `Absent` | Omitted actions mistaken for forgotten ones; untested regions created by implicit defaults |
| `honest-errors` owns cadence storage with one mutator | Competing writers mutating the same display slots |
| Persisted cadence storage | Held or scheduled displays lost across restarts |
| Closed vocabularies (severity, environment, response mode) and bounded unions | Free-string states that cannot be enumerated or exhaustively tested |
| Callers pass environment, timestamp, and `now` as arguments | Hidden environment reads, wall-clock calls, or sends buried inside pure policy code |

### 1.4 Relationship to honest-observe and honest-alerts

`honest-errors` owns the `capture` boundary, the cadence schema, and the persisted cadence store. `honest-observe` and `honest-alerts` consume the `CaptureResult` returned by `capture`, and `honest-errors` depends on neither module.

| Consumer | What it reads from `CaptureResult` |
|---|---|
| **`honest-observe`** | Reads `report` and writes the normalized `ExceptionReport` to the event log, owning the envelope, sequence number, and storage. |
| **`honest-alerts`** | Reads `actions` (immediate or newly due scheduled items) and delivers each over its transport channel. |

### 1.5 What honest-errors does not cover

- **Recording reports:** `honest-observe` writes events to the log; `honest-errors` never logs.
- **Delivering notifications:** `honest-alerts`'s supervisor delivers alerts over channels; `honest-errors` never sends.
- **Reading environment variables or wall clocks:** Callers pass `environment`, `timestamp`, and `now` explicitly; `honest-errors` never calls `os.getenv` or reads system clocks inside policy code.
- **Installing error hooks:** `honest-errors` exposes `capture`, while the host installs `window.onerror`, HTTP error handlers, or `@catch_at_boundary` to catch raw exceptions and invoke `capture`.

---

## 2. The Report IR

We define all IR records as `TypedDict` types without classes or methods.

```
JSErrorPayload = {
    message, source, lineno, colno, stack, url, user_agent, timestamp: ...,
    context: dict,
}

PythonExceptionPayload = {
    exception_type, message, tb_file, tb_line, tb_function, traceback: ...,
    context: dict,
}

ExceptionReport = {
    exception_type: String,
    message:        String,
    severity:       String,    # one of SEVERITIES
    environment:    String,    # one of ENVIRONMENTS
    file:           String,
    line:           Integer,
    function:       String,
    traceback:      String,
    context:        dict,
    timestamp:      String,    # ISO-8601, supplied by the caller
}
```

Both payload formats collapse into one `ExceptionReport` so `honest-observe` and `honest-alerts` remain source-agnostic.

### 2.1 Bounded vocabularies

```
SEVERITIES      = { debug, info, warning, error, critical }   # closed set
ENVIRONMENTS    = { development, production, test }            # closed set
RESPONSE_MODES  = { returned, acknowledged }                  # closed set
PAYLOAD_SOURCES = { js, py }                                  # closed set — which normalizer `capture` selects
```

Hosts pass a `source` from `PAYLOAD_SOURCES` into `capture`: `js` selects `classify_js_payload` and `py` selects `classify_py_payload`. Passing any `source` outside `PAYLOAD_SOURCES` returns an `unknown_source` fault (§6).

We declare all four vocabularies as closed frozensets rather than free-form strings. `honest-test` enumerates them exhaustively, and `honest-check` treats them as closed discriminant sets.

---

## 3. Normalization

```
classify_js_payload(payload, environment, timestamp) -> ExceptionReport | Fault
classify_py_payload(payload, environment, timestamp) -> ExceptionReport | Fault
```

Under the framework's fault-by-return convention, each normalizer returns either an `ExceptionReport` or a `Fault` as a bare union. The normalizer returns `Fault` as a plain record carrying at least `code` and `message`—never raised and never wrapped in an envelope—so callers recognize it directly by shape.

Callers supply `environment` and `timestamp` as explicit arguments because the catching boundary already holds both values; normalizers never read `os.getenv` or the system clock.

Each normalizer checks the raw payload for every required key of its shape and returns `Fault(code="malformed_payload", ...)` when any required key is absent. Only `context` is optional. `classify_py_payload` always sets severity to `error`. `classify_js_payload` derives severity with a single predicate instead of an `if`/`elif` chain: if the message contains `critical` (case-insensitive), it returns `critical`; otherwise it returns `error`.

`classify_py_payload` reads `exception_type` from the Python exception type name and `function` from the traceback. Because browser payloads omit both fields, `classify_js_payload` sets `exception_type` to `Error` and `function` to `""`.

---

## 4. The Cadence Declaration

Callers describe handling with `Cadence`, a chain of typed action parameters where each parameter holds either a typed record or an explicit `Absent` sentinel.

```
ResponseSpec = { mode: ResponseMode }           # ResponseMode in RESPONSE_MODES
Duration     = Once | Period                     # bounded union
Period       = { seconds: Integer }
Timing       = Immediate | Scheduled             # bounded union
Scheduled    = { at: String }                    # ISO-8601
DisplaySpec  = { duration: Duration, timing: Timing }

Cadence = {
    respond: ResponseSpec | Absent,              # Q1 present/absent, Q2 the mode
    display: DisplaySpec | Absent,               # Q3 the duration, Q4 the timing
}
```

- **`respond`:** Pass `Absent` when normalizing and recording are sufficient. Pass a `ResponseSpec` to specify whether `capture` returns the normalized report (`returned`) or a bare acknowledgement (`acknowledged`).
- **`display`:** Pass `Absent` to suppress UI display. Pass a `DisplaySpec` to set `duration` (`Once` or `Period` in seconds) and `timing` (`Immediate` or `Scheduled` for a later ISO-8601 timestamp).

Because callers pass an explicit `Absent` rather than relying on implicit defaults, `honest-test` exercises omitted actions as an explicit bounded case.

### 4.1 Presets and the naming sugar

When you want a common handling policy, pass a named preset instead of writing a full `Cadence`.

```
PRESET_NAMES = { silent, acknowledge, report_back, notify }   # closed set

PRESETS = {
    silent:      { respond: Absent,         display: Absent },
    acknowledge: { respond: {acknowledged}, display: Absent },
    report_back: { respond: {returned},     display: Absent },
    notify:      { respond: {acknowledged}, display: {Once, Immediate} },
}

resolve_cadence(arg: unknown) -> Cadence | Fault
```

`PRESETS` maps each closed `PresetName` in `PRESET_NAMES` to a full `Cadence` via a lookup table, so you add or adjust presets by editing table data rather than control flow. `resolve_cadence` passes a valid `Cadence` through unchanged and resolves a `PresetName` via `PRESETS`. When you pass an unrecognized preset name, `resolve_cadence` returns `Fault(code="unknown_preset", ...)` listing every accepted name.

When you pass a malformed cadence (missing fields, unknown action tags, or mismatched arm values), `resolve_cadence` returns an `invalid_cadence` `Fault` naming the field and expected shape. The input recognizer classifies preset names, valid `Cadence` records, and invalid inputs before any typed cadence step runs. Callers always select the preset explicitly; `honest-errors` never infers a preset from environment variables or hidden inputs.

---

## 5. The Cadence State and Its Single Mutator

Displays held for a period or scheduled for later require persistent state owned by `honest-errors`. Callers never thread this record and nothing reads it from globals; `honest-errors` persists it so held and scheduled displays survive restarts.

```
DisplayStatus = Showing | Pending                # bounded union: showing now, or scheduled and not yet due
LiveDisplay   = { key: DedupKey, status: DisplayStatus, until: String | Absent, due: String | Absent, report: ExceptionReport }
DedupKey      = { exception_type, file, line }
CadenceState  = { live: list<LiveDisplay> }
```

`DedupKey` identifies a display by `(exception_type, file, line)`. `add_display` skips adding a duplicate entry whenever a key is already live, preventing the same error from stacking multiple active displays.

**The orchestrator is the single mutator of `CadenceState`.** Pure helpers compute the next state and due actions from the current `CadenceState`, the new `ExceptionReport`, the `Cadence`, and `now` without mutating inputs:

```
advance_cadence(state, report, cadence, now) -> (CadenceState', list<DisplayAction>)
```

`advance_cadence` and its pure helpers return a fresh `CadenceState'` instead of mutating their arguments. They expire entries whose `until <= now`, release `Pending` entries whose `due <= now`, and add any new entry requested by `cadence`. The orchestrator commits `CadenceState'` as the module's sole persisted state and returns the `DisplayAction` list for `honest-alerts`, upholding the single-mutator law (`honest-state-architecture.md` §1.2).

`advance_cadence` releases each `Pending` entry once, at or after its `due` timestamp, transitioning its status to `Showing` and clearing `due`. When it releases a legacy entry lacking a stored `report`, it records `released_schedule: true` to distinguish it from older immediate `Once` markers. `Showing` entries—including older records carrying a legacy `due` timestamp—emit no further release action.

An immediate `Once` display emits one `show` action for the current capture and creates no live entry. A genuinely live entry with the same `DedupKey` still suppresses the new display; without one, a later capture of the same error emits its own `show` action. Older versions persisted an immediate `Once` marker as `Showing` with `Absent` `until`, `due`, and `report` and no `released_schedule` flag; `advance_cadence` removes that legacy marker and emits a `hide` action (with its key and `Absent` report) before releasing or adding displays. Any `Showing` entry carrying a deadline, a legacy `due` time, or an original report continues to suppress matching keys.

On first use, when no persisted record exists yet, the loader returns an empty state (`{ live: [] }`) instead of a fault so the first capture starts cleanly.

```
DisplayAction = { key: DedupKey, report: ExceptionReport | Absent, kind: ActionKind }
ActionKind    = show | hide | send              # closed set
```

New live entries retain their original normalized `ExceptionReport`. Scheduled `show` and timed `hide` actions return the report stored on that entry, even when a later capture concerns a different error. Legacy entries without a stored report still identify their `DedupKey` and emit an explicit `Absent` report.

`honest-errors` computes each `DisplayAction` and `honest-alerts` delivers it: expiring a held display emits `hide`, releasing a scheduled display emits `show` (plus `send` when its cadence also notifies over a channel), and adding a new immediate display emits `show`.

---

## 6. The Capture Boundary and Its Result

Host hooks invoke `capture` with a raw payload and receive a single `CaptureResult` or `Fault` for downstream consumers.

```
capture(source, payload, environment, timestamp, cadence, now, update_state) -> CaptureResult | Fault
# CaptureResult { report, response, actions }
```

The host passes `update_state`, an atomic persistence boundary. `update_state` takes a pure transition from `CadenceState` to `{ state, result }`, runs it against the current persisted state (or an empty state on first use), and commits the new state before returning. When commit fails, `update_state` returns its own `Fault` and leaves persisted storage unchanged; `capture` propagates that `Fault` unchanged and publishes a result only after commit. `honest-errors` opens no store itself.

`capture` delegates the raw payload to `handle_failure`. `handle_failure` resolves the preset with `resolve_cadence`, then runs a chain via the `honest-type` §12 executor. That chain normalizes the payload for `source`, builds the caller `response` from `respond`, and calls `advance_cadence` to update cadence state and collect due `actions`. Because the chain executor detects any returned `Fault` and short-circuits automatically, `handle_failure` writes no guard clauses: `malformed_payload`, `unknown_source`, `unknown_preset`, and `invalid_cadence` faults halt the chain before `update_state` runs and return directly. On success, the chain returns `CaptureResult`. `honest-errors` never raises exceptions; hosts decide how to handle returned faults.

```
response: the normalized report when respond.mode is returned,
          an Acknowledgement { captured: bool } (captured = true) when it is acknowledged,
          Absent when respond is Absent.
```

Callers read `response` synchronously, `honest-observe` reads `result.report`, and `honest-alerts` reads `result.actions`. `honest-errors` omits `CadenceState` from `CaptureResult` because the module owns and persists it internally.

---

## 7. Conformance Requirements

A spoke's `honest-errors` implementation is conformant if and only if it satisfies all eight requirements:

1. **One report shape:** Both `classify_js_payload` and `classify_py_payload` produce the `ExceptionReport` of §2 with identical field decomposition.
2. **Faults as data, by return:** Every fallible function returns its success value or a bare `Fault` union (never raised, never wrapped in an envelope) carrying at least `code` and `message`. `classify_js_payload` and `classify_py_payload` return `ExceptionReport | Fault` (`malformed_payload`); `resolve_cadence` returns `Cadence | Fault` (`unknown_preset` or `invalid_cadence`); `capture` and `handle_failure` return `CaptureResult | Fault` (`malformed_payload`, `unknown_source`, `unknown_preset`, `invalid_cadence`, or a persistence-boundary `Fault`).
3. **No hidden I/O:** Policy functions never read environment variables, wall clocks, or external sources; callers pass `environment`, `timestamp`, and `now` explicitly.
4. **Caller-declared cadence:** Callers pass a typed `Cadence` record (or preset) where every action parameter is either a typed value or explicit `Absent`; `honest-errors` never infers policies from hidden globals.
5. **Bounded vocabularies and unions:** `SEVERITIES`, `ENVIRONMENTS`, `RESPONSE_MODES`, and `PAYLOAD_SOURCES` are closed frozensets matching §2.1, and `Duration`, `Timing`, `DisplayStatus`, and `ActionKind` are bounded unions.
6. **Single owned, persisted cadence state:** `honest-errors` persists `CadenceState` across restarts and mutates it in exactly one place—the orchestrator applying returns from pure `advance_cadence`—with no pure function mutating it and no caller threading it.
7. **No delivery or recording:** `honest-errors` never writes logs (`honest-observe`) and never delivers notifications (`honest-alerts`).
8. **Boundary capture with chain composition:** Raw payloads enter through `capture`; `handle_failure` runs normalize, respond, and advance via the `honest-type` §12 chain executor (short-circuiting on returned `Fault` with no guard clauses) and returns one `CaptureResult | Fault` consumed directly by downstream modules.

You can find the cross-tier test-of-record in `specs/honest-conformance-suite.md`.
