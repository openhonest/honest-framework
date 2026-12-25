# honest-page: Architecture Specification

**Version:** 0.1 (Draft) **Date:** March 2026 **Status:** Active **Author:** Adam Zachary Wasserman

---

## 1. Purpose and Scope

honest-page defines the structural contract for an honest-framework HTML page. It connects honest-type, honest-DOM, honest-alerts, and honest-py at the page boundary, where a typed server request becomes rendered HTML and user interaction becomes a typed server request again.

Rather than acting as a component or layout engine, honest-page specifies the declared set of surfaces, template slots, and wiring conventions every honest-framework app must provide so compliant hosts can mount honest-framework modules.

### 1.1 What honest-page Defines

- The required page surfaces: header, main, footer, and three notification zones
- The bootstrap sequence for HTMX and honest-DOM
- The manifest declaring application state
- The token contract of CSS custom properties for base layout
- The SSE wiring contract for honest-alerts
- The server context variables expected by the base template
- Reference resolution for rendered surfaces: every `hx-*` target and `{% include %}` must resolve to a mounted route or existing template, verified at the gate by honest-check HC-REF (framework spec, "Every reference resolves, or the gate stops")
- Conformance requirements for spoke modules

### 1.2 What honest-page Does Not Define

- Visual design, colors, or typography — declared as CSS custom properties, resolved by the host
- Visual assembly of component layout within main — out of scope for this standard; the FOSS layout primitives are defined here
- Dynamic theme authoring and visual token management — out of scope for this standard. FOSS theming pairs honest-page's `--ht-` base tokens and `light-dark()` (§7) with each component's `var()` fallback defaults and the runtime's merged token contract (honest-components §6.4)
- Authentication surfaces — honest-auth owns login, session expiry, and access denial rendering
- Navigation structure — application-specific

### 1.3 The Reference Implementation

You will find the reference module in `python/templates/base.html`, `python/templates/page.html`, the composition root `python/app.py`, and the token stylesheet `python/static/theme.css`, shipped together by honest-page as one installable package (§12). Whenever the reference module disagrees with this spec, this spec takes precedence.

---

## 2. Required Surfaces

A conformant honest-page must provide exactly these surfaces, identified by their `id` attributes. No surface may be omitted. Surfaces may be empty; they may not be absent.

### 2.1 Surface Registry

| Surface ID | Element | Purpose |
|---|---|---|
| `honest-header` | `<header>` | Application navigation and identity |
| `honest-main` | `<main>` | Primary page content; HTMX fragment target |
| `honest-footer` | `<footer>` | Secondary navigation and legal text |
| `honest-alerts-banners` | `<div>` | Persistent full-width notification bar; renders `banner` surface messages |
| `honest-alerts-toasts` | `<div>` | Transient overlay notifications; renders `toast` surface messages |
| `honest-alerts-modal` | `<div>` | Blocking overlay; renders `modal` surface messages requiring a reply |

### 2.2 Surface Placement

Surfaces must appear in this document order:

1. `honest-alerts-banners` — immediately after `<body>`, before `honest-header`
2. `honest-header`
3. `honest-alerts-toasts` — immediately after `honest-header`
4. `honest-main`
5. `honest-footer`
6. `honest-alerts-modal` — immediately before `</body>`, after `honest-footer`

Banners appear above the header because they are page-level alerts that supersede normal chrome. Toasts appear after the header because they float in the lower-right corner and must not occlude navigation. The modal appears last so it renders above all other content in stacking order.

### 2.3 Surface Rendering

`honest-alerts-banners`, `honest-alerts-toasts`, and `honest-alerts-modal` are honest-alerts SSE targets. They must carry the SSE wiring described in section 4. They must not contain static content at page load time; honest-alerts populates them at runtime.

`honest-header`, `honest-main`, and `honest-footer` are template blocks. They must be overridable by child templates.

---

## 3. Bootstrap Sequence

Every honest-page must load its dependencies in this exact order; if you load them out of order, runtime behavior is undefined.

```
1. CSS (in <head>)
   - theme.css (CSS custom properties)
   - Application styles

2. HTML body renders

3. Scripts (end of <body>, before </body>)
   - htmx.js
   - htmx-ext-sse.js       (Server-Sent Events extension)
   - domx.js               (honest-DOM client library)
   - Application manifest  (the appManifest declaration)
   - Application scripts
```

