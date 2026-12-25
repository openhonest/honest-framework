# The Declaration Review Cycle

Use this guide to bring a module's architecture file (`.hd`) into agreement with its Python code, one module at a time. The author proposes a declaration, the reviewer inspects the rendered architecture map and flags mismatches, and the author fixes them.

We wrote this guide for programmers building an automated review harness for the loop. Below, we express every check the reviewer ran in practice (`R1`–`R11`) as a predicate over `honest-design`'s intermediate representation (IR), paired with the real module case that uncovered it. Whenever the IR alone cannot settle a check, we document that limit explicitly so your harness asks a human instead of guessing.

## What passes between the three moves

Review one module at a time in build order (see the framework spec, *The build order*), rather than alphabetically. You evaluate each module against the declarations of the modules it depends on, so reviewing `check` before `design` tests `check` against a dependency file that may still contain errors.

Six artifacts move through the loop, each with a clear owner:

| Artifact | Path | Written by | Read by |
|---|---|---|---|
| The declaration | `python/honest-<m>/honest-<m>.hd` | Author | `honest-design`'s reader |
| The IR | in memory, from `read_hd(source)["ok"]` | `honest-design` | The map generator, `honest-check`, review harness |
| The map | `map.html` | `architecture-explorer/build-map.py` | Reviewer |
| The code | `python/honest-<m>/src/honest_<m>/` | Author | `honest-parse` |
| The export list | that package's `__all__` | Author | `HC-REF005` |
| The scenarios | `specs/features/honest-<m>.feature` | Author | Bijection gate |

The reviewer inspects only `map.html`, which `build-map.py` renders directly from the IR, which `honest-design` parses directly from the `.hd` file. Because the reviewer sees nothing outside the IR, a harness can automate every mechanical part of their review directly over the IR.

## The IR a harness reads

`read_hd(source)` returns either `{"ok": {"modules": [...]}}` or `{"err": fault}`. Each module record carries:

`chains`, `dispatches`, `entries`, `envs`, `examples`, `functions`, `html_attrs`, `inputs`, `layer`, `name`, `outputs`, `routes`, `sets`, `stores`, `surface_declared`, `surfaces`, `types`, `vocabularies`

Each function record carries:

`awaited`, `column`, `invokes`, `name`, `note`, `params`, `raises`, `ret`, `role`, `side_effects`

`honest-design` derives `column` from `role` through a closed table: `boundary_in` (an entry boundary, often called a "door") maps to column 1, `reader` also maps to column 1, `orchestrator` maps to column 2, a bare `fn` (pure function) maps to column 3, and `boundary_out` maps to column 4. When `honest-design` sees an unknown role, it raises an error instead of defaulting to a column.

Your harness also parses the Python source through `honest-parse` so it can cross-check the `.hd` file against the real code.

## The checks the reviewer actually ran

Each check below states its predicate, its real-world case, and its severity. The checks are independent, so your harness should run all of them in order.

### R1: A module with more than one function and no declared call

Check the predicate `len(functions) > 1 and sum(len(f["invokes"]) for f in functions) == 0`.

On `honest-parse`, the reviewer saw no connecting arrows on the panel and asked: "I see no lines (so no contracts)." The `.hd` file listed fifteen functions and zero calls, even though the Python code made eleven internal calls: ten language wrappers each called `parse`, and `first_error_node` called `walk`.

You need R1 alongside R2 because `HC-R002` checks arrow directions between columns by reading `invokes`. When a module declares zero calls, `HC-R002` runs zero comparisons and reports clean even though the `.hd` file says nothing about its call graph. Checking for zero calls up front stops a silent file from passing as clean.

Report R1 as an `error`. Multi-function modules whose functions never call each other are rare enough that silence should fail explicitly rather than pass.

### R2: A call the code makes and the declaration does not

For each declared function, find the callees `honest-parse` detects in its body, intersect that set with the function names declared in the same module, and subtract the function's declared `invokes`. Fail if any callee remains.

