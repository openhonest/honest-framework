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
| HC-P020 | Cannot enumerate the miss — a dispatch table read without a guard lets an unknown key stop the program with a bare KeyError, so no generated case covers the unknown-key path |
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

Startup integration runs only construction-time and static analysis rules. It does not run rules that require full AST analysis of the entire codebase, as those are too slow for startup. The subset that runs at startup is declared in each rule's metadata as `startup: true/false`.

**Startup-eligible rules:** HC-SYN, HC001, HC002, HC003, HC006, HC007, HC011, HC-SM01, HC-SM02, HC-SM05. HC-SYN runs first, because a file that does not parse has no architecture to check, so a parse failure blocks startup ahead of every other rule.

---

## 3. Discovery and AST Analysis

### 3.1 Configuration

honest-check reads `honest-check.toml` from the nearest ancestor directory, or from the path specified by `--config`.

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

```
FUNCTION discover_files(paths, exclude):
    files ← []

    FOR EACH path IN paths:
        IF path is a file:
            IF NOT matches_any(path, exclude):
                APPEND path TO files
        IF path is a directory:
            FOR EACH file IN recursive_walk(path):
                IF honest_parse recognizes file.extension:
                    IF NOT matches_any(file, exclude):
                        APPEND file TO files

    RETURN files
```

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

```
FUNCTION resolve_aliases(ast):
    aliases ← {}

    FOR EACH import_statement IN ast:
        // Python: from honest_type import vocabulary as v
        IF import_statement is "from honest_type import X as Y":
            aliases[Y] ← X

        // Python: import honest_type as ht
        IF import_statement is "import honest_type as Z":
            aliases[Z + ".*"] ← "honest_type.*"

        // JavaScript: import { vocabulary as v } from 'honest-type'
        IF import_statement is "import { X as Y } from 'honest-type'":
            aliases[Y] ← X

        // JavaScript: import * as ht from 'honest-type'
        IF import_statement is "import * as Z from 'honest-type'":
            aliases[Z + ".*"] ← "honest_type.*"

    RETURN aliases

FUNCTION is_honest_call(node, name, aliases):
    IF node.func.name = name:
        RETURN true
    IF node.func.name IN aliases AND aliases[node.func.name] = name:
        RETURN true
    RETURN false
```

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

`check_paths` is the orchestrator at startup, and `run_check` is the orchestrator for command-line checks. An orchestrator does no reading and no parsing itself. It calls the thin reader `read_source` to get the file's bytes, and it calls the thin reader `load_config` to get the project's rule configuration, and each reader hands its result back to the orchestrator. `read_source` returns the raw bytes, not decoded text, because honest-parse parses bytes and reports byte offsets, and a node's span is read by slicing those bytes; a decoded string would misalign the moment the file held a non-ASCII character. The orchestrator obtains the parsed root through the declared honest-parse boundary and hands it, together with the original bytes, to the pure context builder.

The public source-taking entry prepares the input for a pure context assembler. The assembler takes the parsed root, the same raw source bytes, the path, and the configuration. It resolves the import aliases by calling `resolve_aliases` on the parsed tree and the source bytes, and walks the syntax-tree nodes. A source-only context has an empty role map. When the caller supplies an admitted declaration, declaration-aware checks use the function roles from that declaration. It calls `resolve_aliases` and not `import_aliases`, because `import_aliases` reads the alias map off a finished context, and the context does not exist yet while the assembler is building it. `resolve_aliases` is the one alias resolver of §3.3 and §3.5, so the assembler reuses it rather than deriving the map a second way. It returns one record that holds the parsed root, the node list, the import-alias map, the declared role map, the source bytes, the path, and the configuration. That record is the check context. Only the assembler builds it, and it runs no rule and does no input or output.

The orchestrator takes the returned context and passes it to `check_source`, the pure function that runs the rules. `check_source` does not build the context. It passes the context to the rule groups, and then it applies suppression and returns the diagnostics. The rule groups pass the context down to the shared helpers they call, so `check_source` reaches the small helpers through the rule groups rather than calling them itself.

The startup, command-line, and whole-program checks use the same grammar and parser recovery behavior. Put parser calls at declared boundaries and supply parsed inputs to pure crossing checks. Preserve the behavior of existing public source-taking entry points, including direct calls on paths with no recognized extension. Keep each reported path and byte span associated with the source that produced it. Declare pure calls against the module that publishes the called function.

Direct source-taking calls preserve the existing Python grammar fallback when the file path does not identify a recognized language. Discovery still excludes unsupported paths. Keep a recovered syntax tree available to the consuming check. A per-file check reports the existing syntax diagnostic before other rule findings, and a crossing check uses the information it can reliably recover. For export checking, retain an unambiguous explicit export list recovered from an initializer with an unrelated syntax error. If damage or competing evidence makes the export list uncertain, treat it as unavailable.

A parser failure that yields no tree stops checking the affected input and carries the parser's original fault to the caller. It does not become a syntax finding or a clean result. Startup applies its configured failure disposition to that failure, and the command-line check reports it and exits unsuccessfully. In declaration mode, an unreadable or invalid declaration keeps precedence because declaration admission precedes source analysis. The parser result advances analysis when it contains a tree and ends analysis with the original fault when it contains no tree. When supported public inputs cannot produce a no-tree parser fault, use a fault produced by the parser to exercise the same result-handling and disposition logic that the running checker uses. Verify public reporting and exit behavior with reachable inputs. Public input contracts remain the same. A direct startup findings query takes the source paths and severity threshold. It returns the full findings and blocking subset on completion and carries the original parser fault if no tree is available. The startup entry alone applies the failure disposition supplied by its caller.

When a package has several architecture declarations, a source definition may use a role from a sibling declaration only through an explicit binding to the exact definition and owning card. Validate the binding before using the role. A missing, stale, or conflicting binding grants no role from a sibling declaration. A binding never grants a role to another definition with the same name. Single-declaration packages retain their existing discovery behavior.

Every function that reads the context receives it from the caller above it. No function builds its own context, and no helper does input or output to fetch missing data. So the context has one builder and a clear line of callers. The assembler returns it to the orchestrator, the orchestrator passes it to `check_source`, `check_source` passes it to the rule groups, and the rule groups pass it to the helpers.

Three submodules hold the shared helpers. `nodes` holds the small utilities for the syntax tree, `analysis` holds the heavier analyzers, and `bindings` holds the helpers that read vocabulary and binding data their callers supply. The design declares every helper as a pure function, and every helper takes the context.

The rule groups keep their existing work. `check_construction` runs the construction-time rules and picks the ones that apply by constructor, `check_per_file` runs the per-file HC-P, HC, and HC-HF rules, and `apply_suppression` applies suppression to the diagnostics. The rules stay nested as data inside their rule group, and they do not become separate module-level definitions.

This arrangement spreads the checking engine across modules instead of packing it into one oversized file, which slop-audit L1.17 forbids. It also keeps the roles apart. The thin input and output functions talk only to an orchestrator, the orchestrator routes and delegates, and the context assembler, `check_source`, the rule groups, and the shared helpers do every piece of processing as pure functions.

### 3.5 Recognizing the framework's constructs

honest-check recognizes the framework's constructs — chains, state machines, template class references, watchlisted calls — inside the rule that checks each one. The declaration graph the context assembler prepares (§3.4) is honest-check's record of the chains and state machines a file declares, resolved against the import-alias map `resolve_aliases` builds (§3.3), and the rules read it. `resolve_aliases` is honest-check's own internal function: the assembler calls it from inside the core to seed each `CheckContext`'s alias map, and nothing outside honest-check imports it.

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

```
FUNCTION check_HC003(vocabulary):
    type_names ← vocabulary.base_types.keys()

    FOR EACH pair (A, B) IN combinations(type_names, 2):
        recog_A ← vocabulary.base_types[A]
        recog_B ← vocabulary.base_types[B]

        IF both are Sets:
            overlap ← recog_A ∩ recog_B
            IF overlap not empty:
                EMIT error(HC003,
                    f"Types '{A}' and '{B}' share values: {overlap}")

        IF one is Set, one is Predicate:
            // honest-check never executes application code, so it cannot evaluate the
            // predicate over the Set's members. It emits an info pointing to honest-test
            // (section 1.1); honest-test runs the predicate over each Set value at test time
            // and emits a warning for any value matched by both.
            EMIT info(HC003,
                "Set and predicate type may overlap on a Set value — verified by honest-test")

        IF both are Predicates:
            EMIT info(HC003,
                "Predicate × predicate overlap cannot be checked statically — verified by honest-test")
```

Both predicate-involved overlaps are statically undecidable (the predicate is opaque source), so the static rule emits an `info` directing the developer to the runtime check, exactly as section 1.1 prescribes. The `Error/Warning` severity in the rule table refers to the decidable Set × Set case (error) and the runtime Set × predicate case honest-test performs (warning); the static rule itself emits error (Set × Set) or info (any predicate involved).

#### HC006 — Composed type references unknown base type

```
FUNCTION check_HC006(vocabulary):
    FOR EACH comp IN vocabulary.composed_types:
        FOR EACH req_type IN comp.requires.keys():
            IF req_type NOT IN vocabulary.base_types:
                EMIT error(HC006, comp.name,
                    f"Composed type requires unknown base type '{req_type}'")

        capture_type ← unwrap_maybe(comp.captures)
        IF capture_type NOT IN vocabulary.base_types:
            EMIT error(HC006, comp.name,
                f"Composed type captures unknown base type '{capture_type}'")
```

#### HC007 — Empty chain

```
FUNCTION check_HC007(chain):
    IF len(chain.links) = 0:
        EMIT error(HC007, chain.name, "Chain has no links")
```

#### HC011 — Catch-all recognizer

A recognizer that accepts all (or nearly all) inputs is not a type. Because a predicate is opaque source, deciding this requires *running* the recognizer, so it is a runtime check, not a static one: the `vocabulary()` constructor performs it at construction time — rejecting a catch-all before the vocabulary exists — and honest-test repeats it over the generated suite. The sampling both perform is:

```
FUNCTION check_HC011(recognizer, type_name):
    IF recognizer is a Set:
        // Sets are always bounded — not a catch-all
        RETURN

    // For predicates: sample 1000 strings from a fixed deterministic corpus
    sample ← catch_all_corpus(1000)
    accepted ← COUNT s IN sample WHERE recognizer(s) = true

    IF accepted / 1000 > 0.95:
        REJECT(HC011, type_name,
            "Recognizer accepts nearly all inputs — not a discriminating type")
```

**Note:** running the predicate is exactly what honest-check does not do — it is a pure static analyzer that never executes application code. So honest-check does not sample the predicate itself; on each predicate recognizer it emits an `info` (CLI and LSP) directing the developer to the runtime checks that decide it, the same static-emits-info / runtime-decides split HC003 uses for predicate overlaps. The catch-all cannot ship regardless: the `vocabulary()` constructor rejects it at construction, and honest-test rejects it under the generated suite.

**The corpus is normative.** `catch_all_corpus` is a fixed, diverse list of 1000 strings, not randomly generated. It is fixed because the `vocabulary()` constructor is a pure function and the framework forbids nondeterminism: a recognizer sitting near the 95% threshold must pass or fail identically on every run, in every invocation mode. It must be diverse in both length and character class — digits, lower-case letters, upper-case letters, punctuation, whitespace, and non-ASCII — so that a genuinely discriminating recognizer accepts only a small fraction of it. A corpus drawn from one character class would pass a recognizer that accepts everything outside that class. A predicate that raises on a corpus string counts as *not* accepting that string, which is the same tolerance classification the runtime applies (honest-type-architecture.md §11.6).