### 3.1 HTMX Version Contract

HTMX 2.x is required; HTMX 1.x is incompatible with this spec. Because HTMX 2.x ships `hx-ext="sse"` as a separate package, you must load it explicitly.

Pin exact versions in production, because the CDN URLs in the reference module exist for development convenience only.

### 3.2 domx Activation

You activate domx by placing `hx-ext="domx"` on `<body>`, instructing HTMX to invoke domx's `configRequest` handler before every outgoing request.

The `dx-manifest` attribute on `<body>` declares the name of the application manifest variable. The Page bundle serves `/static/domx.js` and registers the honest-DOM HTMX extension. domx resolves the named manifest from the browser global object, calls `collect(manifest)`, and adds the resulting state as the HTMX `_state` parameter. HTMX sends that parameter in the query string for GET and in the form body for POST.

```html
<body hx-ext="domx" dx-manifest="appManifest">
```

Both attributes are required. `hx-ext="domx"` without `dx-manifest` means no state is collected. `dx-manifest` without `hx-ext="domx"` has no effect.

---

## 4. honest-alerts SSE Wiring

Each notification surface connects to the honest-alerts SSE stream via the HTMX SSE extension. The stream endpoint authenticates via the honest-auth session cookie; no explicit credentials are required in the template.

### 4.1 Connection Contract

All three surfaces connect to the same SSE endpoint: `/api/alerts/stream`. They filter to different event types via `sse-swap`.

```html
<!-- Banners: persistent, full-width, page-level notices -->
<div id="honest-alerts-banners"
     hx-ext="sse"
     sse-connect="/api/alerts/stream"
     sse-swap="alert:banner"
     hx-swap="afterbegin">
</div>

<!-- Toasts: transient, auto-expiring notifications -->
<div id="honest-alerts-toasts"
     hx-ext="sse"
     sse-connect="/api/alerts/stream"
     sse-swap="alert:toast"
     hx-swap="afterbegin"
     aria-live="polite"
     aria-atomic="false">
</div>

<!-- Modal: blocking overlay requiring explicit reply -->
<div id="honest-alerts-modal"
     hx-ext="sse"
     sse-connect="/api/alerts/stream"
     sse-swap="alert:modal"
     hx-swap="innerHTML"
     role="dialog"
     aria-modal="true">
</div>
```

### 4.2 SSE Event Types

The honest-alerts stream emits events of these types. The `sse-swap` value on each surface selects which events it receives.

| Event type | Target surface | `hx-swap` | Behavior |
|---|---|---|---|
| `alert:banner` | `honest-alerts-banners` | `afterbegin` | New banners prepend; existing banners remain until dismissed or expired |
| `alert:toast` | `honest-alerts-toasts` | `afterbegin` | New toasts prepend; they auto-remove after their TTL |
| `alert:modal` | `honest-alerts-modal` | `innerHTML` | Modal content replaces; only one modal is active at a time |
| `alert:clear` | (handled by domx) | — | Removes a specific message by ID from any surface |

### 4.3 SSE Keep-Alive

The `/api/alerts/stream` endpoint must emit a keep-alive comment (`: keep-alive\n\n`) at minimum every 30 seconds to prevent proxy and load balancer timeout, as implemented in the reference module.

### 4.4 Unauthenticated Users

When no valid session exists, `/api/alerts/stream` returns HTTP 204 No Content, and HTMX's SSE plugin treats it as an empty stream with no error shown. honest-auth delivers login prompts rather than honest-alerts.

### 4.5 Registering a Custom Source

The three notification surfaces are honest-alerts targets by default (§2.3), but honest-page does not reserve the SSE stream for honest-alerts alone. A module registers its own source against one declared surface through a hook honest-page exposes, naming a surface, the event type it emits, and the source. honest-page resolves the surface against the surface registry (§2.1), rejects any undeclared surface before registration, and records the exact surface ID, markup slot, event type, and source. The reference Page factory mounts the endpoint and passes the request and a snapshot of registrations to the supplied Alerts stream door. That door authenticates the session and owns SSE delivery, including keep-alives. With no stream door configured, the endpoint answers 204 and invokes no sources.