Keep the intersection restricted to the current module, because other callees may come from another module or Python builtins; `HC-REF005` checks cross-module calls separately. In `honest-parse`, the Python source contained eleven internal call edges while the `.hd` file declared zero.

Report R2 as an `error`, because missing call edges mean the `.hd` file disagrees with the code.

### R3: An empty output column with nothing said about outputs

Check the predicate `not [f for f in functions if f["role"] == "boundary_out"] and not outputs`.

On `honest-parse`, column 4 stood empty, so the reviewer added: "and no output." The `.hd` file declared `inputs = { "tree-sitter" }` and omitted `outputs` completely, yet the validator reported zero faults because `honest-design` sets `surface_declared` to true as soon as either `inputs` or `outputs` appears.

Record an explicit limit in your harness here. In the current IR, an explicit `outputs = { }` and an omitted `outputs` line produce the exact same shape (`outputs: []` and `surface_declared: true`). Your harness can flag the empty column, yet it cannot tell whether the author deliberately wrote `outputs = { }`. Until `honest-design` distinguishes both forms in the IR, report R3 as a `warning` and explain that limit in the message so a human reviews it.

### R4: Many doors

Check the predicate `len([f for f in functions if f["column"] == 1]) > 1`, focusing specifically on column-1 functions whose `side_effects` list is empty.

On `honest-parse`, the reviewer saw eleven cards stacked in column 1. Ten functions claimed the role `boundary_in` even though they performed no external I/O; only `parse` touched tree-sitter. A `boundary_in` function is meant to be an external entry point, yet ten declared entry points merely called an eleventh.

Your harness can flag any column-1 function with an empty `side_effects` list outright as a contradiction. However, the harness cannot choose how to collapse those functions. In `honest-parse`, the reviewer chose one input boundary, one orchestrator, and a dispatch table over a pure function. Report R4 as an `error` for the contradiction and leave the target architecture to a human.

### R5: A declared return type the code does not return

Compare each function's declared `ret` against what the Python code actually returns. You can decide two mismatches without full type inference: a function declared to return a record while returning a bare tuple, and a function declared to return a named type while at least one path returns `None`/nothing.

In `honest-parse`, `line_col` declared `-> Position` (a record of line and column) while returning a bare tuple, and `first_error_node` declared `-> Node` while returning nothing on a clean syntax tree. The feature file already said "or nothing," so the scenario matched the code while the `.hd` file contradicted both. When your harness reads the feature file alongside the `.hd` file, it catches that mismatch automatically.

Note one grammar limit: `.hd` currently has no syntax for optional/union returns like "`Node` or nothing," and no file in the repository uses one. Your harness must report that no legal `.hd` syntax repair exists instead of demanding an invalid edit. In `honest-parse`, the author avoided changing the grammar by redesigning the signature to `error_nodes(root) -> list<Node>`, where an empty list represents a clean tree and callers cannot forget to handle it.

Report R5 as an `error` for the tuple mismatch and as an `error` (no legal `.hd` syntax repair) for the optional-return case.

### R6: A module with no export list

Verify that the Python package defines a literal `__all__`.

Because `honest-parse` lacked `__all__`, `HC-REF005` skipped it and left the module unverified in the declaration gate. Report R6 as an `error`: a missing or dynamically computed `__all__` must fail explicitly rather than pass as an empty surface (see `HC-REF005` in the `honest-check` architecture spec).

### R7: The map did not change after a claimed fix

Hash the IR before and after every review turn claiming a `.hd` update, and fail if both hashes match.

During Round 1, the author wrote the architecture spec and paused for review without editing `.hd`, prompting the reviewer to ask: "did you fix the .hd file? I am still seeing the same thing."

Your harness benefits most from R7 because R1 through R6 inspect one snapshot at a time, whereas R7 verifies the review loop itself. The harness hashes two IR snapshots cheaply with zero judgment and catches stale handoffs immediately. Report R7 as an `error`.

