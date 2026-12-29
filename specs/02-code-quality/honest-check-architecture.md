# honest-check: Architecture Specification

**Version:** 0.1 (Draft) **Date:** March 15, 2026 **Status:** Active **Author:** Adam Zachary Wasserman

---

## 1. Purpose and Scope

honest-check is the **pre-auto-generation** verification layer of the Honest Framework. It answers a single operational question:

> *Can the complete auto-generated test suite be generated from this code's declarations?*

If yes — the code is honest. Auto-generation proceeds; honest-test runs the generated suite. If no — the code is **dishonest**. No test suite can be generated, so no testing can occur, so no shipping can occur. The code is rejected at the pre-commit boundary.

### 1.1 Closed world, fail closed

honest-check assumes a closed system. Everything except a runtime value is statically knowable once the AST is built, because every reference resolves to something the source declares: a dispatch table's handlers, a vocabulary's members, a template's search roots, the closed set a boundary classifies its input into. So honest-check never skips a construct it cannot resolve at first glance. It traces the reference to where its value is decided in the code it also reads, enumerates the closed set, and resolves every member. A `{% include some_var %}` is followed through the `render` call that set `some_var` to the closed vocabulary that variable ranges over, and each template the vocabulary admits is resolved against the roots. The only thing that is not knowable is a value, and a value is never a reference: plain content interpolation such as `{{ user.name }}` printed as text is data, and nothing touches it.

When a trace reaches a source that is not closed (an unbounded input, a reference whose target is a free runtime value, an indirection whose target the source does not fix), the closed-world assumption is false at that point, and honest-check raises the alarm at once instead of skipping. It reports the failure at the unclosed source, the boundary that admitted an unbounded value, not at the use site downstream. A skip certifies nothing while reading as a pass, which is the opposite of the checker's job: it proves a forbidden shape is absent, and it cannot prove absence through a construct it declined to read. There is therefore no "dynamic, so skipped" bound anywhere in honest-check; where earlier rule text called such a skip "the stated bound of the check," that bound is removed, and the construct is traced or it fails.

Every HC rule is a precondition for auto-generation. Each rule, when it fires, names one reason auto-generation cannot produce a complete suite:

| Rule family | What auto-generation cannot do when the rule fires |
|---|---|
| HC001, HC002 | Cannot generate chain contract tests — vocabulary missing or incompatible |
| HC003, HC011 | Cannot generate unambiguous classification — recognizers overlap or are catch-all |
| HC006, HC007 | Cannot generate composed-type or chain tests — references unresolved or chain empty |
| HC-SM01/02/05 | Cannot generate exhaustive state machine tests — state/event space incomplete |
| HC-P001 | Cannot enumerate dispatch paths — branches are not data |
| HC-P003, HC-P010 | Cannot verify purity — no classes (inheritance), non-serializable data |
| HC-P002 | Cannot verify the caught path — catching in business logic hides faults from the manifest |
| HC-P004, HC008 | Cannot verify boundary isolation — I/O outside declared boundaries |
| HC-P013 | Cannot enumerate the routing key's value space — a predicate behind a database routing key is unbounded |
| HC-P014 | Cannot distinguish slots — recognizer reuse collapses semantic roles |
| HC-P015 | Cannot exercise the omitted-argument region — a default absorbs the caller's omission, so no generated case covers the path where the argument is absent |
| HC-P016 | Cannot verify purity — closure carries mutable state |
| HC-P017 | Cannot generate serialization tests — HTTP output function has no declared vocabulary |
| HC-P018 | Cannot enumerate the callees — a call whose target set is unbounded makes the call graph infinite |
| HC-P019 | Cannot enumerate the miss — a lookup's fallback default serves an unknown key as a known one, so no generated case covers the unknown-key path |
| HC-P020 | Cannot enumerate the miss — a dispatch table read without a guard can raise a bare KeyError before the catch-all reports the miss |
| HC-R001 | Cannot reach every function — orphan function has no declared role |

**honest-check is the gate between dishonest code and the auto-generation pipeline.** Code that passes honest-check has a complete auto-generated test suite. Code that fails has no test story at all.

It reads source files, resolves aliases, walks abstract syntax trees, and reports violations. It never executes application code. It never modifies files. It produces a report. Its exit code is the signal to the commit gate: 0 = generatable, 1 = dishonest, 2 = internal failure.

**Boundary to honest-test.** honest-check asks whether auto-generation *can* run; honest-test asks whether the generated suite *passes*. Rules that can be verified by reading code belong here. Rules that require running the generated code belong in honest-test. When a rule cannot be verified statically but an analog exists at runtime, honest-check emits an `info` diagnostic directing the developer to the corresponding honest-test check.

### 1.1 Relationship to Other Specs

The rule algorithms in this document were originally specified in `honest-type-architecture.md` sections 14 and 15. That document now defers to this one as the canonical reference for all HC rules. `honest-type-architecture.md` retains its own construction-time validation (reserved word checks, vocabulary overlap) as first-class behavior of the `vocabulary()` constructor — those are not honest-check rules, they are runtime errors that happen to fire at construction time.

### 1.2 What honest-check Covers

- Honest Framework structural rules: vocabularies, bindings, links, chains, composed types, state machines
- Honest Code principle rules: the architectural positions from `honest-code-principles.md` that are statically verifiable
- Cross-language minimum rules: a language-agnostic core that every implementation must support
- Language-specific guidance: how each rule manifests in each target language

### 1.3 What honest-check Does Not Cover

- Runtime behavior: correctness of business logic, purity verification, idempotency — these belong in honest-test
- Performance: profiling, benchmarking, runtime measurement
- Security: authentication, authorization, cryptographic correctness — these belong in honest-auth
- Style: formatting, naming conventions, line length — use language-native formatters

---

## 2. Invocation Surfaces

honest-check has three invocation surfaces. The rule set is identical across all three. The delivery mechanism differs.

### 2.1 CLI

The primary invocation surface. Every language implementation must support CLI invocation.

```
honest-check [options] [paths...]
```

**Options:**

| Flag | Description |
|---|---|
| `--config` | Path to `honest-check.toml` (default: nearest ancestor directory) |
| `--format` | Output format: `human` (default), `json`, `github`, `junit` |
| `--severity` | Minimum severity to report: `error`, `warning`, `info` (default: `warning`) |
| `--fix` | Apply auto-fixable corrections (conservative subset only) |
| `--watch` | Re-run on file change |
| `--rule` | Run only the specified rule(s): `--rule HC001 --rule HC-P002` |
| `--no-rule` | Suppress specific rule(s) |
| `--report` | Count every rule's findings across the tree and exit 0 (section 2.1.1) |

**Exit codes:**

| Code | Meaning |
|---|---|
| 0 | No errors (warnings may be present) |
| 1 | One or more errors at or below the declared adoption level |
| 2 | Configuration error or honest-check internal failure |

#### 2.1.1 `--report`

An adopter choosing a level (section 9.4) needs one number per rule: how much would this cost me? `--report` answers it. It runs every rule across the tree and prints the count for each, marking which are enforced at the declared level and which the next level up would add.

```
honest-check: adoption level Boundary — 20 of 58 rules enforced.

  rule        severity  findings  enforced
  HC-P001     error            0  yes
  HC-P004     error            3  yes
  HC001       error          412  no (Typed)
  HC-SM03     warning         18  no (Typed)
```

**A completed `--report` run exits 0 regardless of its findings.** The findings are informational. A configuration or internal failure that prevents the report from completing exits 2.

**Pre-commit hook example (Python):**

```yaml
# .pre-commit-config.yaml
repos:
  - repo: local
    hooks:
      - id: honest-check
        name: honest-check
        entry: honest-check
        language: system
        types: [python]
        pass_filenames: false
        args: [src/]
```

**CI example (GitHub Actions):**

```yaml
- name: honest-check
  run: honest-check --format github src/
```

#### 2.1.2 Governing declaration in base mode

For each source file, base mode looks for a declaration in its enclosing
directories. A directory named `X` supplies the canonical file `X.hd`. The
nearest matching file governs, regardless of the directory's prefix. When the
file declares multiple modules, the first supplies the roles for this check.

If no matching file exists, or the nearest match cannot be read or parsed,
base mode has no declaration-derived roles for that source. Normal diagnostics
still run. A farther declaration cannot supply roles after a nearer match
fails. Discovery supplies declaration context to the existing source checks,
including boundary-role checks, and leaves the normal per-file rule set active.
The explicit `--declaration` crossing mode retains its separate behavior.

### 2.2 Language Server Protocol (LSP)

honest-check implements the Language Server Protocol to provide real-time diagnostics in editors that support LSP (VS Code, Neovim, Emacs, JetBrains IDEs).

**Capabilities:**

| LSP Capability | honest-check support |
|---|---|
| `textDocument/publishDiagnostics` | All HC rules as inline diagnostics |
| `textDocument/codeAction` | Auto-fix actions for fixable rules |
| `textDocument/hover` | Rule documentation on hover over a violation |
| `workspace/symbol` | All declared vocabularies, bindings, chains |
| `textDocument/definition` | Go-to-definition for vocabulary types and chain links |

**LSP server startup:**

```
honest-check --lsp
```

The LSP server reads stdin/stdout using the JSON-RPC 2.0 protocol. Configuration is read from `honest-check.toml` in the workspace root.

**Editor integration notes:**

In LSP mode, honest-check re-runs affected rules incrementally on each file save. Construction-time rules (HC003, HC006, HC011) re-run when any vocabulary definition file changes. Chain rules (HC001, HC002, HC007) re-run when any chain or link definition file changes. Reference rules (HC-REF001, HC-REF002, HC-REF003, HC-REF004) re-run when any template, route, stylesheet, or vocabulary-manifest definition changes, since they resolve a rendered surface's references against the route map (HC-REF001), the template search path (HC-REF002), the classes the stylesheets define (HC-REF003), or honest-format's declared vocabulary manifest (HC-REF004).

### 2.3 Framework Startup Integration

In development mode, honest-check runs at application startup. If violations are found, the application reports them in the terminal and optionally refuses to start.

**Python example:**

```python
# app.py
from honest_check import startup_check

app = FastAPI()

if settings.ENV == "development":
    startup_check(
        paths=["src/"],
        on_error="warn",      # "warn" | "raise" | "halt"
        severity="error",     # only errors block startup
    )
```

**Startup check behavior:**

| `on_error` value | Behavior on errors |
|---|---|
| `warn` | Print violations to stderr, continue startup |
| `raise` | Raise `HonestCheckError` with full report |
| `halt` | Print violations and exit process with code 1 |

The `on_error` choices apply to findings from a completed check. When a required grammar cannot be selected or loaded (§3.2), startup reports the path and reason and exits 2 even under `warn`.

Startup integration runs only construction-time and static analysis rules. It does not run rules that require full AST analysis of the entire codebase, as those are too slow for startup. The subset that runs at startup is declared in each rule's metadata as `startup: true/false`.

**Startup-eligible rules:** HC-SYN, HC001, HC002, HC003, HC006, HC007, HC011, HC-SM01, HC-SM02, HC-SM05. HC-SYN runs first, because a file that does not parse has no architecture to check, so a parse failure blocks startup ahead of every other rule.

---

## 3. Discovery and AST Analysis

### 3.1 Configuration

The CLI reads the file named by `--config` when supplied. Otherwise it selects the nearest ancestor `honest-check.toml`. An unreadable or invalid selected file exits with status 2 and identifies the configuration problem. With no explicit file and no ancestor configuration, the command uses empty configuration.

Positional CLI paths replace `[check].paths` when supplied. Relative configured paths are rooted in the selected configuration file's directory. A command with neither source of paths discovers no files. The `paths` and `disable` settings each require a list of nonempty strings. An empty list is allowed.

```toml
# honest-check.toml

[check]
paths = ["src/pipelines/", "src/vocab/", "src/state/"]
exclude = ["src/migrations/", "**/__pycache__/"]
severity = "warning"
adoption = "Boundary"   # section 9.4; absent means "Declared", the strictest level
declaration = "src/app.hd"   # the module's .hd; HC-R002 and HC-R003 run only where one is named

[rules]
# Suppress specific rules globally
disable = ["HC-P006"]

# Per-rule configuration. honest-check configures only the rules it runs.
# HC-OR003 is honest-check's one configurable rule. min_run has no built-in
# default (see HC-OR003): a project must set it, HC-OR003 runs only when it is
# set, and so a chosen threshold is never confused with a value nobody set.
[rules.HC-OR003]
min_run = 3

# HC-P008 (max_lines) and HC-P012 (max_mocks) are honest-test's rules, which
# honest-check does not run (section 9.4). honest-test configures them in its
# own config, not here.

[startup]
on_error = "warn"
```

### 3.2 File Discovery

An eligible source falls under an input path, is recognized by honest-parse, and matches none of the exclusion patterns. Directory inputs include eligible descendants recursively.

An explicitly requested file with an unsupported extension and an admitted file whose grammar is unavailable both make analysis incomplete. An unmatched dispatch returns `NoMatch` with `accepted` and `arrived`. Checker policy treats failure to obtain a required grammar as an internal failure. The command and startup boundaries report the path and reason to stderr and exit 2. This takes precedence over ordinary findings, severity filters and `--report`. A syntax error under a working grammar remains an HC-SYN finding (normally exit 1).

honest-check takes no language. honest-parse owns the extension-to-grammar table, and the grammar for each file is detected from its extension when honest-parse parses it. Discovery keeps a file when honest-parse recognizes its extension, and the checker requests each file's syntax tree through the declared parser boundary under the grammar honest-parse selects for that file's path. A single run may therefore cover a mixed tree; each file is read under its own grammar, so a Python backend and a browser JavaScript client are checked together, each file under the right rules, with no language named at the boundary.

Extensions honest-parse recognizes:

| Language | Extensions |
|---|---|
| Python | `.py` |
| JavaScript/TypeScript | `.js`, `.ts`, `.mjs`, `.cjs` |
| Ruby | `.rb` |
| Go | `.go` |

### 3.3 AST Alias Resolution

honest-check must resolve import aliases to identify honest-framework calls regardless of how they are imported.

A direct spelling or a resolved import binding identifies the same framework call.

| Binding form | Resolution |
| --- | --- |
| Python named import from `honest_type`, or JavaScript named import from `honest-type` | The local name, including an explicit alias, denotes the imported framework symbol. |
| Python module import or JavaScript namespace import | A member reached through the local module alias denotes that member of the imported framework module. |
| Direct call spelling | The exact framework function name is recognized. |

An alias with no matching framework binding supplies no match.

### 3.4 Declaration Graph

After alias resolution, honest-check builds a declaration graph:

```
declaration_graph = {
    vocabularies: { name → vocabulary_def },
    bindings:     { name → binding_def },
    links:        { name → link_def },
    chains:       { name → chain_def },
    state_machines: { name → state_machine_def },
}
```

Rules operate on this graph, not on raw ASTs. This separates parsing concerns from rule logic.

**Module layout.** The checker keeps three kinds of function apart. The input and output functions are as thin as they can be, and each one talks only to an orchestrator. An orchestrator holds the business and routing logic, and it hands every piece of real processing to a pure function. The pure functions do all of that processing, and they do no input or output.

The startup and command-line orchestrators obtain source bytes and configuration through declared readers, and obtain the parsed root through the declared parser boundary. The check context has a single pure construction path. It contains that parsed root, its node inventory, the alias and role maps, the exact source bytes, the source path, and configuration. A source-only context has no declaration roles. When declaration evidence is admitted, the role map carries that evidence. Aliases have one static resolution rule (§3.3).

Construction and per-file rules receive the same context. The pure checking entry applies the applicable constructor rules and per-file rules, then suppression, and returns diagnostics. Rule evaluation and helper analysis obtain all evidence through their inputs.

The startup, command-line, and whole-program checks use the same grammar and parser recovery behavior. Put parser calls at declared boundaries and supply parsed inputs to pure crossing checks. Public source-taking entry points fail closed on a path with no recognized extension: grammar selection surfaces honest-parse's unplaceable-extension fault (honest-parse-architecture.md, "Where grammar selection and parsing happen"), which the checker carries to exit 2 rather than parsing the file under a default grammar. Keep each reported path and byte span associated with the source that produced it. Declare pure calls against the module that publishes the called function.

Direct source-taking calls fail closed when the file path does not identify a recognized language: grammar selection returns honest-parse's unplaceable-extension fault, and the call carries that fault to exit 2 rather than falling back to the Python grammar. Discovery still excludes unsupported paths, so a built context always carries a recognized extension. Keep a recovered syntax tree available to the consuming check. A per-file check reports the existing syntax diagnostic before other rule findings, and a crossing check uses the information it can reliably recover. For export checking, retain an unambiguous explicit export list recovered from an initializer with an unrelated syntax error. If damage or competing evidence makes the export list uncertain, treat it as unavailable.

A parser failure that yields no tree stops checking the affected input and carries the parser's original fault to the caller. It does not become a syntax finding or a clean result. Startup applies its configured failure disposition to that failure, and the command-line check reports it and exits unsuccessfully. In declaration mode, an unreadable or invalid declaration keeps precedence because declaration admission precedes source analysis. The parser result advances analysis when it contains a tree and ends analysis with the original fault when it contains no tree. When supported public inputs cannot produce a no-tree parser fault, use a fault produced by the parser to exercise the same result-handling and disposition logic that the running checker uses. Verify public reporting and exit behavior with reachable inputs. Public input contracts remain the same. A direct startup findings query takes the source paths and severity threshold. It returns the full findings and blocking subset on completion and carries the original parser fault if no tree is available. The startup entry alone applies the failure disposition supplied by its caller.

When a package has several architecture declarations, a source definition may use a role from a sibling declaration only through an explicit binding to the exact definition and owning card. Validate the binding before using the role. A missing, stale, or conflicting binding grants no role from a sibling declaration. A binding never grants a role to another definition with the same name. Single-declaration packages retain their existing discovery behavior.

The context is supplied through the caller chain. A helper neither reconstructs it nor reads absent evidence from the world. Boundary functions and orchestrators preserve their declared call directions, and rule evaluation remains pure.

### 3.5 Recognizing the framework's constructs

honest-check recognizes the framework's constructs — chains, state machines, template class references, watchlisted calls — inside the rule that checks each one. The declaration graph the context assembler prepares (§3.4) is honest-check's record of the chains and state machines a file declares, resolved against the static import-alias map (§3.3). Rules read that graph without resolving the same binding again.