#### HC-SM01, HC-SM02, HC-SM05 — State machine vocabulary violations

```
FUNCTION check_state_machine_vocab(machine):
    FOR EACH (state, event) IN machine.transitions.keys():
        IF state NOT IN machine.states:
            EMIT error(HC-SM01, machine.name,
                f"State '{state}' in transition table not in states vocabulary")
        IF event NOT IN machine.events:
            EMIT error(HC-SM02, machine.name,
                f"Event '{event}' in transition table not in events vocabulary")

    IF machine.initial NOT IN machine.states:
        EMIT error(HC-SM05, machine.name,
            f"Initial state '{machine.initial}' not in states vocabulary")
```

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

```
FUNCTION check_HC001(chain):
    FOR EACH link IN chain.links:
        IF link has no honest_type metadata:
            EMIT error(HC001, link.name,
                "Function in chain has no vocabulary declared. "
                "Wrap with @link(accepts=..., emits=...) or link() constructor.")
```

#### HC002 — Chain type mismatch

```
FUNCTION check_HC002(chain):
    FOR i FROM 1 TO len(chain.links) - 1:
        emits   ← chain.links[i-1].emits.type_names
        accepts ← chain.links[i].accepts.type_names
        missing ← accepts - emits

        IF missing is not empty:
            EMIT error(HC002, chain.links[i].name,
                f"Accepts types not provided by previous link: {missing}")
```

The first link has no predecessor, but its input is not unknown: it receives the manifest `classify()` produces at intake from the request the templates send — the closed, statically-inspectable input boundary (see honest-framework-spec.md, "The input boundary is closed"). So the first link's `accepts` is checked against that **derived** boundary vocabulary, not a separately declared one. The derivation follows the route map (honest-page-architecture.md §9): for a chain, take its `(method, path)` entries; find the templates whose `hx-post`/`hx-get` target those paths; the union of the fields those templates send — the application-state manifest keys (honest-page §5), the form field `name`s, and the `hx-vals` keys, plus the route's path and query parameters — is the boundary vocabulary. A field name that is not statically resolvable (a fully dynamic template expression) makes the boundary unknowable and is itself a violation. A first link declared `boundary=True` is the intake boundary itself and is exempt (it receives the raw request, by design); a first link that declares no vocabulary at all is HC001's concern, exactly as for any other link.

#### HC-REF001 — Template action target resolves to a mounted route

HC002 runs the boundary *route → template* (does a template supply this route's fields?). HC-REF001 runs the dual, *template → route*: every `hx-get`/`hx-post`/`hx-*` action a template emits must target a mounted route. This is the "Every reference resolves, or the gate stops" principle (honest-framework-spec.md, Verification Model) applied to the rendered surface — a template action pointing at a route nothing mounts is a **dead reference**: it renders, passes every shape test, and does nothing.

```
FUNCTION check_HC_REF001(routes, scanned_templates):
    route_patterns ← { (r.method, normalize_path(r.path)) FOR r IN routes }
    FOR EACH site IN scanned_templates.sites:
        IF (site.method, normalize_path(site.path)) NOT IN route_patterns:
            EMIT error(HC-REF001, site.location,
                "Template action targets {site.method} {site.path}, which no route mounts. "
                "Point it at a mounted route, or add the route.")
```

The route map is the **union across the project** — a template may target a route mounted in another file — the same closed route set HC002 derives its boundary vocabulary from. Path parameters match through `normalize_path`, so an interpolated target (`/items/{{item.id}}`) resolves against its route pattern (`/items/{id}`). Reference kinds beyond the action target extend the same `HC-REF` family as their grammars land in `parse`: a `{% include %}` to a template; a `class` — whether written in a template or emitted at runtime by an `h*-` module, both statically knowable from source — to a stylesheet rule within its component's BEM namespace (honest-components); a behavioural attribute value (`hf-format="currency"`, `hf-phone-format="us"`) to a member of the closed vocabulary its client runtime *declares* — honest-format emits its recognized `hf-*` values (format names, input-type names, enumerated option values) as a data manifest, and the check resolves each authored value against that declared set, never against the runtime's internal dispatch labels (declared, never inferred). An `hf-format="curency"` typo names no formatter, so the span renders raw and silently formats nothing — the same dead reference as an unmounted route, caught before render.

#### HC-REF002 — Template include/extends target resolves to a template

A template composes others with `{% include "path" %}` and `{% extends "path" %}` (honest-components mounts `atoms/` and `molecules/` on the template search path; honest-page defines the base-template `extends` contract). HC-REF002 resolves each **literal** target against that search path — the "Every reference resolves, or the gate stops" principle applied to composition. A target naming a template no search root holds is a **dead reference**: the page renders until that branch is reached, then fails.

```
FUNCTION check_HC_REF002(template_roots, scanned_templates):
    resolvable ← { relative_path(file, root)
                   FOR root IN template_roots
                   FOR file IN html_files_under(root) }
    FOR EACH ref IN scanned_templates.includes:
        IF ref.target IS a string literal AND ref.target NOT IN resolvable:
            EMIT error(HC-REF002, ref.location,
                "Template {ref.tag} targets '{ref.target}', which no template provides. "
                "Add the template, or fix the path.")
```

The **search path is the union of the roots the application registers with its template engine** — the configured templates directory and, by the honest-components convention, its sibling `atoms/` and `molecules/` directories when they exist. A target resolves if it matches a template file relative to any root, exactly as the loader searches: `{% include "button/button.html" %}` resolves under `atoms/`, `{% include "molecules/card/card.html" %}` under the templates root. A **dynamic** target — a variable or expression with no string literal (`{% include some_var %}`) — is not skipped: honest-check traces it to the closed source that sets the variable (the render call that supplied it, and the closed vocabulary that variable ranges over) and resolves every template the vocabulary admits against the roots; a source that is not closed fails there, at the boundary that admitted an unbounded value (§1.1). honest-parse's Jinja grammar (which the HTML grammar cannot supply, reading `{% %}` as opaque text) surfaces a literal target as a `string` child of the include/extends statement and a dynamic one as none.

#### HC-REF003 — Template class reference resolves to a defined rule

A component's markup references CSS classes; a class no stylesheet defines styles nothing — the element renders unstyled (honest-components: every class a component uses is defined in that component's stylesheet). HC-REF003 resolves each **static** class a template emits against the classes the discovered component stylesheets define — the "Every reference resolves, or the gate stops" principle applied to styling. A class no stylesheet defines is a **dead reference**.

```
FUNCTION check_HC_REF003(defined_classes, scanned_templates):
    FOR EACH ref IN scanned_templates.class_refs:
        IF ref.class NOT IN defined_classes:
            EMIT error(HC-REF003, ref.location,
                "Class '{ref.class}' is defined by no stylesheet. Add the rule, or fix the class.")
```

`defined_classes` is the union of the class selectors every discovered component stylesheet defines, read through honest-parse's CSS grammar (a `class_name` under a `class_selector`, so a pseudo-class like `:hover` is not mistaken for a class); a class defined for any component resolves, because the BEM namespace *ownership* is enforced separately, at mount time (honest-components §6.2). A class **value** that carries interpolation (`class="card {{ variant }}"`) is traced to its closed source: the interpolated part is followed to where its value is set and to the closed vocabulary it ranges over, and every class name that vocabulary admits is resolved against the defined classes; a source that is not closed fails there (§1.1). Classes a client `h*-` module adds at runtime are equally statically knowable from the module source: honest-check reads the `.js` modules under the search roots and resolves the string-literal arguments to a `classList` method (`add`/`remove`/`toggle`/`replace`/`contains`) and the tokens of a `className` assignment against the same defined-class set — a class a module *can* add that no stylesheet defines is a dead reference too, caught before the module ever runs. A non-literal argument (a variable or expression) is traced the same way, to the closed source of its value (§1.1). (Which `.js` honest-check reads is the search roots for now; a broader client-JS location is a configuration extension.)

#### HC-REF004 — Behavioural attribute value resolves to a declared vocabulary member

An `hf-*` attribute names a behaviour by value: `hf-format="currency"` selects a formatter, `hf-phone-format="us"` a phone style. A value the client runtime does not recognize selects nothing — the element renders raw and silently formats nothing, the styling-family analogue of a class no stylesheet defines. HC-REF004 resolves each authored `hf-*` value whose attribute names an **enumerated** vocabulary against honest-format's declared manifest — the same "Every reference resolves" principle applied to behavioural attributes. A value naming no member is a **dead reference**.

```
FUNCTION check_HC_REF004(vocabulary, scanned_templates):
    FOR EACH ref IN scanned_templates.hf_refs:
        allowed = vocabulary[ref.attr]           # None for a free-value attribute
        IF allowed IS NOT None AND ref.value NOT IN allowed:
            EMIT error(HC-REF004, ref.location,
                "Attribute {ref.attr}=\"{ref.value}\" names no member of honest-format's "
                "declared vocabulary. Fix the value, or extend the vocabulary.")
```

`vocabulary` maps each checked attribute — `hf-format` to the format names, `hf-type` to the input-type names, and each `hf-*-format` option to its enumerated set — to its allowed values, read from the **manifest honest-format emits** (`manifest.json`), never inferred by scraping the runtime's dispatch tables (declared, never inferred). An attribute carrying a free value — `hf-decimals`, `hf-currency`, a raw prefix — names no enumerated vocabulary, is absent from the map, and is not judged; only the closed-vocabulary attributes are resolved. A value carrying interpolation (`hf-format="{{ kind }}"`) is traced to the closed source that sets it and resolved against the manifest vocabulary; a source that is not closed fails there (§1.1). The manifest is read only where a `format_manifest` path is configured, so HC-REF004 runs only where an application declares which honest-format vocabulary its templates target — exactly as HC002/HC-REF001 run only where templates are configured.

#### HC-REF005 — Declaration and implementation resolve to each other

A module's `.hd` declares its surface: `fn name : (params) -> result` for each function the module offers. HC-REF005 applies "Every reference resolves" between that declaration and the code. The declaration then states what the module is, not what an earlier version of it was. The build order writes the `.hd` before the code, so the check is one-directional: a declared function the code has not written yet is the allowed lag, the declaration simply running ahead of the implementation it will get. An exported function no declaration names is the defect, code that ran ahead of the record. That is the same defect as an unmodelled route: it exists, it is callable, and nobody chose it on the record.

**The rule reads three sets, and the host language supplies the third.** The declared set is the `fn` names in the module's `.hd`, read through honest-design. The defined set is the functions the module's source defines, read through honest-parse. The exported set is the surface the module publishes. It is read from the export declaration the host language already carries: Python's `__all__`, JavaScript's `export`, Rust's `pub`. That export declaration is the module's internal marker, and it is a list the author wrote. A function is internal because it is absent from that list, never because of the shape of its name. A leading underscore is a convention, and a convention cannot carry a gate: `parse` is public by any reading and carries no underscore.

A statically resolved exported exception class is declared by its name in a `raises` clause. It is not a function or subject to function arity. This exception applies only when the package binding resolves to an exception class and the declaration names it in `raises`. An unresolved export or a function binding of that name still requires a function declaration.

For Python, empty `export_source` bytes mean the caller supplied no initializer. In that case skip export checks. A nonempty supplied initializer without an unambiguous literal string list in `__all__` produces one export-list error and no per-export findings. In either case, independent function arity checks still run. Use the verified initializer path for the export-list diagnostic when available, otherwise a known package root. With neither, use the synthetic label `__init__.py`, which makes no filesystem claim. A direct module-scope write attempt to `__all__`, including assignment to an attribute or element of the list, invalidates an otherwise literal list. A plain attribute read does not invalidate it.

