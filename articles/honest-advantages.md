# Honest Advantages

## What the Honest Framework gives you that mainstream web frameworks do not

---

### Stop repeating defensive checks in every function

Every programmer has written code like this:

```python
def process_order(request):
    status = request.get("status")
    if not status:
        return error("missing status")
    if status not in ("active", "pending", "cancelled"):
        return error("invalid status")
    currency = request.get("currency")
    if not currency:
        return error("missing currency")
    if currency not in SUPPORTED_CURRENCIES:
        return error("invalid currency")
    # now finally do the actual work
```

Half of this function checks for bad input instead of processing an order. Because programmers repeat similar guards in every handler, those checks drift out of sync over time. Someone adds a new order status, misses three of the five places checking it, and ships a bug to production on Friday afternoon.

The Honest Framework moves all of those checks to the boundary where raw input enters your app. Before `process_order` runs, the framework classifies, names, and checks every incoming field once in a single place. The function receives a plain dictionary like `{"status": "active", "currency": "USD"}` and immediately runs its business logic. Because the boundary rejects invalid tokens up front, each function only ever sees values it knows how to handle.

### A type system that falls out of dispatch tables

The Honest Framework builds on two core rules of Honest Code:

- **Dict-Lookup Polymorphism:** You replace `if`/`elif`/`else` branching with dictionary dispatch tables, and every table ends with an explicit `no_match` handler returning a verbose `Fault` instead of a silent fallback.
- **Typed Dicts Over Classes:** You pass plain dictionaries with named keys instead of stateful objects.

Once you write your app this way, those dispatch tables double as finite sets of legal values, and a collection of finite sets acts as a type system. You get type checking directly from the tables you already wrote to route behavior.

Mainstream frameworks like Rails, Django, and Spring do not enforce dict dispatch or ban stateful classes, so teams have to bolt separate typing layers onto the side. Because Honest Framework enforces those structural preconditions up front, you get a working type system directly from the tables in your code.

---

### Exhaustive live tests from finite sets

Because most types in an Honest Code codebase are finite sets, you close the space of valid combinations the moment you declare them. For example, `5 formats × 150 currencies × 4 styles` yields exactly `3,000` valid combinations. `honest-test` enumerates all 3,000 combinations and runs every single one through your real code in milliseconds, without asking you to write or sample test cases by hand.

When you add a new format or currency to a set, `honest-test` automatically exercises the new combinations on the next run. When a domain is open-ended—such as arbitrary digit strings (`s.isdigit()`) or UUID strings—you declare a predicate function instead of a set. `honest-test` runs deterministic boundary and adversarial tests on predicates and clearly separates exhaustively executed domains from predicate-probed ones in its report.

---

### One set of tables from pre-commit through production

Most web stacks rely on three separate tools, and they often disagree with one another: TypeScript erases its types before production, Pydantic checks objects at runtime without a matching pre-commit contract check, and `mypy` reads annotations Python ignores when the code runs.

`honest-type` removes that split by running the exact same vocabulary and binding tables at all three stages:

- Before commit, **`honest-check`** verifies structural contracts by checking set intersections across pipeline steps.
- In the test suite, **`honest-test`** executes every bounded combination against your live code, checking purity, mutation safety, and adversarial rejections.
- In production, **`honest-type`** classifies and checks live inputs at every boundary using those same tables.

Because all three tools read the exact same source tables, any contract passing pre-commit and live testing enforces the exact same behavior in production.

---

### Type checking without inline annotations

If you maintain type annotations alongside runtime code, you maintain two separate descriptions of the same rules. `honest-check` avoids that extra work by parsing your AST and inspecting the vocabulary and dispatch tables you already wrote. It verifies compatibility across every pipeline step and input combination without requiring `mypy`, Pyright, TypeScript, or inline annotations in your code.

---

### Automatic tracing without `print()`

When you debug a failing request in most frameworks, your first reflex is to scatter temporary `print()` or `logging.getLogger()` calls through your handlers to see what each function received and returned.