## The order of work inside a round

Run every remediation round in four strict steps, writing the `.hd` file second rather than last:

1. **Write or update the spec:** Document the module's target architecture in its spec file. (`honest-parse` was the only module without one, so the reviewer's shape became its first spec.)
2. **Update the `.hd` file:** Match the `.hd` file to the spec before editing Python code. The gates will immediately flag newly declared functions you have not written yet—for example, the four functions added for `HC-REF005` appeared as unbuilt promises until step 4, which is expected.
3. **Write a failing test:** For a brand-new function, an `ImportError` is a valid first red state, and behavioral assertions keep dummy stubs red until you implement the real logic.
4. **Implement the code**, then update call sites, and finally update the Gherkin scenarios.

Run the verification gates after steps 2, 3, and 4. A harness driving this loop must refuse to advance to the next step while the current step's gates remain red.

## What the reviewer caught that was not in the declaration at all

Two mistakes during review came from tooling errors rather than the `.hd` file itself, and your harness should guard against both:

- **Wrong map renderer:** The author first drew a four-column diagram with a custom script over `honest-design`'s `render()` instead of the canonical generator. The reviewer spotted it right away: "this is the old explorer." Two stale diagram copies sat on disk, one emptied by an earlier sync. Pin the canonical generator path (`architecture-explorer/build-map.py`) in your harness and reject diagrams from anywhere else.
- **Regex parsing over `.hd` text:** When the author searched `.hd` files for `fn `, the pattern skipped every function carrying a role prefix (like `boundary_in fn` or `orchestrator fn`), hiding 28 declared functions and reporting them as undeclared. Always read `.hd` files through `read_hd` in your harness rather than scanning raw text.

## What a harness cannot replace

Three judgment calls in this review have no mechanical answer and must stay with a human reviewer:

- **Choosing how to collapse boundaries:** R4 flags side-effect-free doors as a contradiction, yet deciding on "one input boundary, one orchestrator, and an extension dispatch table" requires human design judgment.
- **Deciding whether to extend `.hd` syntax:** Fixing R5's optional-return case requires either adding union types to `.hd` or changing the function signature. Both paths alter contracts and need human sign-off.
- **Handling newly exposed real errors:** When we added `HC-P018` to the adoption table, `honest-check` promoted two real bugs in `honest-test` from `info` to `error` and turned the gate red. Your harness must report those failures and stop rather than silencing them.

If a harness automates past these decisions, it recreates the exact failure this workflow prevents: a green report hiding an unresolved design question.

## The round log

We logged each round below in chronological order as calibration data. A working harness should reproduce these exact findings on the same inputs.

### Round 1: honest-parse (2 October 2026)

At the start of Round 1, `honest-parse.hd` listed 15 functions, declared `inputs = { "tree-sitter" }` with no `outputs` line, declared zero calls, and marked 11 functions as `boundary_in`. The package had no `__all__` export list and no architecture spec (the only module missing one). Despite all of those gaps, the validator reported zero faults.

