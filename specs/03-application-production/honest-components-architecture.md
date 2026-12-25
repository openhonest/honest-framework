# honest-components: Architecture Specification

**Version:** 0.2 (Draft) **Date:** March 2026 **Status:** Active **Author:** Adam Zachary Wasserman

---

## Orientation: Read This First

Read this mental model first so the CSS and mounting contracts below make sense in context.

### Three tiers, two behaviors

Every component belongs to one of three tiers: atom, molecule, or organism. Its tier determines how you mount it into the application and what capabilities it may use.

An **atom** is the smallest component—such as a button, an input, or a label—accepting primitive values and rendering one HTML element. Atoms handle pure presentation and hold no routes, database access, or application knowledge.

A **molecule** composes one or more atoms into a focused presentation unit, such as a form field (label, input, and error text) or a search bar (input and button). Like atoms, molecules hold no routes, database access, or application knowledge.

In the **organism** tier, a component forms a self-contained page section communicating with the server. It owns a route handler, queries the database, receives typed input, and renders a complete HTML fragment, typically composing multiple molecules (such as a todo list, a data table, or a user profile panel).

The three tiers map to two mounting behaviors:

- **Atoms and molecules:** You place them as static assets in `atoms/` and `molecules/` directories at the project root. At startup, the runtime scans both directories, adds them to the template search path, and emits one `<link>` tag per CSS file into `<head>`. Neither a manifest nor a registration function is required; installed atoms and molecules become available in every template immediately. Because the runtime loads CSS only for components present on disk, you get automatic tree shaking for free.
- **Organisms:** You mount them as packaged plugins exposing a `register()` function. Calling `register()` mounts the package's routes and templates and enforces its CSS namespace.

### One namespace per component, for life

The page uses one global stylesheet, and every component owns a unique class prefix. Each component's stylesheet uses only classes it owns.

The `button` atom owns `.button`, `.button__text`, and `.button--primary`, and no other stylesheet on the page uses those classes. The `data-table` package owns `.data-table`, `.data-table__row`, and `.data-table--loading`. When `data-table` renders a `button` atom inside itself, the button keeps its `.button` classes. Neither CSS file references the other's prefix, so both coexist on the same page without overlapping.

```html
<!-- The organism's territory -->
<div class="data-table" data-component="data-table">
  <div class="data-table__header">Name</div>
  <div class="data-table__row">

    <!-- The atom's territory: completely independent -->
    <button class="button button--ghost" data-component="button">
      Edit
    </button>

  </div>
</div>
```

Components integrate visually through CSS custom properties in `_variables.css`. The button reads `var(--color-primary)`, and `data-table` reads `var(--color-surface)`. The host declares both tokens once in `_variables.css`, while components reference tokens rather than hardcoding colors.

For organism packages, the runtime enforces this namespace contract at mount time by scanning the package's stylesheet and prefixing any selector lacking the BEM block name. Atom and molecule stylesheets stay separate global assets and never undergo rewriting.

### `data-component` does three things at once

Every component at every tier stamps its root HTML element with `data-component="<block-name>"` to serve three roles simultaneously:

1. **honest-observe hook:** The bootloader locates every element carrying `data-component` and emits an instrumentation event automatically, requiring no programmer code.
2. **BEM anchor:** The bootloader and CSS runtime read `data-component` directly as the BEM block name, so `data-component="button"` corresponds to `.button`.
3. **Composition identity:** When components nest, `data-component` keeps their instrumentation events and CSS namespaces distinct so you always know which component owns each element.

### The complete styling model

Four cooperating layers produce a page's appearance across the specification suite:

1. **Component classes (BEM):** Every atom, molecule, and organism owns a CSS namespace anchored by `data-component`, naming its BEM block. The server renders these classes into HTML, and the runtime enforces organism namespaces at mount time (§6).
2. **Custom-property tokens:** Components read tokens via `var(--...)` without setting them, leaving the host free to override them. You style pages using honest-page's `--ht-` base tokens (honest-page §7) together with each organism's own tokens, which supply defaults via `var()` fallbacks and declare their override contract in `style.json` for the runtime's startup merge (§6.4). Tokens form the only visual coupling between components.
3. **The `h*-` attribute runtime:** Programmers declare client behaviour via `h*-` attributes (framework spec, the `h*-` skill registry): the bootloader lazy-loads the owning module, resolves the declared attribute value, and enhances the element within its owning component (§2.3). A module may add or remove declared CSS classes at runtime.
4. **The correctness net:** Because the shared parser reads templates, stylesheets, and client modules together, the gate knows every class a template or `h*-` module can emit ahead of time and checks that each resolves to a CSS rule within its component's namespace (honest-check HC-REF; framework spec, "Every reference resolves, or the gate stops"). Any unresolved class—whether server-rendered or added at runtime—fails the gate as a dead reference.

Together, these four layers uphold one invariant: the gate verifies every CSS class and token used at runtime before deployment.

---

## 1. Purpose and Scope

honest-components specifies the architecture for building server-rendered UI components in the Honest Framework. Rather than shipping a production dependency or installable library, it defines conventions producing native code in each target language.

Each target emits idiomatic code for its ecosystem: Jinja2 templates and FastAPI routes in Python, ERB partials and Rails controllers in Ruby, and Go templates with `net/http` handlers in Go. Programmers read generated files as native code written by a senior peer in that language, without lowest-common-denominator abstractions or deployed runtime wrappers.

Following the same approach pioneered by Neonto, you write one component spec and produce a native, idiomatic implementation for each target server framework.

### 1.1 What honest-components Defines

- The three-tier hierarchy (atoms, molecules, organisms) and each tier's mounting behavior
- The CSS namespace contract, including mount-time enforcement for organisms
- The `data-component` hook contract for automatic honest-observe events
- The client behaviour contract (§2.4), defining how an `h*-` module enhances a component over the DOM and honest-DOM's injected event bus without lifecycle hooks, module state, or runtime-constructed markup or styles
- The honest-type marshalling requirement at the organism boundary
- The multi-target directory layout for organisms, with one implementation directory per target language
- The component runtime—covering discovery, organism mounting and `register()` lifecycle, CSS-namespace enforcement, grid assembly, and the startup merge of declared tokens into one override contract (§6.4)—shipped as part of this module's reference implementation

### 1.2 What honest-components Does Not Define

- The templating syntax for any specific language (Jinja2, ERB, Blade, Go templates — all are valid implementations)
- The HTTP routing mechanism for any specific framework (FastAPI, Rails, Laravel, Gin — all are valid implementations)
- Visual assembly, certification, or a visual design mode — out of scope for this standard
- Dynamic theme management and visual theme editing — out of scope for this standard. FOSS theming is the components' own `var()` fallback defaults with the runtime's merged token contract (§6.4), plus honest-page's `--ht-` base tokens and `light-dark()`
- CSS custom property values — a component's default is its own `var()` fallback; `style.json` declares each token as an override point, and the host overrides it through the cascade (§6.4)

---

## 2. The Three-Tier Model

### 2.1 The Mental Model

Every component in honest-components belongs to one of three tiers: atom, molecule, or organism. Its tier determines how it mounts into the application and what capabilities it may use.

Although there are three tiers, they use two mounting behaviors:

| Tier | Mounting behavior | Has routes | Has manifest | CSS enforced |
|---|---|---|---|---|
| Atom | Static asset | No | No | Declared by convention |
| Molecule | Static asset | No | No | Declared by convention |
| Organism | Component package | Yes | Yes | Enforced at mount time |

Atoms and molecules mount like static CSS and JavaScript assets: placed in well-known directories and added to the template engine's search path at startup, they are available in every template without a registration function, entry point, or discovery manifest.

You mount organism packages as plugins exposing a `register()` function, route handler, declared namespace, and mount-time namespace enforcement. Each package owns its URL prefix, database queries, and CSS namespace, while the runtime discovers, registers, and enforces them at startup.

