# honest-boot: the client bootloader (component spec)

honest-boot is the composition root of the client tier. On page load, it turns declared `h*-` attributes in server-rendered HTML into live behaviour: it finds them, parses each attribute, loads the owning module, initializes that module against the DOM, and repeats the process whenever HTMX or other code swaps in new HTML. It reads the page and holds no state of its own.

honest-boot rebuilds the genX universal bootloader (`genX/src/bootloader.js`) for the Honest Framework, pairing honest-DOM observation with a locally declared attribute vocabulary to resolve attributes at runtime and make the full attribute surface verifiable before execution. It performs no type classification of untrusted input, because honest-type handles untrusted input at the server boundary; the front end only reads and resolves values you already declared. You can read the high-level summary in `../01-framework/honest-framework-spec.md` ("Bootloader Architecture"), while this spec defines the module contract.

## 1. Purpose

Each `h*-` attribute in a page declares a client behaviour for its element. honest-boot fulfills that declaration at runtime and makes it verifiable at commit time. Because templates or server code generate the HTML, you know the complete set of `h*-` attributes a page can emit ahead of time (see **closed** in the glossary). Because honest-boot stores its attribute vocabulary locally as data, the gate verifies pre-commit and offline that every `h*-` attribute emitted by a template resolves to a real module and a valid declared value. Together, these rules eliminate dead controls—elements appearing wired in markup yet staying inert at runtime.

## 2. Working terms

- **`h*-` attribute:** A declared honest attribute on an element (`h<x>-<name>`, such as `hf-format` or `hd-draggable`) names a behaviour provided by a module. honest-boot ignores HTMX's `hx-` attributes.
- **Attribute vocabulary:** A closed, locally declared table maps each honest prefix to its owning module (`hf` → honest-format, `hd` → honest-drag, …) and serves as the source of truth for validity (§3). Programmers declare it explicitly as data rather than letting tools infer it (HC-REF004).
- **Module registry:** A lookup table maps each prefix to the local path or CDN URL where the browser fetches the module's code at runtime. The vocabulary defines valid attributes, while the registry defines code locations.
- **honest.bridge:** honest-DOM provides one shared DOM observer (`observe`/`on`) so honest-boot watches the entire page through a single observer rather than creating one per module.

## 3. The attribute vocabulary is declared locally; the CDN hosts the code

Programmers declare the set of valid honest prefixes and their owning modules **in the repository as data**, and both honest-boot and honest-check read that single source of truth. The browser fetches module code from the module registry (a local path or CDN URL).

**Location and format:** The vocabulary belongs to the client tier (the successor to genX), which handles browser formatting and presentation—for example, `hf-format="currency"` renders a server-supplied `1299.99` as `$1,299.99`—keeping presentation out of the backend. Because both honest-boot (JavaScript at runtime) and honest-check (Python during pre-commit template verification) read the same table, we store the vocabulary as a **language-neutral data file** (such as JSON) declared explicitly rather than scraped from module source (HC-REF004).

Separating the vocabulary from the registry upholds three framework rules:

- **Explicit declaration:** Programmers list valid attributes in a reviewable data table rather than inferring them from whatever a remote server happens to host at check time (matching HC-REF004 for genX's `fx-*` vocabulary).
- **Hermetic verification:** When the gate resolves a template's `h*-` attributes against the local vocabulary, it needs no network access, so pre-commit runs execute offline and agree across runs. The gate *may* query the module registry (including a CDN) to confirm a declared module resolves—matching the `hx-get`→route and `class`→CSS reference checks—while relying strictly on the local vocabulary to decide validity (see **closed** in the glossary: upfront knowability rather than runtime isolation).
- **Single source of truth:** Because honest-check and honest-boot read one shared table, a template cannot emit an attribute resolving at runtime yet failing verification, or vice versa.

## 4. The pipeline

honest-boot follows the same pure-core / boundary split as the genX bootloader (`scan`/`detectPrefix`/`parse` pure; `load`/`init`/`observe` at the boundary).

**Pure steps (input in, output out):**

1. **scan(root, vocabulary) → elements:** Find every element under `root` carrying a declared honest attribute. honest-boot builds the selector from the closed declared vocabulary rather than an `h*` wildcard, ignoring HTMX's `hx-` and any undeclared attributes.
2. **resolve(element, vocabulary) → prefix:** Determine which module owns the element's honest attribute.
3. **read(element, vocabulary) → config:** Parse the element's declared honest-attribute tokens against the vocabulary to produce the module config. In the framework spec, we call this parse-and-dispatch function the bootloader's "classify" operation (glossary: **classify**, sense 2). Because the programmer authors these values from a closed vocabulary instead of taking untrusted input, honest-boot needs no client-side honest-type engine; honest-type runs on the server at the request boundary. The parser supports multiple notations (verbose `hf-format="currency"`, colon, JSON options, and unordered "Type Magic" `hf="currency USD 2"`), turning each into the same config (§10).

**Boundary steps (I/O touching the network, DOM, or event log):**

4. **load(prefix, registry) → module:** Dynamically import the module for each required prefix from the registry so the browser loads only modules used on the page. You may configure imports as lazy or eager, local or CDN-hosted, without affecting pre-commit checkability (§3).
5. **init(module, element, manifest):** Initialize the module against the DOM. Under DATAOS, honest-boot calls the module's DOM-reading entry point instead of passing pre-built data, because the DOM holds the state.
6. **observe / rescan:** Subscribe once to honest.bridge (honest-DOM's shared observer). When HTMX or other code swaps in new HTML, honest-boot rescans the swapped subtree, loads any newly needed modules, and initializes available modules against that subtree while carrying loaded names and module handles forward in event order. As a result, content inserted after initial load always receives enhancement.
7. **emit `hf.browser.classify`:** Automatically emit one honest-observe event for each element honest-boot resolves (honest-observe §4.8), with no programmer code required. (`hf.browser.classify` is the event's declared name in honest-observe; it records that honest-boot processed the element rather than performing type classification.)

## 5. Pre-commit checkability (the poka-yoke)

Because §3 supplies a local vocabulary and §1 supplies template-generated HTML, the gate verifies pre-commit and offline that:

- every `h*-` attribute a template emits names a prefix in the declared vocabulary, and
- each attribute's value is listed in the declared vocabulary.

An undeclared prefix or unlisted value fails the gate before the page runs, preventing dead controls and serving as the client counterpart to the `hx-get`→route and `class`→CSS reference checks.

## 6. Invariants

- **I1 (Local vocabulary as source of truth):** Runtime resolution and pre-commit checks read the same declared table; tools may query a CDN to confirm code resolves, never to decide validity.
- **I2 (Closed scanner set):** The scanner matches only the closed declared set rather than a wildcard, ignoring `hx-` and undeclared attributes so honest-boot and HTMX never collide.
- **I3 (One shared observer):** honest-boot routes all rescanning through honest.bridge and creates no observer of its own.
- **I4 (Pure core, boundary edges):** `scan`, `resolve`, and `read` stay pure, while `load`, `init`, `observe`, and `emit` form the I/O boundary. `read()` resolves declared values against the local vocabulary, leaving type classification of untrusted input to honest-type on the server.
- **I5 (DATAOS init):** Modules initialize by reading state from the DOM, and honest-boot passes no separate state store.

## 7. Inputs

honest-boot reads four inputs:

1. **Server-rendered HTML** from templates or server code (the closed input surface).
2. **The declared attribute vocabulary** (§3), mapping prefixes to owning modules and allowed values.
3. **honest-DOM**, supplying the shared observer (`honest.bridge`) and the `hf.browser.classify` emit path.
4. **The module registry**, specifying where the browser fetches each module's code at runtime.

honest-boot excludes honest-type as an input because the client resolves programmer-declared values rather than classifying untrusted input.

## 8. Placement, dependencies, and order

honest-boot is a JavaScript module in the application-production (client) tier alongside honest-DOM, honest-format, and honest-components. As the composition root, it sits **last** in the client tier: it depends on honest-DOM (`observe`/`emit`) and the modules it loads (honest-format, honest-components, and any other `h*-` module). It does **not** depend on honest-type, because the server owns classification of untrusted input. The browser executes honest-boot at runtime rather than during a build.

## 9. Conformance

honest-boot passes the standard JS module gate (`javascript/gate.sh`): honest-check (JS rules) clean, `test/*.test.js` and `conformance/` (`suite.json` + `run.js`) green under full coverage, one or more Gherkin scenarios per function (`javascript/feature-gate.sh`), and mutation adequacy (`javascript/js_mutate.py`, with equivalents declared in `conformance/mutants_setaside.json`). The test suite exhaustively exercises the pure steps (`scan`, `resolve`, `read` mapping, selector building) from the declared vocabulary, and exercises the boundary steps (`load`, `init`, `observe`, `emit`) through injected plugs matching honest-DOM's `sendBeacon` and observer boundary tests.

**Real-browser conformance runs under headless Playwright.** The unit gate verifies the pure and boundary steps in isolation, while Playwright verifies end-to-end binding: a real page loads, `scan` finds attributes, modules load and initialize, an HTMX swap triggers a rescan, and `hf.browser.classify` fires. Because honest-DOM uses the same headless-browser harness, both modules share one browser test setup. You run Playwright after the unit gate passes; it complements rather than replaces the unit tests.

## 10. Open items

- **Exact vocabulary filename:** As established in §3, both honest-boot and honest-check read a language-neutral data file in the client tier. We will finalize its exact path when we implement the honest-check template scan (§5) so the file sits where the scanner reads it.
- **Notation set and slot structure:** honest-boot supports genX's authoring notations, parsing each into the same module config against the declared vocabulary (HC-REF004 resolves every notation's tokens). Two self-describing forms need only the prefix: **verbose** (each `prefix-<name>` attribute acts as a key, skipping `-opts` and `-raw`) and **JSON** (`prefix-opts` holds a config object). Two positional forms rely on a per-prefix **ordered slot list** declared in the vocabulary (the cardinality order, corresponding to genX's `CARDINALITY_ORDERS`, declared as data from each module's option order): **colon** splits the type attribute's value on `:`, and **class** splits the mapped class token after its prefix on `-`, with both zipping tokens to slots in order. honest-boot merges forms from most explicit to least explicit: verbose, colon, class, Type Magic, then JSON. It validates merged values against any value lists declared for their dashed attribute names, dropping out-of-list values while retaining slots without a value list. When a resolved element parses to an empty config, honest-boot emits no classify event.
- **Type Magic (built, bounded by recognizers):** In the unordered single-attribute form (`hf="currency USD 2"`), honest-boot places each token into the first slot whose declared recognizer accepts it, filling each slot at most once. Each module declares its recognizers by kind: a **closed value-set** (such as honest-format's format types and enumerated option sets), a **coercion kind** (such as an integer for `decimals`), or **currency** (ISO-4217 membership via the platform's `Intl` currency table). For example, honest-boot parses `hf="currency USD 2"` by placing `currency` via the format set, `USD` via the currency recognizer, and `2` via the integer kind. honest-boot drops tokens for any slot lacking a declared recognizer rather than guessing, so any future open-string slot must declare its own recognizer in its module. Because genX includes no Type-Magic parser, honest-boot implements this matching directly from declared recognizers, and its scanner matches the bare-prefix attribute (`[hf]`) separately from dashed `hf-*` attributes.
