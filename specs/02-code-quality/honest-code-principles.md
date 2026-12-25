# Honest Code: Coding Principles

## Dict-Lookup Polymorphism
Replace `if`/`elif`/`else` branches dispatching on a type or category with a dictionary mapping keys to functions—for example, `HANDLERS = {"email": send_email, "sms": send_sms}`—and dispatch on `channel` using the explicit catch-all pattern described under "Dispatch Tables Close Open Input." To add a new case, you add one entry to the dictionary instead of editing control flow.

## Typed Dicts Over Classes
Replace a `class User` holding fields, methods, getters, setters, and lifecycle hooks with `User = TypedDict("User", {"email": str, "name": str})`. Plain dictionaries hold data with no hidden behavior or lifecycle hooks attached. If you cannot serialize a record directly with `json.dumps()`, you have packed too much machinery into it.

## Pure Functions Over Methods
Replace a state-mutating method like `user.validate()` with a standalone function like `validate_user(user: dict) -> dict`. The function takes inputs and returns a new value with no `self` to mutate, so it depends solely on its arguments and causes no hidden side effects.

## I/O at the Boundary
Keep pure business logic in the core and perform I/O—database queries, HTTP calls, and file reads or writes—once at the edges, such as route handlers or CLI commands. The boundary calls the pure function and runs the resulting I/O. Because the pure function touches no external services, you can test it directly without mocks.

## Flat Composition Over Inheritance
Replace inheritance chains like `class B extends A extends Base` with a flat pipeline such as `pipe(validate, authenticate, rate_limit, create_order)`. You compose independent functions in one visible sequence, avoiding `super()` calls and hidden lookup order.

## DOM as State (DATAOS)
Treat the rendered DOM as the active UI state. Instead of wiring Redux, MobX, or Zustand to mirror server records in the browser, render HTML on the server and let HTMX swap it into the page. You replace `useState` and `useEffect` with `hx-get` and `hx-target`, keeping one authoritative copy of state on the server.

## HTML Attributes Over Imperative DOM Manipulation
Instead of writing imperative JavaScript with `addEventListener`, `querySelector`, and `innerHTML`, declare behavior directly in HTML attributes such as `hx-post="/endpoint"`, `hx-target="#result"`, and `hf-format="currency"`. You declare what should happen, the library handles the wiring, and half a dozen attributes often replace dozens of lines of glue JavaScript.

## Faults as Values, Exceptions Only at a Boundary
Never raise or catch exceptions inside business logic. When a function cannot complete its work, it returns a `Fault` record describing what failed and what the caller can do next. Callers pass that `Fault` up to the orchestrator, which either raises it across a declared boundary or logs it through an output boundary. You may throw an exception only from a boundary that explicitly lists it under `raises`. Server startup boundaries are a clear example: if startup returned a value and the caller ignored it, the server could boot in a broken state and serve requests against nothing, whereas a declared exception stops startup immediately. Keep retry logic in your task queue rather than inline inside functions.

## SQL Over Application Caches
Profile the query before adding an application cache. A single indexed SQL join typically runs in under 3 ms, whereas a cache introduces invalidation bugs, stale reads, and a second source of truth. Fix the query or schema first, and add a cache only after benchmarks prove you need one.

## Pure Function Assertions Over Mocks
You can test a pure function directly with `assert f(input) == expected_output`. When you need nine mocks to test one function, that function hides nine dependencies. Extract the pure logic so your tests assert directly on return values, and verify the wiring separately with integration tests against real services.

## Type Declarations Over Imperative Validation
Instead of scattering `if not isinstance(x, str)`, `if len(x) > 255`, and `if not re.match(...)` checks across function bodies, declare each rule in a validation schema, a `TypedDict`, a SQL column constraint, or an `<input type="email">` attribute. You declare the rule once, and the runtime, type checker, database, or browser enforces it everywhere.

## Context Managers Over Instance State
Instead of storing `self._connection = await connect()` on a class instance, open the resource in a context manager such as `async with create_connection(config) as conn:`. Python opens and closes the connection within one scope, prevents persistent state from leaking into callers, and leaves nothing behind to clean up after a crash.

## Configuration as Parameters
Instead of attaching `self._config` inside `__init__`, pass `config: dict` explicitly to every function needing it. You make the dependency visible right in the function signature, eliminating hidden state and preventing startup-order bugs.

## No Implicit Defaults
When you write a default parameter like `def f(x, timeout=30)`, Python silently fills in omitted arguments. Inside the function, you cannot tell whether the caller chose 30 seconds on purpose or forgot to pass a value, and callers relying on the default leave the non-default branch untested. Represent an absent value explicitly in a bounded type—such as a `Maybe` or a named `Nothing`—and resolve it in a visible boundary step covered by your test suite.

## Simple Gherkin Steps Signal Honest Architecture
When you write 30 lines of mock setup for one Gherkin step, the function under test hides too many dependencies. When a function is pure, you simply call it in the step and assert on the return value. Short, direct steps tell you the architecture stays clean.

## Declarative Equivalents Over Framework Lifecycle Hooks
Replace browser lifecycle hooks like `componentDidMount`, `useEffect` cleanups, and `ngOnInit` with HTMX attributes declaring when to load (`hx-trigger="load"`) or with server-rendered HTML arriving ready to display. You eliminate browser setup and teardown sequences altogether.

## Strangler Pattern for Migration
Extract one pure function from one class method per sprint, then update the method to call that function. The class stays in place and its public interface stays unchanged. After a few months, the class shrinks to a thin shell you can delete safely in one cleanup pass.

## Dispatch Tables Close Open Input
Every dispatch table lists the keys it handles and ends with an explicit catch-all entry—never a silent fallback. For the channel table above, your tests cover both named handlers and the miss case. When a caller passes `"fax"`, the catch-all returns a verbose `NoMatch` value carrying `{"accepted": ["email", "sms"], "arrived": "fax"}` without running either handler.

The pipeline carries that value forward, and callers must handle the miss explicitly before using any handler result. Under `honest-type` §13.7, you can also attach a declared policy converting the miss into a verbose `Fault` (naming what was expected, what arrived, and the function) to halt the pipeline. Avoid bare subscripting, which can raise an unhandled `KeyError` before the catch-all runs, and avoid silent fallbacks like `table.get(key, default)`, which disguise an unmatched key as a valid hit.

## Atomic Test-and-Set Over Check-Then-Act
When you guard a shared resource by reading a value and writing it in a second step, you leave a race window open: another caller can read the same value in between, letting both proceed as if they hold exclusive access. Under OS threads this race can appear intermittently and resist reproduction, while under an async runtime any `await` between the read and write—even a log call, metric, or minor I/O—makes the race almost certain in ordinary code. Replace the two-step check with one atomic operation—such as an atomic insert, compare-and-swap, or insert-if-absent—whose return tells you whether you acquired the lock or another caller already holds it. Write a caller-unique token rather than a shared sentinel value, because later callers can read a shared sentinel back, match it, and falsely report success.

## References Resolve Statically
Every identifier you emit in a rendered file crosses a boundary: an `hx-get` points to a route, a `class` points to a stylesheet rule, and a `{% include %}` points to a template. If your test checks only whether the HTML contains a string, two passing tests can still describe a button and a target that never connect. Resolve every emitted reference against its definition at the verification gate instead of waiting to catch dead links in a browser, and generate matching files from one shared declaration whenever possible so they cannot drift apart.