### 2.2 Why This Separation

Atoms such as `button` or `form-field` work across every application and organism without server interaction, data dependencies, or application-specific logic. If you packaged them with a manifest and registration function, you would add ceremony without benefit, so they mount as static assets.

Packages in the organism tier—such as `data-table` or `user-profile`—own server routes, database queries, typed input, and a dedicated namespace. Because they register new routes and behavior at startup, you mount them as packaged components.

Molecules compose atoms without server interaction and remain reusable across organisms, so they mount as static assets alongside atoms. Once a molecule grows application-specific enough to require routes and server data, promote it to the organism tier.

### 2.3 Component Sovereignty

Every component at every tier stays sovereign over its own CSS namespace; composing one component inside another never transfers namespace ownership.

When an organism template includes an atom, the atom keeps its own CSS classes and the organism's namespace stops at the boundary. Both coexist on the same page under separate namespaces, and the CSS cascade integrates them visually through shared tokens in `_variables.css`—their sole coupling.

Rendered HTML makes this boundary explicit:

```html
<!-- The organism owns .data-table and .data-table__* -->
<div class="data-table" data-component="data-table">
  <div class="data-table__header">...</div>
  <div class="data-table__row">

    <!-- The atom owns .button and .button__* independently -->
    <button class="button button--ghost" data-component="button">
      Edit
    </button>

  </div>
</div>
```

honest-observe sees two independent instrumentation events: one for `data-component="data-table"` and one for `data-component="button"`. Each component stays observable independently, regardless of nesting.

Client modules follow the same sovereignty rule. An `h*-` attribute—handled by a lazy-loaded client module (framework spec, the `h*-` skill registry)—acts only on its own element within that element's component and never crosses a `data-component` boundary into a nested component. A module enhancing an organism never touches an atom composed inside it, and vice versa. Each scan handles the matching root and any descendants sharing the root's nearest `data-component` ancestor (including the root itself when resolving its owner), while a scan outside any component handles unowned descendants. Nested components, even with the same name, receive their own scan.

### 2.4 The Client Behaviour Contract

An interactive component declares its behaviour on an `h*-` attribute (`hc-switch`, `hc-accordion`), and a client module supplies that enhancement over server-rendered markup without becoming an imperative widget. Five rules keep every module verifiable by honest-check (no classes, no lifecycle hooks, no hidden state, and I/O confined to the boundary) and eliminate specific categories of client bugs:

1. **Pure over the DOM and an injected event bus:** You write each handler as a pure `handle(element, event) -> changes` function taking an element and a DOM event and returning attribute changes to apply (or nothing for a no-op). The module reads no clock, calls no `addEventListener`, and constructs no DOM nodes. Instead, it subscribes through honest-DOM's injected `bus` (`bus.onEvent(element, type, handler)`), returning an unsubscribe function just like honest-DOM's `on()` and avoiding HC-P011 lifecycle hooks. Using an injected bus eliminates leaked listeners and untestable handlers.

2. **DOM-backed interactive state (DATAOS):** The DOM holds interactive state in ARIA attributes (`aria-checked`, `aria-expanded`), CSS classes, or input `checked` properties. A module holds no instance objects, element-to-state `Map`s, or module-level mutable variables. Because `handle()` reads current state from the element and returns the next state as attribute changes, widget internals can never drift out of sync with what users see.

3. **Server-rendered markup, pure enhancement:** Server templates render every element a component needs—a switch's track, a tab's panels, a menu's items. The client module adds behaviour and ARIA updates to existing markup and never calls `createElement` or injects HTML, so the full UI renders even without JavaScript. Rendering markup on the server eliminates flashes of unstyled structure and JavaScript-only elements invisible to the gate.

4. **Gate-verified runtime classes:** A module may add or remove CSS classes only if its component stylesheet defines them, allowing the gate to resolve every class before deployment (HC-REF003; styling model item 4). A module never computes inline styles (`element.style.color = …`); templates supply visual variation through CSS tokens rather than JavaScript. Restricting runtime styling to declared classes prevents unverified inline styles and dead class names.