In the Honest Framework, you decorate pipeline steps with `@link` to declare their input and output keys (slots in the request's input dictionary, or manifest). Every time a linked function runs, `honest-observe` automatically writes an `hf.link.executed` event recording the function name, pipeline name, declared inputs, declared outputs, duration, and outcome. You write no logging code. During development, you run `honest-observe tail` to stream events live in your terminal, or `honest-observe inspect <request_id>` to print the full execution tree for one request across browser and server in timestamp order.

---

### Unified browser and server observability in one log

Most teams split observability into two disconnected stacks: a server logging pipeline and a browser real-user monitoring (RUM) tool they have to stitch together manually with correlation IDs.

`honest-observe` sends browser events via `sendBeacon()` into the same append-only event table holding server events, linked automatically by a `request_id` carried in the `X-Request-ID` header. You can trace a bug from a DOM change through an HTMX request, server pipeline, HTTP response, and final DOM update with a single query against one table, without a separate RUM tool or manual log correlation.

---

### Canonical request events for single-query incident response

When production breaks, you often have to join five or six log tables under pressure just to see what happened. Stripe popularized canonical log lines—emitting one wide summary record per request—as one of the fastest ways to debug incidents, yet mainstream frameworks still leave teams to build it themselves.

In the Honest Framework, `@catch_at_boundary` emits one `hf.request.canonical` event at the end of every request. That single record captures the HTTP method, path, status code, authenticated user, every pipeline step in order with its outcome, database query count and total duration, any fault code, and overall request time. You investigate a broken request with one `WHERE request_id = 'req_abc'` query instead of joining seven separate event streams.

---

### Built-in threshold alerts and mutation checks

Because every runtime event lands in the same structured log, the framework monitors its own health and triggers `honest-alerts` whenever a metric crosses a threshold you declare. You specify the threshold, the recipient, and an optional remediation pipeline in config, and the framework wires the monitoring automatically.

Several common production alerts work out of the box without external alerting stacks or cron jobs:

- When a database pool runs out of connections (**pool exhaustion**), the framework pages the on-call recipient.
- When queries exceed your threshold (**slow queries**), the framework alerts the programmer with the SQL hash and call frequency.
- When an endpoint returns too many faults (**high fault rates**), the framework reports the full breakdown by fault code.
- When a pure `@link` function modifies its input dictionary in place (**manifest mutations**), the framework immediately opens a blocking alert with the link name and manifest diff, and keeps it open until someone acknowledges it.

You can add custom alerts in two steps: write a metric as a fold over any event type in your app, and set its threshold in config. Because the framework already checks manifest integrity at every pipeline boundary, you get a zero-tolerance check on hidden state mutation without writing any monitoring code.

---

### The DOM as the single state store

Client frameworks like React maintain a virtual DOM, a JavaScript state store, and a reconciliation engine, while libraries like Redux add yet another layer to coordinate updates. Teams pay for all of that machinery just to keep a JavaScript copy of UI state synchronized with the real DOM, and when the two drift apart, the resulting bugs are notoriously hard to reproduce.

The Honest Framework avoids the sync problem by keeping only one copy of UI state: the DOM itself (a model the framework calls `DATAOS`). You treat whatever the browser renders in the DOM as the current client state, so you never have a shadow copy to reconcile. While HTMX moves in a similar direction, Honest Framework pairs DOM-as-state with typed boundary checks, structured state collection, and explicit request manifests.

---

### Inline formatting rules on HTML elements

In most front-end setups, formatting rules live far away from the markup, split across component files, stylesheets, and template directives. When you change how currency values display, you often have to hunt through multiple templates and helper files.

In `honest-ui`, the server classifies values through `honest-type` and renders them into HTML as plain text, because everything in HTML is text. You place an `h*-` attribute directly on the HTML tag to declare how the browser should display it:

```html
<span hf="currency USD 2">1299.99</span>
```

One shared browser library reads the attribute and formats every matching tag consistently. You can see how a value formats without opening another file, and when you update a formatting rule, you edit the library in one place.

---

### Schema-first database migrations without revision chains

Programmers using Rails, Django, SQLAlchemy, Prisma, Flyway, or Liquibase know how easily numbered migration files (`V001`, `V002`, `V003`) collide across feature branches or fail when applied out of order.

`honest-persist` drops linear migration chains altogether. You declare the target schema as your source of truth, and the framework computes the required SQL by diffing your schema against the live database. Feature branches carry their own schema definitions cleanly without numbering collisions, and you roll back simply by diffing in the opposite direction.

---

### Why these pieces reinforce each other

You get every capability above from one structural choice: write your app under the rules of Honest Code—dict dispatch tables with explicit `no_match` faults, plain typed dictionaries instead of stateful classes, pure functions in one-way pipelines, and I/O isolated at the boundaries.

Once you write code under those rules, finite dispatch tables supply your type system, closed vocabularies let `honest-test` execute every path live, sharing one set of tables eliminates drift from pre-commit to production, and `@link` declarations give you automatic tracing and mutation checks. Instead of bolting extra tools onto unconstrained imperative code, the framework simplifies your code structure so these guarantees hold directly.

---

*These ideas are developed at length in [Honest Code](https://honestcode.software). The technical specs are at [github.com/adamzwasserman/honest](https://github.com/adamzwasserman/honest).*