honest-test recognizes the same constructs by a different mechanism, and the two tools share no recognizer. honest-test loads each module under test and reads its live chains, state machines, components and vocabularies off honest-type's metadata (honest-test §11), rather than extracting them statically from a parse tree. Because it reads the running declarations, it needs no static chain or state-machine recognizer, and no alias resolver of its own.

An earlier design put four static construct recognizers in honest-check — `extract_chains`, `extract_state_machines`, `template_class_references`, `matches_watchlist` — and exposed them for honest-test to import, on the argument that one shared recognizer keeps the two tools from drifting. honest-test never imported them: it loads modules live and reads their real constructs, so static extraction had no consumer. honest-check never called them either, because its rules recognize each construct inline. The four were dead on both sides and have been removed.

### 3.6 Declaration Ownership and Sibling Declarations

In base mode each source file is governed by one declaration. The default is the package's own declaration: the nearest enclosing `honest-*/honest-*.hd`. A package folder may also hold sibling declarations, other `.hd` files in the same folder, each declaring one module of the package. A sibling governs a file only when it owns that file.

A declaration states ownership on its first line, in this form: `# Ownership: this declaration owns <path>.`, where `<path>` is one source file named from the repository root, such as `python/honest-mutation/src/honest_mutation/report.py`. Text after the path is free, so long as it names no second file. A first line that begins `# Ownership:` and does not name exactly one file is malformed. A directory, a wildcard, a second path and a missing path are each malformed. A declaration with no such first line owns nothing and is ignored as a sibling.

Discovery for one file reads the first line of the package declaration and of every sibling, and then decides:

| Owners of the exact file | Result |
|---|---|
| none | the package declaration governs, as before |
| the package declaration only | the package declaration governs, as before |
| one sibling | that sibling governs, and no other declaration is consulted for the file |
| two or more, the package declaration counted | a Fault: conflicting declarations own the file |

A Fault is also raised when the single owning sibling cannot be read, is not UTF-8 text, or does not parse, and when any sibling's Ownership line is malformed, whichever file is being checked. The Fault travels by return to the door exactly as a failed `--declaration` read does (§HC-R002), names the file and the reason, and ends the run with the CLI's error exit before any rule runs. Nothing is chosen by guessing, by file name or by order. A file with a Fault has no declaration.

The package declaration still governs every file no sibling owns, including `__init__.py`. `--declaration` mode is unchanged and names its one declaration directly.

---

## 4. Rules by Firing Time

Rules are organized by when they fire. Every rule fires in CLI mode. The `startup` column indicates whether the rule fires in framework startup integration. The `lsp` column indicates whether the rule provides real-time LSP diagnostics.

### 4.1 Construction Time

These rules fire when honest-framework objects are constructed: `vocabulary()`, `binding()`, `chain()`, `composed()`, `state_machine()`. In CLI and LSP mode, honest-check simulates construction by analyzing the call sites. In startup mode, actual construction fires these checks.

| Rule | Severity | Startup | LSP | Description |
|---|---|---|---|---|
| HC003 | Error/Warning | ✓ | ✓ | Recognizer overlap within a vocabulary |
| HC006 | Error | ✓ | ✓ | Composed type references unknown base type |
| HC007 | Error | ✓ | ✓ | Empty chain |
| HC011 | Error | ✓ | ✓ | Catch-all recognizer |
| HC-SM01 | Error | ✓ | ✓ | State not in vocabulary |
| HC-SM02 | Error | ✓ | ✓ | Event not in vocabulary |
| HC-SM05 | Error | ✓ | ✓ | Initial state not in vocabulary |

#### HC003 — Recognizer overlap

**Trigger:** Two types in the same vocabulary can both match the same token.

| Pair of base recognizers | Static outcome |
| --- | --- |
| Two Sets | A nonempty intersection is an HC003 error naming both types and their shared members. |
| Set and predicate | HC003 info identifies possible overlap. Honest Test evaluates the predicate on each Set member and warns on shared matches. |
| Two predicates | HC003 info identifies overlap as a verification obligation for Honest Test. |

Checker does not execute predicates.

Both predicate-involved overlaps are statically undecidable (the predicate is opaque source), so the static rule emits an `info` directing the developer to the runtime check, exactly as section 1.1 prescribes. The `Error/Warning` severity in the rule table refers to the decidable Set × Set case (error) and the runtime Set × predicate case honest-test performs (warning); the static rule itself emits error (Set × Set) or info (any predicate involved).

#### HC006 — Composed type references unknown base type

An undeclared base name in a composition's requirements or capture is an HC006 error at the composition. A Maybe capture names the base inside the optional declaration. The finding identifies which requirement or capture name is unknown.

#### HC007 — Empty chain

A chain whose declared link list is empty is an HC007 error naming the chain.

#### HC011 — Catch-all recognizer

A recognizer that accepts all (or nearly all) inputs is not a type. Because a predicate is opaque source, deciding this requires *running* the recognizer, so it is a runtime check, not a static one: the `vocabulary()` constructor performs it at construction time — rejecting a catch-all before the vocabulary exists — and honest-test repeats it over the generated suite. Both use the same fixed corpus.

A bounded Set is exempt. At construction, a predicate that accepts more than 95 percent of the fixed 1,000-string corpus is refused with HC011, naming the type. Exactly 95 percent does not meet the refusal threshold.

**Note:** running the predicate is exactly what honest-check does not do — it is a pure static analyzer that never executes application code. So honest-check does not sample the predicate itself; on each predicate recognizer it emits an `info` (CLI and LSP) directing the developer to the runtime checks that decide it, the same static-emits-info / runtime-decides split HC003 uses for predicate overlaps. The catch-all cannot ship regardless: the `vocabulary()` constructor rejects it at construction, and honest-test rejects it under the generated suite.

**The corpus is normative.** `catch_all_corpus` is a fixed, diverse list of 1000 strings, not randomly generated. It is fixed because the `vocabulary()` constructor is a pure function and the framework forbids nondeterminism: a recognizer sitting near the 95% threshold must pass or fail identically on every run, in every invocation mode. It must be diverse in both length and character class — digits, lower-case letters, upper-case letters, punctuation, whitespace, and non-ASCII — so that a genuinely discriminating recognizer accepts only a small fraction of it. A corpus drawn from one character class would pass a recognizer that accepts everything outside that class. A predicate that raises on a corpus string counts as *not* accepting that string, which is the same tolerance classification the runtime applies (honest-type-architecture.md §11.6).

#### HC-SM01, HC-SM02, HC-SM05 — State machine vocabulary violations

| Reference absent from its declared vocabulary | Error |
| --- | --- |
| Transition source state | HC-SM01 |
| Transition event | HC-SM02 |
| Initial state | HC-SM05 |

Each finding names the machine and the undeclared reference.

### 4.2 Static Analysis Time

These rules require reading and analyzing source files. They fire in CLI and LSP mode. They do not fire at startup.

| Rule | Severity | LSP | Description |
|---|---|---|---|
| HC001 | Error | ✓ | Link missing vocabulary declaration |
| HC002 | Error | ✓ | Chain type mismatch between adjacent links |
| HC004 | Warning | ✓ | Dead vocabulary type |
| HC005 | Warning | ✓ | Unused binding entry |
| HC008 | Warning | ✓ | Impure link (framework tier) |
| HC009 | Warning | ✓ | Predicate may throw |
| HC010 | Warning | ✓ | Declared emission never produced |
| HC-SM03 | Warning | ✓ | Unreachable state |
| HC-SM04 | Warning | ✓ | Dead state (no outgoing transitions) |
| HC-P001 | Error | ✓ | any `if` (a branch not expressed as a dispatch table) |
| HC-P002 | Error | ✓ | Exception caught in non-boundary function |
| HC-P003 | Error | ✓ | Class declaration (inheritance or bare class) |
| HC-P004 | Error | ✓ | I/O inside non-boundary function |
| HC-P005 | Warning | ✓ | isinstance() or type() in business logic |
| HC-P006 | Warning | ✓ | Cache without profiling annotation |
| HC-P007 | Warning | ✓ | Instance state in a constructor |
| HC-P010 | Error | ✓ | Non-serializable return value |
| HC-P011 | Error | ✓ | Framework lifecycle hook |
| HC-P013 | Error | ✓ | Unbounded database routing key |
| HC-P014 | Error | ✓ | Recognizer reused across slots |
| HC-P015 | Error | ✓ | Default parameter value (implicit default) |
| HC-P016 | Error | ✓ | Nonlocal closure over mutable state |
| HC-P017 | Error | ✓ | Serializer not declared as chain link |
| HC-P018 | Error | ✓ | Unbounded call target (provably-unbounded call site) |
| HC-P019 | Error | ✓ | Lookup read with a fallback default (`dict.get(key, default)`) |
| HC-P020 | Error | ✓ | Dispatch read not proved safe (`TABLE[key]` without proof of membership) |
| HC-R001 | Error | ✓ | Orphan function (no role, not reachable) |
| HC-OR001 | Error | ✓ | Orchestrator calls another orchestrator |
| HC-OR003 | Warning | ✓ | Suspected duplication between orchestrators |
| HC-A001 | Warning | ✓ | No AuthProvider registered; actor-using operations unverifiable |
| HC-A002 | Error | ✓ | Actor trusted from request input instead of the boundary |
| HC-HF001 | Error | ✓ | feature_state references a flag not declared in FEATURES |
| HC-HF002 | Warning | ✓ | Handler table missing an entry for a declared flag state |
| HC-REF001 | Error | ✓ | Template action target resolves to no mounted route (dead reference) |
| HC-REF002 | Error | ✓ | Template include/extends target resolves to no template (dead reference) |
| HC-REF003 | Error | ✓ | Template class reference resolves to no defined rule (dead reference) |
| HC-REF004 | Error | ✓ | Behavioural `hf-*` attribute value resolves to no declared vocabulary member (dead reference) |

#### HC001 — Link missing vocabulary

Each link in a chain must carry honest-type vocabulary metadata. HC001 is an error at a link with no such declaration. The remediation is an explicit link declaration with its accepted and emitted vocabulary.

#### HC002 — Chain type mismatch

For each adjacent link pair, the downstream accepted types must be a subset of the upstream emitted types. HC002 is an error at the downstream link naming the missing types.

The first link has no predecessor, but its input is not unknown: it receives the manifest `classify()` produces at intake from the request the templates send — the closed, statically-inspectable input boundary (see honest-framework-spec.md, "The input boundary is closed"). So the first link's `accepts` is checked against that **derived** boundary vocabulary, not a separately declared one. The derivation follows the route map (honest-page-architecture.md §9): for a chain, take its `(method, path)` entries; find the templates whose `hx-post`/`hx-get` target those paths; the union of the fields those templates send — the application-state manifest keys (honest-page §5), the form field `name`s, and the `hx-vals` keys, plus the route's path and query parameters — is the boundary vocabulary. A field name that is not statically resolvable (a fully dynamic template expression) makes the boundary unknowable and is itself a violation. A first link declared `boundary=True` is the intake boundary itself and is exempt (it receives the raw request, by design); a first link that declares no vocabulary at all is HC001's concern, exactly as for any other link.

#### HC-REF001 — Template action target resolves to a mounted route

HC002 runs the boundary *route → template* (does a template supply this route's fields?). HC-REF001 runs the dual, *template → route*: every `hx-get`/`hx-post`/`hx-*` action a template emits must target a mounted route. This is the "Every reference resolves, or the gate stops" principle (honest-framework-spec.md, Verification Model) applied to the rendered surface — a template action pointing at a route nothing mounts is a **dead reference**: it renders, passes every shape test, and does nothing.

A template action requires a mounted route with the same method and normalized path. A missing pair is an HC-REF001 error at the reference, naming the target method and path.

The route map is the **union across the project** — a template may target a route mounted in another file — the same closed route set HC002 derives its boundary vocabulary from. Path parameters match through `normalize_path`, so an interpolated target (`/items/{{item.id}}`) resolves against its route pattern (`/items/{id}`). Reference kinds beyond the action target extend the same `HC-REF` family as their grammars land in `parse`: a `{% include %}` to a template; a `class` — whether written in a template or emitted at runtime by an `h*-` module, both statically knowable from source — to a stylesheet rule within its component's BEM namespace (honest-components); a behavioural attribute value (`hf-format="currency"`, `hf-phone-format="us"`) to a member of the closed vocabulary its client runtime *declares* — honest-format emits its recognized `hf-*` values (format names, input-type names, enumerated option values) as a data manifest, and the check resolves each authored value against that declared set, never against the runtime's internal dispatch labels (declared, never inferred). An `hf-format="curency"` typo names no formatter, so the span renders raw and silently formats nothing — the same dead reference as an unmounted route, caught before render.

#### HC-REF002 — Template include/extends target resolves to a template

A template composes others with `{% include "path" %}` and `{% extends "path" %}` (honest-components mounts `atoms/` and `molecules/` on the template search path; honest-page defines the base-template `extends` contract). HC-REF002 resolves each **literal** target against that search path — the "Every reference resolves, or the gate stops" principle applied to composition. A target naming a template no search root holds is a **dead reference**: the page renders until that branch is reached, then fails.

Literal include targets are resolved against HTML files relative to the configured template roots. An unresolved literal path is an HC-REF002 error at the reference, naming its tag and target.

The **search path is the union of the roots the application registers with its template engine** — the configured templates directory and, by the honest-components convention, its sibling `atoms/` and `molecules/` directories when they exist. A target resolves if it matches a template file relative to any root, exactly as the loader searches: `{% include "button/button.html" %}` resolves under `atoms/`, `{% include "molecules/card/card.html" %}` under the templates root. A **dynamic** target — a variable or expression with no string literal (`{% include some_var %}`) — is not skipped: honest-check traces it to the closed source that sets the variable (the render call that supplied it, and the closed vocabulary that variable ranges over) and resolves every template the vocabulary admits against the roots; a source that is not closed fails there, at the boundary that admitted an unbounded value (§1.1). honest-parse's Jinja grammar (which the HTML grammar cannot supply, reading `{% %}` as opaque text) surfaces a literal target as a `string` child of the include/extends statement and a dynamic one as none.

#### HC-REF003 — Template class reference resolves to a defined rule

A component's markup references CSS classes; a class no stylesheet defines styles nothing — the element renders unstyled (honest-components: every class a component uses is defined in that component's stylesheet). HC-REF003 resolves each **static** class a template emits against the classes the discovered component stylesheets define — the "Every reference resolves, or the gate stops" principle applied to styling. A class no stylesheet defines is a **dead reference**.

Every scanned class reference requires a definition in the stylesheet class inventory. An absent definition is an HC-REF003 error at the reference.

`defined_classes` is the union of the class selectors every discovered component stylesheet defines, read through honest-parse's CSS grammar (a `class_name` under a `class_selector`, so a pseudo-class like `:hover` is not mistaken for a class); a class defined for any component resolves, because the BEM namespace *ownership* is enforced separately, at mount time (honest-components §6.2). A class **value** that carries interpolation (`class="card {{ variant }}"`) is traced to its closed source: the interpolated part is followed to where its value is set and to the closed vocabulary it ranges over, and every class name that vocabulary admits is resolved against the defined classes; a source that is not closed fails there (§1.1). Classes a client `h*-` module adds at runtime are equally statically knowable from the module source: honest-check reads the `.js` modules under the search roots and resolves the string-literal arguments to a `classList` method (`add`/`remove`/`toggle`/`replace`/`contains`) and the tokens of a `className` assignment against the same defined-class set — a class a module *can* add that no stylesheet defines is a dead reference too, caught before the module ever runs. A non-literal argument (a variable or expression) is traced the same way, to the closed source of its value (§1.1). (Which `.js` honest-check reads is the search roots for now; a broader client-JS location is a configuration extension.)

#### HC-REF004 — Behavioural attribute value resolves to a declared vocabulary member

An `hf-*` attribute names a behaviour by value: `hf-format="currency"` selects a formatter, `hf-phone-format="us"` a phone style. A value the client runtime does not recognize selects nothing — the element renders raw and silently formats nothing, the styling-family analogue of a class no stylesheet defines. HC-REF004 resolves each authored `hf-*` value whose attribute names an **enumerated** vocabulary against honest-format's declared manifest — the same "Every reference resolves" principle applied to behavioural attributes. A value naming no member is a **dead reference**.

A reference to an attribute with a closed Honest Format vocabulary must name one of its members. A value outside that vocabulary is an HC-REF004 error at its reference. Free-value attributes are exempt.

`vocabulary` maps each checked attribute — `hf-format` to the format names, `hf-type` to the input-type names, and each `hf-*-format` option to its enumerated set — to its allowed values, read from the **manifest honest-format emits** (`manifest.json`), never inferred by scraping the runtime's dispatch tables (declared, never inferred). An attribute carrying a free value — `hf-decimals`, `hf-currency`, a raw prefix — names no enumerated vocabulary, is absent from the map, and is not judged; only the closed-vocabulary attributes are resolved. A value carrying interpolation (`hf-format="{{ kind }}"`) is traced to the closed source that sets it and resolved against the manifest vocabulary; a source that is not closed fails there (§1.1). The manifest is read only where a `format_manifest` path is configured, so HC-REF004 runs only where an application declares which honest-format vocabulary its templates target — exactly as HC002/HC-REF001 run only where templates are configured.

#### HC-REF005 — Declaration and implementation resolve to each other

A module's `.hd` declares its surface: `fn name : (params) -> result` for each function the module offers. HC-REF005 applies "Every reference resolves" between that declaration and the code. The declaration then states what the module is, not what an earlier version of it was. The build order writes the `.hd` before the code, so the check is one-directional: a declared function the code has not written yet is the allowed lag, the declaration simply running ahead of the implementation it will get. An exported function no declaration names is the defect, code that ran ahead of the record. That is the same defect as an unmodelled route: it exists, it is callable, and nobody chose it on the record.

**The rule reads three sets, and the host language supplies the third.** The declared set is the `fn` names in the module's `.hd`, read through honest-design. The defined set is the functions the module's source defines, read through honest-parse. The exported set is the surface the module publishes. It is read from the export declaration the host language already carries: Python's `__all__`, JavaScript's `export`, Rust's `pub`. That export declaration is the module's internal marker, and it is a list the author wrote. A function is internal because it is absent from that list, never because of the shape of its name. A leading underscore is a convention, and a convention cannot carry a gate: `parse` is public by any reading and carries no underscore.

A statically resolved exported exception class is declared by its name in a `raises` clause. It is not a function or subject to function arity. This exception applies only when the package binding resolves to an exception class and the declaration names it in `raises`. An unresolved export or a function binding of that name still requires a function declaration.