5. **Idempotent enhancement with a DOM marker:** Each module marks enhanced elements with an attribute (`hc-enhanced`), and `scan()` enhances only elements carrying the behaviour attribute without that marker—matching honest-format's processed-marker predicate (honest-format §8.3) rather than an in-memory seen-set. Calling `scan()` again on already-enhanced elements performs a no-op, and markup inserted after initial load (such as an HTMX swap) receives enhancement on the next pass. Tracking enhancement in the DOM eliminates double-bound handlers and unwired swapped-in elements.

Programmers declare the `hc-*` behaviour vocabulary (behaviour names and enumerated options) as data, and the gate validates it just like honest-format's vocabulary (HC-REF004) so a misspelled `hc-switch` attribute fails the gate as a dead reference. The reference module ships these pure enhancement handlers—each passing all five gates—mounted through the same `atoms/` and `molecules/` discovery as their markup and styles.

---

## 3. Atoms

An atom is the smallest independently renderable component. It renders one HTML element or a tightly coupled group of elements without meaning when separated.

### 3.1 Mounting

Atoms live in the `atoms/` directory at the project root, peer to `static/`. Each atom is a subdirectory named after the atom's BEM block:

```
atoms/
    button/
        button.html     ← Jinja2 template (or ERB, Blade, etc. for other targets)
        button.css      ← CSS using only .button, .button__*, .button--* classes
    input/
        input.html
        input.css
    label/
        label.html
        label.css
```

At application startup, the runtime adds `atoms/` to the template engine's search path without requiring a manifest, registration function, or entry-point declaration. Every atom is immediately available in templates via `{% include 'button/button.html' %}`.

### 3.2 Rules

- Parameters accept primitives only: string, boolean, integer, enum, `safe_html`, with no component references and no server data.
- An atom imports nothing from other components.
- An atom holds no routes, database queries, or business logic.
- An atom's CSS file must use only classes prefixed with its BEM block name.

### 3.3 CSS Namespace

The atom declares its own namespace by convention, so `.button` belongs to the button atom. No framework enforces this at mount time because the atom's CSS file is a static asset scoped to its own file.

### 3.4 The `data-component` Attribute

Every atom stamps its root HTML element with `data-component="<name>"` for three roles simultaneously:

1. **honest-observe instrumentation:** The bootloader scans for `data-component` and emits `hf.component.rendered` automatically, requiring no programmer instrumentation code.
2. **BEM namespace anchor:** `data-component` names the BEM block directly: `data-component="button"` maps to the root CSS class `.button`, connecting HTML identity to the CSS namespace in one attribute.
3. **Identity under composition:** When an atom renders inside an organism, `data-component` identifies it as the atom's own element rather than part of the organism's namespace.

### 3.5 Examples

Common atoms include `button`, `input`, `label`, `checkbox`, `radio`, `select`, `textarea`, `avatar`, `badge`, `icon`, `separator`, `link`, and `spinner`.

---

## 4. Molecules

A molecule combines atoms into a meaningful unit serving a single, focused purpose.

### 4.1 Mounting

Molecules live in the `molecules/` directory at the project root, peer to `static/` and `atoms/`. Each molecule is a subdirectory named after the molecule's BEM block:

```
molecules/
    form-field/
        form-field.html     ← includes atoms from atoms/
        form-field.css      ← uses only .form-field, .form-field__*, .form-field--*
    card/
        card.html
        card.css
    search-input/
        search-input.html
        search-input.css
```

At application startup, the runtime adds `molecules/` to the template engine's search path alongside `atoms/`, requiring neither a manifest nor a registration function.

### 4.2 Rules

- Parameters accept primitives plus references to atom templates.
- A molecule imports and composes atoms and never imports other molecules.
- A molecule holds no routes, database queries, or business logic.
- A molecule's CSS file uses only classes prefixed with its BEM block name.

### 4.3 CSS Namespace

