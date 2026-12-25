# honest-DOM: Architecture Specification

**Version:** 0.1 (Draft) **Date:** March 15, 2026 **Status:** Active **Author:** Adam Zachary Wasserman

---

## 1. Purpose and Scope

honest-DOM is the browser DATAOS layer of the Honest Framework. It provides the JavaScript primitives making the DOM the authority on state in honest-framework apps: `collect()`, `apply()`, `observe()`, `on()`, `send()`, and `replay()`.

honest-DOM is a small, pure-function library implementing the DATAOS pattern (DOM As The Authority On State) defined in `honest-state-architecture.md`.

### 1.1 Reference Implementation

honest-DOM has one dependency-free reference module:

**domx** is the canonical vanilla JavaScript module. It ships under 1 KB gzipped with zero runtime dependencies, works with HTMX, vanilla `fetch`, or any other transport, and is available at [domx.software](https://domx.software).

Because we keep the reference module dependency-free, the test suite remains a closed system: every branch is reachable and verifiable from the framework's own code without pulling in unverified third-party libraries. Because UI framework adapters (React, Vue, Svelte) carry third-party dependencies, they belong to the community (§4) rather than the reference tier. The Foundation neither ships nor gates those adapters and makes no conformance claim about them; `domx` is the sole normative reference for the API contract.

### 1.2 What honest-DOM Owns

- The `collect()`, `apply()`, `observe()`, `on()`, `send()`, `replay()` API contract
- The manifest format and read/write shortcut specification
- The HTMX extension for automatic state collection
- The page refresh recovery (cache-and-replay) pattern
- Browser-side event emission via `sendBeacon()` to honest-observe
- `request_id` threading from server responses to browser events
- Conformance requirements for spoke implementations

### 1.3 What honest-DOM Does Not Own

- DATAOS architectural principles — honest-state owns this
- Server-side request handling — honest-py / honest-js
- Theme tokens and CSS custom properties
- Table and component configuration

---

## 2. The API Contract

The complete honest-DOM public API is six functions. All are pure functions or have explicit side effects with documented behavior.

### 2.1 collect(manifest) → state

Reads the current DOM state using a manifest and returns a plain object.

```
collect(manifest) → { [key]: value | [value] | null }
```

**Behavior:**
- For each manifest entry, queries the DOM using the declared selector
- If the selector matches zero elements: the key maps to `null`
- If the selector matches one element: the key maps to the scalar value extracted by `read`
- If the selector matches multiple elements: the key maps to an array of values
- Returns a plain object; never modifies the DOM
- Every call extracts fresh from the current DOM; no caching

The manifest declares the app's user state: its keys name the state fields, and each entry's `selector` identifies the template elements holding that field. Because the shared parser reads templates deterministically, you know the complete set of state fields before the app runs, allowing the gate to enforce the DOM-as-single-store rule (no duplicate copy of user state outside the page) directly from templates at check time (honest-state §3).

**Manifest entry format:**
```javascript
{
    selector: String,        // CSS selector
    read:     String | Function, // read shortcut or custom extractor
    write:    String | Function, // write shortcut or custom writer (for apply())
    watch:    String?,       // explicit event name override for observe()
}
```

**Read shortcuts:**

| Shortcut | Reads |
|---|---|
| `'value'` | `el.value` |
| `'checked'` | `el.checked` |
| `'text'` | `el.textContent` |
| `'attr:name'` | `el.getAttribute('name')` |
| `'data:name'` | `el.dataset.name` |
| Function | `(el) => any` — custom extractor |

### 2.2 apply(manifest, state) → void

Writes a state object back to the DOM using a manifest.

```
apply(manifest, state)
```

**Behavior:**
- For each manifest entry with a `write` shortcut and a present state key, writes the corresponding value to the matching elements.
- With multiple matches and an array value, pairs array entries with elements in query order. Missing array entries leave the corresponding elements unchanged. Extra entries have no matching element and are ignored.
- With multiple matches and a scalar value, writes that value to every match. With one match, passes the complete value to the writer, including an array returned by a custom extractor.
- Entries without a `write` shortcut and entries absent from the state are skipped.
- Does not add or remove elements; only updates existing elements
- Used for page refresh recovery, multi-tab synchronization, and optimistic UI rollback

**Write shortcuts:**

| Shortcut | Writes |
|---|---|
| `'value'` | `el.value = v` |
| `'checked'` | `el.checked = v` |
| `'text'` | `el.textContent = v` |
| `'attr:name'` | `el.setAttribute('name', v)` |
| `'data:name'` | `el.dataset.name = v` |
| Function | `(el, v) => void` — custom writer |

### 2.3 observe(manifest, callback) → unsubscribe

Watches the DOM for changes to elements covered by a manifest and calls a callback when state changes.

```
observe(manifest, callback) → () => void
```

**Behavior:**
- Uses a single shared `MutationObserver` internally; does not create a new observer per call
- Batches callbacks via `requestAnimationFrame` — at most one callback per animation frame regardless of mutation volume
- For `read: 'value'` entries: uses `input` event delegation
- For `read: 'checked'` entries: uses `change` event delegation
- For all other read shortcuts: uses the shared `MutationObserver`
- `watch` override in the manifest entry forces a specific event type
- Returns an unsubscribe function; calling it removes all listeners added by this `observe()` call

**Callback signature:**
```javascript
callback(state)  // called with the result of collect(manifest)
```

### 2.4 on(callback) → unsubscribe

Low-level subscription to raw DOM mutations.

```
on(callback) → () => void
```

**Behavior:**
- Subscribes `callback` to the shared `MutationObserver`
- Callback receives the raw `MutationRecord[]` array
- Returns an unsubscribe function

Use `on()` when you need raw mutation access. Use `observe()` when you want state-level change detection.

### 2.5 send(url, manifest, opts) → Promise\<Response\>

Collects state, caches it to localStorage, and sends it via fetch.

```
send(url, manifest, opts?) → Promise<Response>
```

**Behavior:**
- Calls `collect(manifest)` to get fresh state
- Caches the `{url, state, timestamp}` tuple to `localStorage` under key `domx:lastRequest`
- Sends a POST request with `Content-Type: application/json` and the state as the JSON body
- Returns the fetch `Response` promise

**Security note:** Cached state in localStorage is accessible to any script on the same domain. Do not include passwords, tokens, or sensitive PII in manifests used with `send()`.

### 2.6 replay() → Promise\<Response | null\>

Restores and replays the last cached request on page refresh.

```
replay() → Promise<Response | null>
```

**Behavior:**
- Reads the `domx:lastRequest` entry from localStorage
- If absent, expired (default TTL: 5 minutes), or malformed: returns `null`
- If valid: replays the cached POST request and returns the `Response` promise

**Pattern:**
```javascript
// On page load
const response = await replay()
if (response) {
    // Restore UI from replayed response
} else {
    // Fresh page load — use defaults
}
```

### 2.7 clearCache() → void

Removes the `domx:lastRequest` localStorage entry.

---

## 3. The HTMX Extension

honest-DOM provides an HTMX plugin collecting state automatically before every HTMX request. While the plugin is active, programmers never call `collect()` manually for HTMX interactions.

**Activation:**
```html
<body hx-ext="domx" dx-manifest="appManifest">
    <!-- State is auto-collected and sent with every HTMX request -->
    <button hx-post="/api/search">Search</button>
</body>
```

**Extension behavior:**
1. Intercepts every HTMX `configRequest` event
2. Finds the nearest ancestor with a `dx-manifest` attribute
3. Resolves the manifest by name from the global scope
4. Calls `collect(manifest)` to get fresh state
5. Merges the state into the HTMX request parameters as `_state`

The state is included as a flat JSON string in `_state`. Server-side, honest-py extracts and classifies it via honest-type's `classify()`.

**dx-manifest attribute:**
```html
<!-- Root manifest applied to all HTMX requests -->
<body hx-ext="domx" dx-manifest="appManifest">

<!-- Override manifest for a specific subtree -->
<div dx-manifest="tableManifest">
    <button hx-post="/api/table">Refresh</button>
</div>
```

The nearest ancestor's `dx-manifest` wins, allowing scoped manifests for components holding independent state separate from the global app state.

---

## 4. Framework Adapters (community)

Adapters binding `domx` to a UI framework (React, Vue, Svelte) are community contributions listed in §7. Because each carries its framework as a runtime dependency, the Foundation does not ship, gate, or make conformance claims about them (§1.1).

Every adapter obeys three rules to preserve DATAOS across frameworks:

- **Re-export rather than reimplement:** Re-export `collect`, `apply`, and `observe` from `domx`; `domx` owns the read, write, and observe semantics.
- **Read the DOM through the framework's external-store primitive:** The DOM remains the single source of truth. A React adapter reads through `useSyncExternalStore` (subscribing via `observe` and snapshotting via `collect`) instead of mirroring state into `useState`; Vue (`shallowRef` + `watchEffect`) and Svelte (stores) use their equivalent primitives. If an adapter keeps a second copy of user state in framework state, it violates DATAOS and HC-ST002.
- **Forbid lifecycle hooks:** `useEffect`, `componentDidMount`, `ngOnInit`, and equivalent lifecycle hooks are forbidden (§6, HC-P011). Route subscription and teardown through the external-store primitive's subscribe callback, returning `observe`'s unsubscribe function.

By convention, a React adapter exposes `useDomState(manifest)`, `useDomValue(selector, read)`, `useDomArray(selector, read)`, and `useDomMap(selector, keyRead, valueRead)` as thin wrappers over `collect` on the corresponding manifest. These names are a community convention rather than a framework-gated surface.

---

## 5. Browser Observability

honest-DOM is the browser-side instrumentation layer for honest-observe. It emits events automatically via `navigator.sendBeacon()` to `/api/observe/ingest`. These events land in the same event log as server events and are joined by `request_id`.

No programmer code is required. The bootloader and domx instrument attribute classification, DOM state changes, and HTMX requests and responses automatically.

### 5.1 Browser Event Envelope

Browser instrumentation automatically submits a JSON event envelope to `/api/observe/ingest` through the browser beacon boundary. Application code does not call the emitter.

| Field | Contract |
| --- | --- |
| `event_id` | A fresh UUID per event. |
| `event_type` | The declared browser event type. |
| `event_version` | `1.0`. |
| `timestamp` | ISO-8601 instant from the browser event clock, with the page's clock origin included. |
| `source` | `browser`. |
| `session_id` | The honest-auth session identifier read from its cookie, with no write to that cookie. |
| `request_id` | The most recent stored server request identifier, when available (§5.2). |
| `payload` | The data for the selected event type. |

### 5.2 request_id Threading

The domx HTMX extension's response handler is the single writer of `data-request-id` on the root HTML element. Its input is the response's `X-Request-ID` header. A response carrying an identifier replaces the stored value. A response without the header leaves it intact. Before the first identified response the DOM attribute is absent, and browser events omit the envelope's request ID.

Every subsequent event reads the identifier directly from the DOM. It carries that identifier until an identified response changes it. The extension's declared lifecycle dispatch owns the response observation and browser instrumentation. No additional document listener or module-level mutable copy participates. The shared identifier joins browser and server events without changing either event's source.

### 5.3 Automatic Events

domx emits four event types automatically. See `honest-observe-architecture.md §8.4` for the full payload schemas.

| Event | Emitted when |
|---|---|
| `hf.browser.classify` | Bootloader classifies `h*-` attribute tokens |
| `hf.browser.request` | HTMX request is sent (`htmx:beforeRequest`) |
| `hf.browser.response` | HTMX response arrives (`htmx:afterRequest`) |
| `hf.dom.changed` | `observe()` detects a manifest state change |

**`hf.dom.changed` carries only the changed slots and their new values, never previous values.** The browser keeps no copy of prior state: the DOM holds current state, and the event log already holds prior values. When an event arrives, honest-observe projects the previous value (`from`) from the last recorded value for that slot. The browser therefore sends `{changed_keys, to}`, avoiding any hidden shadow copy of state that DATAOS forbids.

### 5.4 Privacy

In production, browser events carry manifest keys but not values. The event records which slots changed, not what they changed to. Full values are included only in development mode (controlled by server config, communicated to domx via a meta tag).

```html
<!-- Set by server in development mode only -->
<meta name="honest-observe-mode" content="development">
```

domx reads this tag at boot. If absent or not `"development"`, values are omitted from all browser event payloads.

### 5.5 Reload Recovery

A full page reload re-renders the page from the server and discards user state that lived only in the DOM, such as a half-filled form or active filters. To guard against that loss, domx applies the cache-and-restore pattern from `send()`/`replay()` (§2.5–§2.7) on every state change rather than only on server round-trips. Whenever `observe()` detects a manifest change, domx writes the current manifest state to `localStorage` (or a `cookie` when the value must survive a storage-cleared reload). On page load, domx reads that cache and applies it over the freshly rendered page so unsent changes survive the reload. Because the cache is written from the DOM on every change and read only after reload when the previous DOM no longer exists, it acts strictly as a recovery cache (`honest-state-architecture.md §1.2`) and cannot drift into a competing source of truth. The cache uses the same keying and TTL bounds as `replay()`.

---

## 6. Anti-Patterns

These patterns violate DATAOS and are forbidden in honest-framework applications. honest-check HC-P011 flags client-side lifecycle hooks that indicate these patterns.

**Caching extracted state for backend requests:** Extract fresh state immediately before every backend call instead of storing extracted state in a variable and reusing it across calls.

**Hidden state in JavaScript variables:** If you store a copy of DOM state in a JavaScript variable, you create a second source of truth; read directly from the DOM instead.

**Extracting before DOM updates complete:** The HTMX plugin handles timing automatically. For manual `fetch` calls, extract state inside the function sending the request rather than beforehand.

**Bypassing the manifest:** Replace scattered inline `querySelector` calls in business logic with a declared manifest so you explicitly enumerate all user state.

**Using lifecycle hooks:** Lifecycle and listener hooks (`useEffect`, `componentDidMount`, `addEventListener`, `ngOnInit`) indicate imperative DOM manipulation. You should use HTMX attributes and `observe()` for declarative state synchronization, and route framework adapters (§4) through their external-store primitives.

---

## 7. Language Mapping

honest-DOM is a browser-side library implemented in JavaScript or TypeScript.

| Environment | Implementation | Status |
|---|---|---|
| Vanilla JS / HTMX | `domx` | reference implementation |
| React | community adapter | not started |
| Vue | community adapter | not started |
| Svelte | community adapter | not started |

`domx` is the sole reference implementation (§1.1). React, Vue, and Svelte adapters are community contributions, held to the adapter contract in §4: conform to the honest-DOM conformance suite, re-export `collect`, `apply`, and `observe` from `domx` rather than reimplementing them, and read the DOM through the framework's external-store primitive rather than a duplicate store. The Foundation ships and gates none of them.

---

## 8. Conformance

### 8.1 Conformance Levels

| Level | Requirement |
|---|---|
| **Core** | `collect()`, `apply()`, `observe()` pass the conformance suite with all read/write shortcuts |
| **Full** | Core + `on()` + `send()` + `replay()` + HTMX extension |
| **Observable** | Full + `sendBeacon` event emission + `request_id` threading + all four automatic event types |

`Observable` is the top level: it is the whole DATAOS surface the Foundation ships and gates. Framework adapters (§4) add no conformance level of their own — an adapter conforms by re-exporting a conformant `domx`.

### 8.2 Conformance Suite

The conformance suite is `javascript/honest-dom/conformance/suite.json`, beside the module and run by its gate. Its cases are language-agnostic data, so a Vue or Svelte adapter proves conformance by running the same file. Test cases run in a browser environment (jsdom or real browser) and cover:

- `collect()`: all read shortcuts, multi-element selectors, missing selectors returning null
- `apply()`: all write shortcuts, partial state application, missing write keys skipped
- `observe()`: fires on attribute change, text change, input event, checked event; batches via rAF; unsubscribe stops firing
- `send()`: caches to localStorage before fetching; sends correct Content-Type
- `replay()`: restores from cache; returns null when expired or absent
- HTMX extension: state is merged into HTMX request parameters; nearest `dx-manifest` wins
- Round-trip: `apply(manifest, collect(manifest))` leaves each matched element unchanged, including distinct values returned for a multi-element selector.

### 8.3 Reference Implementation Status

The reference implementation is `domx`. It is at the `Full` level — Core plus `on`, `send`, `replay`, and the HTMX extension — with `Observable` (browser-event emission, `request_id` threading, all four automatic events) in progress.

| Implementation | Core | Full | Observable |
|---|---|---|---|
| `domx` | ✅ | ✅ | in progress |