The explicit initializer bytes are authoritative for direct export bindings. Only Python files may supply exception binding evidence. A same-package from-import can be verified only when exactly one supplied Python `__init__.py` path has bytes identical to `export_source` and the import resolves in one hop to a unique supplied Python file. A mismatched or unrelated initializer supplies no origin, and competing candidates cannot be selected by input order. Direct bindings in the explicit bytes remain eligible without a file path.

```
FUNCTION check_HC_REF005(hd_module, sources, source_functions, export_source):
    declared ← { d.name FOR d IN hd_module.fn_declarations }
    defined  ← { f.name FOR f IN source_functions }
    exported ← {}
    exceptions ← {}

    IF export_source is not empty bytes:
        export_declaration ← literal_export_list(export_source)
        IF export_declaration is absent, ambiguous or not a literal string list:
            EMIT error(HC-REF005, verified_initializer_path or known_module_root or "__init__.py",
                "The package initializer requires one literal export list in __all__.")
        ELSE:
            exported ← { n FOR n IN export_declaration.names }
            raised ← { name FOR d IN hd_module.fn_declarations FOR name IN d.raises }
            exceptions ← statically_resolved_exception_exports(sources, export_source) & raised

    FOR EACH name IN exported - declared - exceptions:
        EMIT error(HC-REF005, source_location_of(name),
            f"'{name}' is exported by the module and declared in no .hd. "
            "Declare it, or stop exporting it.")

    # declared - defined is the allowed lag (the .hd runs ahead of the code) and emits nothing.

    FOR EACH name IN (declared & defined) - exceptions:
        IF arity(hd_module.declaration(name)) ≠ arity(source_function(name)):
            EMIT error(HC-REF005, source_location_of(name),
                f"'{name}' is declared with {n} parameters and defined with {m}.")
```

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

```
FUNCTION check_seams(caller, declarations, path):
    FOR EACH function IN caller.functions:
        FOR EACH side IN function.side_effects:
            IF side.module IS "" THEN CONTINUE          // no dot: nothing to resolve
            IF side.module NOT IN declarations THEN CONTINUE   // a module not in view

            callee ← declarations[side.module]
            target ← callee.function_named(side.door)

            IF target IS absent:
                EMIT error(HC-REF006, path, function.location,
                    f"'{function.name}' {side.direction} '{side.module}.{side.door}', and "
                    f"{side.module} declares no function of that name.")
            ELSE IF target.role IS NOT "boundary_in":
                EMIT error(HC-REF007, path, function.location,
                    f"'{function.name}' {side.direction} '{side.module}.{side.door}', which "
                    f"{side.module} declares as a {target.role} and not an entrance.")
```

**A module not in view is skipped, not assumed absent.** A workspace holds the modules it holds, and a declaration may name one from outside it. Reporting a dead reference because the file was not loaded would make the rule depend on how it was invoked, and a gate whose answer changes with its arguments is not a gate. The caller supplies the declarations and the rule judges only those.

#### HC-REF008: a cross-module side effect names its door

For `pure_call`, HC-REF006 reports an unresolved or malformed qualified target. HC-REF007 reports a target that is not a plain function without side effects or that lacks publication across a distribution boundary. A caller and target in the same directory with a verified project manifest belong to the same distribution and need no entry or export for the target. Calls across distributions require a public entry or export, whether or not the target module has boundaries. Resolving a `pure_call` does not satisfy an I/O seam or other world-side obligation. HC-REF008 still applies to cross-module side effects.

In ordinary CLI mode, use the nearest ancestor containing the conventional `honest-*/honest-*.hd` inventory for each affected code path. Resolve against the complete admitted inventory and its manifests, and report seam findings only for declarations in affected distributions. Refuse conflicting roots or ambiguous declaration ownership before running seam checks. A source without inventory keeps its existing checks, and the explicit `--declaration` route keeps its declaration crossing behavior. The whole-program evaluator receives admitted evidence as data and performs no filesystem discovery.

HC-REF006 and HC-REF007 both resolve a door name. A side effect that names another module but no door carries no name for them to resolve, so both rules pass it in silence. That is the state of the framework today. honest-observe declares `writes "honest-persist"`, honest-persist is a real module with four boundaries, and nothing checks that the write reaches any of them. The rule that would catch a write landing nowhere never runs, because the seam never said where it lands. Measured across both trees on 18 October 2026: no seam anywhere names a door, so HC-REF006 and HC-REF007 have never fired.

HC-REF008 requires the door. A side effect whose target names a module in view must name a function in that module, written with a dot: `writes "honest-persist.execute"`, never `writes "honest-persist"`. The bare module name is the fault. It reads as a reach into another module and tells the resolver nothing it can act on, which is what leaves the other two rules idle.

A side effect that names the world is untouched. `reads "HTTP"`, `reads "clock"`, `reads "env:POOL_SIZE"`, and every target a module declares in its own inputs and outputs name no module and resolve against no declaration. HC-REF008 fires on one case only: a target whose name, before any dot, matches a module the caller supplied, and that carries no door. It reads the same set of module names HC-REF006 and HC-REF007 read, so it runs beside them over the same declarations, and it skips a module not in view for the same reason they do.

Recognizing the bare module name is honest-design's half of this rule. A target written without a dot parses as a world side effect today, which is how `writes "honest-persist"` passes as though it named no module. honest-design marks a target whose name matches a module as a cross-module seam even when the dot is absent, so the checker can tell a disguised seam from a world read. The `.hd` step records that change before the rule is built.

```
FUNCTION check_ref008(caller, declarations, path):
    FOR EACH function IN caller.functions:
        FOR EACH side IN function.side_effects:
            IF side.module_name NOT IN declarations THEN CONTINUE   // a world target, or a module not in view
            IF side.door IS "":
                EMIT error(HC-REF008, path, function.location,
                    f"'{function.name}' {side.direction} '{side.module_name}', which names a module "
                    f"and not a door. Name the function it enters, as '{side.module_name}.<door>'.")
```

#### HC-REF009: two modules meet at a resource and neither names the other

HC-REF006, HC-REF007 and HC-REF008 each resolve a name one module wrote for another, so a module that names no other module gives them nothing and passes all three. A page of modules that each name nobody then reads clean, and the emptiest page scores highest. The coupling is still there to see. When one module writes a resource and another reads the same resource, the two meet through it, and the declarations show it even though neither names the other.