Like atoms, a molecule declares its namespace by convention: `.form-field` belongs to the form-field molecule. Atom CSS files included within a molecule template remain sovereign, so `.input` inside `form-field.html` still belongs to the input atom.

### 4.4 The `data-component` Attribute

Molecules follow the same contract as atoms: every molecule stamps its root element with `data-component="<name>"` for honest-observe events and namespace identity.

### 4.5 Examples

Common molecules include `form-field` (label + input + error), `card`, `button-group`, `search-input`, `stat-display`, `breadcrumb`, `pagination`, and `alert`.

---

## 5. Organisms

An organism package provides a self-contained UI section carrying server interaction and structured server data.

### 5.1 Mounting

You mount organism packages as installed Python packages (discovered via `entry_points`) or explicitly registered local packages. At startup, the runtime calls each package's `register()` function to mount its routes and templates.

At mount time, the runtime scans the package's CSS file to enforce its namespace (see Section 6 for the algorithm).

### 5.2 Rules

- Parameters accept primitives, atom/molecule template references, and `data` structures from the server.
- Each organism package may import and compose atoms and molecules.
- Each organism package may carry HTMX interaction attributes directly.
- Only this tier may call `classify()` and receive typed input from an HTTP request.
- Each organism package must provide a route handler in the target language.
- Each organism package must declare a unique BEM block name in its manifest; if another package already registered that name, mounting fails.
- Organism packages never import other organism packages.

### 5.3 The `data-component` Attribute

Organism packages follow the same contract as atoms and molecules, with one addition: because each owns a route handler, `data-component` also anchors the HTMX request target so honest-observe correlates each rendered event with the serving route.

### 5.4 Examples

Common organism packages include `data-table`, `filter-panel`, `modal`, `header`, `tabs`, `performance-chart`, `security-card`, `user-profile`, and `login-form`.

---

## 6. The CSS Namespace Contract

### 6.1 The Core Rule

Every CSS class used by a component must start with that component's BEM block name:

- The `button` atom uses `.button`, `.button__text`, and `.button--primary`, and no other classes.
- The `form-field` molecule uses `.form-field`, `.form-field__label`, and `.form-field--error`, and no other classes.
- The `data-table` package uses `.data-table`, `.data-table__row`, and `.data-table--loading`, and no other classes.

When a molecule template includes a button atom, the button keeps its `.button__*` classes and the molecule's CSS never touches `.button`. The button atom ships its own separate CSS file declaring `.button` globally, untouched by the molecule.

### 6.2 Enforcement

**Atoms and molecules:** You follow the namespace by convention without mount-time rewriting, because each CSS file is a static asset and authors can easily keep one small file scoped to its own prefix.

**Organisms:** The runtime enforces namespace ownership when it mounts the package's stylesheet. Top-level, unescaped commas separate selector lists, while commas inside strings, attributes, functions, or escapes stay part of the selector.

| Selector or rule | Scope result |
| --- | --- |
| Bare `html`, `body`, `:root`, or `*` | Global. |
| Leading exact BEM block, element (`.<block>__name`), or modifier (`.<block>--name`) class | Unchanged when the selector cannot escape that owned element. |
| Leading owned class followed by a sibling combinator escaping the owned element | Scoped beneath the block with a descendant combinator. |
| Other selectors | Scoped beneath the block with a descendant combinator. |
| At-rule statement or prelude | Preserved. |
| Style rule within a conditional group or layer | The same selector rules apply inside the group. |

The parser ignores escaped selector punctuation as separators or combinators and leaves custom property declarations and references intact (§6.3).

The scanner rewrites selectors automatically. When an organism author writes `.row` inside `data-table.css`, the scanner outputs `.data-table .row`. When an atom author writes `.button` inside `button.css`, the scanner never touches it because the runtime mounts atom stylesheets globally before any organism mounts.

As a result, organism templates can freely include atom and molecule classes because each stylesheet stays separate and the scanner rewrites only the organism's own CSS file.

### 6.3 Token Values Are Never Namespaced