| Turn | Move | What happened |
|---|---|---|
| 1 | Author proposes | Rendered a four-column diagram with an ad-hoc script calling `honest-design`'s `render()`. |
| 2 | Reviewer catches | "this is the old explorer, please ask explorer for the latest." The canonical generator is `commercial-honest/products/architecture-explorer/build-map.py`. Two stale copies sat on disk; a sync on 14 September had emptied one while leaving a `.agents.md` describing deleted files. |
| 3 | Author remediates | Ran the canonical generator across all 16 framework declarations, pointing its root at the framework repo from outside to avoid editing uncommitted work in the explorer repo. |
| 4 | Reviewer catches | "reorder the explorer to the build order instead of alphabetical." |
| 5 | Author remediates | Reordered the map to match the build order in the framework spec. Because `estimate` was absent from that list, the author placed it third (after `design`), since `estimate` reads size from the declaration. |
| 6 | Reviewer catches | "module: honest-parse. I see no lines (so no contracts) and no output." The reviewer spotted **R1** and **R3** straight off the map. |
| 7 | Author verifies | Found 11 real intra-module call edges in code versus zero declared (ten `parse_<lang>` functions calling `parse`, plus `first_error_node` calling `walk`). Also found **R4** (ten doors, nine doing no I/O), **R5** twice (`line_col` declared as a record while returning a tuple; `first_error_node` declared as `Node` while returning nothing), and **R6** (missing `__all__`). |
| 8 | Reviewer supplies the shape | "abstract the input and orchestrator to 1 each. something like grab file. then the orchestrator picks a pure function based on a dispatch table that scans file extension." This gave the design shape **R4** cannot infer. |
| 9 | Author remediates (step 1) | Wrote `honest-parse`'s first architecture spec from that design, then stopped for review without updating `.hd`. |
| 10 | Reviewer catches | "did you fix the .hd file? I am still seeing the same thing." That turn produced **R7**: the author reported progress without updating the reviewed file. |
| 11 | Author remediates (step 2) | Rewrote `.hd` with `parse` as the single `reader`, `language_of` as the pure dispatch chooser, `parse_source` as the single `orchestrator`, three declared calls, explicit `outputs = { }`, and the ten wrapper functions removed. |
| 12 | Author remediates (steps 3 and 4) | Added a failing conformance law (`ImportError` as the first red), wrote the Python code, updated 84 call sites across `honest-check` and `honest-test`, and updated the scenarios. |

At the end of Round 1, `honest-parse` shrank to 7 functions: one reader, one orchestrator, five pure functions, three declared calls, an explicitly empty output column, and a literal `__all__` list. That moved `honest-parse` onto the verified list in the declaration gate (six packages verified, ten remaining).

During the repair, the author also found a bonus defect: `honest-check` already held an extension table called `language_for_path`, meaning `honest-parse`'s own vocabulary had been living inside one of its consumers. That old table carried only three rows and fell back to Python for everything else, silently parsing Ruby files as Python and reporting clean trees. The new table covers all ten grammars, and a conformance law checks that every grammar in the module is reachable from at least one extension so unreachable grammars fail the gate.

Watch for two tooling mistakes the author hit in Round 1. First, scanning `.hd` files with a text pattern for `fn ` skipped role-prefixed functions and miscounted by 28. Second, a blanket regex replacement across call sites treated `parse_source` as if `"source"` were a language name and injected a language string inside `encode()`, breaking seven call sites the author had to fix by hand. Both errors happened because the author used raw regexes where structured AST and IR data already existed.

At round end, the `parse`, `check`, and `test` suites passed at 33, 66, and 131 test cases, with 9, 21, and 42 laws. The runner reached 100% line and branch coverage with 333 of 333 value cases passing, and both the declaration gate and the bijection gate passed. One gate stayed red due to two pre-existing `HC-P018` errors in `honest-test` that Round 1 exposed rather than caused.

## The four-column law, as the reviewer states it

After Round 1 on 2 October 2026, the reviewer distilled four rules governing `R1`–`R11`:

1. **Nothing starts without a left-edge input:** Every workflow begins when an external caller or trigger passes values into a column-1 boundary. A card with no incoming call is unreachable.
2. **An orchestrator calls the pure functions:** The orchestrator owns process flow and routing logic.
3. **A pure function calls another pure function only for composition, never for business logic:** Because that boundary depends on domain meaning, a human reviewer must inspect the pair.
4. **Every orchestrator reaches at least one output (or returns an answer through a door):** When column 4 sits empty, the module often hides I/O inside a pure function instead of avoiding I/O.

Rule 4 turns an empty output column from a visual quirk into a real design check. When `honest-parse` displayed no outputs and the author assumed that was fine because the module only reads, rule 4 forced the real question: what consumes the module's answer, and where do any writes go?