For Python, empty `export_source` bytes mean the caller supplied no initializer. In that case skip export checks. A nonempty supplied initializer without an unambiguous literal string list in `__all__` produces one export-list error and no per-export findings. In either case, independent function arity checks still run. Use the verified initializer path for the export-list diagnostic when available, otherwise a known package root. With neither, use the synthetic label `__init__.py`, which makes no filesystem claim. A direct module-scope write attempt to `__all__`, including assignment to an attribute or element of the list, invalidates an otherwise literal list. A plain attribute read does not invalidate it.

The explicit initializer bytes are authoritative for direct export bindings. Only Python files may supply exception binding evidence. A same-package from-import can be verified only when exactly one supplied Python `__init__.py` path has bytes identical to `export_source` and the import resolves in one hop to a unique supplied Python file. A mismatched or unrelated initializer supplies no origin, and competing candidates cannot be selected by input order. Direct bindings in the explicit bytes remain eligible without a file path.

| Evidence | Outcome |
| --- | --- |
| Nonempty initializer lacks one unambiguous literal string-list `__all__` | HC-REF005 error at the verified initializer path, known module root, or `__init__.py` in that precedence. |
| Export has no declaration and is not an admitted exception | HC-REF005 error at the export's source location. |
| Declared and defined function has mismatched parameter counts | HC-REF005 error at the function source location, naming both counts. |
| Declaration is ahead of the implementation | No finding for the absent body. |

An exception export qualifies only when static resolution establishes that it is an exception and a function's declaration names it in `raises`. Such an export is exempt from function declaration and arity checks.

**Declaring more than you build or export is allowed; building or exporting more than you declare is not.** The two directions are not symmetric, because they answer different questions. Every exported name must be declared, since an unlisted export is surface nobody chose. A declared name need not be exported, because the `.hd` is also the module's architecture diagram, and a module may put its internal structure on the record deliberately. honest-design declares its own private readers and validators, and the diagram is better for it. A declared name also need not yet be defined: the build order writes the `.hd` first, so between declaring a function and implementing it the declaration legitimately names code that does not exist yet. The rule holds the surface to the declaration, not the declaration to the surface.

**An absent or computed export list fails the rule rather than passing it.** A list built by a call is inferred, not declared, so the surface it names is whatever the call happens to return on the day. The rule has nothing to read and says so, in place of returning clean, the same posture the checker takes on source it cannot fully parse (HC-SYN). A module whose declaration names a surface in another language, with no source of this language behind it, likewise reports that it did not run; a rule that treats absent input as agreement is the defect this whole tier exists to remove.

**Names and arity first, types later.** Matching the `.hd` type language against the host language's annotations is a separate problem with its own decisions, and the name and parameter-count check catches the drift this rule exists for without waiting on it. A conformant implementation may check types; none is required to yet.

**The declaration is edited with the code, so there is no migration to schedule.** Every change either adds a module, which means writing its `.hd`, or alters a module, which means altering its `.hd`. A module's declaration therefore comes into agreement as part of whatever change next touches it, not in a separate pass. An implementation adopting this rule after the fact names, as data, the modules it has not yet crossed, the same way the mutation gate names the changes it sets aside: a module absent from that list is gated, a module on it is on the record as ungated, and the list only shrinks. Asserting "the rest will follow later" without that list is how a rule comes to exist in a catalogue and nowhere else.

**The repair is generatable, and that matters for adoption.** Hundreds of findings is not hundreds of judgments. honest-design already parses `.hd` and honest-parse already parses source, so the missing `fn` lines can be emitted from the parse tree for a person to review and correct, once. The gate then holds the two artifacts in step. A rule whose first run produces hundreds of findings is only affordable when the fix is mechanical, and here it is.

#### HC-REF006 and HC-REF007: a seam names a door that is there, and a door

A declaration never crosses a module boundary. The caller names the callee's door on its own side effect, with a dot: `reads "honest-parse.parse_source"`. The callee never names its callers, which is what lets a library be used by code it has never heard of. So the seam is written once, by the side that knows, and resolving it needs both declarations in view at the same time. `validate` sees one module and reports nothing here; this is honest-check's, like every other reference that resolves or does not.

Measured across the framework on 6 October 2026, before the word existed: 74 distinct seams between modules in the code, and one of them declared anywhere. Eleven enter honest-parse alone.

**HC-REF006, the named module declares no such door.** The caller says it enters `M.d`, the declaration of `M` names no function `d`, and the reference is dead. This is the same fault as a template naming a route nothing mounts: the artifact reads as working and the thing it points at is absent.

**HC-REF007, the name is there and is not an entrance.** A side-effect seam must land on a declared input boundary. A published pure function is an entrance for a pure dependency. honest-check reaches parse through its side-effect seam and calls the explicitly published language chooser and tree walker through their boundaryless owners.

The two are separate codes because they call for different repairs. The first is a wrong name and someone corrects it. The second is a name that is right and a shape that is wrong, and correcting it means either giving that module a door or moving the function to something that is a library by design. Reporting both as one finding would hand a reader a repair that fits half the cases.

A dotted side-effect target whose module is in the declaration set must name an input boundary.

| Target in that module | Outcome at the caller's side effect |
| --- | --- |
| No function with the named target | HC-REF006 error. |
| Function exists with any role other than `boundary_in` | HC-REF007 error naming the actual role. |
| Declared `boundary_in` | Resolved seam. |

A target without a module qualifier or with a module outside the declaration set has no HC-REF006 or HC-REF007 finding.

**A module not in view is skipped, not assumed absent.** A workspace holds the modules it holds, and a declaration may name one from outside it. Reporting a dead reference because the file was not loaded would make the rule depend on how it was invoked, and a gate whose answer changes with its arguments is not a gate. The caller supplies the declarations and the rule judges only those.

#### HC-REF008: a cross-module side effect names its door

For `pure_call`, HC-REF006 reports an unresolved or malformed qualified target. HC-REF007 reports a target that is not a plain function without side effects or that lacks publication across a distribution boundary. A caller and target in the same directory with a verified project manifest belong to the same distribution and need no entry or export for the target. Calls across distributions require a public entry or export, whether or not the target module has boundaries. Resolving a `pure_call` does not satisfy an I/O seam or other world-side obligation. HC-REF008 still applies to cross-module side effects.

In ordinary CLI mode, use the nearest ancestor containing the conventional `honest-*/honest-*.hd` inventory for each affected code path. Resolve against the complete admitted inventory and its manifests, and report seam findings only for declarations in affected distributions. Refuse conflicting roots or ambiguous declaration ownership before running seam checks. A source without inventory keeps its existing checks, and the explicit `--declaration` route keeps its declaration crossing behavior. The whole-program evaluator receives admitted evidence as data and performs no filesystem discovery.

HC-REF006 and HC-REF007 both resolve a door name. A side effect that names another module but no door carries no name for them to resolve, so both rules pass it in silence. That is the state of the framework today. honest-observe declares `writes "honest-persist"`, honest-persist is a real module with four boundaries, and nothing checks that the write reaches any of them. The rule that would catch a write landing nowhere never runs, because the seam never said where it lands. Measured across both trees on 18 October 2026: no seam anywhere names a door, so HC-REF006 and HC-REF007 have never fired.

HC-REF008 requires the door. A side effect whose target names a module in view must name a function in that module, written with a dot: `writes "honest-persist.execute"`, never `writes "honest-persist"`. The bare module name is the fault. It reads as a reach into another module and tells the resolver nothing it can act on, which is what leaves the other two rules idle.

A side effect that names the world is untouched. `reads "HTTP"`, `reads "clock"`, `reads "env:POOL_SIZE"`, and every target a module declares in its own inputs and outputs name no module and resolve against no declaration. HC-REF008 fires on one case only: a target whose name, before any dot, matches a module the caller supplied, and that carries no door. It reads the same set of module names HC-REF006 and HC-REF007 read, so it runs beside them over the same declarations, and it skips a module not in view for the same reason they do.

Recognizing the bare module name is honest-design's half of this rule. A target written without a dot parses as a world side effect today, which is how `writes "honest-persist"` passes as though it named no module. honest-design marks a target whose name matches a module as a cross-module seam even when the dot is absent, so the checker can tell a disguised seam from a world read. The `.hd` step records that change before the rule is built.

A side-effect target that names a known module but no function is an HC-REF008 error at the caller. The diagnostic identifies the module and requires the specific door name. World resources and modules outside the declaration set do not qualify.

#### HC-REF009: two modules meet at a resource and neither names the other

HC-REF006, HC-REF007 and HC-REF008 each resolve a name one module wrote for another, so a module that names no other module gives them nothing and passes all three. A page of modules that each name nobody then reads clean, and the emptiest page scores highest. The coupling is still there to see. When one module writes a resource and another reads the same resource, the two meet through it, and the declarations show it even though neither names the other.