CSS custom properties (`--color-primary`, `--button-height`, etc.) are global by definition, so the namespace scanner never rewrites custom property declarations or references. When an organism writes `var(--data-table-bg, #fff)`, it reads a global token defaulted by its fallback and overridable by the host (§6.4), so the scanner leaves it unprefixed.

### 6.4 The Token File and Token Resolution

Every component supplies its own default styling by reading each owned token with an inline fallback—for example, `var(--data-table-bg, #fff)`. Components **read** their tokens without setting them. Because the default lives only inside the `var()` fallback, any host stylesheet declaring `--data-table-bg` earlier in the cascade overrides it automatically without runtime value resolution. Dark mode uses honest-page's `light-dark()` mechanism (honest-page §7), so fallbacks such as `light-dark(#fff, #000)` resolve natively in the browser.

**Normative (FOSS) path:** At startup, the runtime reads `style.json` from every installed component and merges all declared tokens into one **token contract** listing every customization point exposed by the installed set. Because defaults live in each component's CSS `var()` fallbacks, the runtime injects no default values; the merged contract serves as documentation and a duplicate-key guard. Every owned token is block-namespaced (`--data-table-bg`, `--button-height`), so two components declaring the same token key constitute a namespace collision. The runtime **fails loudly at startup** on any duplicate key instead of picking a winner silently, preventing load-order-dependent styling bugs. Together, the merged token contract, the components' `var()` fallbacks, and honest-page's `--ht-` base tokens provide the complete FOSS theming model.

**Out of scope for this standard:** Dynamic theme management—resolving token values against a theme record in honest-persist at serve time, regenerating CSS on theme changes, and providing a visual token editor—falls outside this standard, and the FOSS component runtime never depends on it.

### 6.5 style.json: The CSS Token Contract

Every organism package ships a `style.json` file accounting for every CSS custom property referenced via `var()` in its stylesheet. Its `tokens` field lists the public customization points it owns, and its `uses` field lists shared Page dependencies.

```json
{
  "block": "data-table",
  "tokens": {
    "--data-table-bg":          "Table background",
    "--data-table-border":      "Row and container borders",
    "--data-table-header-bg":   "Header row background",
    "--data-table-row-hover":   "Row hover highlight",
    "--data-table-accent":      "Sort indicator and selection highlight"
  },
  "uses": ["--ht-space-md"]
}
```

`block` must match `data-component` on the organism's root element and the BEM block prefix in its CSS file so all three hold the exact same string.

`tokens` maps strictly block-owned names under `--<block>-` to human-readable descriptions. `uses` lists only names in the canonical honest-page §7 token set, without duplicates; omitting `uses` declares no shared dependencies. Every name in either field must appear in a CSS `var()` reference (including references inside fallbacks), and every CSS `var()` reference must appear in exactly one field, or the gate rejects the foreign, misspelled, or undeclared token. During startup, the runtime merges only owned `tokens`, rejects duplicate ownership, and permits multiple organism packages to reference the same Page token.

`style.json` declares token names and descriptions rather than default values. Each token's default lives in the component's own `var(--...)` fallback in CSS (§6.4), while `style.json` documents the public override surface for hosts and provides the bijection contract verified at the gate. Each component declares only the tokens it needs.

`style.json` serves two normative (FOSS) roles:

1. **Source for the startup token contract:** The runtime reads every installed component's `style.json` to assemble the merged token contract and verify that no two components claim the same key (§6.4). The installed component set determines the merged token set.
2. **Override documentation for the host:** Host teams read `style.json` to see every supported customization point they may override.

You can read `style.json` directly without extra tooling.

Atoms and molecules ship no `style.json`, because their CSS reads tokens from the host's `_variables.css` directly. Only organism packages carry an explicit token contract because only they ship as packaged components with a declared external interface.

---

## 7. The honest-type Marshalling Requirement

At the organism boundary, the route handler passes every HTTP request input through `classify()` before rendering, handing the package a typed manifest. Atoms and molecules receive only typed parameters passed down from the enclosing organism, so no raw HTTP request string ever reaches an atom or molecule.