### R8: An orchestrator nothing reaches

Flag any orchestrator that no column-1 function calls and that no verified route or import entry reaches at a real callsite.

In `honest-parse`, the author gave `parse_source` an entry claiming external modules imported it, even though nothing in the framework actually imported `parse_source`. That fake entry hid a red card reporting a real orphan. Your harness must verify every entry against actual code: an import entry passes only if another module imports that name, and a route entry passes only if the server mounts that route. Report R8 as an `error`.

### R9: A pure function the orchestrator does not call

Flag any column-3 function whose only callers are other column-3 functions.

In `honest-parse`, only `first_error_node` calls `walk` inside the module. That call is valid only if the pair performs pure structural composition with zero hidden business logic—a call only a human can make. Report R9 as a `question` (never an automatic pass or fail), listing each pair for human review.

### R10: An orchestrator whose work nothing consumes

Flag any orchestrator whose declared calls reach no `boundary_out` **and** whose return value flows back to no column-1 door declaring a non-empty return type.

On 3 October 2026, the reviewer amended the original version of R10 ("calls no `boundary_out`") because returning a value to a caller differs from writing to an external sink. A read-only module hands its answer back through its door rather than writing to a fake `boundary_out`. On `map.html`, return values travel right-to-left and stop at the door, whose return type defines the contract with external callers.

In `honest-parse`, `parse_source` calls `language_of` (pure) and `parse` (reader). Under the amendment, calling no `boundary_out` is fine on its own, yet `honest-parse` declared no door at all—leaving nowhere for `parse_source` to return its answer. Report R10 as an `error`.

### R11: A module nothing consumes

Flag any module declaring no `boundary_out` function **and** no column-1 door with a return type.

When R11 fires, either the module buries undeclared I/O inside a pure function, or nothing consumes the module's answer. Your harness should report both possibilities and list any pure functions touching external resources.

Because a `.hd` file describes only one module, a calling module models another module as an external boundary (just as `honest-parse` models tree-sitter): use a `reader` when the caller fetches a value back, or a `boundary_out` when it writes. Programmers therefore declare cross-module return values twice—once on the callee's door and once on the caller's reader—and `HC-REF005` verifies that both sides agree. Report R11 as an `error` (it fired on 15 of the 16 modules at the time of writing).

## The development method

On 3 October 2026, after watching Round 1 build a module backwards, the reviewer wrote down a five-stage build sequence. While `R1`–`R11` catch broken declarations, following these five stages in order prevents you from writing broken ones in the first place:

1. **Declare every external input (caller or trigger) and every output first:** These boundaries define why the module exists. Keep them thin—I/O only, with zero business logic or data transformation.
2. **Decide how many orchestrators you need:** Wire one orchestrator to many inputs, or one orchestrator to one input; never wire multiple orchestrators to one input.
3. **Write the orchestrator's data dictionary:** Specify every input, every output, and every record passed to or returned from pure functions.
4. **Revisit the inputs:** Add any secondary pulls the orchestrator turned out to need, such as a system clock or external reader.
5. **Fill in the pure functions one orchestrator path at a time**, writing each function's data dictionary as you go.

Stages 1 and 2 establish what the module does for external callers, while stage 5 fills in internal details. When you start from an existing list of helper functions instead, you lock in internal shapes before clarifying what the module is for.

### What went wrong on honest-parse in Round 1

In Round 1, the author started at stage 5: took 15 existing functions, collapsed 10 of them, labeled one a reader and one an orchestrator, declared their calls, wrote code, added entry lines, and chased red cards on the map.

Because the author skipped stage 1, `honest-parse` ended up with an input and neither an output nor a returning door. The orchestrator added in stage 2 had nowhere to send its result, which `map.html` flagged immediately as "calls no output."