Because the hook acts as a dependency door, each registering module declares its dependency on honest-page and the hook door rather than honest-page listing custom modules, keeping the page contract fixed as you add modules. Each entry in the surface registry specifies the markup slot where a registered source's HTML lands.

---

## 5. Application State Manifest

The application manifest declares which DOM elements hold user state. domx calls `collect(appManifest)` before every HTMX request and includes the result as `_state` in the request body.

### 5.1 Declaration Contract

You must declare a global JavaScript variable named `appManifest` before any HTMX requests fire, ideally inside a template block named `manifest` immediately after loading domx.

```javascript
const appManifest = {
    search:   { selector: '#search-input', read: 'value' },
    filters:  { selector: '.filter-tag',   read: 'data:value' },
    sort:     { selector: '#sort-control', read: 'data:order' },
}
```

An empty manifest is valid and required: `const appManifest = {}`. After the manifest block, the reference base template publishes that binding as `globalThis.appManifest`. Publish named subtree overrides on the same global object; if `appManifest` is missing, domx raises an error because it cannot resolve the variable declared in `dx-manifest`.

### 5.2 Manifest Scope

`dx-manifest="appManifest"` on `<body>` applies to all HTMX requests on the page. You may override it on a child element with a local `dx-manifest` attribute applying to all requests inside that subtree, where the nearest ancestor with `dx-manifest` wins. Scoped attributes let independent components collect their own state separately from the global manifest.

### 5.3 Server-Side Manifest Receipt

The server receives the collected manifest as `_state` in the request body (POST) or as a query parameter (GET). The honest-py intake middleware deserializes `_state` and merges its classified slots into `request.state.manifest` alongside the route's own classified parameters.

---

## 6. Server-Side Context Variables

The base template expects these variables from the server. All are optional with defaults; none are required.

| Variable | Type | Default | Description |
|---|---|---|---|
| `app_name` | String | `"Honest App"` | Application name shown in title and header |
| `page_title` | String | `"Page"` | Page-specific title prepended to app_name |
| `lang` | String | `"en"` | BCP 47 language tag for `<html lang="">` |
| `theme` | String | `"auto"` | Initial theme: `"light"`, `"dark"`, or `"auto"` |
| `request_id` | String | `""` | Request correlation ID for `X-Request-ID` header |

Child templates may declare additional context variables for their own blocks. The base template does not validate or reject unknown context variables.

---

## 7. CSS Custom Property Contract

honest-page defines a minimum token set every conformant spoke must provide. These tokens govern base page layout only (surfaces, spacing, and typography), while individual components declare their own tokens.

### 7.1 Required Token Namespaces

The [Page token manifest](../../python/honest-page/src/honest_page/static/tokens.json) is the canonical, closed set of shared `--ht-*` names. Components validates its `uses` entries against that set. The shipped `theme.css` declares each listed name once on `:root` and provides its value. The categories below describe the published names.

**Color:**
```
--ht-color-bg-primary        Page background
--ht-color-bg-secondary      Surface background (cards, panels)
--ht-color-bg-surface        Elevated surface background

--ht-color-text-primary      Body text
--ht-color-text-secondary    Secondary text
--ht-color-text-muted        Disabled and placeholder text

--ht-color-border            Default border
--ht-color-border-strong     Emphasized border

--ht-color-accent            Interactive element highlight
--ht-color-accent-text       Text on accent background

--ht-color-success           Success state
--ht-color-warning           Warning state
--ht-color-danger            Error and destructive state
--ht-color-info              Informational state
```

**Spacing:**
```
--ht-space-xs    0.25rem
--ht-space-sm    0.5rem
--ht-space-md    1rem
--ht-space-lg    1.5rem
--ht-space-xl    2rem
--ht-space-2xl   3rem
```

**Typography:**
```
--ht-font-sans         System sans-serif stack
--ht-font-mono         System monospace stack

--ht-font-size-sm      0.875rem
--ht-font-size-md      1rem
--ht-font-size-lg      1.125rem
--ht-font-size-xl      1.25rem
--ht-font-size-2xl     1.5rem
```

**Radius:**
```
--ht-radius-sm     0.25rem
--ht-radius-md     0.5rem
--ht-radius-lg     0.75rem
--ht-radius-pill   999px
```

### 7.2 Token Value Contract