HC-REF009 reads the coupling off the world targets rather than off the seams. When one module's `writes` target and another module's `reads` target are the same string, and that string carries a name after its kind, so it is not ambient (honest-design's world-side vocabulary), the two modules are joined through that resource. The rule names the pair and the resource and asks whether the join is intended. It does not fail the build. A module may honestly stand alone, and two modules may share a resource on purpose, so this is a question the reader answers, not a fault the gate refuses. It is the complement of the other three: they fire on a declared reference that fails to resolve, and this fires on an undeclared coupling that the declarations reveal. It carries the posture set for the reach count on 6 October 2026, that a cross-module observation informs the reader and does not bind the caller.

A shared bare kind raises nothing, because a bare kind is ambient and every module may read `clock` or write `DOM` without meeting another module there. The rule fires on a shared target that carries a name after its kind: `file:design/data`, `database:mockument`, `messages:inbox`. A named side names one place, so two modules naming the same one meet there. The reserved name `given` is the one exception: `database:given` names a place the module learns at run time, so one `given` never matches another and two modules carrying it are not shown to meet. Both tests, the bare-kind one and the `given` one, live in honest-design's `couples_on`, which honest-check and the system map both call, so neither keeps its own copy of the rule. The rule reads two or more declarations at once, as HC-REF006 and HC-REF007 do, and it skips a module not in view.

**HC-REF009 answers by meaning once the declarations use the closed world-side vocabulary, and the vocabulary is now closed (honest-framework-j15), so enforcement waits on the migration rather than on a ruling.** Measured across 25 declarations on 22 October 2026, the sides were free strings, so one resource was named two ways and an exact-string match missed the join. provider wrote `data_dir` and renderer read `data`, both the design/data directory, and the rule saw no meeting, which was the motivating case escaping the rule it motivated. The cause was the one the layer list just had: a free string compared against a free string answers by spelling. j15 closes the sides into kinds, so a resource named twice resolves to one side and the join becomes visible: provider writes `file:design/data` and renderer reads the same string. The rule is enforceable against a migrated corpus; it fires on nothing useful against the free strings in place today, so the migration to the vocabulary gates it. The ambient test is no longer a membership list that can misspell. A bare kind is ambient and a named kind is not, decided from the string's own shape.

An explicit world resource that qualifies for coupling, shared by a writer in one module and a reader in another, produces an HC-REF009 question at the writer. A read-write side belongs to both sets. Bare ambient kinds, `given`, side-effect seams, and a module's self-pairs are excluded. The question names the resource and both modules.

#### HC-REF010: a module that touches nothing and that one module calls

HC-REF009 asks about two modules that meet at a resource. HC-REF010 asks about one module that meets nothing. Adam set the rule on 22 October 2026, out of honest-parse. A module that declares no side of the world, and that exactly one other module calls, carries a question on its system card: fold it into that one caller, or is a second caller coming? A module that owns a side of the world is never asked, whoever calls it, because the side is its own reason to stand apart. The rule asks and never rules, because folding two modules into one is a person's call, the same posture HC-REF009 carries.

The rule reads two facts off the declarations and the packaging. A module touches no side of the world when no function of it declares a side whose target is a world kind, counting a seam that names another module and the module's own `store` as not a world side. A caller is a module that reaches one of this module's doors, by a declared seam or by an import the packaging shows, which is why honest-parse reads as three callers even before the three seams are declared. The question fires only on a count of exactly one. Zero callers is a different finding, an unreached module, and two or more is the standing honest-parse answer: a module earns its own file.

A module with exactly one distinct caller and no world side produces an HC-REF010 question at its declaration. An internal `store:` is not a world side. Zero callers, multiple callers, or any world side are outside the predicate. The question names the sole caller and asks whether the module belongs with it.

#### HC-REF011 — Every workspace module declares itself

HC-REF005 through HC-REF009 each read a module's `.hd`. A module that carries no `.hd` gives them nothing to read, so it passes every one of them by being invisible. That is the way out of the whole declaration tier: delete the declaration, and the architecture is no longer on the record, and no check says a word. honest-page is the case that proved it. It is a workspace member with a spec, a conformance suite running green, and a reference implementation the spec names by path, and for a time it carried no declaration and the gate reported clean. A gate you can leave by deleting a file is not a gate.

HC-REF011 turns "Every reference resolves" on the set of modules. Every module that owes a declaration resolves to one, or the gate stops. Its subject is the workspace, not a single file: it reads the set of modules and the set of declarations and reports each module that is on the first and absent from the second. This is why it runs before any rule reads the content of a declaration. A missing declaration comes before every check over a declaration's content, so the membership check settles it first, and the later rules run only over modules that are on the record.

**A module is a directory carrying a package manifest, and the check reads every language's tree.** A module is a directory that holds its language's manifest: `pyproject.toml`, `package.json`, `Cargo.toml`. The declaration language does not depend on the language a module is written in, so the membership check does not either. Reading only the Python tree is how four JavaScript modules once stayed invisible to it. The walk covers every tree the workspace holds, and a module in any of them owes a declaration the same way.

An inventoried workspace member with a package manifest requires a declaration or a named exemption with its reason. HC-REF011 is an error at a member with neither. Directory and manifest evidence comes from the discovery boundary.

**A member is exempt only by name, with a reason, and the list only shrinks.** The rule subtracts the modules named on an exemption list, each carrying the reason it is not yet declared, the same adoption posture HC-REF005 takes toward a module it has not yet crossed. A module absent from the list owes a declaration. A module on the list is on the record as ungated, with its reason beside it, where a person can read why. Asserting that the rest will follow, without naming them on that list, is how a rule comes to exist in a catalogue and nowhere else. The list does not grow on its own: a new module is written with its declaration, not added to the exemptions.

**Absence is a finding, never permission, and the two absences are kept apart.** A reader that returns the same empty answer for "a module that declares nothing" and "a module whose `.hd` will not parse" hides the second case inside the first, and the module passes on an error the gate should have raised. The decision keeps them apart: a member with no `.hd` is this rule's finding, and a member whose `.hd` is present but unreadable is a syntax finding (HC-SYN), not silent agreement. Collapsing the two into one empty value is the exact defect this tier exists to remove, so the reader reports which of the two it found.

#### Staged source traceability

The traceability gate reads changed source, the package manifest, and declarations from the Git index. A declaration's first-line Ownership claim names one repository-relative source file. A valid sibling claim for the changed source selects that declaration. With no matching claim, the canonical package declaration owns the source. Conflicting file claims, a malformed claim, a conflicting manifest ownership row, and unreadable or invalid staged evidence block the gate.

For each function definition in the staged source, the adjacent `# hd:` marker names that function. Every adjacent provenance chain names the resolved declaration path and the same function symbol, followed by its feature scenario and test. A symbol in another declaration cannot satisfy the check. Existing package exemptions and explicitly marked bootstrap source keep their existing scope. Diagnostics name the staged path and failed evidence. The gate leaves working files available for repair.

#### HC-REF012: every workspace dependency is a declared seam or a declared pure dependency

The gate requires a resolved side-effect seam or a resolved pure dependency for each workspace manifest dependency, without per-module exemptions. The public four-argument check_ref012 also accepts a single Declaration for callers that need the historical local, side-effect-only check. The gate supplies a resolved coverage set explicitly, including an empty set when no coupling resolves.

A module's packaging manifest names the other modules it depends on: `pyproject.toml` lists them, `package.json` lists them, and a dependency on another workspace module is a real coupling, because the code imports and calls across it. A coupling the manifest names but the declaration does not is a reach into another module that answers to no rule, the hiding place the withdrawal of the `edge` role closed for a function no declaration reached. Eleven modules import honest-type and one declares any coupling onto it; the other ten couple to it invisibly.

A cross-module coupling is one of two kinds, and the declaration states which. A coupling that touches the world on the callee's side is a side-effect seam: a side effect whose target, before the dot, is that module (`reads "honest-parse.parse_source"`). A coupling that touches no world is a pure dependency: a call into a pure function another module owns, declared with the pure-dependency form in the honest-design spec (section 3.2.1a, the `pure_call "<module>.<function>"` annotation). The two are not interchangeable: writing a pure call as a side-effect seam claims an I/O that does not happen, and writing an I/O call as a pure dependency hides the world it touches.

HC-REF012, general form: each dependency named by a package manifest on another workspace distribution requires at least one resolved coupling authored by a declaration belonging to the caller distribution. Either a side-effect seam or a pure dependency supplies evidence. A side-effect seam must name an existing input boundary in the target module. A bare target, missing function, unresolved module, or wrong role supplies no evidence. Collect both kinds across the caller distribution and resolve them against all loaded workspace declarations, including siblings outside the reporting scope. Only declarations whose distribution ownership is known contribute evidence to that distribution. A resolved landing into a sibling owned by the dependency distribution covers that dependency. The caller and target distribution identities both use the verified roots passed to the gate. Report invalid calls at their declaring module and missing coverage at the manifest owner. Honest Check is the manifest owner for the Honest Design dependency. Its command module owns the reader that imports and calls the published Honest Design input boundary read_hd, so that seam supplies evidence for the Honest Check distribution. External dependencies remain outside this rule.

A same-distribution sibling pure dependency needs no entry or export, because the `pure_call` is itself the declared coupling. Adam ruled on 2026-12-03, deciding between two ways of admitting a sibling, an internal entry on the target (call it `a`) and the sibling `pure_call` standing on its own (call it `b`): "a is a sham, b is honest." A `pure_call` from one module to a sibling module in the same distribution counts as its own declared coupling and needs no extra entry or export on the target. Every other condition stays exactly as before: the target exists, is a plain pure `fn` with no side effects, and is not the retired `edge` role.

Same distribution is defined from how the tree encodes it, and stated exactly: two modules are in the same distribution when BOTH conditions hold — their `.hd` files sit in the same directory `python/<dist>/` (the parent directory of each module's `.hd` path in the `paths` map is equal), AND that shared parent directory holds a `pyproject.toml`, making it a real distribution root. Sharing a parent directory is necessary but not sufficient: a directory with no `pyproject.toml` is not a distribution, so two `.hd` files that merely share such a directory are not siblings, and the strict cross-distribution path below applies to a `pure_call` between them. The presence of the `pyproject.toml` is read from the filesystem — a directory existence check for the file — and because that is a world read it is performed by a declared reader at the boundary, `read_pyproject_dirs`, never inside the pure callability predicate. The gate already opens each module's `pyproject.toml` to build `manifest_deps`; the same boundary classifies each `.hd` parent directory through `read_pyproject_dirs` into the set of directories that hold a `pyproject.toml` (the distribution roots, `dist_roots`) and hands that set in as data, exactly as it hands in `manifest_deps`. The pure predicate then decides same-distribution siblinghood from `paths` and `dist_roots` alone, touching no filesystem. This is the same shared-directory-plus-`pyproject.toml` identity `distribution_pure_dependencies` uses as the caller-distribution identity. honest-alerts (`python/honest-alerts/honest-alerts.hd`) and honest-alerts-pure (`python/honest-alerts/honest-alerts-pure.hd`) share `python/honest-alerts/`, and that directory holds the distribution's `pyproject.toml`, so they are siblings in one distribution and a `pure_call` between them is callable with no entry or export. honest-observe (`python/honest-observe/`) and honest-type (`python/honest-type/`) sit in different directories, so they are in different distributions and a `pure_call` across them keeps the strict publication requirement below. Two `.hd` files that happened to share a directory with no `pyproject.toml` would likewise fall to the strict path, because that directory is no distribution root.

For a pure dependency the checker verifies the named target is callable under the framework rules, not merely named. Four conditions hold in every case, same distribution or not: the target module is in view; it declares a function of the target name; that function is the plain pure `fn` role, not `boundary_in`, `boundary_out`, `orchestrator` or `reader`, and never the retired `edge` role, which names no new surface; and that function declares no side effect, because a side-effecting target is a seam and not a pure dependency. An unresolved target, or a target failing any of those four, provides no dependency evidence and does not satisfy the manifest dependency.

The publication condition then splits on distribution. When the caller and the target are siblings in the same distribution (their `.hd` paths share the same parent directory AND that directory holds a `pyproject.toml`, so it is in `dist_roots`, the test above), the target is callable with no entry and no export: the `pure_call` is itself the declared coupling, so the four conditions are all that is checked. When the caller and the target are in different distributions — their `.hd` paths have different parent directories, either path is unknown, or their shared parent directory holds no `pyproject.toml` so it is not a distribution root — the strict publication requirement is unchanged: the target must be a pure function the target module publishes as a way in, a declared `fn` the target module exposes through a non-internal `entry` or an `export`, the same published-pure-function evidence HC-REF007 and the entry checker already resolve. An `entry` whose callsite is `internal <caller>` does not count: it is an internal grant that publishes the target only to its named sibling caller inside the same module or distribution (option `a` of the 2026-12-03 ruling, the sham), so it is publication for that named sibling alone and never for an outside caller in a different distribution. Strict cross-distribution publication therefore means exactly one of three things: a non-internal `entry` naming the target, an exports entry, or an `__all__` export; an internal `entry` is none of them for an outside cross-distribution caller. This explicit cross-distribution publication is required of every module, a boundaryless library included. A boundaryless library still has internal helpers another distribution must not reach, so declaring no boundary does not publish its whole surface across a distribution boundary, and a function a boundaryless module names with no non-internal entry and no export is interior and not callable from another distribution. A cross-distribution target that is a private or interior function, or a function reached only by an internal entry, is refused here, because a pure dependency onto an unexported interior function is the same reach into the core HC-REF007 refuses for a seam.

honest-observe's `pure_call` onto honest-type's `is_fault` is the cross-distribution case: honest-observe (`python/honest-observe/`) and honest-type (`python/honest-type/`) sit in different directories, so the strict publication requirement applies and the call resolves through honest-type's entry publishing `is_fault` (`entry "import honest_type" -> is_fault`), not because the two modules are siblings.

The manifest is a second input the rule reads beside the declarations, the same set of workspace module names HC-REF006 through HC-REF011 resolve against.

The boundary supplies verified distribution roots and manifest dependencies as data. A distribution contains the declarations that share a parent directory known to contain its package manifest. Each manifest owner's reporting scope includes the admitted declarations in that distribution.

| Dependency evidence | Eligibility |
| --- | --- |
| Side-effect seam | A declared edge to an existing `boundary_in` in a visible dependency module. |
| Pure dependency within one verified distribution | An existing plain `fn` with no side effects, named by the caller's pure dependency. No publication is required for the sibling. |
| Pure dependency across distributions or without verified common ownership | An existing plain `fn` with no side effects and a public entry or export. An internal entry does not publish it beyond its authorized sibling. |

For a workspace dependency named by the manifest, the qualifying target can be the dependency itself or a declaration in its verified distribution. HC-REF012 reports each uncovered dependency at the manifest owner. Proof uses the supplied ownership, role and publication evidence. It performs no filesystem reads.

It fails the build, where HC-REF009 only asks. A manifest dependency is a definite coupling, not a resource two modules might share by chance, so an undeclared coupling onto it is a fault the gate refuses rather than a question the reader answers.

No per-module exemption. The rule carries no allow-list for module pairs. The parser dependency is supported by its declared parse seam and the published pure calls to the boundaryless chooser and tree walker in the same distribution. Retire the temporary check-to-parse deferral when the full affected gate confirms those declarations.

HC-REF012 is the rule the other seam rules stand on. It reads the coupling and insists the declaration name it; HC-REF008 then insists a side-effect seam name the door it enters; HC-REF007 adjudicates where that door may land. For a pure dependency the callability check above plays HC-REF007's part, refusing a landing on an interior or side-effecting function. Without HC-REF012 the later rules judge only the couplings someone happened to write down.

#### HC004 — Dead vocabulary type

For an explicit binding, HC004 warns on a declared base type that has no binding and is neither a composition requirement nor a capture. Automatic identity binding is exempt.

#### HC005 — Unused binding

For an explicit binding, HC005 warns on each binding key absent from both the base and composed type names. Automatic identity binding is exempt.

#### HC008 — Impure link

The impurity watch list is exhaustive and **conformance-tested**. Every item below must be trapped by a conformant honest-check implementation; if any item is missed, the implementation fails the conformance suite. The list is not "representative examples" — it is the normative set.

A link without a declared boundary produces an HC008 warning when its body contains a watched I/O call, a watched nondeterministic call, or a reference to mutable global data. Functions and frozen constants are not mutable global data. The finding identifies the link and observed sites.

**IO_WATCH_LIST (Python):**

```
# Filesystem
"open", "pathlib.Path.open", "pathlib.Path.read_text", "pathlib.Path.write_text",
"pathlib.Path.read_bytes", "pathlib.Path.write_bytes", "os.open", "os.read",
"os.write", "os.remove", "os.rename", "os.mkdir", "os.rmdir", "os.listdir",
"os.walk", "shutil.copy", "shutil.move", "shutil.rmtree", "tempfile.*",
"mmap.mmap",

# Process / shell
"subprocess.run", "subprocess.Popen", "subprocess.call", "subprocess.check_output",
"os.system", "os.popen", "os.execvp", "os.spawn*", "os.fork",

# Network
"socket.*", "http.client.*", "urllib.request.*", "urllib.urlopen",
"requests.*", "httpx.*", "aiohttp.*", "urllib3.*", "smtplib.*",
"ftplib.*", "poplib.*", "imaplib.*", "telnetlib.*", "ssl.*",

# Process state / stdio
"print", "input", "sys.stdout.write", "sys.stderr.write",
"sys.stdin.read", "logging.*",

# Database drivers
"psycopg2.connect", "psycopg.connect", "asyncpg.connect", "sqlite3.connect",
"aiosqlite.connect", "pymongo.MongoClient", "redis.Redis",
```

**NONDETERMINISTIC_WATCH_LIST (Python):**

```
# Randomness
"random.*", "secrets.*", "uuid.uuid1", "uuid.uuid3", "uuid.uuid4", "uuid.uuid5",
"os.urandom", "hashlib.*.hexdigest" (when fed non-deterministic input),

# Time
"time.time", "time.time_ns", "time.monotonic", "time.perf_counter",
"time.process_time", "time.sleep",
"datetime.datetime.now", "datetime.datetime.utcnow", "datetime.datetime.today",
"datetime.date.today",

# Environment / process
"os.environ", "os.getenv", "os.getlogin", "os.getpid", "os.getppid",
"os.getcwd", "os.uname", "os.environ.get", "getpass.getpass", "getpass.getuser",
"platform.*", "sys.argv", "sys.version", "sys.path" (read),
"__file__", "__name__" (read in non-module-init context),

# Thread / process state
"threading.current_thread", "threading.get_ident", "threading.active_count",
"multiprocessing.current_process", "multiprocessing.cpu_count",
"asyncio.get_event_loop", "asyncio.current_task",

# Object identity (non-deterministic across runs)
"id",

# Hash of mutable / unordered containers (set, dict) — hash order non-deterministic
"hash" (when argument is a set or frozenset of heterogeneous types),
```

**Conditional Python provenance.** These two entries require positive evidence from the link's own source. For `hash`, resolve the builtin and a set or frozenset whose literal members prove at least two distinct Python types. Inspect set literals and builtin set or frozenset constructors over a literal set, list or tuple. Carry the evidence through simple local name assignments in statement order. A homogeneous or unknown collection supplies no evidence.

For `hexdigest()`, resolve the receiver to a hash object created by an imported `hashlib` constructor. Follow module and imported-member aliases, the constructor's initial data, and straight-line local assignments. A watched nondeterministic input remains such through parentheses, byte encoding, subscripting and composed literal or binary expressions. Literal bytes and ordinary parameters supply no nondeterministic evidence. Reassignment clears earlier evidence for that name. A boundary link retains its existing exemption. Evidence is scoped to the link and the directly visible imports. This check makes no inference through arbitrary callbacks, nested functions, control-flow joins, mutable buffer updates or dynamically obtained aliases.

**IO_WATCH_LIST (JavaScript / TypeScript):**

```
# Filesystem / Node
"fs.*", "fsp.*", "fs/promises.*", "path.*" (when used for I/O),

# Network
"fetch", "XMLHttpRequest", "http.request", "https.request",
"WebSocket", "EventSource", "navigator.sendBeacon",

# Storage (browser)
"localStorage.*", "sessionStorage.*", "indexedDB.*", "caches.*",

# Process / stdio
"process.stdout.write", "process.stderr.write", "process.stdin.*",
"console.log", "console.error", "console.warn", "console.info", "console.debug",

# Database drivers
"pg.*", "mongodb.*", "redis.*", "mysql.*", "sqlite3.*",
```

**NONDETERMINISTIC_WATCH_LIST (JavaScript / TypeScript):**

```
# Randomness
"Math.random", "crypto.getRandomValues", "crypto.randomUUID",

# Time
"Date.now", "new Date()", "performance.now",

# Environment / process
"process.env", "process.pid", "process.cwd", "process.argv",
"process.platform", "process.version",
"navigator.*", "location.*", "document.cookie" (read),

# Object identity
"Symbol()", "Symbol.for" (when the key is computed non-deterministically),
```

**Other languages (Ruby, Go):** no watch list is published for them yet. The Python and JavaScript lists are the declared data in `python/honest-check/src/honest_check/watchlists.py`; an implementation for another language would publish its list the same way, and must cover every entry for its declared language.

**Module-level mutable values.** An annotation without an initializer supplies no value for this check. If a later assignment binds the name, check the assigned value normally.

**What is NOT in the watch list:** pure computation, data-structure construction and access on immutable types, module-level constants bound to immutable values, function definitions. These do not trigger HC008.

**What global reads ARE flagged:** any read of a module-level `list`, `dict`, `set`, or other mutable container; any read of a module-level variable that is not `Final` / `const` / frozen. Reads of module-level function definitions and frozen constants (tuples, frozensets, `dataclasses.frozen=True`) are not flagged.

#### HC009 — Predicate may throw

A predicate body containing a potentially throwing conversion to integer or float, index access, or division produces an HC009 warning with the risky sites. Bounded Sets are outside this test.

#### HC010 — Declared emission never produced

HC010 warns on emitted type names that are neither accepted by the link nor produced by assignments to manifest slots, resolved through the binding table. The warning identifies the link and the unsupported emitted types.

#### HC-SM03, HC-SM04 — Unreachable and dead states

| State evidence | Warning |
| --- | --- |
| No transition path from the initial state to another declared state | HC-SM03, identifying the unreachable state. |
| No outgoing transition and no terminal declaration | HC-SM04, identifying the dead end. |

The initial state is reachable by definition.

#### HC-P001 — any conditional branch

A conditional branch written as an `if` is a violation. There is no branch-count threshold and no dispatch-only exemption: a single `if` fails the commit. The rule covers every form the keyword takes — the `if`/`elif`/`else` statement, the conditional expression `a if cond else b`, and the `if` filter inside a comprehension. Branching is expressed as data: a value computed by a pure predicate or a recognizer, used to index a dispatch table of functions or values, which honest-check can enumerate. Control flow the AST cannot read as a table is the bug category this eliminates.

The one exception is the script guard `if __name__ == "__main__":`. It is not business branching: it is Python's module-versus-script boundary, decided by the interpreter, with no value to dispatch on and no table that would express it. An `if` statement whose condition is exactly `__name__ == "__main__"` passes. The exemption is that statement alone: an `elif` on it is a separate node and still fires, as does any `if` whose condition is anything else.

HC-P001 is an error at an if statement, elif clause, conditional expression, or comprehension filter. The entry guard whose exact condition is `__name__ == "__main__"` is exempt. Branch selection belongs to a closed dispatch table.

Detection: any `if` node of the four kinds above, except the single `if __name__ == "__main__":` statement. A loop (`for`, `while`) is not a branch and is not caught. The condition is read only to recognize the `__main__` guard; for every other `if` the keyword itself is the violation and the condition is not analyzed.

#### HC-P002 — Exception caught in non-boundary function

Honest Code principle *Faults as Values, Exceptions Only at a Boundary*: business logic neither raises nor catches. A function that cannot do what it was asked returns a `Fault` that says what went wrong and what to do instead, and each caller returns it in turn, up to the orchestrator. The orchestrator decides what happens next: a boundary raises the fault, or an output boundary the orchestrator invokes logs it. Only a boundary that declares what it `raises` may throw. A `try`/`except` inside a non-boundary function is a structural violation — it swallows faults, hides control flow inside the raise/catch pair, and produces a result auto-generation cannot verify, because the caught path is invisible to the manifest. Faults inside business logic must be **data** (rejections, faults), not exceptions.

> **Note.** This rule was formerly "class with mutating methods." That rule was redundant: Honest Code admits no classes (HC-P003 permits only TypedDict / Protocol / ABC / Exception / BaseException bases in Python, none of which carry mutating behaviour), so there is no "class with mutating methods" to police. The poka-yoke inventory always assigned HC-P002 to *typed faults at the boundary*; the rule now matches the inventory.

A catch clause in the body of a non-boundary function is an HC-P002 error at the catch-bearing statement. Declared boundary roles may catch. Cleanup with a finally clause and no catch is permitted.

A `try` with only a `finally` (cleanup, no `except`) is not a catch and does not fire HC-P002, though Honest Code prefers a context manager (principle *Context Managers Over Instance State*). The rule eliminates the bug category the poka-yoke inventory names under *Typed faults at the boundary*: exception swallowing, control-flow-via-raise, and unchecked exception propagation inside business logic.

#### HC-P003 — Class declaration

A class definition is permitted only when it subclasses one of the framework-approved bases of its language (section 5.3). In Python these are `TypedDict`, `Protocol`, `ABC`, `Exception` and `BaseException`. Both inheriting from a non-approved base AND declaring a class with no explicit base (which implicitly inherits from `object` in Python) are violations — `object` is not an approved base.

A class with no explicit base, or with a base outside the language's approved list (§5.3), produces an HC-P003 error at the class. Each unapproved base is identified.

**Why this matters.** A bare `class Foo:` is the main way non-honest code sneaks in. It can hold hidden state (class attributes and changeable instance state) and stand in for if/elif/else by dispatching through method lookup. Without the empty-bases check, someone could add a class that slips past HC-P003, hide state in it, and defeat the purity and repeat-run guarantees. With the check, every class that is not a data-shape declaration (TypedDict), an interface (Protocol or ABC), or a raised type (Exception or BaseException subclass) fails test generation and the code is turned away as dishonest.

#### HC-P004 — I/O inside non-boundary function

Same detection as HC008, elevated from warning to error for the principle tier. A function not declared as a boundary that performs I/O is a structural violation of Honest Code principle 4.

**Closed-World Pure Kernel Mode (`Formal` adoption level):** At adoption levels `Boundary`, `Typed`, and `Declared`, `HC-P004` operates in watch-list mode. At adoption level **`Formal`** (`honest-formal-method.md` §2.3), `HC-P004` switches to **closed-world mode**, eliminating uncatalogued I/O, hidden non-determinism, and transitive ("one call away") boundary invocation inside a declared pure `fn`:

```text
FUNCTION check_HC_P004_formal(source_tree, declaration, workspace_decls, pure_kernel):
    FOR EACH fn IN declared_functions_with_role(declaration, "fn"):
        FOR EACH call IN static_calls(fn.ast):
            target ← resolve_call_target(call, source_tree, workspace_decls)
            IF target IS UNRESOLVED:
                EMIT error(HC-P004, call.location,
                    "Pure function '{fn.name}' calls '{call}', which does not resolve "
                    "to a declared pure fn or the Pure Kernel allowlist.")
            ELSE IF target IS workspace_function:
                IF target.role ≠ "fn":
                    EMIT error(HC-P004, call.location,
                        "Pure function '{fn.name}' calls '{target.qualified_name}' "
                        "(declared {target.role}). Pure functions may call only pure fn.")
            ELSE IF target IS host_or_external_callable:
                IF target NOT IN pure_kernel AND target NOT IN declared_record_constructors:
                    EMIT error(HC-P004, call.location,
                        "Pure function '{fn.name}' calls '{target}', which is outside "
                        "the versioned Pure Kernel allowlist. Move the call to a boundary "
                        "or reader.")

        FOR EACH ref IN non_local_reads(fn.ast):
            IF NOT is_frozen_constant_or_pure_binding(ref):
                EMIT error(HC-P004, ref.location,
                    "Pure function '{fn.name}' reads non-frozen global '{ref.name}'.")
```

The per-language Pure Kernel allowlist (`pure_kernel.<lang>.json`) is published as versioned, conformance-tested plain data; its SHA-256 digest is recorded as `tcb.pure_kernel_hash` on `FormalAttestation`.

#### HC-P005 — isinstance() or type() in business logic

HC-P005 warns at a call to `isinstance` or `type` in a function outside a declared boundary. The diagnostic directs type-dependent business rules to the vocabulary.

#### HC-P006 — Cache without profiling annotation

An unprofiled cache use produces an HC-P006 warning at its site. Evidence includes cache decorators `lru_cache`, `cache`, `memoize`, and `cached_property`, Redis and memcache imports, and explicit cache-membership patterns. A profiling declaration or reasoned profiling annotation accounts for the site.

#### HC-P007 — Instance state in a constructor

An initializer assignment to an instance attribute with a leading underscore produces an HC-P007 warning at the assignment, identifying the state.

#### HC-P010 — Non-serializable return value

A pure return of a behavior-bearing class instance is an HC-P010 error at the return. Plain data records, typed dicts, and immutable read-only mappings are exempt.

An **immutable read-only mapping** (`MappingProxyType`) is accepted alongside `dict` and `TypedDict`. It is serializable-equivalent — it round-trips through `dict()` — and it is *preferable* to a mutable dict for a shared constant, because it cannot be corrupted after construction (the poka-yoke of §7c's state machine). HC-P010 targets opaque, behaviour-bearing objects, not read-only data, so a read-only mapping is honest data, not a class instance to be flagged.

#### HC-P011 — Framework lifecycle hook

A call to a watched lifecycle hook is an HC-P011 error at the call. The watched names include `useEffect`, `useLayoutEffect`, `componentDidMount`, `componentDidUpdate`, `componentWillUnmount`, `ngOnInit`, `ngOnDestroy`, `addEventListener`, and `removeEventListener`.

#### HC-P013 — Unbounded database routing key

A manifest key that routes to a database — `db_id`, `tenant_id`, or `credential` — bound to a predicate recognizer rather than a bounded Set lets an arbitrary identifier reach the pool layer. The vocabulary is the whitelist; a predicate bypasses it. The rule is specified by honest-persist section 8.4 and reproduced here as the canonical HC reference.

A binding of `db_id`, `tenant_id`, or `credential` to a predicate base recognizer is an HC-P013 error identifying the routing slot and recognizer. These slots require bounded Sets.

**Why this matters.** A connection pool routes on whatever the manifest carries. If the routing key is validated by a predicate (any string the predicate accepts), a caller can name a database the application never declared, and the pool will try to reach it. A bounded Set makes the set of reachable databases a closed, declared list — the type system becomes the access-control list. A ref recognizer is not flagged at the binding site: it names a recognizer defined elsewhere, and resolving it is out of scope for this structural check.

#### HC-P014 — Duplicated functions that should be one polymorphic function

A module that declares two or more functions whose bodies do the same thing over different values has failed to polymorphize. One function that takes the differing value, dispatched through a lookup table, handles every case; the copies are a hazard, because a fix applied to one copy is a fix the others silently miss. This is the across-function form of HC-P001, which catches the same failure inside one function as an if/elif chain that should be a dict dispatch.

Sameness is behavioural, read from the source, never from the values. Two functions are the same behaviour when their bodies are structurally identical once every literal value is blanked: the same calls, the same operators, the same control flow, the same names, differing only in the constants they name. Four `line.strip().startswith(<prefix>)` predicates are one predicate written four times; `deliver_email` and `deliver_sms` that differ only in a channel string are one function written twice. Distinct value domains are the point, not an exemption — the rule exists to collapse same-logic-different-domain copies into one parameterized function. Value-set overlap is never the test: two functions with disjoint value sets still fire when their logic matches, and two functions with overlapping value sets but genuinely different logic do not.

Compare normalized bodies of top-level functions that contain a call. Normalization discards literal values and keeps names, calls, operators, and structure. A group of at least three identical bodies, or a pair with more than two statements per body, yields an HC-P014 error at the first member naming the group.

**Scope.** Top-level functions in one file. A nested helper is the inner scope's own and is not compared, and cross-file duplication is out of this per-file rule's reach. `canonical_body` keeps identifier names, so two functions that call different helpers, or read differently named parameters, do not match; it blanks only literal values, so two functions that differ only in the constants they name do match. `body_has_call` skips a body with no call, which carries no logic worth sharing.

**Threshold.** A body written **three or more** times fires outright — a shape repeated that often is a pattern, however short each copy. A body shared by exactly **two** functions fires only when it runs **past two statements**: two long copies are a real duplication, but two one- or two-statement functions often share an incidental shape without being the same operation — `execute` returning `result["rows"]` and `execute_many` returning `result["rowcount"]` are two distinct operations, not one written twice, and folding them behind a `key` parameter that selects which field to return would be a worse design (a flag that picks behaviour, forbidden in its own right) rather than the honest value-parameterization this rule asks for. The threshold keeps the rule aimed at genuine failures to polymorphize.

**Why this matters.** The same logic written several times drifts: the day a bug is found in one copy, the fix lands there and the other copies keep the bug, because nothing ties them together. A single function behind a dispatch table has one place to fix and one place to test. The resolution is one of two shapes — a parameter that carries the differing value, or a dispatch table (HC-P001) keyed on it — never a second copy.

#### HC-P015 — Parameter default that bakes in a real value

A default carrying a real value absorbs the caller's omission. After `def f(x, timeout=30)` runs, the program cannot tell a caller who chose thirty seconds from one who forgot, and no call site exercises the path where the argument is absent, so auto-generation produces no case for it. A real-valued default is catch-and-swallow applied to the input list: it manufactures an untested input region by construction (principle P15, No Implicit Defaults).

Emptiness is not this. A default of None, false, zero, empty text, or an empty list, dict, set or tuple stands for "nothing was given," which is the honest encoding of absence rather than a baked-in choice, so it is left alone. The rule fires only on a default whose value is non-empty — a number, a non-empty string, true, a populated collection, or a name or call that is not an empty constructor. The default and its value are both plain syntactic facts, so the rule is decidable.

A parameter with an explicit nonempty default is an HC-P015 error at that parameter. Nothing, false, zero, empty string, empty list, dict, set, tuple, and empty-constructor calls qualify as empty.

**Resolution.** Make the parameter required and let the caller pass the value, or, when absence is the honest nothing, default it to an empty value. The swallow is a default that stands in for a real choice; an empty default surfaces nothing because there is no choice to surface. Where a function must mirror a host framework's required signature and genuinely cannot drop a real-valued default, a `# honest: disable HC-P015 <reason>` directive suppresses the rule at that definition, naming why.

**Severity.** HC-P015 emits an error. A real-valued default manufactures an untested input region by construction, so the module does not pass until each one is made a required parameter or an explicit empty default.

**Language equivalents:**

| Language | Real-valued default to flag | Empty default to allow |
|---|---|---|
| Python | `def f(x=30)`, `def f(x="h")`, `def f(x=[1])` | `def f(x=None)`, `def f(x=0)`, `def f(x=[])`, `def f(x=False)` |
| JavaScript | `function f(x = 30)`, `(x = "h") =>` | `function f(x = null)`, `(x = []) =>` |
| Ruby | `def f(x = 30)` | `def f(x = nil)`, `def f(x = [])` |
| Go | no parameter defaults; rule does not apply | — |

#### HC-P016 — Nonlocal closure over mutable state

A function that captures a name from an enclosing scope via `nonlocal` (or equivalent) and mutates it hides state outside class declarations — closures are the non-class vector for smuggling state into otherwise-pure-looking functions.

A nested function that declares an enclosing binding `nonlocal` and mutates it produces an HC-P016 error at the nested function, naming the captured binding.

**Language equivalents:**

| Language | Mutable-closure pattern to detect |
|---|---|
| Python | `nonlocal x; x = ...` or `nonlocal x; x += ...` |
| JavaScript | `let x = ...; return () => { x = ... }` (outer `let`/`var` captured and mutated) |
| Ruby | block captures local and mutates it via `|=`, `+=`, etc. |
| Go | Goroutine captures outer variable and mutates it |

#### HC-P017 — Serializer not declared as chain link

Any function that produces HTTP output (response body, headers, status, cookies) must either be a `@link` with declared `emits` vocabulary covering the full protocol surface, or must compose exclusively with a declared serializer `@link`. Inline serialization inside a non-link function escapes chain contract testing — the serializer's output is not classified by any vocabulary, so mutations in the serializer cannot be detected by auto-generation.

A function with a recognized HTTP response operation must be a declared link with an emits vocabulary. An absent link role or emits declaration produces an HC-P017 error at the function. Response evidence includes response constructors, send, JSON, status or render operations, and assignment to a response body, as defined for the source language. The vocabulary covers status, content type, headers, body shape, and cookies.

The `emits` vocabulary for an HTTP-producing link must include at minimum: a status recognizer, a Content-Type recognizer, and a body-shape recognizer. Additional recognizers for individual headers and cookies are required whenever the function sets them.

#### HC-P018 — Unbounded call target

A call site whose target set cannot be bounded to a finite, statically-visible set of callees gives its node an unbounded number of out-edges. The program's control-and-call graph is then no longer finite, and no finite set of traversals covers it — so auto-generation cannot enumerate the reachable callees and no complete suite exists. This is the call-graph twin of unbounded mutable state: the same reason exhaustive testing runs to infinity, moved from the state space to the set of possible next hops. HC-P013 rejects an unbounded *routing-key* value space; HC-P018 rejects an unbounded *callee* set.

HC-P018 is the gate-force realisation of the shared finite-testability predicate (`../finite-testability.md`): rejecting the unbounded call target is what keeps the reaching-domain locally computable (that spec's §6), so it is the precondition the honest-test / Slop Audit meters depend on rather than a rule that stands alone.

**The line is bounded vs unbounded, not static vs dynamic.** A dynamic-looking construct passes when its target set is bounded and visible, and the framework already prefers those forms:

- A dict dispatch table (`HANDLERS = {...}`) has next hops equal to the table's literal values. Bounded — this is exactly the form HC-P001 pushes code toward.
- `getattr(obj, key)` where `key` ranges over a fixed, statically-visible set is bounded.
- A callable parameter is bounded when every call site passes it from a fixed, visible set.

The violation is the provably-unbounded target set:

- `eval` / `exec` of code, or of a string built at runtime.
- `getattr` / `setattr`-then-call where the attribute name comes from unbounded input.
- import by runtime string (`importlib.import_module(name)`, `__import__`) used to produce a callable.
- a callable reconstructed from a string, or injected across a public boundary with no bounded contract.

The classifier is three-valued, modelled on the state-bounds classifier (`slop-audit/tools/l1_analyzer/.../state_bounds.py`): prove the target set bounded, prove it unbounded, otherwise report undetermined. Only the **proven-unbounded** case is the rejection; undetermined is reported, never rejected, so the pure-static check never guesses.

| Static call-target evidence | Outcome |
| --- | --- |
| Proven finite target set | No finding. |
| Proven unbounded target set | HC-P018 error at the call. |
| Neither proven finite nor proven unbounded | HC-P018 info at the call, requesting explicit dispatch evidence. |

A declared dispatch table or a callable parameter with a fixed set of visible call sites can establish the finite set.

**Why this matters.** `eval`, a callable rebuilt from a runtime string, or `importlib.import_module(request_value)` can invoke anything, so the set of functions a single line may run is open. No enumeration of test inputs reaches every callee, and a mutation in an unreachable callee is invisible to the generated suite. Bounding the target set to declared data makes the reachable callees a closed, inspectable list — the same move HC-P001 makes for branches and HC-P013 makes for routing keys.

**Purity of the check.** HC-P018 is pure static analysis (it decides on the AST alone) and reasons about the *declared* dispatch surface, never by executing anything. Its runtime counterpart is honest-test's `call_monitor` (honest-test §4.5), which traps dynamic dispatch that reaches a watched symbol through an attribute chain (`getattr(time, "time")()`) at import time — the dynamic path a static check cannot see. Static rejection of the provably-unbounded form and runtime trapping of the dynamic residue are complementary, not redundant.

**Relationship to the research program.** The corresponding Slop Audit measurement — a finite-testability *indicator* over the call graph, parallel to the L1.18 mutable-state indicator — is a separate instrument that requires its own pre-registration before any data collection and must not be folded into the frozen L1.18–L1.20. HC-P018 here is the framework's structural gate rule; the indicator is the measured artifact. They share the classifier but are governed separately.

#### HC-R002 — Output boundary invoking inward

The four columns are ordered and the arrows run one way: work enters at column 1, is composed in column 2, is computed in column 3, and leaves at column 4. An output boundary is the terminus. It may call pure functions and other output boundaries, and it may not invoke an orchestrator, a chain, or an input boundary. The claim and its reason are stated in `honest-design-architecture.md` §3.1; this rule is what enforces it.

Why a backward arrow is not merely untidy: an output that re-enters the interior turns the graph into a loop. The pipeline stops being something that runs once between an arrival and a departure, an emit can trigger work that emits again, and the interior is no longer reachable only from column 1. That last property is what the finite-testability argument rests on, so column 4 calling inward removes the thing the layout exists to show.

**This rule cannot be written from Python alone, which is why it did not exist.** The role decorators are `link`, `recognizer`, `boundary`, `helper` and `orchestrator`, and `boundary` carries no direction: `@link(boundary=True)` is one boolean and reads the same for an intake and an emit. The declaration separates them, so the rule reads the role the author declared, through `declared_roles`, and crosses it with the call graph the source gives.

```
FUNCTION check_HC_R002(source_tree, declaration):
    roles ← declared_roles(declaration)          // name -> boundary_in | boundary_out | orchestrator | fn
    IF roles is a failure: RETURN []             // an unreadable .hd is honest-design's fault to report

    FOR EACH function IN source_tree.all_functions:
        IF roles[function.name] ≠ "boundary_out": CONTINUE
        FOR EACH callee IN function_calls(function):
            IF callee NOT IN roles: CONTINUE      // not a declared function of this module
            IF roles[callee] IN {"orchestrator", "boundary_in"}:
                EMIT error(HC-R002, function.location,
                    f"'{function.name}' is declared boundary_out and invokes '{callee}', "
                    f"declared {roles[callee]}. An output boundary is a terminus: it may call "
                    "pure functions and other output boundaries. Return a value the caller acts "
                    "on, or move the work upstream of the boundary.")
```

A callee the declaration does not name is skipped rather than assumed. It may be a helper in another module, a host-language builtin, or a function the declaration is missing, and the last of those is `HC-REF005`'s finding rather than this rule's, and only where that function is exported, since an internal helper is declared at the author's discretion.

**The declaration is named, not found.** The rule runs only where a module's `.hd` is configured, as `[check] declaration` or `--declaration`, exactly as `HC-REF001` runs only where templates are configured and `HC-REF004` only where a format manifest is. In crossing mode, walking up from a source file to guess which `.hd` governs it would infer what the framework says must be declared. Base mode is different and intentional: `discover_declaration` resolves the nearest-package declaration for role ownership (§3.6); that discovery is the base-mode contract, not a guess this rule forbids. A configured declaration that is missing or does not parse is a read failure, exit 2: a gate that reports clean over a declaration it could not open is no gate.

#### HC-R003 — Declaration and code disagree about awaiting

The `.hd` word `awaited` says a caller gets a promise of the answer and must await it (honest-design §3.2). honest-design carries the word up the call graph: an awaited callee makes its caller awaited, along the edges a fault travels, out to the door (`unawaited_caller`). That rule can only carry what somebody set. A declaration that never says `awaited` is clean under it whether the code is synchronous or not, so without a check at the root the word is a flag nobody verifies, and a gate that reports green because nothing ever set it.

This rule decides the root from the one fact the source states outright, the `async` keyword. A function written `async def` whose declaration does not say `awaited` hands a caller written from the card a coroutine where the card promised the answer: truthy, not a Fault, not the answer, and the failure lands on a later line that names neither function. A declaration saying `awaited` over a plain `def` has that caller await a value that is not awaitable. Either way the card lies, and the default (absent means false) is verified rather than assumed (P15).

A declared function whose source awaiting mode differs from the declaration's `awaited` marker yields an HC-R003 error at the function. The diagnostic identifies the direction of the mismatch. Functions outside the admitted declaration are excluded.

The rule reads the same named declaration as HC-R002 and runs under the same condition. A function the declaration does not name is `HC-REF005`'s finding where that function is exported, and otherwise an internal helper the author chose not to declare. A host with blocking calls has no `async` keyword and no `awaited` word, and the rule finds nothing there, which is correct: there is nothing to disagree about.

#### HC-R004: declaration and code disagree about absence

The `.hd` names an absence as a type atom in a union: a return of `Node | NOTHING` says the answer is a `Node` or nothing, and a caller written from that card checks for the nothing before it reads the Node. A return of plain `Node` promises a `Node` every time. The host language has its own nothing: Python returns `None`, from an explicit `return None`, a bare `return`, or a function that falls off its end.

This rule crosses the two, and it fires only on a disagreement the source *proves*. Each declared function falls into one of three cases. A function that can provably return the host nothing — an explicit `return None`, a bare `return`, or a path that falls off the end — while its card names no absence arm, hands a caller written from the card a `None` where the card promised the answer; the caller reads an attribute of it and fails on a later line that names neither function, the same shape as HC-R003's coroutine. A function that provably never returns the host nothing — every path hands back a value the source shows is not `None` — while its card names an absence arm, tells the opposite lie: the caller tests for an absence that cannot arrive. Between the two sits the function the source cannot decide, because its answer leaves through an expression the checker does not resolve to present-or-absent: a field read like `return registry["provider"]`, a `dict.get(...)`, or a call whose result it does not follow. A pass-through like that can carry the host nothing or a value, so it contradicts neither card, and the rule stays silent rather than invent a disagreement it cannot show. honest-auth's `registered_provider` and honest-observe's `resolve_identity` are this case — each returns a declared `X | NOTHING` through a pass-through — and neither is a defect.

A declared function that can return Nothing without a `NOTHING` return arm, or is proved always to return a value despite such an arm, yields an HC-R004 error identifying the mismatch. An indeterminate pass-through supplies no finding. Functions outside the admitted declaration are excluded.

`code_absence` is decided from the source, like `is_async`, but with three values rather than two. A function with an explicit `return None`, a bare `return`, or a path that falls off the end can answer the host nothing (`RETURNS_NOTHING`). A function whose every return hands back a value the source shows is not `None` — a constructed record, a literal — answers a value every time (`RETURNS_VALUE`). A function whose answer leaves through an expression the checker does not resolve — a subscript, a `.get`, an unfollowed call — is `INDETERMINATE`, and the rule skips it. The reading counts only the function's own returns: a `return` inside a function defined within the declared one belongs to that inner function, so the walk stops at a nested definition, the same bound HC-R005 draws for a `yield`. honest-test's `io_monitor` answers a list and holds an inner `_restore` that ends `return None`; that nested `return None` is the inner helper's, not `io_monitor`'s, so it does not make `io_monitor` read as `RETURNS_NOTHING`. The absence atoms the card may name are `NOTHING` and `Absent`, the same word a union uses for an `env` that may be missing, and the host writes that absence as its idiomatic null, Python's `None` (honest-type §5.6). A function the declaration does not name is skipped, as in HC-R002 and HC-R003. The default — an absent arm means the card promises an answer — is verified against the code rather than assumed (P15), and the rule reports only the disagreement the source proves.

This is the fourth of the rules that tell an honest absence from a dishonest one. The other three are honest-design's, over the declaration alone: a parameter typed only `NOTHING`, which no caller can hand over, is refused; a pure function whose whole answer is `NOTHING`, which touched no world and kept no result, is refused; a pure function answering `X | NOTHING`, and a boundary answering bare `NOTHING` with no `raises` and no `note`, are each marked as a question for a person. This rule is the one no declaration can see alone, because it needs the code.

#### HC-R005: a declared function answers with a stream

A card says a function answers with a value. A list reads the same twice and says the same thing both times. A generator does not: it empties as it is read, so a second reader gets nothing back and sees an empty input rather than an error. A declared function whose body yields is a generator wearing a value's card, and the failure it permits is silent, which is the worst kind. `honest-parse`'s `walk` is declared `list<Node>` and yields. The framework reads it in over a hundred places, each reading it where it opens it, so nothing is broken today and the shape permits the break: one rule binding that answer and handing it to two checks would report a clean file it stopped reading partway through.

A stream is also mutable state whose owner changes with every reader, which the framework's third convention forbids. So the format gains no `stream<X>` word. Laziness lives below the declaration line instead: a helper the module does not declare may yield as much as it likes, because the function holding it is its only reader and no second one can arrive.

A declared function with a yielding body produces an HC-R005 error unless it is a context manager. The declaration promises a value. A lazy stream can belong to a helper outside that declaration.

Two exemptions, each needed. A context manager yields exactly once and hands back a value for the length of a block, so it is not a stream; a `contextmanager` decorator on the enclosing definition marks it. A yield inside a function defined within the declared one belongs to that inner function, so the search stops at a nested definition. A function the declaration does not name is a private helper whose laziness is its own business, as in HC-R002, HC-R003 and HC-R004.

#### HC-R006: a door that transforms its input

A door is a declarative surface. honest-design places a `boundary_in`, a `reader` and a `boundary_out` at the edge to touch the world and hand the value on, and the hd authoring rule is that such a card is a signature and a side effect and nothing more. The transforming — parsing decoded data into the module's own records, deriving a representation from them, interpreting, branching on content — belongs to the pure functions the orchestrator calls, where it is enumerable and testable. A door that transforms its input has an orchestrator hiding in it, and nothing in the declaration shows it: the card reads the same whether the body passes the world's value through or reshapes it first. So the lie lives only in the code, and like HC-R002 through HC-R005 only a rule that reads the body against the declared role can catch it.

This rule crosses the declared boundary role with the body. A function the declaration gives a boundary role has a body that does its one declared I/O and then passes the result through: the value read from the world is returned, or handed to the single orchestrator the card names, without being reshaped into the module's records; the value written to the world is the one the caller handed in, not one the body derived. Anything else is a transformation the pure core should own, and the rule fires on it.

HC-R006 reports an error at a declared input boundary, reader, or output boundary when the body still constructs a record, renders, interprets, or derives a representation after accounting for its declared I/O and return or handoff. The transformation belongs to the pure core.

Two carve-outs draw the line between a door that touches the world and a door doing the core's work. Each is needed, and each is decided from the source.

- **Reading a handle is part of the I/O.** A live object the world just produced — a database connection, an open file, a module freshly imported — can only be read at the boundary, because a pure function that names a handle is refused (honest-design's `handle_read`). So a door that obtains a handle and reads data off it, including through a pure library that reads the handle for it, is touching the world, not reshaping in-memory data. honest-test's `load_under_test`, which imports the modules under test and reads each one's declared vocabulary and link metadata off the live objects, is a door by this carve-out, not a violation.
- **Encoding to or decoding from a standard data format is part of the I/O.** Turning the world's bytes into the text or the plain values they already are, and turning a value into the bytes a format demands, is the format boundary: a utf-8 decode, a `json.load` of a file just read, a `json.dump` of a record on the way out. It is mechanical and reversible, so it is not the forbidden reshaping. honest-test's `write_coverage`, which dumps the already-measured coverage record as `coverage.json`, is clean by this carve-out. What the rule forbids is the step past the format: building the module's own record from the decoded data, or deriving a new representation from a record the core already holds — a config reader that resolves a parsed table into the module's supplied-values record, or a report sink that renders a result record into the human layout of §11.

The transformation predicate is decided from the source: with the declared I/O call and the single return or handoff removed, a clean door has nothing left but the names flowing through and at most a format encode or decode, while a transforming door has the comprehension, the record it assembles, or the representation it renders. A function the declaration does not name is skipped, as in the rules above.

Each source is consumed at most once per check. A parser failure preserves the provider's original failure result and leaves later sources untouched. Completed sources cannot re-enter export or binding analysis. An undeclared internal route is refused.

#### HC-P021 — Parameter or Alias Mutation in Pure Role (`Formal`)

**Severity:** Error · **Firing time:** Static · **Adoption level:** `Formal`  
**Bug category eliminated:** Hidden in-place mutation of caller-owned data inside a declared pure `fn` (the static counterpart to `honest-test` §4.2 `detect_mutation`).

Using intra-procedural alias tainting from `fn.param_names` (fixed-point propagation across bindings that do not copy or construct a fresh value), `HC-P021` rejects index mutation, field mutation, element deletion, mutating host calls from `mutating_ops_for_lang`, or mutable-reference passing on any tainted binding inside a pure `fn`.

#### HC-R007 — Exact Call-Graph Bijection and Four-Column Directionality (`Formal`)

**Severity:** Error · **Firing time:** Static · **Adoption level:** `Formal`  
**Bug category eliminated:** Undeclared calls, phantom `invokes`/seam/`pure_call` declarations, reordered chains, and four-column directionality violations directly over host source code (generalizing `HC-R002` and extending `honest-design` `column_direction` from `.hd` to source).

For every declared function, `HC-R007` recursively expands every indirect call site (dispatch-table lookups, nested tables, chain links, function-typed bindings) down to concrete termini (failing closed via `HC-P018` on `UNRESOLVED`) and verifies: (1) bidirectional intra-module call agreement (`actual_intra == declared_intra`), (2) bidirectional cross-module seam and `pure_call` agreement (respecting `HC-REF012` publication rules), (3) ordered chain sequence preservation, and (4) four-column role directionality (`boundary_in -> {orchestrator}`, `reader -> ∅`, `orchestrator -> {reader, fn, boundary_out}`, `fn -> {fn}`, `boundary_out -> {fn, boundary_out}`).

#### HC-R008 — Boundary Effect-Kind Containment (`Formal`)

**Severity:** Error · **Firing time:** Static · **Adoption level:** `Formal`  
**Bug category eliminated:** A boundary function (`boundary_in`, `reader`, `boundary_out`) performing an undeclared kind or direction of external I/O, or declaring a world `side_effect` kind never exercised.

Every host call outside `pure_kernel` and declared workspace targets is resolved against `effect_map.<lang>.json` (or audited `foreign_effects`); unmapped calls fail closed, disallowed `(direction, kind)` calls emit `HC-R008`, `env:<NAME>` reads must pass literal `<NAME>`, and every declared non-`store` world side kind must be exercised.

#### HC-R009 — Fault, `raises`, and `emits` Fidelity (`Formal`)

**Severity:** Error · **Firing time:** Static · **Adoption level:** `Formal`  
**Bug category eliminated:** Undeclared exceptions inside interior roles, undeclared `Fault` codes/categories/detail keys, phantom `fault`/`raises`/`emits` declarations, and event-payload schema drift.

Explicit `throw`/`raise`/`panic` is forbidden outside `boundary_in` and `boundary_out` (and boundary raises must name a static literal code in `raises`). Every constructed `Fault` must match a declared `fault` clause's `code`, `category`, and closed `detail` keys; every emitted event must match a declared `emits` clause's `event` and closed `payload` keys; and locally declared `fault`/`emits` clauses must be constructed or propagated from an invoked callee.

#### HC-R010 — Structural Type & Handle-Opacity Conformance (`Formal`)

**Severity:** Error · **Firing time:** Static · **Adoption level:** `Formal`  
**Bug category eliminated:** Record field typos, missing/extra record fields, unhandled non-halting `NoMatch` misses, missing downstream field provenance, mismatched union returns, invalid call argument shapes, and pure functions inspecting opaque `handle` values.

In the closed `.hd` type environment (`HC-P003`, `HC-P001`, `HC-P018`), `HC-R010` infers structural types across expressions and rejects indeterminate types, unknown record fields, mismatched record literals, incompatible call arguments, pure-role inspection of `handle` values, non-inhabiting exit paths (subsuming `HC-R004` with zero indeterminate skips), and passing unhandled `B | NoMatch` where bare `B` is expected.

#### HC-R001 — Orphan function (no role, not reachable from any role)

Every function in source must have exactly one of the declared roles — `@link`, `@recognizer`, `@boundary`, `@helper` — or must be reachable by static call analysis from a function that does. Auto-generation exercises all roled functions through vocabulary enumeration; helpers are exercised transitively via call graphs. A function with no role and no reachable-from-roled caller is an orphan — auto-generation does not reach it, so it has no test coverage, so the code is dishonest.

In active scope, static reachability is the transitive closure from functions with declared roles, including the roots themselves. A function outside that closure is an HC-R001 error at its definition. The diagnostic names the orphan and asks for a declared role, a reachable caller, or removal.

**CLI whole-program ownership.** Base-mode CLI checking carries each parsed source's package root and resolved declaration evidence into this rule. Resolve sibling ownership and fallback to the base declaration as for per-file checks. Exact definition ownership supplies roots only for the selected definition, and a rejected claim supplies no declaration root. A decorator activates its own package, and a static edge that reaches a function in another package brings that package into the connected scope. A disconnected package with no roots does not become adopted because a different package has a root.

Key each function by its source module and definition location. Key dispatch tables by their source module and binding. Local definitions and dispatch tables resolve within their binding scope. Unambiguous same-package recovered P16 references may resolve to a sibling module. A cross-package edge requires a visible Python import binding or an explicit relationship in the caller's owning declaration. Unrelated equal names do not qualify an edge, including colliding dictionaries in different modules. A statically bound function argument to Python's built-in map or filter is a call edge. A statically named fallback from an open-key lookup is a call edge when the selected result is called directly or through a unique local assignment. A visible function passed positionally to a resolved function is a callback edge when that callee directly calls the corresponding parameter. The reachable bindings of a literal dispatch dictionary include direct calls in its value expressions, including calls in a lambda body or a handler factory. Report unreachable definitions in the active package scope in the existing input order.

Direct analyses without file ownership use bare names and the union of same-named dispatch targets. Whole-program analyses instead use the source-qualified identities above. No owner information is read from source comments, and whole-program checking does not parse a file a second time to determine reachability.

**Role semantics:**

| Role | How auto-generation exercises it |
|---|---|
| `@link` | Exhaustive vocabulary enumeration of `accepts` through the link |
| `@recognizer` | Every Set member + adversarial neighbors; Fibonacci for numeric predicates |
| `@boundary` | Called during chain integration; I/O side-effects declared, not tested for purity |
| `@helper` | Transitively exercised by the callers that reach it; must be branchless (HC-P001) so every reachable call path is exhaustive |

This rule unifies the coverage story: no function escapes auto-generation, because no function is permitted to exist outside the role-declaration-plus-reachability graph.

#### HC-OR001 — Orchestrator calls another orchestrator

Orchestrators are the root of a request or operation. They wire input I/O, chain execution, and output I/O. They are **not composable with other orchestrators**. If a function declared `role=orchestrator` (or `@orchestrator`) contains a direct call to another declared orchestrator, it is a structural violation. The intended refactor: extract the shared logic as a pure helper (if side-effect-free) or as a chain (if I/O is involved), and have both orchestrators invoke that.

An orchestrator calling another declared orchestrator produces an HC-OR001 error at the call, naming both endpoints. Shared behavior belongs to a pure helper or to a chain when it involves I/O.

**Rationale:** Orchestrator composition is the "dispatcher of dispatchers" anti-pattern Honest Code explicitly rejects. It re-introduces the invisible nesting the 4-column architecture model is built to prevent. The single-root constraint keeps I/O accounting visible and the wire-up layer auditable at a glance.

#### HC-OR003 — Suspected duplication between orchestrators

Soft rule. Static AST-based duplication detection across orchestrator bodies. When two or more orchestrators share a run of N or more consecutive equivalent call expressions, emit a warning suggesting extraction. N is configurable; the value reaches the rule as an argument it cannot omit.

`min_run` is a required parameter with no built-in value. A parameter that defaults cannot distinguish a caller that chose the documented N from one that never knew the setting existed, and the two need different answers: the first is a decision and the second is a bug in the wiring. The setting sat in the configuration file unread for exactly this reason — nothing could thread it without writing the default twice.

The framework ships `min_run = 3` in `honest-check.toml`. The configuration reader supplies the project’s explicit settings to the check context. A project without an explicit `min_run` does not enable this rule. The source checker binds the explicit threshold before running the diagnostic.

For each pair of declared orchestrators in the same source, the rule compares the named calls in their own bodies in source order. An unresolved call target interrupts an equivalent run. An equivalent consecutive run at least as long as the explicit `min_run` threshold is an HC-OR003 warning naming the pair and the run length. The finding suggests a pure helper or a chain when the shared behavior involves I/O.

**Threading the configuration.** Only some rules read configuration, and the shape must not tax the ones that do not. A registry names each configurable rule beside the settings it takes, and `check_source` binds those settings to the named rules before running the set; every other rule is run unchanged. The alternative — passing the whole configuration to all rules — makes one uniform signature at the cost of a parameter most of them never read, and an argument a function ignores is indistinguishable from one it forgot to use.

**Soft rule, not error.** A developer may have legitimate reasons to keep two similar orchestrators distinct (e.g., different fault-mapping strategies). HC-OR003 surfaces the pattern without forcing the refactor. Developers suppress per-case with `# honest: ignore HC-OR003` when the duplication is intentional.

**Why soft:** duplication detection is inherently heuristic. Cosmetic-vs-structural duplication is a judgment call that belongs in the edit, not the gate. But surfacing the detection keeps the orchestrator-extraction principle visible during development.

**Companion to HC-OR001.** HC-OR001 catches the direct case (orchestrator calls orchestrator). HC-OR003 catches the latent case (orchestrators are evolving toward an unstated shared pattern; extract it before the temptation to compose them arises).

**Interaction with HC008 (impurity in non-boundary function):** if a developer responds to HC-OR003 by extracting a shared helper that happens to contain I/O, HC008 flags it. The two rules together force the correct choice: shared logic with I/O becomes a chain (containing `boundary=True` links), not an impure helper.

#### HC-A001 — No AuthProvider registered

An application with no registered AuthProvider and at least one operation acting on behalf of an actor produces an HC-A001 warning naming those operations. A registered provider or no actor-dependent operations leaves this predicate false.

**Severity:** Warning. An application with no authentication may be intentional (read-only public applications, local development). The warning surfaces the gap without blocking honest-check from passing. HC-A002 (below) is the blocking rule for an operation that takes its actor from request input.

#### HC-A002 — Actor trusted from request input

A link declared `authorizes=True` must use the actor resolved at the boundary (honest-auth `resolve_actor`), which the framework passes inward as `actor`. A link that does not reference `actor` is sourcing identity from request input (body, query string, form fields, the manifest) — forgeable. Identity is established once, at the boundary, and flows inward as data.

A link that declares authorization, in an application with a registered provider, must reference the boundary-resolved actor. Its absence produces an HC-A002 error at the link. A missing provider is handled by HC-A001.

#### HC-HF001 / HC-HF002 — Feature-flag references

The two feature-flag rules are specified in full in honest-features §7; honest-check implements them. Both read the module-scope `FEATURES` vocabulary and the `feature_state(state, "flag")` call sites, and are checked only when `FEATURES` is a readable module-scope dict literal.

- **HC-HF001 (error)** — a `feature_state(state, "flag")` call whose flag (the second positional, a string literal) is not a key in `FEATURES`. An undeclared flag raises `KeyError` at runtime.
- **HC-HF002 (warning)** — a handler table dispatched as `TABLE[feature_state(state, "flag")]` whose dict literal is missing an entry for one of `FEATURES["flag"]["states"]`. A missing entry raises `KeyError` when the flag enters that state.

With a readable nonempty FEATURES declaration, a literal flag reference outside the declared names produces an HC-HF001 error at the call. An empty or unavailable declaration supplies no findings from this predicate.

### 4.3 Test Time (Deferred to honest-test)

These rules cannot be verified statically. honest-check emits an `info` diagnostic noting they are verified by honest-test. They are specified here because the identifiers are honest-check's; the verification is honest-test's.

| Rule | Owner | Description |
|---|---|---|
| HC003 (predicate × predicate) | honest-test | Predicate overlap requires empirical testing |
| HC011 (predicate sampling) | honest-test | Catch-all predicate detection via sampling |
| HC-P008 | honest-test | Gherkin step definition exceeds the line threshold |
| HC-P009 | honest-test | Roled function without a gherkin |
| HC-P012 | honest-test | Excessive test doubles in a test |

#### HC-P019 — Lookup read with a fallback default

A lookup reads a value out of a table by a key. When it is written `TABLE.get(key, default)`, the `default` is handed back for any key the table does not hold, so a key nobody wrote a row for is served the answer written for a different situation, and the fact that the key was unknown disappears (principle P16, Dispatch Tables Close Open Input). The miss is filed as a hit, which is the input side of silent failure.

Two honest forms replace it. If the empty or absent case is itself a real, expected case, it gets its own row: an explicit key in the table, so an ordinary lookup finds it rather than falling through. A dispatch catch-all returns `NoMatch` with `accepted` and `arrived` (honest-type §13.7). A declared policy may then convert the miss to a `Fault`, as `recognize()` does for an unknown kind.

The violation is the fallback argument, and it sits in the call the way a parameter default sits in a signature: a `.get` with a second positional argument. The rule fires on every such call, not only on a handler-dispatch table, because no lookup is allowed to come up empty by falling back.

An attribute call named `get` with at least two positional arguments is an HC-P019 error at the call because it supplies a fallback. An absent case requires an explicit key. A dispatch miss reports the expected keys and the key received.

**Severity.** HC-P019 emits an error. A fallback lookup files a miss as a hit and loses the unknown key, so the module does not pass until each one is given its own row or read without a fallback and reports the miss.

**Language equivalents:**

| Language | Fallback-lookup pattern to detect |
|---|---|
| Python | `d.get(key, default)`, `d.pop(key, default)` |
| JavaScript | `map.get(key) ?? default`, `obj[key] ?? default`, `obj[key] || default` |
| Ruby | `h.fetch(key, default)`, `h[key] || default` |

#### HC-P020 — Dispatch read not proved safe

A variable-key read of `TABLE[key]` can raise a bare `KeyError` before the dispatch reports `NoMatch`. HC-P020 checks the safety of the read. HC-P019 separately rejects fallback defaults that hide a miss.

The guarded read defined here is Python only; the JavaScript and Ruby rows below are not changed by it. The honest form reads the table under a guard. The exemption belongs to one read, never to a function: a read of `TABLE[key]` is exempt only when every path that reaches it has proved that this `key` is a member of this `TABLE`.

**A guard** is a statement that branches on the single test `key in TABLE` or `key not in TABLE`, with the same two names as the read. The test is the whole condition of an `if`, or the whole subject of a `match` whose arms are the literals `True` and `False` or a final wildcard, none of them with a condition of its own.

**The read is proved** when both of these hold:

1. Every path from the start of the function to the read passes through a guard and leaves it on the member side.
2. On each path from the test to the read, nothing can have changed the answer: neither name is bound again or deleted, no entry of the table is assigned or deleted, no method of the table is called, no other call is made, and execution does not pass into a nested function, lambda or class body.

**A guard proves membership only.** The non-member path must avoid the read. Every dispatch still needs a catch-all returning non-halting `NoMatch` with `accepted` and `arrived` (honest-type §13.7). Only explicit policy may convert that value to a `Fault`. Passing HC-P020 alone proves neither the catch-all result nor its handling by callers (HC-R010). HC-P001 still applies to the guard.

A proof does not enter a loop, a `with` block, an exception handler or a `finally` clause from outside it, and no proof survives a loop, `try` or `with` statement. A read inside a comprehension is not proved. Anything the checker cannot establish is not proved, and the read is reported. A conditional expression, a boolean operator, an `assert` and a helper that is passed the test are not guards.

The violation is a subscript whose object is a name bound to a dict literal and whose key is a variable, where the read is not proved. A string or other constant key is a fixed row, not a dispatch on an unknown value, and is left alone, the decidable line HC-P019 draws from the other side.

A subscript of a named nonempty literal dispatch table with a variable key produces an HC-P020 error unless membership of that key in that table is proved on every reaching path. The diagnostic identifies the unguarded read.

**Severity.** HC-P020 emits an error. Each variable-key read in scope requires proof of membership.

**Language equivalents:**

| Language | Unguarded dispatch read to detect |
| --- | --- |
| Python | `TABLE[key]` over a dict literal, key a variable, not a guarded read |
| JavaScript | `TABLE[key]` over an object literal, no `in`/`hasOwnProperty` guard |
| Ruby | `TABLE.fetch(key)` with no block, over a hash literal, no `key?` guard |

#### HC-P008 — Gherkin step definition exceeds the line threshold

**Severity: Warning.** A step definition longer than the threshold signals hidden dependencies in the code under test. When the function under test is pure, the step definition calls it and checks the result, which takes one to three lines. A long step definition is almost always mock configuration, and mock configuration is the shape of a function with dependencies it does not declare.

A step body longer than the explicitly supplied `max_lines` limit produces an HC-P008 warning at the step, naming its length and the threshold.

The documented threshold is 10 lines, resolved at the boundary and passed in, never defaulted inside the rule. `[rules.HC-P008] max_lines` overrides it.

#### HC-P009 — Roled function without a gherkin

**Severity: Warning.** Every roled function carries at least one gherkin scenario stating its behaviour (honest-test-architecture.md §8.3); a function that branches carries more, one per branch or decision path, and an orchestrator one per routing path. One is the floor. The live enforcer is `feature-gate.sh`, which reads the function names from `src/` and the scenario subjects from the `.feature` files and fails a written function with no scenario; the function count, not the gherkin count, is the function-point measure (honest-gherkin §9.2). A roled function with no scenario is behaviour that is neither specified nor counted.

A roled function with no scenario whose subject names that function produces an HC-P009 warning at the function.

Chain-level gherkins are filed one `.feature` file per chain, named after the chain, so `create_user_pipeline` expects `features/create_user_pipeline.feature`. Function-level gherkins are filed alongside their function. honest-test reads the mapping from `coverage.json` (honest-test §9.5).

#### HC-P012 — Excessive test doubles in a test

**Severity: Warning.** More than the threshold number of doubles in one test function means the code under test has that many dependencies it did not declare. The fix is to extract the pure logic and assert against it directly, then test the wiring separately.

A test with more double usages than its explicitly supplied `max_mocks` limit produces an HC-P012 warning at the test, naming the count and threshold. The recognized evidence includes Mock, MagicMock, patch, jest.fn, sinon.stub, and double.

The documented threshold is 2. `[rules.HC-P012] max_mocks` overrides it.

### 4.4 Link Declaration

A link declares its vocabulary for static verification. The declaration does not restrict runtime access.

```python
@link(
    accepts  = format_vocab,
    emits    = format_vocab | result_vocab,
    boundary = False,
)
def format_value(manifest):
    ...
```

The `@link` decorator / `link()` wrapper:
1. Attaches vocabulary metadata for honest-check introspection
2. Does not modify the function's runtime behavior
3. Does not scope or filter the manifest passed to the function

`emits` uses `|` (vocabulary merge) to express "everything I received, plus what I added."

---

## 5. Language Guidance

The rules in section 4 are language-agnostic. This section maps each rule to its natural form in each target language. Implementors must support the canonical detection described in section 4; this section provides translation guidance to ensure no rule is accidentally missed due to syntactic differences.

### 5.1 HC-P001: Any Conditional Branch

| Language | Pattern to detect |
|---|---|
| Python | any `if` / `elif` statement, the conditional expression `a if c else b`, and a comprehension `if`-filter |
| JavaScript/TypeScript | any `if` / `else if` statement and the conditional `c ? a : b` |
| Ruby | any `if` / `elsif` / `unless` statement and the modifier forms (`x if c`) |
| Go | any `if` / `else if` statement |

Note: a `switch` / `case` statement over literal cases is a dict lookup written in keywords and is HC-P001 compliant; a single `if` in any language is a violation. The threshold is one: branching is expressed by computing a key and indexing a dispatch table, never by a conditional the AST cannot read as data. Loops (`for`, `while`) are not branches and are not caught. The one exemption is the script-entry guard: Python's `if __name__ == "__main__":`, and the equivalent entry-point guard in another language, is the module-versus-script boundary, not business branching, and passes.

### 5.2 HC-P002: Exception Caught in Non-Boundary Function

| Language | Catch construct to detect in non-boundary functions |
|---|---|
| Python | `try: ... except ...:` |
| JavaScript / TypeScript | `try { ... } catch (e) { ... }` |
| Ruby | `begin ... rescue ... end`, or inline `rescue` |
| Go | `recover()` inside a deferred function |

A `try`/`finally` (or equivalent) with no catch clause is cleanup, not catching, and is compliant — though a context manager is preferred (HC-P007 / principle *Context Managers Over Instance State*). Boundary functions (`@boundary`, `@link(boundary=True)`, route handlers) may catch.

**Marking a boundary in a language without decorators.** Python and TypeScript mark a boundary with `@boundary` / `@link(boundary=True)`. Vanilla JavaScript has no decorator syntax, so honest-check marks a boundary with a `// honest: boundary` comment on the function's line or the line immediately above it. Inside a function so marked, I/O (HC-P004) and a caught exception (HC-P002) are intentional and are not flagged. This is the same directive comment channel as `// honest: ignore`, so it needs no new syntax.

### 5.3 HC-P003: Class declaration

| Language | Allowed bases | Violations |
|---|---|---|
| Python | `TypedDict`, `Protocol`, `ABC`, `Exception`, `BaseException` | `class X(Y)` with Y not in allowed; `class X:` with no declared base |
| JavaScript/TypeScript | No `extends` except `Error` | `class X extends Y`; `class X {}` |
| Ruby | `StandardError`, `RuntimeError` | Any `class X`; any `class X < Y` with Y not in allowed |
| Go | Go has no class inheritance — HC-P003 does not apply | N/A |

**Bare class declarations** (no explicit base) are violations in every language that treats such a class as implicitly extending a root type (Python's `object`, Ruby's `Object`, JavaScript's `Object`). These root types are not framework-approved bases, and the implicit inheritance is still inheritance.

Go's interface system is structurally compliant with Honest Code principles. Embedding (`type X struct { Y }`) is flagged as HC-P007 (instance state) if the embedded type carries mutable state.

### 5.4 HC-P004/HC008: I/O Detection

| Language | I/O patterns to detect |
|---|---|
| Python | `open()`, `requests.*`, `urllib.*`, `subprocess.*`, `os.system()`, `print()` (in non-boundary functions) |
| JavaScript | `fetch()`, `fs.*`, `http.*`, `console.log()` (in non-boundary functions) |
| Ruby | `File.*`, `Net::HTTP`, `open()`, `puts` (in non-boundary functions) |
| Go | `os.*`, `net.*`, `fmt.Print*` (in non-boundary functions) |

### 5.5 HC-P005: Type Checking

| Language | Pattern to detect |
|---|---|
| Python | `isinstance(x, T)`, `type(x) == T`, `type(x) is T` |
| JavaScript/TypeScript | `typeof x === 'string'`, `x instanceof T` |
| Ruby | `x.is_a?(T)`, `x.kind_of?(T)`, `x.class == T` |
| Go | Type assertions `x.(T)` and type switches `switch x.(type)` outside boundary functions |

### 5.6 HC-P006: Cache Detection

| Language | Cache patterns |
|---|---|
| Python | `@lru_cache`, `@cache`, `@cached_property`, direct dict cache patterns |
| JavaScript | `Map` used as cache, `WeakMap` cache patterns, `memoize` imports |
| Ruby | `||=` memoization pattern (`@result ||= compute()`), `Rails.cache.*` |
| Go | `sync.Map`, package-level map variables used as cache |

The JavaScript implementation flags the constructs that are caches by nature — `new WeakMap()` (a WeakMap's only use is associating data with objects, i.e. memoization) and `memoize` / `memoizeOne` calls. A bare `new Map()` is **not** flagged: a Map is a general-purpose collection, and "used as cache" is not statically decidable without flow analysis, so flagging every Map would be a false positive. As with any warning, `// honest: ignore HC-P006` dismisses it once the path is profiled.

### 5.7 HC-P011: Lifecycle Hooks

| Language | Hooks to detect |
|---|---|
| JavaScript | `useEffect`, `useLayoutEffect`, `componentDidMount`, `addEventListener` |
| TypeScript | Same as JavaScript plus Angular `ngOnInit`, `ngOnDestroy` |
| Ruby | Rails `before_action`, `after_action`, `before_save` (in non-model contexts) |
| Python | FastAPI `@app.on_event("startup")` outside of legitimate startup registration |
| Go | No direct equivalent — flag `http.HandleFunc` calls inside business logic functions |

---

## 6. Output Format

### 6.1 Human-readable (CLI default)

```
honest-check src/

src/pipelines/user.py:42:5: error HC-P001
  if/elif/else chain dispatches on value — use dict lookup.
  See honest-code-principles.md §3.
  |
  42 | if role == "admin":
  43 |     return admin_view(manifest)
  44 | elif role == "editor":
  45 |     return editor_view(manifest)
  ...

src/vocab/format.py:18:1: warning HC004
  Type 'style_name' defined in vocabulary but never bound or composed.

src/chains/report.py:67:1: error HC002
  Link 'render_pdf' accepts types not provided by previous link 'format_numbers': {'locale'}

Found 2 errors, 1 warning.
```

### 6.2 JSON (CI and tooling)

```json
{
    "version": "0.1",
    "timestamp": "2026-03-15T...",
    "summary": {
        "errors": 2,
        "warnings": 1,
        "infos": 0
    },
    "diagnostics": [
        {
            "rule":     "HC-P001",
            "severity": "error",
            "file":     "src/pipelines/user.py",
            "line":     42,
            "col":      5,
            "message":  "if/elif/else chain dispatches on value — use dict lookup.",
            "context":  "if role == \"admin\":",
            "fixable":  false
        }
    ]
}
```

### 6.3 GitHub Annotations

```
::error file=src/pipelines/user.py,line=42,col=5,title=HC-P001::if/elif/else chain dispatches on value — use dict lookup.
::warning file=src/vocab/format.py,line=18,col=1,title=HC004::Type 'style_name' defined in vocabulary but never bound or composed.
```

### 6.4 JUnit XML

For CI systems that consume JUnit format:

```xml
<testsuites name="honest-check">
  <testsuite name="src/pipelines/user.py" failures="1">
    <testcase name="HC-P001:42" classname="src/pipelines/user.py">
      <failure message="if/elif/else chain dispatches on value">
        Line 42: if role == "admin":
      </failure>
    </testcase>
  </testsuite>
</testsuites>
```

---

## 7. Rule Suppression

A directive names a verb, one or more rules, and — for `ignore` and `disable` — a reason after a colon. Everything after the first colon is the reason; the rules before it are separated by commas or spaces. `enable` only closes a block, so it carries no reason.

```
# honest: VERB RULE[, RULE...][: reason]
```

### 7.1 Inline suppression

A single line:
```python
if role == "admin":  # honest: ignore HC-P001: dispatch retained pending table conversion
```

A block:
```python
# honest: disable HC-P001: dispatch retained pending table conversion
if role == "admin":
    return admin_view(manifest)
elif role == "editor":
    return editor_view(manifest)
# honest: enable HC-P001
```

### 7.2 File-level suppression

```python
# honest: disable HC-P001, HC-P003: this module is the CLI boundary
```

At the top of a file, applies to the entire file. This is the widest and therefore the most dangerous form: it also covers every violation the file acquires later.

### 7.3 Configuration suppression

In `honest-check.toml`:
```toml
[rules]
disable = ["HC-P006"]
```

In ordinary CLI execution, an explicit `--rule` selection overrides the configured disable for that rule. `--no-rule` excludes a rule even when it is explicitly selected. Configured disables do not limit `--report` counts.

### 7.4 Suppression policy

A suppression is a claim about the codebase — this violation is known, and here is why it stands. Three requirements keep that claim true. Together they make "passes honest-check" mean the same thing in every codebase that says it.

**Source-suppressed diagnostics stay visible.** A diagnostic suppressed by a source directive is downgraded to `info`, never dropped:

```
src/pipelines/user.py:42: info
  HC-P001 suppressed by directive.
```

**A suppression that suppresses nothing is an error (HC-SUP001).** A directive whose rule never fires is dead, and a dead directive is indistinguishable from a live one — it sits in the file silently covering whatever violation the file grows next. This is the bug category the rule eliminates: a disable written for one problem swallowing a different problem added later. An inline `ignore` is live only when the rule fired on its own line; a `disable` only when the rule fired inside the range that this directive opened. A redundant second `disable` of an already-open rule opens no range of its own, so it is dead. `enable` suppresses nothing by definition and is never reported.

**A suppression without a reason is an error (HC-SUP002).** The reason is what lets the next reader judge whether the suppression still holds. Without one, the directive records that someone silenced a rule and nothing about whether they were right.

**A soundness rule suppressed at the `Formal` adoption level is an error (HC-SUP003).** At adoption level `Formal`, any inline or file suppression directive (`ignore` / `disable`) targeting a soundness rule, or any non-empty module exemption list (`HC-REF005` / `HC-REF011`), is rejected as `HC-SUP003`.

**None of these rules can itself be suppressed.** `HC-SUP001`, `HC-SUP002`, and `HC-SUP003` are excluded from every suppression form. A directive naming one suppresses nothing, so it is reported as dead by HC-SUP001 — the attempt to hide the rule is what surfaces it.

---

## 8. Complete Rule Summary

| Rule | Severity | Firing time | Startup | Description |
|---|---|---|---|---|
| HC001 | Error | Static | ✓ | Link missing vocabulary |
| HC002 | Error | Static | ✓ | Chain type mismatch |
| HC003 | Error/Warning/Info | Construction | ✓ | Recognizer overlap |
| HC004 | Warning | Static | — | Dead vocabulary type |
| HC005 | Warning | Static | — | Unused binding |
| HC006 | Error | Construction | ✓ | Composed type references unknown base |
| HC007 | Error | Construction | ✓ | Empty chain |
| HC008 | Warning | Static | — | Impure link (framework tier) |
| HC009 | Warning | Static | — | Predicate may throw |
| HC010 | Warning | Static | — | Declared emission never produced |
| HC011 | Error | Construction | ✓ | Catch-all recognizer |
| HC-SM01 | Error | Construction | ✓ | State not in vocabulary |
| HC-SM02 | Error | Construction | ✓ | Event not in vocabulary |
| HC-SM03 | Warning | Static | — | Unreachable state |
| HC-SM04 | Warning | Static | — | Dead state |
| HC-SM05 | Error | Construction | ✓ | Initial state not in vocabulary |
| HC-P001 | Error | Static | — | if/elif/else dispatch chain |
| HC-P002 | Error | Static | — | Exception caught in non-boundary function |
| HC-P003 | Error | Static | — | Class declaration (inheritance or bare class) |
| HC-P004 | Error | Static | — | I/O inside non-boundary function |
| HC-P005 | Warning | Static | — | isinstance() or type() in business logic |
| HC-P006 | Warning | Static | — | Cache without profiling annotation |
| HC-P007 | Warning | Static | — | Instance state in a constructor |
| HC-P008 | Warning | Test | — | Gherkin step too long (honest-test) |
| HC-P009 | Warning | Test | — | Roled function without a gherkin (honest-test) |
| HC-P010 | Error | Static | — | Non-serializable return value |
| HC-P011 | Error | Static | — | Framework lifecycle hook |
| HC-P013 | Error | Static | — | Unbounded database routing key |
| HC-P014 | Error | Static | — | Recognizer reused across slots |
| HC-P016 | Error | Static | — | Nonlocal closure over mutable state |
| HC-P017 | Error | Static | — | Serializer not declared as chain link |
| HC-R001 | Error | Static | — | Orphan function (no role, not reachable) |
| HC-R002 | Error | Static | — | Output boundary invokes an orchestrator or an input boundary |
| HC-R003 | Error | Static | — | Declaration and code disagree about awaiting (async def without `awaited`, or `awaited` over a plain def) |
| HC-R004 | Error | Static | — | Declaration and code disagree about absence (code returns nothing with no declared absence arm, or the reverse) |
| HC-R005 | Error | Static | — | Declared function answers with a stream (a declared value whose body yields) |
| HC-R006 | Error | Static | — | A door transforms its input (a declared boundary whose body builds a record or renders a representation rather than only touching the world and handing off) |
| HC-OR001 | Error | Static | — | Orchestrator calls another orchestrator |
| HC-OR003 | Warning | Static | — | Suspected duplication between orchestrators |
| HC-A001 | Warning | Static | — | No AuthProvider registered |
| HC-A002 | Error | Static | — | Actor trusted from request input instead of the boundary |
| HC-P012 | Warning | Test | — | Excessive test doubles in test (honest-test) |
| HC-SUP001 | Error | Static | — | Suppression matched no diagnostic (dead directive) |
| HC-SUP002 | Error | Static | — | Suppression carries no reason |
| HC-SYN | Error | Static | ✓ | Source does not parse — gates every other rule |
| HC-P018 | Error | Static | — | Unbounded call target |
| HC-REF001 | Error | Static | — | Template action target does not resolve to a mounted route |
| HC-REF002 | Error | Static | — | Template include/extends target does not resolve to a template |
| HC-REF003 | Error | Static | — | Template class reference does not resolve to a defined rule |
| HC-REF004 | Error | Static | — | Behavioural attribute value is not a declared vocabulary member |
| HC-REF005 | Error | Static | — | Declaration and implementation do not resolve to each other |
| HC-REF006 | Error | Static | — | A seam enters `M.d` but module `M` declares no function `d` |
| HC-REF007 | Error | Static | — | A side-effect seam enters `M.d` but `d` is not a `boundary_in`, or a pure call targets a function that is not a published pure entry |
| HC-REF008 | Error | Static | — | A cross-module side effect names a module but no door |
| HC-REF009 | Question | Static | — | Two modules meet at a named resource and neither names the other |
| HC-REF010 | Question | Static | — | A world-less module that exactly one module calls |
| HC-REF012 | Error | Static | — | A module imports a workspace module in its manifest but declares no seam onto it |
| HC-ST001 | Error | Static | — | Write to persisted state outside an I/O-boundary function |
| HC-ST002 | Error | Static | — | Shadow copy of user state outside the manifest-declared DOM |
| HC-HF001 | Error | Static | — | `feature_state` references a flag not declared in FEATURES |
| HC-HF002 | Warning | Static | — | Handler table missing an entry for a declared flag state |
| HC-P021 | Error | Static | — | Parameter or alias mutation in pure role (`Formal`) |
| HC-R007 | Error | Static | — | Exact call-graph bijection and four-column directionality (`Formal`) |
| HC-R008 | Error | Static | — | Boundary effect-kind containment (`Formal`) |
| HC-R009 | Error | Static | — | Fault, `raises`, and `emits` fidelity (`Formal`) |
| HC-R010 | Error | Static | — | Structural type and handle-opacity conformance (`Formal`) |
| HC-SUP003 | Error | Static | — | Soundness rule suppressed at `Formal` adoption level |

**Withdrawn:** *HC-SM06 ("transition writes to undeclared state field")* has been removed. It assumed a state-machine model where a state is a record of fields and transitions are field-writing functions. The canonical model (`honest-state-architecture.md`) defines a state as an atomic name and `transition()` as a pure `(state, event) → next_state` lookup that writes nothing — the caller persists the next state. There are no transition-written fields to police, so the rule described a model the framework does not have. honest-state §4 correctly lists only HC-SM01/02/03/04/05.

---

## 9. Conformance

### 9.1 Conformance Levels

| Level | Requirement |
|---|---|
| **Core** | All construction-time rules (HC003, HC006, HC007, HC011, HC-SM01, HC-SM02, HC-SM05) pass the conformance suite |
| **Full** | All static analysis rules pass the conformance suite |
| **Complete** | Full + LSP support + framework startup integration |

### 9.2 Conformance Suite

The conformance suite is `python/honest-check/conformance/suite.json`, beside the module and run by its gate. Each test case provides source code (as a string) and the expected diagnostics.

```json
{
    "id": "HC-P001-001",
    "description": "Three-branch if/elif/else dispatch chain is an error",
    "category": "HC-P001",
    "input": {
        "language": "python",
        "source": "def handle(role):\n    if role == 'admin':\n        return 1\n    elif role == 'editor':\n        return 2\n    elif role == 'viewer':\n        return 3"
    },
    "expected": {
        "diagnostics": [
            {
                "rule": "HC-P001",
                "severity": "error",
                "line": 2
            }
        ]
    }
}
```

### 9.3 Implementation Declaration (of the checker)

Implementations declare their conformance level in their README and package metadata:

```toml
# pyproject.toml
[tool.honest-check]
conformance = "Full"
conformance-suite-version = "1.0"
```

Sections 9.1 to 9.3 grade the checker: which rules an implementation of honest-check is able to enforce. Section 9.4 grades the codebase being checked: which rules it currently holds.

### 9.4 Adoption Levels (of the codebase being checked)

There are two ways to adopt a strict checker: turn every rule on at once, or never turn it on at all. Adopters need a third, and the usual answer is a per-rule dial. A dial is the wrong instrument. A codebase that has left an arbitrary subset of rules off forever cannot say what it holds, and neither can anyone reading it: "passes honest-check" stops being a claim and becomes a configuration detail. The bug category that eliminates is a false guarantee — a project that reports clean while the rule protecting the reader's actual concern was never switched on.

An adoption level is a named, closed set of rules. A codebase declares one; the level says exactly which rules it holds. Then "clean at level Boundary" means the same thing everywhere, moving up a level is a real event, and the on-ramp is still gradual.

**The levels.** Each is cumulative: a level enforces its own rules and every rule of the levels below it.

| Level | What the codebase holds | Rules added at this level |
|---|---|---|
| **Structural** | The shape of the code: no classes, no dispatch chains, no hidden state in closures or constructors, no lifecycle hooks, no implicit defaults, no unclosed lookups | HC-P001, HC-P003, HC-P007, HC-P011, HC-P016, HC-P015, HC-P019, HC-P020 |
| **Boundary** | I/O, faults, persistence, and identity cross only at declared boundaries; the interior is pure | HC-P002, HC-P004, HC-P005, HC-P006, HC-P010, HC-P013, HC-ST001, HC-A001, HC-A002 |
| **Typed** | The vocabulary, chain, and state-machine type system holds | HC001–HC011, HC-SM01–HC-SM05, HC-P014, HC-P017, HC-P018 |
| **Declared** | Everything is declared rather than inferred: roles, orchestration, static references, and user state | HC-R001, HC-R002, HC-R003, HC-R004, HC-R005, HC-R006, HC-OR001, HC-OR003, HC-REF001–HC-REF012, HC-ST002, HC-HF001, HC-HF002 |
| **Formal** | Every `.hd` proposition is statically proved over source with fail-closed semantics and zero soundness suppressions (`honest-formal-method.md`) | HC-P004 (closed-world Pure Kernel), HC-P021, HC-R007, HC-R008, HC-R009, HC-R010, HC-SUP003 + fail-closed HC-P018 / HC-R004 / HC-REF005 / HC-REF006–008 + validator `untyped_any` |

**Fail-closed switches active at `Formal`:** (1) `HC-P018` elevates `UNDETERMINED` from `info` to `Error`; (2) `HC-R004` elevates `INDETERMINATE` from skip to `Error` (resolved via `HC-R010`); (3) `HC-REF005` requires every declared function to exist in source with zero module exemptions; (4) `HC-REF006`–`008` treat any unloaded workspace seam module as `Error`; and (5) `HC-REF011` forbids module exemptions. The six `Formal`-tier rule IDs (`HC-P021`, `HC-R007`–`HC-R010`, `HC-SUP003`) are catalogued in `specs/rules.json` with `emitted_by_honest_check: false` until implemented in `honest-check`.

**Three rules hold at every level: HC-SYN, HC-SUP001, and HC-SUP002.** A codebase that does not parse has no level, and the suppression guarantee of section 7.4 cannot be level-dependent — if it were, a low level would silently buy the right to hide things, which is the dial problem again.

**Declaring a level.** In `honest-check.toml`:

```toml
[check]
adoption = "Boundary"
```

**An absent declaration currently defaults to `Declared`** until all reference framework modules self-certify at `Formal`. Silence never buys leniency below `Declared`; a project opting into the formal proof tier declares `adoption = "Formal"`.

**Rules above the declared level still run, and still report, downgraded to `info`.** They never fail the run and they are never dropped — the same treatment a suppressed diagnostic gets, for the same reason. A level is a statement about what a codebase holds today, not permission to stop looking.

**The table defines 62 tier memberships, including the three rules shared by every level.** An ordinary run counts 60 active tier IDs. HC-R006 runs only on explicit declaration crossing with `--declaration <file> --rule HC-R006`. At Declared adoption, the opt-in finding is an error and the report counts it in addition to the ordinary 60 rules. Default checking waits for corpus migration. The current detector flags explicit aggregate construction, interpolation, binary operations, and direct calls to declared pure functions. Passing an existing value to a codec and reading a live handle remain permitted. Constructing SQL text or domain records belongs in pure preparation. HC-REF009 and HC-REF010 emit informational questions through the seam gate. HC-REF011 is enforced by the separate membership gate. HC-P008, HC-P009, and HC-P012 are test-time rules owned by honest-test and do not count toward Checker adoption.

**Every run states its level.** Human output opens with it, and the JSON `summary` carries `adoption` and `enforced_rules`. A passing run therefore always says what it proved:

```
honest-check: adoption level Boundary — 20 of 58 rules enforced.
```

**Ordering.** Suppression is resolved first (section 7.4), then the level is applied. A suppressed diagnostic keeps its directive alive whether or not its rule is enforced at the current level, so raising or lowering a level never makes a live directive look dead.

---

## 10. Declaration Provenance (Staleness)

### 10.1 The question this answers, and the one it does not

Sections 2 through 9 answer one question: does this code, read now, obey this declaration, read now? That question has no memory. A `.hd` edited five minutes ago and code written against the version from yesterday both look the same to `check_source` and to the crossing rules — each reads its two inputs fresh and says whether they agree. HC-REF005 says so explicitly in its own right: a declared name the code has not caught up to yet is "the allowed lag," and the gate stays quiet on it on purpose, because the build order is declaration first, code after, and a `.hd` running ahead of its code is correct, not a fault.

That design is right for its question. It is the wrong instrument for a different one: was this artifact actually generated from the declaration as it now stands, or does it only look compatible with the declaration's current shape by coincidence, having in truth been generated from an earlier version that has since changed underneath it? A `.hd` revised to add a fault arm, change a return type, or rename a function can still parse, still validate clean on its own, and still cross cleanly against a feature file, a test, or an implementation that were written before the revision and never regenerated — provided nothing in the old artifact happens to touch the part that changed. Section 2 through 9's rules compare shapes; they were never built to compare history, and widening them to do so would blur the one-directional lag HC-REF005 depends on. This section specifies a second, independent gate for that second question. It does not replace the crossing rules. It runs beside them.

### 10.2 What is stamped, and where

Every artifact generated downstream of a `.hd` — a feature file, a test file, an implementation file — carries a provenance stamp recording the hash (10.3) of the exact `.hd` state it was generated from. The stamp is a single line, in that file's own comment syntax, placed as the first line of the file:

```
# hd-provenance: <module-path>@<hash>
```

`<module-path>` is the `.hd` file's path, exactly as named in the `--declaration` argument the generating agent read it from. `<hash>` is the hex-encoded hash from 10.3. Gherkin's `#` and Python's `#` both admit this line unchanged; a language whose comment syntax differs uses that language's own leading comment marker, same field order, same key.

The stamp names one `.hd`, not a chain of predecessors. A test file's stamp names the `.hd`, not the feature file it was written from, and an implementation's stamp names the `.hd`, not the test. Every artifact is checked against the one root declaration directly — never against its immediate predecessor — so staleness in a feature file can never mask staleness in the test or the implementation beneath it, and a gap in one link of the authoring chain never widens into a blind spot for the links after it.

A file carries exactly one stamp. A file regenerated in place replaces its stamp; it does not accumulate a second line.

### 10.3 The hash: canonical IR, not raw bytes

The hash is taken over the parsed declaration, not the `.hd` file's text. `read_declaration` (9.5, `readers.py`) already parses a `.hd` to the IR honest-design owns; this gate canonicalizes that same IR and hashes the canonical form:

1. Parse the `.hd` with `read_hd`, exactly as `read_declaration` does, and take `parsed["ok"]["modules"][0]` — the same Declaration this gate's own callers already read.
2. Render that Declaration as JSON with sorted object keys at every level, no insignificant whitespace, UTF-8 encoding, and no trailing newline. This is `json.dumps(declaration, sort_keys=True, separators=(",", ":"))` under Python's own json module, or the equivalent canonical form in another implementation — the requirement is the output, not the call, so an implementation in another language reproduces the same sorted-key, whitespace-free, UTF-8 rendering rather than this exact function.
3. Hash the resulting bytes with SHA-256 and hex-encode the digest. SHA-256 is the existing choice elsewhere in the framework (the ledger's hash-chain); this gate uses the same primitive rather than introducing a second one.

Hashing the parsed IR rather than the file's raw bytes is the one property this whole gate depends on: a comment reflowed, a note's wording tightened, or whitespace changed inside the `.hd` produces an unchanged IR and an unchanged hash, so a cosmetic edit never trips staleness. A change that alters what the IR actually says — a new fault arm, a changed return type, a renamed function, a note whose content changes a declared field — changes the IR and the hash with it. The canonicalization step exists only to make that distinction, and nothing else is asked of it.

### 10.4 Verdicts

Given a `.hd` and an artifact that carries a stamp naming it, the gate reads the stamp, computes the `.hd`'s current hash per 10.3, and returns exactly one of three verdicts:

- **`fresh`** — the artifact's stamped hash equals the `.hd`'s current hash. The artifact was generated from the declaration as it now stands.
- **`stale`** — the artifact carries a stamp naming this `.hd`, but the stamped hash does not equal the `.hd`'s current hash. The `.hd` has changed since this artifact was generated from it.
- **`unstamped`** — the artifact carries no provenance line at all, or its first line does not parse as one.

**`stale` and `unstamped` both fail the gate.** An artifact that has never been stamped gives no evidence it was ever generated from any version of this `.hd` — treating it as presumptively fresh would readmit exactly the hole this gate exists to close, by the easiest possible route: never stamp anything, and the check can never catch staleness because it can never establish a baseline. Fail-closed is not a conservative default chosen for safety; it is the only verdict consistent with what `unstamped` actually means, which is "unknown," not "assumed current."

A `.hd` with no downstream artifact yet is not checked — the gate runs on an existing artifact's claim, and a file that does not exist makes no claim. This is a different case from `unstamped`: a feature file not yet written is simply absent from the run; a feature file that exists but was never stamped is present and fails.

### 10.5 Who stamps, and when

`feature-author`, `test-author`, and `honest-coder` each write the provenance line into their own output, and only into their own output — a generating agent stamps what it generates, never what another agent generates.

Each stamps at the same point in its run: immediately before the file is written to disk for the last time in that run, reading the `.hd`'s hash fresh at that moment rather than reusing a hash read earlier in a long-running session. A session that reads the `.hd`, works for several minutes, and only then writes its output must re-hash at write time — the `.hd` the agent opened at the start of its run is not guaranteed to be the `.hd` that exists when the file is actually written, and the stamp's entire purpose is to record the latter, not the former.

A stage that revises only some scenarios or some functions — the common case, since a `.hd` revision usually touches a handful of functions, not the whole module — restamps only the files it actually rewrites. A test file untouched by this round keeps its existing stamp, which still correctly names the `.hd` state it was actually generated from; restamping it without regenerating its content would be a false claim in the other direction, asserting freshness a file that was never re-examined hasn't earned.

### 10.6 Invocation

This is a separate command from `check_source` and the crossing rules, not a new numbered `HC-R` rule: it reads Gherkin feature files and test files, which `check_source`'s AST analysis does not parse, and it compares an artifact against history rather than a code body against a declaration in the present tense — a different shape of question from everything in sections 4 and 9.

```
honest-check provenance --declaration <path/to/module.hd> <artifact-path> [<artifact-path> ...]
```

Exit code 0 only if every named artifact verdicts `fresh`. Exit code 2 if any artifact verdicts `stale` or `unstamped`, with the output naming each failing artifact and its verdict. `--format json` follows the same envelope as `--format json` elsewhere in this document (section 6.2), with a `provenance` array replacing `diagnostics`, one entry per artifact, each carrying `path`, `verdict`, and — for `stale` — both the stamped hash and the `.hd`'s current hash, so a caller can show what changed without re-deriving it.

### 10.7 Why this does not weaken section 1's guarantee

The framework's governing claim is that the map cannot drift from the code because there is no second copy for it to drift from. A provenance stamp is a second copy — of a hash, not of the declaration's content — and admitting it is a real exception to that claim, not a cosmetic one. It is accepted on three grounds, each necessary and none sufficient alone: the stamp is narrow, carrying nothing but a hash, so it cannot itself become a second source of truth about what the declaration says; it is self-validating, since its only use is to be compared against the thing it claims to describe and found wanting, never trusted on its own; and it answers a question sections 2 through 10.6 genuinely cannot answer by design, since every existing rule reads both its inputs in the present tense and HC-REF005 depends on that being true. A mechanism that exists solely to catch its own drift, and that asserts nothing when it is absent beyond "unknown, treat as failing," is the narrowest form a second copy can take.