Your harness should block work on later stages whenever an earlier stage remains incomplete. Otherwise, programmers and agents naturally jump to stage 5 where concrete code already sits in front of them.

### Round 2: honest-parse, declared again from step 1 (4 October 2026)

Round 1 passed every automated gate while remaining designed backwards. In Round 2, the author discarded that `.hd` file and rebuilt it from stage 1, reading only the feature file, the spec, and external imports before touching internal functions.

- **Stage 1 findings:** Only two external actors touch `honest-parse`: another module requesting a syntax tree, and tree-sitter providing the grammars. That produced two column-1 cards—a door for `"caller"` and a reader for `"tree-sitter"`—plus an explicit `outputs = { }` because the module returns results through the door.
- **Stage 3 findings:** Grammar names form a closed set of ten words, so you declare them as a vocabulary rather than an open `str` (item 12 in the `hd` skill). The same pass caught `Result` named in the old file without being declared anywhere (item 16 in the `hd` skill).
- **Why three cards stayed red:** Nothing inside `honest-parse` calls `node_text`, `line_col`, or `first_error_node`, because `honest-check` and `honest-test` import all three directly without going through a door. Wrapping one-line tree helpers in dummy doors would create pointless forwarders. Leaving those cards red exposed a genuine design tension Round 1 had hidden behind four fake entries.
- **Extra defect fixed:** `parse` raised a bare `KeyError` on an unknown grammar name, showing only the missing key—not what was requested, which grammars exist, or how to fix it. `parse` now refuses unknown grammars with a named typed error, and the author updated the old conformance law that had pinned the bare `KeyError`.
- **Two open decisions for the author:** First, decide whether those three tree helpers should become private or move into a dedicated library module. Second, reconcile the failure shape across six modules whose `.hd` files declare `-> Tree | Fault` while their Python code returns an `ok`/`err` envelope. Parameter-count checks alone cannot spot either issue.

### Round 3: the seam, and two vocabularies nothing closed (6 October 2026)

Round 3 reviewed a cross-cutting bug pattern that appeared three times in two days: a programmer proposed a design assuming a set of words was closed, even though nothing in the grammar or validator actually closed it.

Three proposals hit this pattern:

1. A matcher from another session treated seven targets for side effects as a closed vocabulary, even though any module could invent an eighth string in its surface block.
2. Metrics designed to catch domain-noun decomposition relied on `layer` values flowing toward the foundation, yet `layer` was unchecked free text ignored by the grammar, reader, and validator.
3. Cross-module seams could name a target module without naming which door was called, leaving 74 code connections represented by one coarse line.

Separate an unimplemented rule from an open design question. We closed `layer` right away because its six allowed values were already documented as guidance—enforcing them simply fixed an implementation lag. We left the side-effect target list open because its values depend on every repository writing `.hd` files, and nobody has decided where that vocabulary should live. Your harness must enforce documented rules automatically while escalating undecided vocabularies to a human.

Before debating breadth metrics, we measured the repository: 7 of the 16 modules declared no side effects at all, and the widest declared profile listed only 2 targets. Any breadth metric run today therefore measures declaration coverage rather than module coherence. Sharing those counts convinced the other session to mark its metrics provisional until seam declarations exist.

The author also caught three harness bugs of the same shape in Round 3:

- The catalogue gate marked a rule as implemented whenever its ID appeared in the adoption table (four days after fixing a bug that counted IDs inside comments). Adding two rules to the table made the gate report them emitted before anyone wrote code. The author tightened the check to verify that code actually passes the ID to the diagnostic constructor.
- The author added dotted side-effect names to the reader before updating the validator, so the validator compared the dotted string against bare module names and rejected every seam.
- The gate read a diagnostic field called `file` when the actual field name was `path`, crashing instead of reporting findings.

Whenever a design assumes a closed vocabulary, run one quick command to check what actually enforces it before investing build time. Two designs in two days skipped that check, and a single command would have caught both.