Every **colour** token must use `light-dark()` to supply both light and dark values, serving as honest-page's sole dark-mode mechanism with no JavaScript dark-mode logic in the base page layer.

Because `light-dark()` resolves to a `<color>`, use it only on colour tokens; spacing, typography, and radius tokens are plain values invariant across colour schemes, and the browser rejects any length wrapped in `light-dark()` as invalid CSS.

```css
:root {
    color-scheme: light dark;
    --ht-color-bg-primary: light-dark(#ffffff, #0a0a0c);
}
```

The `color-scheme: light dark` declaration on `:root` is required. Without it, `light-dark()` values do not resolve correctly in all browsers.

### 7.3 Dark Mode Switching

honest-page supports three theme modes, controlled by the `data-theme` attribute on `<html>`:

| `data-theme` value | Behavior |
|---|---|
| absent | Follows OS preference via `@media (prefers-color-scheme)` |
| `"light"` | Forces light mode regardless of OS preference |
| `"dark"` | Forces dark mode regardless of OS preference |

The root selectors for light and dark declare their respective CSS color schemes, and when a user selects auto, the host removes `data-theme` so CSS resolves every token in all modes.

The host's preference boundary retains the user's choice in local storage under `honest-theme` and restores an explicit light or dark choice before first paint, leaving `data-theme` absent when no explicit choice is saved. The host uses local storage on the base page solely to restore this preference; the base stylesheet and templates ship no JavaScript to select or resolve color schemes.

### 7.4 Page Layout

The base page uses CSS Grid on `<body>` with three named areas:

```css
body {
    display: grid;
    grid-template-rows: auto 1fr auto;
    grid-template-areas:
        "header"
        "main"
        "footer";
}
```

`honest-header` maps to `header`, `honest-main` maps to `main`, `honest-footer` maps to `footer`. The notification surfaces (`banners`, `toasts`, `modal`) are positioned outside the grid flow:

- `honest-alerts-banners`: `position: sticky; top: 0` — stays visible during scroll
- `honest-alerts-toasts`: `position: fixed; bottom: ...; right: ...` — always in corner
- `honest-alerts-modal`: `position: fixed; inset: 0` — covers full viewport

---

## 8. Template Block Contract

A conformant base template must define these blocks. Child templates extend base.html and override blocks as needed.

| Block | Required | Default content | Purpose |
|---|---|---|---|
| `title` | No | `app_name` | `<title>` content |
| `styles` | No | empty | Additional CSS in `<head>` |
| `header` | No | `<nav>` with app_name link | Content of `honest-header` |
| `nav` | No | empty | Navigation links inside the default header nav |
| `content` | Yes | empty | Content of `honest-main` |
| `footer` | No | empty | Content of `honest-footer` |
| `manifest` | No | `const appManifest = {}` | appManifest declaration |
| `scripts` | No | empty | Page-specific scripts |

Child templates must override `content`; if you leave `content` empty, the server renders a valid but blank main area.

---

## 9. Route Map

Every app declares a **route map**—a declarative mapping from `(method, path)` pairs to the chain each route executes—so tools can inspect request-to-chain bindings directly from source without executing handler bodies.

Both the runtime and the gate read this single map. At runtime, the framework registers a handler per entry so intake classifies the request (§5.3, §10.3) and passes the manifest to the named chain. At check time, the gate follows the route map to derive each chain's boundary vocabulary (honest-check-architecture.md §4.2, HC002): a template's `hx-post` or `hx-get` names a path, the route map resolves that path to a chain, and the gate checks the chain's first link against the fields emitted by templates targeting that path (honest-framework-spec.md, "The input boundary is closed").

The route map is pure data: each entry pairs one method and path with one chain named by a parseable reference. Each spoke expresses it in its own idiom (such as a declared mapping value or routing table), provided a parser can inspect it without running the app. In honest-py, you declare it as a Python mapping (§10.2).

---

## 10. honest-py Integration

### 10.1 Template Registration

The host registers its template directory with the template renderer at startup. A full-page response uses that registered environment and the base template contract.

### 10.2 Route Handler Contract

The route map pairs method and path with exactly one resolvable chain. For example, an orders POST can name the create-order chain and an items GET can name the fetch-items chain, and both runtime registration and honest-check route resolution read that single map.

