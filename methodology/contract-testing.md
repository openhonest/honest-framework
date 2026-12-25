# Contract Testing Methodology

Use this workflow to verify a feature end-to-end: map the user journey, trace every step to a function, write down the contracts between functions, and test every branch and boundary.

## Why This Exists

Isolated unit tests can all pass while the feature itself breaks in production. Teams usually hit four gaps:

- A caller passes different arguments than the unit test assumed.
- A function returns a shape that breaks what the consumer expects.
- The test suite never exercises a branch in the user journey.
- Two systems share a wire format with an undocumented constraint.

When you start from the user's actions and work inward, you anchor every test to real behavior.

## Step 1: Map the User Journey

Start from the user's first action and trace every step to the final visible screen. Record every branch, including errors and edge cases, rather than stopping at the happy path.

Follow five steps to build the map:

1. Open the UI, perform the user's action, and write down what happens.
2. At each step, ask what else could happen and write down every branch.
3. Number each node and show branches with tree notation:
   ```
   8.  POST /api/endpoint
   9.  ├─ 9A: Validation fails → error HTML
       ├─ 9B: Auth expired → redirect
       └─ 9C: Valid → continues
   ```
4. Track parallel paths—such as background tasks, SSE streams, and WebSockets—as separate tracks joining back into the main journey.
5. Include lifecycle events such as timeouts, reconnections, and server restarts.

Use the node and branch totals as a sanity check. If you end up with only 10 nodes and 2 branches, you have probably missed error paths or lifecycle transitions. Non-trivial features typically produce 20–40 nodes and 10–20 branches.

## Step 2: Trace Each Step to a Function

For every numbered node in your map, record three details:

- The **file and function** handling the step
- The **caller** invoking that function
- The **consumer** reading the function's output

When you trace these links end-to-end, you get a call chain where every edge defines a contract.

## Step 3: Document Contracts

Write down the exact agreement between caller and callee for every function:

- **Inputs** specify what the caller provides (types, valid ranges, and edge cases).
- **Outputs** specify what the function returns (type, shape, and possible values).
- **Side effects** specify what the function mutates (state, DOM, database, or network).
- **Invariants** specify conditions you must preserve on every call (for example, "reassembled output == original input").

Write contracts as tables or structured entries rather than loose prose:

```
CONTRACT: _render_progress_html(progress_dict) → str

| Branch | Input              | Output                        |
|--------|--------------------|-------------------------------|
| 25A    | not active         | ""                            |
| 25B    | active, <2s        | ""                            |
| 25C    | active, >=2s, 1-99 | progress span (single line)   |
| 25D    | progress >= 100    | completion modal (multiline)  |
| 25E    | progress == -1     | error modal (multiline)       |

Invariant: 25D is NOT suppressed by the 2-second window.
```

Put every branch from your user journey map into a contract. If you leave a branch out of the contracts, your test suite will miss it.

## Step 4: Write Tests Against Contracts

Follow four guidelines for every contract test you write:

1. **Name the exact contract and branch** with a specific label like `"CONTRACT 24, branch 25D: completion modal"` instead of a vague name like `"test_render_progress"`.
2. **Pass the exact input from the contract** rather than a convenient approximation that skips edge cases.
3. **Assert the exact output from the contract** by checking that the HTML contains `'import-complete-modal'`, `'64'`, and `'outlook'`, rather than asserting only that the function returned some HTML.
4. **Cover every branch** by writing five tests whenever a contract lists five branches.

Count your assertions when you finish. Write at least:

- One assertion per contract branch
- One assertion per invariant
- One end-to-end assertion per parallel path

If `total_assertions < total_branches`, you still have at least one uncovered branch.

## Step 5: Test Across Boundaries

The hardest bugs hide where two systems hand off data:

- Across **Python → SSE wire format → Browser JavaScript**, multiline newline bugs in SSE show up.
- Across **HTMX response → DOM swap → JavaScript handler**, mismatched HTML formats break handlers.
- Across **Background task → shared memory → SSE poller**, timing and race bugs appear.
- Across **Middleware → StreamingResponse → browser**, response buffering breaks SSE streaming.

At each boundary, check what the sender produces and what the receiver expects, then write a test verifying that both sides match exactly.

Here is an example boundary test for multiline SSE output:

```python
# Sender: _progress_stream yields SSE-encoded multiline HTML
# Receiver: EventSource reassembles data: lines with \n joins
# Test: reassembled output == original HTML

lines = html.split("\n")
sse = "".join(f"data: {line}\n" for line in lines) + "\n"
parts = [l[6:] for l in sse.split("\n") if l.startswith("data: ")]
reassembled = "\n".join(parts)
assert reassembled.strip() == html.strip()
```

### Static references are boundaries too

Cross-file references form boundaries just like wire formats do. Whenever you test an artifact's **shape**—such as a rendered HTML fragment, a config file, or a stylesheet—also verify that every identifier it **references** exists where you defined it. Rendered HTML and templates routinely point to definitions in other files: an `hx-get="/api/…"` expecting a mounted route, an `onclick="openMenu('X')"` expecting `X` in a JS config object, a `class="widget-panel"` expecting a stylesheet rule, or a `{% include %}` pointing to another template. If you check only whether the HTML contains those strings, a "dead button" can pass every shape test even though its target is missing.

For every external identifier a template or file emits, add a test verifying that the target exists:

```python
# For each nav button emitting toggleMenu('X') + a dropdown container selector:
assert 'X' in parse_menu_config(base_html)            # the JS config key exists
assert f'{dropdown_selector}:not(.active)' in css     # the CSS rule exists
# ...and the route it hx-gets is mounted (a route test covers that reference).
```

These tests read files directly without launching a browser, server, or database, so they run fast and deterministically. Keep them out of end-to-end browser tests, which catch a dangling reference only by accident while adding latency and flakiness. When you maintain three separate files (HTML, JS config, and CSS) that must stay in sync, you can eliminate drift permanently by generating all three from one shared declaration; until you do, keep reference checks in your test suite.

## Step 6: Honest Code Audit

Audit every function in the chain against five criteria:

- **Pure functions** perform no I/O, trigger no side effects, and keep no hidden state.
- **I/O functions** sit at the boundary rather than inside business logic.
- **HTML** lives in templates rather than Python f-strings.
- **State mutations** appear explicitly in the contract.
- **Error paths** surface faults to the user instead of swallowing them silently.

## Checklist

Verify every item before you call a feature tested:

- [ ] You mapped the user journey with numbered nodes.
- [ ] You documented all branches (happy path plus every error and edge case).
- [ ] You stated the total node count and branch count.
- [ ] You traced every node to a `file:function`.
- [ ] You documented a contract for every function boundary.
- [ ] You wrote at least one assertion for every contract branch.
- [ ] You tested every wire boundary so sender output matches receiver input.
- [ ] You verified directly—without relying on browser tests—that every referenced identifier (route, config key, CSS class, template include) resolves to a real definition.
- [ ] You stated the total assertion count.
- [ ] You completed the Honest Code audit.
- [ ] You ran an end-to-end browser test confirming the visible result.