HC-REF009 reads the coupling off the world targets rather than off the seams. When one module's `writes` target and another module's `reads` target are the same string, and that string carries a name after its kind, so it is not ambient (honest-design's world-side vocabulary), the two modules are joined through that resource. The rule names the pair and the resource and asks whether the join is intended. It does not fail the build. A module may honestly stand alone, and two modules may share a resource on purpose, so this is a question the reader answers, not a fault the gate refuses. It is the complement of the other three: they fire on a declared reference that fails to resolve, and this fires on an undeclared coupling that the declarations reveal. It carries the posture set for the reach count on 6 October 2026, that a cross-module observation informs the reader and does not bind the caller.

A shared bare kind raises nothing, because a bare kind is ambient and every module may read `clock` or write `DOM` without meeting another module there. The rule fires on a shared target that carries a name after its kind: `file:design/data`, `database:mockument`, `messages:inbox`. A named side names one place, so two modules naming the same one meet there. The reserved name `given` is the one exception: `database:given` names a place the module learns at run time, so one `given` never matches another and two modules carrying it are not shown to meet. Both tests, the bare-kind one and the `given` one, live in honest-design's `couples_on`, which honest-check and the system map both call, so neither keeps its own copy of the rule. The rule reads two or more declarations at once, as HC-REF006 and HC-REF007 do, and it skips a module not in view.

**HC-REF009 answers by meaning once the declarations use the closed world-side vocabulary, and the vocabulary is now closed (honest-framework-j15), so enforcement waits on the migration rather than on a ruling.** Measured across 25 declarations on 22 October 2026, the sides were free strings, so one resource was named two ways and an exact-string match missed the join. provider wrote `data_dir` and renderer read `data`, both the design/data directory, and the rule saw no meeting, which was the motivating case escaping the rule it motivated. The cause was the one the layer list just had: a free string compared against a free string answers by spelling. j15 closes the sides into kinds, so a resource named twice resolves to one side and the join becomes visible: provider writes `file:design/data` and renderer reads the same string. The rule is enforceable against a migrated corpus; it fires on nothing useful against the free strings in place today, so the migration to the vocabulary gates it. The ambient test is no longer a membership list that can misspell. A bare kind is ambient and a named kind is not, decided from the string's own shape.

```
FUNCTION check_ref009(modules, path):
    writers ← {}   // resource -> [(module, function)]
    readers ← {}
    FOR EACH module IN modules:
        FOR EACH function IN module.functions:
            FOR EACH side IN function.side_effects:
                IF side.module_name IS NOT "" THEN CONTINUE     // a seam; HC-REF006/007/008 own it
                IF NOT couples_on(side.target) THEN CONTINUE    // honest-design: a bare kind is ambient, and "given" never matches another
                IF side.direction IN ("writes", "reads_writes"): writers[side.target].add((module, function))
                IF side.direction IN ("reads", "reads_writes"):  readers[side.target].add((module, function))
    FOR EACH resource IN writers:
        FOR EACH (wm, wf) IN writers[resource]:
            FOR EACH (rm, rf) IN readers.get(resource, []):
                IF wm IS rm THEN CONTINUE                        // one module meeting itself is not two modules meeting
                EMIT question(HC-REF009, path, wf.location,
                    f"'{wm.name}' writes '{resource}' and '{rm.name}' reads it, so the two meet through "
                    f"'{resource}' and neither names the other. Confirm the coupling is intended.")
```

#### HC-REF010: a module that touches nothing and that one module calls

HC-REF009 asks about two modules that meet at a resource. HC-REF010 asks about one module that meets nothing. Adam set the rule on 22 October 2026, out of honest-parse. A module that declares no side of the world, and that exactly one other module calls, carries a question on its system card: fold it into that one caller, or is a second caller coming? A module that owns a side of the world is never asked, whoever calls it, because the side is its own reason to stand apart. The rule asks and never rules, because folding two modules into one is a person's call, the same posture HC-REF009 carries.

The rule reads two facts off the declarations and the packaging. A module touches no side of the world when no function of it declares a side whose target is a world kind, counting a seam that names another module and the module's own `store` as not a world side. A caller is a module that reaches one of this module's doors, by a declared seam or by an import the packaging shows, which is why honest-parse reads as three callers even before the three seams are declared. The question fires only on a count of exactly one. Zero callers is a different finding, an unreached module, and two or more is the standing honest-parse answer: a module earns its own file.

```
FUNCTION check_ref010(module, callers, path):
    touches_world ← ANY(side.module_name IS "" AND side.target DOES NOT START "store:"
                        FOR function IN module.functions FOR side IN function.side_effects)
    IF touches_world THEN RETURN                      // it owns a side; never asked
    IF count(callers) IS NOT 1 THEN RETURN            // zero is unreached; two or more stands apart
    EMIT question(HC-REF010, path, module.location,
        f"'{module.name}' touches no side of the world and only '{callers[0].name}' calls it. "
        f"Fold it into '{callers[0].name}', or is a second caller coming?")
```

#### HC-REF011 — Every workspace module declares itself

HC-REF005 through HC-REF009 each read a module's `.hd`. A module that carries no `.hd` gives them nothing to read, so it passes every one of them by being invisible. That is the way out of the whole declaration tier: delete the declaration, and the architecture is no longer on the record, and no check says a word. honest-page is the case that proved it. It is a workspace member with a spec, a conformance suite running green, and a reference implementation the spec names by path, and for a time it carried no declaration and the gate reported clean. A gate you can leave by deleting a file is not a gate.

HC-REF011 turns "Every reference resolves" on the set of modules. Every module that owes a declaration resolves to one, or the gate stops. Its subject is the workspace, not a single file: it reads the set of modules and the set of declarations and reports each module that is on the first and absent from the second. This is why it runs before any rule reads the content of a declaration. A missing declaration comes before every check over a declaration's content, so the membership check settles it first, and the later rules run only over modules that are on the record.

**A module is a directory carrying a package manifest, and the check reads every language's tree.** A module is a directory that holds its language's manifest: `pyproject.toml`, `package.json`, `Cargo.toml`. The declaration language does not depend on the language a module is written in, so the membership check does not either. Reading only the Python tree is how four JavaScript modules once stayed invisible to it. The walk covers every tree the workspace holds, and a module in any of them owes a declaration the same way.

```
FUNCTION check_HC_REF011(workspace_roots, exempt):
    members  ← { d FOR root IN workspace_roots
                   FOR d IN directories_under(root)
                   IF d carries a package manifest }            # I/O: the directory walk
    declared ← { d FOR d IN members IF d carries a .hd }

    FOR EACH module IN (members - declared) - exempt:
        EMIT error(HC-REF011, module.path,
            f"'{module.name}' is a workspace module and carries no .hd, so it escapes every "
            "declaration check. Write its declaration, or exempt it by name with a reason.")
```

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

The pyproject-presence read is a filesystem read, so it is a declared READER at the boundary, not a step inside the pure predicate. The gate calls it before `check_seams`, the same boundary at which it reads each module's `pyproject.toml` to build `manifest_deps`, and hands the resulting set in as data:

```
// READER (boundary, side effect: reads "file"). The one declared owner of the pyproject-presence read.
READER read_pyproject_dirs(dirs):                              // dirs: the .hd parent directories to classify
    RETURN { d FOR d IN dirs IF file_exists(join(d, "pyproject.toml")) }   // dist_roots: the distribution roots

// At the boundary the gate builds dist_roots once and threads it in as data, beside manifest_deps:
dist_roots ← read_pyproject_dirs({ parent_dir(paths[m]) FOR m IN declarations })

FOR EACH manifest owner in reporting scope:
    caller_modules ← { module IN declarations IF same_distribution(owner, module, paths, dist_roots) }
    seam_targets ← { seam.module FOR caller IN caller_modules FOR seam IN declared_seams(caller)
                     IF seam names an existing boundary_in in declarations }
    pure_targets ← { call.module FOR caller IN caller_modules FOR call IN resolved_pure_calls(caller) }
    targets ← seam_targets UNION pure_targets
    covered ← { dependency IN manifest_deps[owner]
                IF dependency IN targets OR any target shares the verified dependency distribution }
    findings ← check_ref012(covered, manifest_deps[owner], workspace_module_names, paths[owner])

FUNCTION pure_target_is_callable(call, declarations, caller, paths, dist_roots):      // PURE: reads data only, no filesystem
    // call is the string "<module>.<function>": split once on the dot into module and function.
    // The target must be a plain pure fn with no side effects, not edge. Publication then
    // depends on distribution: a same-distribution sibling needs no entry or export (the
    // pure_call is itself the coupling); a cross-distribution target must be published through
    // a non-internal entry or an export, not an unexported interior function and not an internal
    // entry (an "internal <caller>" grant publishes only to its named sibling inside the same
    // distribution, option a of the ruling, the sham, so it is no publication for an outside
    // cross-distribution caller). dist_roots is handed in as data (read by read_pyproject_dirs
    // at the boundary); this predicate performs no filesystem read.
    (target_module, target_fn) ← split_once(call, ".")
    IF target_module NOT IN declarations: RETURN FALSE
    fn ← declarations[target_module].function(target_fn)
    IF NOT (fn EXISTS AND fn.role IS "fn" AND fn.side_effects IS EMPTY): RETURN FALSE
    // same distribution := both .hd paths known, sharing one parent directory, AND that
    // directory is a distribution root (holds a pyproject.toml, so it is in dist_roots)
    IF caller IN paths AND target_module IN paths
       AND parent_dir(paths[caller]) IS parent_dir(paths[target_module])
       AND parent_dir(paths[caller]) IN dist_roots:
        RETURN TRUE                                            // sibling: pure_call is the coupling
    RETURN published_as_noninternal_entry_or_export(fn, declarations[target_module])  // cross-distribution (incl. no pyproject.toml): strict, internal entry does not count
```

It fails the build, where HC-REF009 only asks. A manifest dependency is a definite coupling, not a resource two modules might share by chance, so an undeclared coupling onto it is a fault the gate refuses rather than a question the reader answers.

No per-module exemption. The rule carries no allow-list for module pairs. The parser dependency is supported by its declared parse seam and the published pure calls to the boundaryless chooser and tree walker in the same distribution. Retire the temporary check-to-parse deferral when the full affected gate confirms those declarations.

HC-REF012 is the rule the other seam rules stand on. It reads the coupling and insists the declaration name it; HC-REF008 then insists a side-effect seam name the door it enters; HC-REF007 adjudicates where that door may land. For a pure dependency the callability check above plays HC-REF007's part, refusing a landing on an interior or side-effecting function. Without HC-REF012 the later rules judge only the couplings someone happened to write down.

#### HC004 — Dead vocabulary type

```
FUNCTION check_HC004(vocabulary, binding):
    IF binding is auto_binding: RETURN

    FOR EACH type_name IN vocabulary.base_types:
        in_binding  ← type_name IN binding
        in_composed ← ANY comp IN vocabulary.composed_types
                       WHERE type_name IN comp.requires
                       OR type_name = comp.captures

        IF NOT in_binding AND NOT in_composed:
            EMIT warning(HC004, type_name,
                "Type defined in vocabulary but never bound or composed")
```

#### HC005 — Unused binding

```
FUNCTION check_HC005(vocabulary, binding):
    IF binding is auto_binding: RETURN

    FOR EACH (type_name, slot) IN binding:
        IF type_name NOT IN vocabulary.base_types
        AND type_name NOT IN vocabulary.composed_type_names:
            EMIT warning(HC005, type_name,
                f"Binding references type '{type_name}' not found in vocabulary")
```

#### HC008 — Impure link

The impurity watch list is exhaustive and **conformance-tested**. Every item below must be trapped by a conformant honest-check implementation; if any item is missed, the implementation fails the conformance suite. The list is not "representative examples" — it is the normative set.

```
FUNCTION check_HC008(link):
    IF link.boundary = True: RETURN

    ast ← link.function_ast
    violations ← []

    io_calls ← IO_WATCH_LIST[language]

    FOR EACH call IN ast.all_calls:
        IF call.name IN io_calls:
            APPEND call.name TO violations

    FOR EACH name_ref IN ast.name_references:
        IF name_ref is a global variable (not a function or frozen constant):
            APPEND name_ref TO violations

    FOR EACH call IN ast.all_calls:
        IF call.name IN NONDETERMINISTIC_WATCH_LIST[language]:
            APPEND call.name TO violations

    IF violations not empty:
        EMIT warning(HC008, link.name,
            f"Link may be impure: {violations}. "
            "Add boundary=True if I/O is intentional.")
```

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

```
FUNCTION check_HC009(vocabulary):
    FOR EACH (type_name, recognizer) IN vocabulary.base_types:
        IF recognizer is a predicate:
            ast ← recognizer.function_ast
            risky ← []

            FOR EACH node IN ast:
                IF node is int(), float(), index_access, division:
                    APPEND node TO risky

            IF risky not empty:
                EMIT warning(HC009, type_name,
                    f"Predicate may throw on non-matching input: {risky}. "
                    "Wrap in try/except or guard with isinstance().")
```

#### HC010 — Declared emission never produced

```
FUNCTION check_HC010(link):
    emitted_types ← link.emits.type_names
    ast           ← link.function_ast
    produced_keys ← extract_manifest_assignments(ast)
    produced_types ← { binding_reverse[key] FOR key IN produced_keys }
    phantom ← emitted_types - produced_types - link.accepts.type_names

    IF phantom not empty:
        EMIT warning(HC010, link.name,
            f"Link declares emission of types never produced: {phantom}")
```

#### HC-SM03, HC-SM04 — Unreachable and dead states

```
FUNCTION check_state_machine_reachability(machine):
    reachable ← { machine.initial }
    frontier  ← { machine.initial }

    WHILE frontier is not empty:
        next ← {}
        FOR EACH state IN frontier:
            FOR EACH (s, e), target IN machine.transitions:
                IF s = state AND target NOT IN reachable:
                    reachable.ADD(target)
                    next.ADD(target)
        frontier ← next

    FOR EACH state IN machine.states:
        IF state NOT IN reachable AND state ≠ machine.initial:
            EMIT warning(HC-SM03, machine.name,
                f"State '{state}' is unreachable")

    FOR EACH state IN machine.states:
        has_outgoing ← ANY (s, e) IN machine.transitions WHERE s = state
        is_terminal  ← state IN (machine.terminal OR [])
        IF NOT has_outgoing AND NOT is_terminal:
            EMIT warning(HC-SM04, machine.name,
                f"State '{state}' has no outgoing transitions and is not declared terminal")
```

#### HC-P001 — any conditional branch

A conditional branch written as an `if` is a violation. There is no branch-count threshold and no dispatch-only exemption: a single `if` fails the commit. The rule covers every form the keyword takes — the `if`/`elif`/`else` statement, the conditional expression `a if cond else b`, and the `if` filter inside a comprehension. Branching is expressed as data: a value computed by a pure predicate or a recognizer, used to index a dispatch table of functions or values, which honest-check can enumerate. Control flow the AST cannot read as a table is the bug category this eliminates.

The one exception is the script guard `if __name__ == "__main__":`. It is not business branching: it is Python's module-versus-script boundary, decided by the interpreter, with no value to dispatch on and no table that would express it. An `if` statement whose condition is exactly `__name__ == "__main__"` passes. The exemption is that statement alone: an `elif` on it is a separate node and still fires, as does any `if` whose condition is anything else.

```
FUNCTION check_HC_P001(ast):
    forbidden ← { if_statement, elif_clause, conditional_expression, comprehension_if }
    FOR EACH node IN ast.all_nodes:
        EMIT_WHEN node.type IN forbidden AND NOT is_main_guard(node):
            error(HC-P001, node.location,
                "a branch written as `if` is not data. Compute a key with a pure "
                "predicate or recognizer and index a dispatch table of functions or "
                "values. See honest-code-principles.md §3.")

FUNCTION is_main_guard(node):
    RETURN node.type = if_statement
       AND node.condition is the equality comparison `__name__ == "__main__"`
```

Detection: any `if` node of the four kinds above, except the single `if __name__ == "__main__":` statement. A loop (`for`, `while`) is not a branch and is not caught. The condition is read only to recognize the `__main__` guard; for every other `if` the keyword itself is the violation and the condition is not analyzed.

#### HC-P002 — Exception caught in non-boundary function

Honest Code principle *Faults as Values, Exceptions Only at a Boundary*: business logic neither raises nor catches. A function that cannot do what it was asked returns a `Fault` that says what went wrong and what to do instead, and each caller returns it in turn, up to the orchestrator. The orchestrator decides what happens next: a boundary raises the fault, or an output boundary the orchestrator invokes logs it. Only a boundary that declares what it `raises` may throw. A `try`/`except` inside a non-boundary function is a structural violation — it swallows faults, hides control flow inside the raise/catch pair, and produces a result auto-generation cannot verify, because the caught path is invisible to the manifest. Faults inside business logic must be **data** (rejections, faults), not exceptions.

> **Note.** This rule was formerly "class with mutating methods." That rule was redundant: Honest Code admits no classes (HC-P003 permits only TypedDict / Protocol / ABC / Exception / BaseException bases in Python, none of which carry mutating behaviour), so there is no "class with mutating methods" to police. The poka-yoke inventory always assigned HC-P002 to *typed faults at the boundary*; the rule now matches the inventory.

```
FUNCTION check_HC_P002(ast):
    FOR EACH function_def IN ast.all_functions:
        IF function_def is a boundary (decorated @boundary or @link(boundary=True)):
            CONTINUE
        FOR EACH try_stmt IN function_def.body:
            IF try_stmt has an except clause:
                EMIT error(HC-P002, try_stmt.location,
                    f"Function '{function_def.name}' catches an exception in business "
                    "logic. Let the function raise; catch at the boundary (@boundary / "
                    "route handler), or return a fault as data. A `try`/`finally` with "
                    "no `except` is permitted for cleanup, but prefer a context manager.")
```

A `try` with only a `finally` (cleanup, no `except`) is not a catch and does not fire HC-P002, though Honest Code prefers a context manager (principle *Context Managers Over Instance State*). The rule eliminates the bug category the poka-yoke inventory names under *Typed faults at the boundary*: exception swallowing, control-flow-via-raise, and unchecked exception propagation inside business logic.

#### HC-P003 — Class declaration

A class definition is permitted only when it subclasses one of the framework-approved bases of its language (section 5.3). In Python these are `TypedDict`, `Protocol`, `ABC`, `Exception` and `BaseException`. Both inheriting from a non-approved base AND declaring a class with no explicit base (which implicitly inherits from `object` in Python) are violations — `object` is not an approved base.

```
FUNCTION check_HC_P003(ast):
    allowed_bases ← approved_bases(ast.language)  // the section 5.3 table

    FOR EACH class_def IN ast.all_classes:
        IF class_def.bases IS EMPTY:
            // Bare class: implicit object base in Python; not approved.
            EMIT error(HC-P003, class_def.location,
                f"Class '{class_def.name}' has no declared base. "
                "Honest Code permits class definitions only as subclasses of "
                "TypedDict, Protocol, ABC, Exception, or BaseException. "
                "Use a TypedDict for data shapes or a pure function.")
            CONTINUE

        FOR EACH base IN class_def.bases:
            IF base NOT IN allowed_bases:
                EMIT error(HC-P003, class_def.location,
                    f"Class '{class_def.name}' inherits from '{base}'. "
                    "Use composition over inheritance.")
```

**Why this matters.** A bare `class Foo:` is the main way non-honest code sneaks in. It can hold hidden state (class attributes and changeable instance state) and stand in for if/elif/else by dispatching through method lookup. Without the empty-bases check, someone could add a class that slips past HC-P003, hide state in it, and defeat the purity and repeat-run guarantees. With the check, every class that is not a data-shape declaration (TypedDict), an interface (Protocol or ABC), or a raised type (Exception or BaseException subclass) fails test generation and the code is turned away as dishonest.

#### HC-P004 — I/O inside non-boundary function

Same detection as HC008, elevated from warning to error for the principle tier. A function not declared as a boundary that performs I/O is a structural violation of Honest Code principle 4.

#### HC-P005 — isinstance() or type() in business logic

```
FUNCTION check_HC_P005(ast):
    FOR EACH call IN ast.all_calls:
        IF call.name IN {"isinstance", "type"}:
            IF NOT in_boundary_function(call):
                EMIT warning(HC-P005, call.location,
                    "isinstance() check in business logic. "
                    "Consider vocabulary declaration instead.")
```

#### HC-P006 — Cache without profiling annotation

```
FUNCTION check_HC_P006(ast):
    cache_patterns ← {
        decorators: {"lru_cache", "cache", "memoize", "cached_property"},
        imports:    {"redis", "memcache"},
        patterns:   ["if key in _cache"],
    }

    FOR EACH cache_use IN find_cache_patterns(ast, cache_patterns):
        IF NOT has_profiling_annotation(cache_use):
            EMIT warning(HC-P006, cache_use.location,
                "Cache detected without profiling evidence. "
                "Add @profiled annotation or # honest: profiled comment.")
```

#### HC-P007 — Instance state in a constructor

```
FUNCTION check_HC_P007(ast):
    FOR EACH class_def IN ast.all_classes:
        init ← class_def.get_method("__init__")
        IF init:
            FOR EACH assignment IN init.assignments_to_self:
                IF assignment.name starts with "_":
                    EMIT warning(HC-P007, assignment.location,
                        f"Instance state '{assignment.name}'. "
                        "Pass as parameter or use context manager.")
```

#### HC-P010 — Non-serializable return value

```
FUNCTION check_HC_P010(ast):
    FOR EACH function_def IN ast.pure_functions:
        FOR EACH return_stmt IN function_def.return_statements:
            IF return_stmt.value is class_instance:
                IF NOT is_typeddict(return_stmt.value)
                   AND NOT is_immutable_mapping(return_stmt.value):   // MappingProxyType
                    EMIT error(HC-P010, return_stmt.location,
                        "Pure function returns non-serializable object. "
                        "Use TypedDict or dict.")
```

An **immutable read-only mapping** (`MappingProxyType`) is accepted alongside `dict` and `TypedDict`. It is serializable-equivalent — it round-trips through `dict()` — and it is *preferable* to a mutable dict for a shared constant, because it cannot be corrupted after construction (the poka-yoke of §7c's state machine). HC-P010 targets opaque, behaviour-bearing objects, not read-only data, so a read-only mapping is honest data, not a class instance to be flagged.

#### HC-P011 — Framework lifecycle hook

```
FUNCTION check_HC_P011(ast):
    lifecycle_hooks ← {
        "useEffect", "useLayoutEffect", "componentDidMount",
        "componentDidUpdate", "componentWillUnmount",
        "ngOnInit", "ngOnDestroy",
        "addEventListener", "removeEventListener",
    }

    FOR EACH call IN ast.all_calls:
        IF call.name IN lifecycle_hooks:
            EMIT error(HC-P011, call.location,
                f"Lifecycle hook '{call.name}'. "
                "Use HTMX attributes or server-rendered HTML.")
```

#### HC-P013 — Unbounded database routing key

A manifest key that routes to a database — `db_id`, `tenant_id`, or `credential` — bound to a predicate recognizer rather than a bounded Set lets an arbitrary identifier reach the pool layer. The vocabulary is the whitelist; a predicate bypasses it. The rule is specified by honest-persist section 8.4 and reproduced here as the canonical HC reference.

```
FUNCTION check_HC_P013(vocabulary, binding):
    routing_keys = {"db_id", "tenant_id", "credential"}

    FOR EACH (type_name, slot) IN binding:
        IF slot IN routing_keys:
            recognizer = vocabulary.base_types.get(type_name)
            IF recognizer is a predicate:
                EMIT error(HC-P013, type_name,
                    f"Routing key '{slot}' is bound to predicate recognizer "
                    f"'{type_name}' — use a bounded Set recognizer instead")
```

**Why this matters.** A connection pool routes on whatever the manifest carries. If the routing key is validated by a predicate (any string the predicate accepts), a caller can name a database the application never declared, and the pool will try to reach it. A bounded Set makes the set of reachable databases a closed, declared list — the type system becomes the access-control list. A ref recognizer is not flagged at the binding site: it names a recognizer defined elsewhere, and resolving it is out of scope for this structural check.

#### HC-P014 — Duplicated functions that should be one polymorphic function

A module that declares two or more functions whose bodies do the same thing over different values has failed to polymorphize. One function that takes the differing value, dispatched through a lookup table, handles every case; the copies are a hazard, because a fix applied to one copy is a fix the others silently miss. This is the across-function form of HC-P001, which catches the same failure inside one function as an if/elif chain that should be a dict dispatch.

Sameness is behavioural, read from the source, never from the values. Two functions are the same behaviour when their bodies are structurally identical once every literal value is blanked: the same calls, the same operators, the same control flow, the same names, differing only in the constants they name. Four `line.strip().startswith(<prefix>)` predicates are one predicate written four times; `deliver_email` and `deliver_sms` that differ only in a channel string are one function written twice. Distinct value domains are the point, not an exemption — the rule exists to collapse same-logic-different-domain copies into one parameterized function. Value-set overlap is never the test: two functions with disjoint value sets still fire when their logic matches, and two functions with overlapping value sets but genuinely different logic do not.

```
FUNCTION check_HC_P014(module):
    groups ← {}
    FOR EACH function IN module.top_level_functions:
        IF NOT body_has_call(function): CONTINUE        // no call: no behaviour to share
        key ← canonical_body(function)                  // literals blanked; names, calls, operators, structure kept
        APPEND function TO groups[key]

    FOR EACH (key, members) IN groups:
        IF len(members) >= 3 OR (len(members) == 2 AND body_statement_count(members[0]) > 2):
            EMIT error(HC-P014, members[0].location,
                f"Functions {member_names} have the same body. Collapse them into one "
                f"function; pass any value they differ on as a parameter, dispatched "
                f"through a lookup table (HC-P001).")
```

**Scope.** Top-level functions in one file. A nested helper is the inner scope's own and is not compared, and cross-file duplication is out of this per-file rule's reach. `canonical_body` keeps identifier names, so two functions that call different helpers, or read differently named parameters, do not match; it blanks only literal values, so two functions that differ only in the constants they name do match. `body_has_call` skips a body with no call, which carries no logic worth sharing.

**Threshold.** A body written **three or more** times fires outright — a shape repeated that often is a pattern, however short each copy. A body shared by exactly **two** functions fires only when it runs **past two statements**: two long copies are a real duplication, but two one- or two-statement functions often share an incidental shape without being the same operation — `execute` returning `result["rows"]` and `execute_many` returning `result["rowcount"]` are two distinct operations, not one written twice, and folding them behind a `key` parameter that selects which field to return would be a worse design (a flag that picks behaviour, forbidden in its own right) rather than the honest value-parameterization this rule asks for. The threshold keeps the rule aimed at genuine failures to polymorphize.

**Why this matters.** The same logic written several times drifts: the day a bug is found in one copy, the fix lands there and the other copies keep the bug, because nothing ties them together. A single function behind a dispatch table has one place to fix and one place to test. The resolution is one of two shapes — a parameter that carries the differing value, or a dispatch table (HC-P001) keyed on it — never a second copy.

#### HC-P015 — Parameter default that bakes in a real value

A default carrying a real value absorbs the caller's omission. After `def f(x, timeout=30)` runs, the program cannot tell a caller who chose thirty seconds from one who forgot, and no call site exercises the path where the argument is absent, so auto-generation produces no case for it. A real-valued default is catch-and-swallow applied to the input list: it manufactures an untested input region by construction (principle P15, No Implicit Defaults).

Emptiness is not this. A default of None, false, zero, empty text, or an empty list, dict, set or tuple stands for "nothing was given," which is the honest encoding of absence rather than a baked-in choice, so it is left alone. The rule fires only on a default whose value is non-empty — a number, a non-empty string, true, a populated collection, or a name or call that is not an empty constructor. The default and its value are both plain syntactic facts, so the rule is decidable.

```
FUNCTION check_HC_P015(ast):
    FOR EACH function_def IN ast.all_functions:
        FOR EACH parameter IN function_def.parameters:
            IF parameter has a default value AND that value is not empty:
                EMIT error(HC-P015, parameter.location,
                    f"Parameter '{parameter.name}' defaults to a real value. A default "
                    f"hides whether the caller chose the value or omitted it, and leaves "
                    f"the omitted-argument path untested. Make the parameter required, or "
                    f"default it to empty if absence is the honest nothing.")

// empty: None, false, zero, "", [], {}, set(), (), or an empty-constructor call
```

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

```
FUNCTION check_HC_P016(ast):
    FOR EACH function_def IN ast.all_functions:
        FOR EACH inner_function IN function_def.nested_functions:
            FOR EACH stmt IN inner_function.body:
                IF stmt is "nonlocal X":
                    // Does inner_function mutate X?
                    IF ANY mutation of X in inner_function.body:
                        EMIT error(HC-P016, inner_function.location,
                            f"Inner function '{inner_function.name}' captures "
                            f"'{X}' via nonlocal and mutates it. Closures may "
                            f"not carry mutable state — use pure parameters "
                            f"or move state into persist.")
```

**Language equivalents:**

| Language | Mutable-closure pattern to detect |
|---|---|
| Python | `nonlocal x; x = ...` or `nonlocal x; x += ...` |
| JavaScript | `let x = ...; return () => { x = ... }` (outer `let`/`var` captured and mutated) |
| Ruby | block captures local and mutates it via `|=`, `+=`, etc. |
| Go | Goroutine captures outer variable and mutates it |

#### HC-P017 — Serializer not declared as chain link

Any function that produces HTTP output (response body, headers, status, cookies) must either be a `@link` with declared `emits` vocabulary covering the full protocol surface, or must compose exclusively with a declared serializer `@link`. Inline serialization inside a non-link function escapes chain contract testing — the serializer's output is not classified by any vocabulary, so mutations in the serializer cannot be detected by auto-generation.

```
FUNCTION check_HC_P017(ast):
    http_response_markers ← {"Response", "JSONResponse", "HTMLResponse",
                              "res.send", "res.json", "res.status",
                              "render", "ctx.body = ...", ...}  // language-specific

    FOR EACH function_def IN ast.all_functions:
        IF function_def produces http_response_markers:
            IF function_def IS NOT @link OR function_def.emits is unset:
                EMIT error(HC-P017, function_def.location,
                    f"Function '{function_def.name}' produces HTTP output "
                    f"without being a declared @link with emits vocabulary. "
                    f"Declare emits covering status, content-type, headers, "
                    f"body shape, and cookies; or delegate to a declared "
                    f"serializer link.")
```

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

```
FUNCTION check_HC_P018(ast):
    FOR EACH call_site IN ast.all_calls:
        bound = target_set_bound(call_site)     # BOUNDED | UNBOUNDED | UNDETERMINED
        IF bound is UNBOUNDED:
            EMIT error(HC-P018, call_site.location,
                f"Call target at '{call_site}' is not bounded to a finite, "
                f"statically-visible set of callees — the call graph is infinite "
                f"and cannot be exhaustively tested. Use a declared dict dispatch "
                f"table (HC-P001), or pass the callable as a parameter from a fixed "
                f"set of call sites.")
        ELIF bound is UNDETERMINED:
            EMIT info(HC-P018, call_site.location,
                "Call target could not be proven bounded or unbounded; declare the "
                "dispatch set as data so it can be verified.")
```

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

**The declaration is named, not found.** The rule runs only where a module's `.hd` is configured, as `[check] declaration` or `--declaration`, exactly as `HC-REF001` runs only where templates are configured and `HC-REF004` only where a format manifest is. Walking up from a source file to guess which `.hd` governs it would infer what the framework says must be declared. A configured declaration that is missing or does not parse is a read failure, exit 2: a gate that reports clean over a declaration it could not open is no gate.

#### HC-R003 — Declaration and code disagree about awaiting

The `.hd` word `awaited` says a caller gets a promise of the answer and must await it (honest-design §3.2). honest-design carries the word up the call graph: an awaited callee makes its caller awaited, along the edges a fault travels, out to the door (`unawaited_caller`). That rule can only carry what somebody set. A declaration that never says `awaited` is clean under it whether the code is synchronous or not, so without a check at the root the word is a flag nobody verifies, and a gate that reports green because nothing ever set it.

This rule decides the root from the one fact the source states outright, the `async` keyword. A function written `async def` whose declaration does not say `awaited` hands a caller written from the card a coroutine where the card promised the answer: truthy, not a Fault, not the answer, and the failure lands on a later line that names neither function. A declaration saying `awaited` over a plain `def` has that caller await a value that is not awaitable. Either way the card lies, and the default (absent means false) is verified rather than assumed (P15).

```
FUNCTION check_HC_R003(source_tree, declaration):
    awaited ← declared_awaited(declaration)      // name -> true | false
    FOR EACH function IN source_tree.all_functions:
        IF function.name NOT IN awaited: CONTINUE   // not a declared function of this module
        IF function.is_async ≠ awaited[function.name]:
            EMIT error(HC-R003, function.location,
                is_async ? f"'{name}' is async def and its declaration does not say awaited. ..."
                         : f"'{name}' is declared awaited and is a plain def. ...")
```

The rule reads the same named declaration as HC-R002 and runs under the same condition. A function the declaration does not name is `HC-REF005`'s finding where that function is exported, and otherwise an internal helper the author chose not to declare. A host with blocking calls has no `async` keyword and no `awaited` word, and the rule finds nothing there, which is correct: there is nothing to disagree about.

#### HC-R004: declaration and code disagree about absence

The `.hd` names an absence as a type atom in a union: a return of `Node | NOTHING` says the answer is a `Node` or nothing, and a caller written from that card checks for the nothing before it reads the Node. A return of plain `Node` promises a `Node` every time. The host language has its own nothing: Python returns `None`, from an explicit `return None`, a bare `return`, or a function that falls off its end.

This rule crosses the two, and it fires only on a disagreement the source *proves*. Each declared function falls into one of three cases. A function that can provably return the host nothing — an explicit `return None`, a bare `return`, or a path that falls off the end — while its card names no absence arm, hands a caller written from the card a `None` where the card promised the answer; the caller reads an attribute of it and fails on a later line that names neither function, the same shape as HC-R003's coroutine. A function that provably never returns the host nothing — every path hands back a value the source shows is not `None` — while its card names an absence arm, tells the opposite lie: the caller tests for an absence that cannot arrive. Between the two sits the function the source cannot decide, because its answer leaves through an expression the checker does not resolve to present-or-absent: a field read like `return registry["provider"]`, a `dict.get(...)`, or a call whose result it does not follow. A pass-through like that can carry the host nothing or a value, so it contradicts neither card, and the rule stays silent rather than invent a disagreement it cannot show. honest-auth's `registered_provider` and honest-observe's `resolve_identity` are this case — each returns a declared `X | NOTHING` through a pass-through — and neither is a defect.

```
FUNCTION check_HC_R004(source_tree, declaration):
    optional ← declared_optional(declaration)    // name -> true (card has a NOTHING arm) | false
    FOR EACH function IN source_tree.all_functions:
        IF function.name NOT IN optional: CONTINUE   // not a declared function of this module
        absence ← code_absence(function)             // RETURNS_NOTHING | RETURNS_VALUE | INDETERMINATE
        IF absence = INDETERMINATE: CONTINUE          // a pass-through contradicts neither card
        IF (absence = RETURNS_NOTHING) ≠ optional[function.name]:
            EMIT error(HC-R004, function.location,
                absence = RETURNS_NOTHING
                    ? f"'{name}' can return None and its card names no absence arm. "
                      "Add '| NOTHING' to the return, or stop returning None."
                    : f"'{name}' is declared to return an absence and provably never returns None. "
                      "Remove the absence arm, or return None where the answer is absent.")
```

`code_absence` is decided from the source, like `is_async`, but with three values rather than two. A function with an explicit `return None`, a bare `return`, or a path that falls off the end can answer the host nothing (`RETURNS_NOTHING`). A function whose every return hands back a value the source shows is not `None` — a constructed record, a literal — answers a value every time (`RETURNS_VALUE`). A function whose answer leaves through an expression the checker does not resolve — a subscript, a `.get`, an unfollowed call — is `INDETERMINATE`, and the rule skips it. The reading counts only the function's own returns: a `return` inside a function defined within the declared one belongs to that inner function, so the walk stops at a nested definition, the same bound HC-R005 draws for a `yield`. honest-test's `io_monitor` answers a list and holds an inner `_restore` that ends `return None`; that nested `return None` is the inner helper's, not `io_monitor`'s, so it does not make `io_monitor` read as `RETURNS_NOTHING`. The absence atoms the card may name are `NOTHING` and `Absent`, the same word a union uses for an `env` that may be missing, and the host writes that absence as its idiomatic null, Python's `None` (honest-type §5.6). A function the declaration does not name is skipped, as in HC-R002 and HC-R003. The default — an absent arm means the card promises an answer — is verified against the code rather than assumed (P15), and the rule reports only the disagreement the source proves.

This is the fourth of the rules that tell an honest absence from a dishonest one. The other three are honest-design's, over the declaration alone: a parameter typed only `NOTHING`, which no caller can hand over, is refused; a pure function whose whole answer is `NOTHING`, which touched no world and kept no result, is refused; a pure function answering `X | NOTHING`, and a boundary answering bare `NOTHING` with no `raises` and no `note`, are each marked as a question for a person. This rule is the one no declaration can see alone, because it needs the code.

#### HC-R005: a declared function answers with a stream

A card says a function answers with a value. A list reads the same twice and says the same thing both times. A generator does not: it empties as it is read, so a second reader gets nothing back and sees an empty input rather than an error. A declared function whose body yields is a generator wearing a value's card, and the failure it permits is silent, which is the worst kind. `honest-parse`'s `walk` is declared `list<Node>` and yields. The framework reads it in over a hundred places, each reading it where it opens it, so nothing is broken today and the shape permits the break: one rule binding that answer and handing it to two checks would report a clean file it stopped reading partway through.

A stream is also mutable state whose owner changes with every reader, which the framework's third convention forbids. So the format gains no `stream<X>` word. Laziness lives below the declaration line instead: a helper the module does not declare may yield as much as it likes, because the function holding it is its only reader and no second one can arrive.

```
FUNCTION check_HC_R005(source_tree, declaration):
    declared ← names the declaration carries
    FOR EACH function IN source_tree.all_functions:
        IF function.name NOT IN declared: CONTINUE
        IF function.body yields AND function is not a context manager:
            EMIT error(HC-R005, function.location,
                f"'{name}' is declared and its body yields, so it answers with a stream rather "
                "than a value. Return a value, or move the laziness into a helper this module "
                "does not declare.")
```

Two exemptions, each needed. A context manager yields exactly once and hands back a value for the length of a block, so it is not a stream; a `contextmanager` decorator on the enclosing definition marks it. A yield inside a function defined within the declared one belongs to that inner function, so the search stops at a nested definition. A function the declaration does not name is a private helper whose laziness is its own business, as in HC-R002, HC-R003 and HC-R004.

#### HC-R006: a door that transforms its input

A door is a declarative surface. honest-design places a `boundary_in`, a `reader` and a `boundary_out` at the edge to touch the world and hand the value on, and the hd authoring rule is that such a card is a signature and a side effect and nothing more. The transforming — parsing decoded data into the module's own records, deriving a representation from them, interpreting, branching on content — belongs to the pure functions the orchestrator calls, where it is enumerable and testable. A door that transforms its input has an orchestrator hiding in it, and nothing in the declaration shows it: the card reads the same whether the body passes the world's value through or reshapes it first. So the lie lives only in the code, and like HC-R002 through HC-R005 only a rule that reads the body against the declared role can catch it.

This rule crosses the declared boundary role with the body. A function the declaration gives a boundary role has a body that does its one declared I/O and then passes the result through: the value read from the world is returned, or handed to the single orchestrator the card names, without being reshaped into the module's records; the value written to the world is the one the caller handed in, not one the body derived. Anything else is a transformation the pure core should own, and the rule fires on it.

```
FUNCTION check_HC_R006(source_tree, declaration):
    doors ← declared_boundaries(declaration)   // name -> boundary_in | reader | boundary_out
    FOR EACH function IN source_tree.all_functions:
        IF function.name NOT IN doors: CONTINUE
        residue ← body_minus_io_and_handoff(function)   // what is left after the one I/O and the return or handoff
        IF residue_builds_a_record_or_representation(residue):
            EMIT error(HC-R006, function.location,
                f"'{name}' is a declared {doors[name]} and its body reshapes its data "
                "(parses into a record, renders, interprets or derives) rather than only touching the "
                "world and handing off. Move the transformation into a pure function the orchestrator calls.")
```

Two carve-outs draw the line between a door that touches the world and a door doing the core's work. Each is needed, and each is decided from the source.

- **Reading a handle is part of the I/O.** A live object the world just produced — a database connection, an open file, a module freshly imported — can only be read at the boundary, because a pure function that names a handle is refused (honest-design's `handle_read`). So a door that obtains a handle and reads data off it, including through a pure library that reads the handle for it, is touching the world, not reshaping in-memory data. honest-test's `load_under_test`, which imports the modules under test and reads each one's declared vocabulary and link metadata off the live objects, is a door by this carve-out, not a violation.
- **Encoding to or decoding from a standard data format is part of the I/O.** Turning the world's bytes into the text or the plain values they already are, and turning a value into the bytes a format demands, is the format boundary: a utf-8 decode, a `json.load` of a file just read, a `json.dump` of a record on the way out. It is mechanical and reversible, so it is not the forbidden reshaping. honest-test's `write_coverage`, which dumps the already-measured coverage record as `coverage.json`, is clean by this carve-out. What the rule forbids is the step past the format: building the module's own record from the decoded data, or deriving a new representation from a record the core already holds — a config reader that resolves a parsed table into the module's supplied-values record, or a report sink that renders a result record into the human layout of §11.

The residue test is decided from the source, like `is_async` and `code_returns_nothing`: with the declared I/O call and the single return or handoff removed, a clean door has nothing left but the names flowing through and at most a format encode or decode, while a transforming door has the comprehension, the record it assembles, or the representation it renders. A function the declaration does not name is skipped, as in the rules above.

Checker source routes consume a source or pending stage before processing it. One source cannot be replayed because a continuation is absent. A parser failure returns its provider envelope and leaves subsequent sources untouched. Staged initializer routes recognize completion and original-input stages explicitly, and reject an internal step outside their declared vocabulary. Exception export completion ends the stage loop before calculating the answer, so no completed source can re-enter the binding stage.

#### HC-R001 — Orphan function (no role, not reachable from any role)

Every function in source must have exactly one of the declared roles — `@link`, `@recognizer`, `@boundary`, `@helper` — or must be reachable by static call analysis from a function that does. Auto-generation exercises all roled functions through vocabulary enumeration; helpers are exercised transitively via call graphs. A function with no role and no reachable-from-roled caller is an orphan — auto-generation does not reach it, so it has no test coverage, so the code is dishonest.

```
FUNCTION check_HC_R001(source_tree):
    roled ← { fn FOR fn IN all_functions IF fn.role IN {link, recognizer, boundary, helper} }
    call_graph ← build_static_call_graph(source_tree)
    reachable ← transitive_closure(roled, call_graph)

    orphans ← all_functions - reachable

    FOR EACH orphan IN orphans:
        EMIT error(HC-R001, orphan.location,
            f"Function '{orphan.name}' has no declared role and is not called "
            f"by any roled function. Auto-generation cannot reach it, so no "
            f"tests will be generated for it. Declare a role with @link, "
            f"@recognizer, @boundary, or @helper — or remove the function.")
```

**CLI whole-program ownership.** Base-mode CLI checking carries each parsed source's package root and resolved declaration evidence into this rule. Resolve sibling ownership and fallback to the base declaration as for per-file checks. Exact definition ownership supplies roots only for the selected definition, and a rejected claim supplies no declaration root. A decorator activates its own package, and a static edge that reaches a function in another package brings that package into the connected scope. A disconnected package with no roots does not become adopted because a different package has a root.

Key each function by its source module and definition location. Key dispatch tables by their source module and binding. Local definitions and dispatch tables resolve within their binding scope. Unambiguous same-package recovered P16 references may resolve to a sibling module. A cross-package edge requires a visible Python import binding or an explicit relationship in the caller's owning declaration. Unrelated equal names do not qualify an edge, including colliding dictionaries in different modules. A statically bound function argument to Python's built-in map or filter is a call edge. A named fallback returned by the Checker's read_or is an edge when the result is called directly or through a unique local assignment. A visible function passed positionally to a resolved function is a callback edge when that callee directly calls the corresponding parameter. The reachable bindings of a literal dispatch dictionary include direct calls in its value expressions, including calls in a lambda body or a handler factory. Report unreachable definitions in the active package scope in the existing input order.

Direct low-level calls to `check_parsed_roles` and `_dispatch_tables` without file ownership retain their bare-name contract, including unioning dictionary targets in that mode. No owner information is read from source comments, and whole-program checking does not parse a file a second time to determine reachability.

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

```
FUNCTION check_HC_OR001(ast):
    declared_orchestrators ← { fn FOR fn IN ast.all_functions IF fn.role = "orchestrator" }
    orch_names ← { fn.name FOR fn IN declared_orchestrators }

    FOR each orchestrator IN declared_orchestrators:
        FOR each call IN orchestrator.body.all_calls:
            IF call.name IN orch_names:
                EMIT error(HC-OR001, call.location,
                    f"Orchestrator '{orchestrator.name}' calls orchestrator "
                    f"'{call.name}'. Orchestrators are the root of an operation and "
                    f"do not compose. Extract the shared logic as a pure helper "
                    f"(if no I/O) or as a chain (if I/O is involved).")
```

**Rationale:** Orchestrator composition is the "dispatcher of dispatchers" anti-pattern Honest Code explicitly rejects. It re-introduces the invisible nesting the 4-column architecture model is built to prevent. The single-root constraint keeps I/O accounting visible and the wire-up layer auditable at a glance.

#### HC-OR003 — Suspected duplication between orchestrators

Soft rule. Static AST-based duplication detection across orchestrator bodies. When two or more orchestrators share a run of N or more consecutive equivalent call expressions, emit a warning suggesting extraction. N is configurable; the value reaches the rule as an argument it cannot omit.

`min_run` is a required parameter with no built-in value. A parameter that defaults cannot distinguish a caller that chose the documented N from one that never knew the setting existed, and the two need different answers: the first is a decision and the second is a bug in the wiring. The setting sat in the configuration file unread for exactly this reason — nothing could thread it without writing the default twice.

The framework ships `min_run = 3` in `honest-check.toml`. The configuration reader supplies the project’s explicit settings to the check context. A project without an explicit `min_run` does not enable this rule. The diagnostic callback is still unwired, so setting `min_run` does not yet produce an HC-OR003 warning.

```
FUNCTION check_HC_OR003(ast, min_run):        # required: see above
    orchestrators ← [fn FOR fn IN ast.all_functions IF fn.role = "orchestrator"]
    normalized ← { orch.name: normalize_ast(orch.body) FOR orch IN orchestrators }

    FOR each pair (a, b) IN combinations(orchestrators, 2):
        lcs ← longest_common_subsequence(normalized[a.name], normalized[b.name])
        IF len(lcs) >= min_run:
            EMIT warning(HC-OR003,
                f"Orchestrators '{a.name}' and '{b.name}' share {len(lcs)} "
                f"consecutive operations. Consider extracting the shared sequence "
                f"as a pure helper (if side-effect-free) or as a chain (if I/O is "
                f"involved). Orchestrators are not composable (HC-OR001); "
                f"reusable orchestration logic belongs in helpers or chains.")
```

**Threading the configuration.** Only some rules read configuration, and the shape must not tax the ones that do not. A registry names each configurable rule beside the settings it takes, and `check_source` binds those settings to the named rules before running the set; every other rule is run unchanged. The alternative — passing the whole configuration to all rules — makes one uniform signature at the cost of a parameter most of them never read, and an argument a function ignores is indistinguishable from one it forgot to use.

**Soft rule, not error.** A developer may have legitimate reasons to keep two similar orchestrators distinct (e.g., different fault-mapping strategies). HC-OR003 surfaces the pattern without forcing the refactor. Developers suppress per-case with `# honest: ignore HC-OR003` when the duplication is intentional.

**Why soft:** duplication detection is inherently heuristic. Cosmetic-vs-structural duplication is a judgment call that belongs in the edit, not the gate. But surfacing the detection keeps the orchestrator-extraction principle visible during development.

**Companion to HC-OR001.** HC-OR001 catches the direct case (orchestrator calls orchestrator). HC-OR003 catches the latent case (orchestrators are evolving toward an unstated shared pattern; extract it before the temptation to compose them arises).

**Interaction with HC008 (impurity in non-boundary function):** if a developer responds to HC-OR003 by extracting a shared helper that happens to contain I/O, HC008 flags it. The two rules together force the correct choice: shared logic with I/O becomes a chain (containing `boundary=True` links), not an impure helper.

#### HC-A001 — No AuthProvider registered

```
FUNCTION check_HC_A001(application_context):
    provider ← get_registered_auth_provider()

    IF provider IS NONE:
        actor_using_ops ← [O FOR O IN all_operations IF O acts on behalf of an actor]
        IF actor_using_ops IS NOT EMPTY:
            EMIT warning(HC-A001,
                "No AuthProvider registered. "
                f"These operations act on behalf of an actor but no boundary "
                f"validator resolves one: {actor_using_ops}. "
                f"Register a provider (e.g., example-auth-pro), or remove the "
                f"actor dependency.")
```

**Severity:** Warning. An application with no authentication may be intentional (read-only public applications, local development). The warning surfaces the gap without blocking honest-check from passing. HC-A002 (below) is the blocking rule for an operation that takes its actor from request input.

#### HC-A002 — Actor trusted from request input

A link declared `authorizes=True` must use the actor resolved at the boundary (honest-auth `resolve_actor`), which the framework passes inward as `actor`. A link that does not reference `actor` is sourcing identity from request input (body, query string, form fields, the manifest) — forgeable. Identity is established once, at the boundary, and flows inward as data.

```
FUNCTION check_HC_A002(link, provider_registered):
    IF NOT provider_registered: RETURN          // HC-A001 handles the no-provider case
    IF link.authorizes = False: RETURN

    IF "actor" NOT referenced_in link.body:
        EMIT error(HC-A002, link.location,
            f"Link '{link.name}' declares authorizes=True but does not use the "
            f"boundary-resolved actor ('actor'). Actor identity must come from the "
            f"boundary, not be trusted from request input.")
```

#### HC-HF001 / HC-HF002 — Feature-flag references

The two feature-flag rules are specified in full in honest-features §7; honest-check implements them. Both read the module-scope `FEATURES` vocabulary and the `feature_state(state, "flag")` call sites, and are checked only when `FEATURES` is a readable module-scope dict literal.

- **HC-HF001 (error)** — a `feature_state(state, "flag")` call whose flag (the second positional, a string literal) is not a key in `FEATURES`. An undeclared flag raises `KeyError` at runtime.
- **HC-HF002 (warning)** — a handler table dispatched as `TABLE[feature_state(state, "flag")]` whose dict literal is missing an entry for one of `FEATURES["flag"]["states"]`. A missing entry raises `KeyError` when the flag enters that state.

```
FUNCTION check_HC_HF001(features, calls):
    IF features is empty: RETURN          // no readable FEATURES to verify against
    FOR EACH (flag, call) IN calls:
        IF flag NOT IN features:
            EMIT error(HC-HF001, call.location,
                f"feature_state references '{flag}', which is not a declared flag in FEATURES.")
```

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

Two honest forms replace it. If the empty or absent case is itself a real, expected case, it gets its own row: an explicit key in the table, so an ordinary lookup finds it rather than falling through. If the key can lie outside the table's declared set, the lookup is read without a fallback and the miss is handled in the open — the code returns or raises a fault that says the key was not expected and names the keys that are, the way `recognize()` names the accepted recognizer kinds.

The violation is the fallback argument, and it sits in the call the way a parameter default sits in a signature: a `.get` with a second positional argument. The rule fires on every such call, not only on a handler-dispatch table, because no lookup is allowed to come up empty by falling back.

```
FUNCTION check_HC_P019(ast):
    FOR EACH call IN ast.all_calls:
        IF call.func is an attribute access named "get"
           AND call has two or more positional arguments:
            EMIT error(HC-P019, call.location,
                "This lookup falls back to a default for a key the table does not hold, "
                "so an unknown key is served as a known one and the miss is lost. If the "
                "absent case is real, give it its own row with its own key. If the key can "
                "be unknown, read without a fallback and report the miss, naming the "
                "expected keys.")
```

**Severity.** HC-P019 emits an error. A fallback lookup files a miss as a hit and loses the unknown key, so the module does not pass until each one is given its own row or read without a fallback and reports the miss.

**Language equivalents:**

| Language | Fallback-lookup pattern to detect |
|---|---|
| Python | `d.get(key, default)`, `d.pop(key, default)` |
| JavaScript | `map.get(key) ?? default`, `obj[key] ?? default`, `obj[key] || default` |
| Ruby | `h.fetch(key, default)`, `h[key] || default` |

#### HC-P020 — Dispatch read not proved safe

A dispatch table maps a key to the function or value that handles it. Read as `TABLE[key]` with a variable key, an unknown key raises a bare `KeyError`: the program stops, and the error names neither the keys the table expected nor a fault a caller can read. The miss halts the run without closing the input (principle P16, Dispatch Tables Close Open Input), the same open input HC-P019 leaves when it swallows the miss with a fallback default. The two rules are the two directions of the one requirement: a dispatch table may neither default the miss (HC-P019) nor leave it to a bare exception (HC-P020).

The guarded read defined here is Python only; the JavaScript and Ruby rows below are not changed by it. The honest form reads the table under a guard. The exemption belongs to one read, never to a function: a read of `TABLE[key]` is exempt only when every path that reaches it has proved that this `key` is a member of this `TABLE`.

**A guard** is a statement that branches on the single test `key in TABLE` or `key not in TABLE`, with the same two names as the read. The test is the whole condition of an `if`, or the whole subject of a `match` whose arms are the literals `True` and `False` or a final wildcard, none of them with a condition of its own.

**The read is proved** when both of these hold:

1. Every path from the start of the function to the read passes through a guard and leaves it on the member side.
2. On each path from the test to the read, nothing can have changed the answer: neither name is bound again or deleted, no entry of the table is assigned or deleted, no method of the table is called, no other call is made, and execution does not pass into a nested function, lambda or class body.

**The miss belongs to the function.** This rule asks only whether the lookup is safe. What the non-member path does is governed by the function's declared outcome: it may raise, return a `Fault`, return plain data such as `NoMatch`, or continue to other work. It need not name the key or the table. A non-member path that reaches the read is not guarded, whatever it does on the way.

A proof does not enter a loop, a `with` block, an exception handler or a `finally` clause from outside it, and no proof survives a loop, `try` or `with` statement. A read inside a comprehension is not proved. Anything the checker cannot establish is not proved, and the read is reported. A conditional expression, a boolean operator, an `assert` and a helper that is passed the test are not guards.

The violation is a subscript whose object is a name bound to a dict literal and whose key is a variable, where the read is not proved. A string or other constant key is a fixed row, not a dispatch on an unknown value, and is left alone, the decidable line HC-P019 draws from the other side.

```
FUNCTION check_HC_P020(ast):
    tables = names assigned a dict literal with at least one entry
    FOR EACH subscript TABLE[key] IN ast:
        IF TABLE IN tables
           AND key is a variable, not a constant
           AND NOT guarded_read(subscript, key, TABLE):   // proved on every reaching path
            EMIT error(HC-P020, subscript.location,
                "This dispatch read raises a bare KeyError for a key the table does not "
                "hold, or no guard proves it cannot. Before the read, test this key against "
                "this table, so that only a member reaches the read, "
                "or give the absent case its own row.")
```

**Severity.** HC-P020 emits an error. A bare dispatch read stops the program on an unknown key and names neither the expected keys nor a fault, so the module does not pass until each one is a guarded read.

**Language equivalents:**

| Language | Unguarded dispatch read to detect |
| --- | --- |
| Python | `TABLE[key]` over a dict literal, key a variable, not a guarded read |
| JavaScript | `TABLE[key]` over an object literal, no `in`/`hasOwnProperty` guard |
| Ruby | `TABLE.fetch(key)` with no block, over a hash literal, no `key?` guard |

#### HC-P008 — Gherkin step definition exceeds the line threshold

**Severity: Warning.** A step definition longer than the threshold signals hidden dependencies in the code under test. When the function under test is pure, the step definition calls it and checks the result, which takes one to three lines. A long step definition is almost always mock configuration, and mock configuration is the shape of a function with dependencies it does not declare.

```
FUNCTION check_HC_P008(step_files, max_lines):      # required: see HC-OR003 on threading
    FOR EACH step_file IN step_files:
        FOR EACH step_def IN step_file.step_definitions:
            IF line_count(step_def.body) > max_lines:
                EMIT warning(HC-P008, step_def.location,
                    f"Step '{step_def.name}' is {line_count} lines against a threshold "
                    f"of {max_lines}. An honest function needs a one-to-three-line step.")
```

The documented threshold is 10 lines, resolved at the boundary and passed in, never defaulted inside the rule. `[rules.HC-P008] max_lines` overrides it.

#### HC-P009 — Roled function without a gherkin

**Severity: Warning.** Every roled function carries at least one gherkin scenario stating its behaviour (honest-test-architecture.md §8.3); a function that branches carries more, one per branch or decision path, and an orchestrator one per routing path. One is the floor. The live enforcer is `feature-gate.sh`, which reads the function names from `src/` and the scenario subjects from the `.feature` files and fails a written function with no scenario; the function count, not the gherkin count, is the function-point measure (honest-gherkin §9.2). A roled function with no scenario is behaviour that is neither specified nor counted.

```
FUNCTION check_HC_P009(roled_functions, feature_files):
    subjects ← { scenario.subject FOR f IN feature_files FOR scenario IN f.scenarios }

    FOR EACH fn IN roled_functions:
        IF fn.name NOT IN subjects:
            EMIT warning(HC-P009, fn.location,
                f"'{fn.name}' carries a role and no gherkin scenario. "
                "Add a scenario naming it, or remove the role.")
```

Chain-level gherkins are filed one `.feature` file per chain, named after the chain, so `create_user_pipeline` expects `features/create_user_pipeline.feature`. Function-level gherkins are filed alongside their function. honest-test reads the mapping from `coverage.json` (honest-test §9.5).

#### HC-P012 — Excessive test doubles in a test

**Severity: Warning.** More than the threshold number of doubles in one test function means the code under test has that many dependencies it did not declare. The fix is to extract the pure logic and assert against it directly, then test the wiring separately.

```
FUNCTION check_HC_P012(test_files, max_mocks):      # required: see HC-OR003 on threading
    double_patterns ← {"Mock", "MagicMock", "patch", "jest.fn", "sinon.stub", "double"}

    FOR EACH test_function IN test_files.all_tests:
        count ← count_double_usages(test_function, double_patterns)
        IF count > max_mocks:
            EMIT warning(HC-P012, test_function.location,
                f"{count} test doubles in '{test_function.name}' against a threshold of "
                f"{max_mocks}. Extract the pure logic and assert on it directly.")
```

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

### 7.4 Suppression policy

A suppression is a claim about the codebase — this violation is known, and here is why it stands. Three requirements keep that claim true. Together they make "passes honest-check" mean the same thing in every codebase that says it.

**Suppressed diagnostics stay visible.** A suppressed diagnostic is downgraded to `info`, never dropped:

```
src/pipelines/user.py:42: info
  HC-P001 suppressed by directive.
```

**A suppression that suppresses nothing is an error (HC-SUP001).** A directive whose rule never fires is dead, and a dead directive is indistinguishable from a live one — it sits in the file silently covering whatever violation the file grows next. This is the bug category the rule eliminates: a disable written for one problem swallowing a different problem added later. An inline `ignore` is live only when the rule fired on its own line; a `disable` only when the rule fired inside the range that this directive opened. A redundant second `disable` of an already-open rule opens no range of its own, so it is dead. `enable` suppresses nothing by definition and is never reported.

**A suppression without a reason is an error (HC-SUP002).** The reason is what lets the next reader judge whether the suppression still holds. Without one, the directive records that someone silenced a rule and nothing about whether they were right.

**Neither rule can itself be suppressed.** `HC-SUP001` and `HC-SUP002` are excluded from every suppression form. A directive naming one suppresses nothing, so it is reported as dead by HC-SUP001 — the attempt to hide the rule is what surfaces it.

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

**Three rules hold at every level: HC-SYN, HC-SUP001, and HC-SUP002.** A codebase that does not parse has no level, and the suppression guarantee of section 7.4 cannot be level-dependent — if it were, a low level would silently buy the right to hide things, which is the dial problem again.

**Declaring a level.** In `honest-check.toml`:

```toml
[check]
adoption = "Boundary"
```

**An absent declaration means `Declared`**, the strictest level. Silence never buys leniency; a project that has said nothing is held to everything. This is the same rule as section 7.4's: the mechanism must not reward saying less.

**Rules above the declared level still run, and still report, downgraded to `info`.** They never fail the run and they are never dropped — the same treatment a suppressed diagnostic gets, for the same reason. A level is a statement about what a codebase holds today, not permission to stop looking.

**The table defines 62 tier memberships, including the three rules shared by every level.** The current reporter counts 58 tier IDs. It does not yet include HC-R006 or HC-REF009–HC-REF011 in its runtime membership, and those rules have no diagnostic implementation in the current Checker. The reported count also includes HC-OR003, whose diagnostic callback is still unwired. HC-P008, HC-P009, and HC-P012 are test-time rules owned by honest-test and do not count toward Checker adoption.

**Every run states its level.** Human output opens with it, and the JSON `summary` carries `adoption` and `enforced_rules`. A passing run therefore always says what it proved:

```
honest-check: adoption level Boundary — 20 of 58 rules enforced.
```

**Ordering.** Suppression is resolved first (section 7.4), then the level is applied. A suppressed diagnostic keeps its directive alive whether or not its rule is enforced at the current level, so raising or lowering a level never makes a live directive look dead.