A full-page response renders a page template with the request, application name, and page title. An HTMX fragment response returns only the HTML intended for the swap target, such as `honest-main`. Fragment templates do not extend `base.html`.

### 10.3 Intake Middleware and _state

Intake is installed ahead of every route and supplies the classified manifest to the request handler. The honest-py adapter exposes it as `request.state.manifest`.

| Input | Precedence |
| --- | --- |
| Route path parameters | Lowest |
| Query parameters other than the consumed transport field | Middle |
| JSON-encoded domx manifest in `_state` | Highest |

GET takes `_state` from the query, and POST takes it from the form body. Intake consumes the transport field before merging the remaining query parameters, so explicit DOM user state always overrides any colliding URL parameter.

### 10.4 The Application Factory

honest-py assembles §10.1 through §10.3 inside a single factory, building the app from declared data in one place instead of wiring pieces down a file. Acting as the composition root, this factory knows every module an app mounts.

The composition root supplies the app, mounted static assets, registered templates, intake, and handlers. Static assets include the token stylesheet and client scripts. Intake precedes every handler, and every route-map entry has a handler—including declared module routes, the honest-alerts SSE stream, and replies.

The factory returns the app object and constructs nothing at import time beyond module-level declarations. Because you leave the route map and surface list as module-level data, the parser resolves paths to chains and surfaces to slots directly without invoking the factory.

The honest-py factory publishes `create_app()`; each spoke returns its host's app value and serves it through that spoke's HTTP boundary.

---

## 11. Conformance

### 11.1 Conformance Levels

| Level | Requirement |
|---|---|
| **Core** | All six surfaces present with correct IDs and document order; HTMX and domx loaded in correct sequence; `appManifest` declared; all required CSS tokens present using `light-dark()` |
| **Full** | Core + honest-alerts SSE wiring on all three notification surfaces; dark mode switching via `data-theme`; localStorage theme preference restoration; template blocks all declared |
| **Complete** | Full + honest-py intake middleware integrating `_state`; `request_id` header forwarding; fragment route handlers returning non-base templates |

### 11.2 Conformance Suite

A conformant spoke passes every check below:

**Structural:**
- Render all six surface IDs in the declared document order.
- Stamp `<body>` with `hx-ext="domx"` and `dx-manifest`.
- Stamp `<html>` with `lang` and `data-theme` (omitting `data-theme` for auto).

**Bootstrap:**
- Load the HTMX script tag before the SSE script tag, load SSE before domx, and declare `appManifest` after domx.
- Restore any saved explicit theme preference before first paint.

**SSE:**
- Set `sse-connect="/api/alerts/stream"` and the required `sse-swap` event type on each notification surface.
- Use `afterbegin` on banner and toast surfaces and `innerHTML` on the modal surface.

**CSS:**
- Declare all required `--ht-*` tokens and `color-scheme: light dark` on `:root`.
- Use `light-dark()` on every colour token while keeping spacing, typography, and radius tokens as plain values.
- Include `[data-theme="dark"]` and `[data-theme="light"]` rules.

**Server:**
- Pass `request` as the first context variable in route handlers, and supply declared defaults for omitted optional variables.
- Keep fragment routes independent of `base.html`.
- Build the app in a single factory (§10.4) that installs intake ahead of every route and registers every route-map entry, while keeping the route map and surface list as module-level data readable without running the factory.

---

## 12. Distribution and Install

An honest-framework app installs and starts just as programmers expect from Rails or Django: install one package, scaffold a project, and run it. Below we specify the Python spoke; each other spoke installs through its own language's package manager.

### 12.1 The Shipped Package

honest-page ships the application factory (§10.4), base templates (§8), token stylesheet (§7), and intake middleware (§10.3) as one installable package. Once you install it, you already have every foundation required by §2 through §10 and write only your own routes, chains, and templates on top.

### 12.2 Scaffolding a Project

The framework's scaffolding command (framework spec, "the same scaffolding commands") generates a new project containing a module directory, a route map with one example route, a child template extending `base.html`, and an entry calling the factory. The generated project runs through its host HTTP boundary without further wiring.

You receive ordinary target-language code carrying no `.hd` files and no conformance obligation; the `.hd` layer builds the framework itself and is never imposed on adopting apps.