The organism's intake classifies declared request values against the organism's vocabulary and binding, including path parameters, query parameters, and domx state when present. Page intake owns the `_state` transport and merge precedence (honest-page §10.3), and the template receives classified slots—such as page, sort, order, and filter—through the manifest contract.

Atoms and molecules never call `classify()`, receiving only typed values passed down from their parent organism.

---

## 8. The Multi-Target Structure for Organisms

An organism package contains one implementation directory per supported target language alongside its shared CSS file and `manifest.json`.

```
honest-organism-data-table/
    manifest.json               ← interface contract, tier, BEM block name
    css/
        data-table.css          ← shared across all target languages
    python/
        data-table.html         ← Jinja2 template
        routes.py               ← FastAPI route handler
        vocab.py                ← honest-type vocabulary
    ruby/
        _data-table.html.erb    ← ERB partial
        data_table_controller.rb
        vocab.rb
    go/
        data-table.html         ← Go template
        handler.go
        vocab.go
    php/
        data-table.blade.php    ← Blade component
        DataTableController.php
        vocab.php
    javascript/
        data-table.html         ← Nunjucks template
        routes.js
        vocab.js
```

Atoms and molecules carry no `manifest.json` and no `routes.*` files, keeping a flat directory layout:

```
atoms/button/
    button.html     ← template only
    button.css      ← CSS only
```

---

## 9. The `data-component` Attribute: Three Roles

Every component at every tier must stamp its root HTML element with `data-component="<block-name>"`.

**Role 1 (honest-observe instrumentation hook):** The bootloader scans every DOM element carrying `data-component` and emits `hf.component.rendered` automatically, requiring no programmer instrumentation code at any tier.

**Role 2 (BEM namespace anchor):** `data-component` names the BEM block directly: `data-component="button"` maps to the root CSS class `.button`, connecting HTML identity to the CSS namespace without a separate declaration.

**Role 3 (Composition identity):** When components nest, `data-component` identifies which component owns each subtree. You stamp the organism's root with the organism's `data-component` and each nested atom's root with the atom's `data-component`, so honest-observe emits separate events while their CSS namespaces remain independent.

---

## 10. Composition Rules Summary

| Rule | Atom | Molecule | Organism |
|---|---|---|---|
| Mounting behavior | Static asset | Static asset | Component package |
| Has manifest.json | No | No | Yes |
| Has route handler | No | No | Yes |
| May include atoms | No | Yes | Yes |
| May include molecules | No | No | Yes |
| May include organisms | No | No | No |
| May receive server data | No | No | Yes |
| May call classify() | No | No | Yes |
| CSS namespace enforced | Convention | Convention | Mount-time scan |
| data-component required | Yes | Yes | Yes |

---

## 11. Relationship to Other Specs

**honest-page:** defines host page structure; organism packages render into honest-page's `honest-main` via HTMX fragment swaps.

**honest-type:** provides `classify()`, used only at the organism boundary; atoms and molecules never call it.

**honest-observe:** instruments all components automatically via `data-component`; no component at any tier calls honest-observe directly.

---

## 12. Conformance

A conformant spoke satisfies all requirements below:

**Atoms and molecules:**
- Place the HTML and CSS files in the correct directory (`atoms/` or `molecules/`).
- Stamp the root element with `data-component="<block-name>"`.
- Restrict the CSS file to classes under the BEM block namespace.
- Reference tokens via `var(--...)` rather than hardcoding CSS values.
- Keep server data types out of atom and molecule parameters.

**Organisms:**
- Declare name, tier, BEM block, and all parameters (with types and defaults) in `manifest.json`.
- Stamp the root element with `data-component="<block-name>"`.
- Assign a unique BEM block name across all mounted organism packages; fail mounting on duplicates.
- Pass the mount-time CSS namespace scan.
- Call `classify()` in the route handler before rendering so no raw HTTP strings reach the template.
