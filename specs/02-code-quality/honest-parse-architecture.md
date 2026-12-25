# honest-parse: Architecture Specification

`honest-parse` is the framework's sole parser. Every other module obtains syntax trees through `honest-parse`, and no other module calls tree-sitter directly. By centralizing parsing here, we maintain one place to register grammars, one boundary for parser calls, and one uniform tree shape across every language the framework reads: Python, JavaScript, Ruby, PHP, Go, Elixir, HTML, Jinja, CSS, and `.hd`.

`honest-parse` is the sole dependency leaf of the framework. It depends on no other framework module; we write and hand-check it before `honest-check` exists, and the entire verification gate stands on top of it (see the framework spec, *The build order*).

## Where grammar selection and parsing happen

All three entry paths share the same grammar table and the same reader.

### One reader

`read_tree(source, grammar)` is the sole function calling tree-sitter. It takes source bytes and a resolved grammar handle, creates a parser for the call, and returns the syntax tree with recovery nodes intact.

### The grammar-directed door

`parse(source, language)` passes the source bytes and explicit grammar name to `read_by_language`. The orchestrator calls `grammar_for` to look up the name in the immutable grammar table. When `grammar_for` recognizes the name, it supplies the handle to `read_tree`. When the name is unsupported, `grammar_for` returns the `unknown_grammar` server fault containing the requested name and a sorted list of supported names, and `read_by_language` returns that fault unchanged without calling `read_tree`.

### One published chooser

`language_of(path)` is a public pure function mapping a file path to its grammar via an explicit, closed table of extensions. When `language_of` receives an unrecognized extension, it returns a named `unplaceable_extension` fault instead of falling back to a default language. If the chooser fell back to another grammar (such as parsing a Ruby file as Python), tree-sitter could emit a false clean parse and let downstream rules pass without inspecting the real syntax.

We keep the extension-to-grammar table in `honest-parse` because extension lookup belongs to this module's vocabulary; keeping one copy prevents drift across other modules.

`language_of` has its own boundaryless declaration and explicit publication. The parser package keeps `language_of` available to existing callers, while `honest-parse` retains grammar handles and parsing effects.

### The path-directed door

`parse_source(source, path)` delegates to `place_source`. `place_source` resolves the language via `language_of`, looks up the grammar handle via `grammar_for`, and calls `read_tree`. It returns any lookup fault unchanged, or passes the tree to `_checked_tree`. `_checked_tree` wraps a clean tree or calls `_syntax_error` to report the path, grammar, and one-based location of the first `ERROR` or `MISSING` node.

### The pure helpers

`node_text`, `line_col`, `walk`, and `first_error_node` compute purely over a syntax tree without side effects. `node_text(node, source)` decodes the supplied bytes from the node's inclusive start byte to its exclusive end byte as UTF-8, replacing malformed sequences. `first_error_node` invokes `walk`, as declared in `honest-parse.hd`.

## Grammar-directed root inspection

`parse_root_node(source, language)` accepts source bytes and an explicit grammar name and delegates both to `read_root_node`. `read_root_node` resolves the grammar with `grammar_for` and returns an `unknown_grammar` fault unchanged on failure. For a resolved grammar, it calls `read_tree` and passes the tree to `root_node_or_fault` for inspection.

When `grammar_for` recognizes the grammar, `root_node_or_fault` returns the tree-sitter root even when descendants contain `ERROR` or `MISSING` nodes. Returning the root lets test-body scans inspect recovered statements while the mutation engine applies its own failure contract to an erroneous root. Meanwhile, `parse_source` continues to reject syntax errors with their exact location.

## No per-language functions

We avoid per-language wrappers such as `parse_python` or `parse_javascript` because they duplicate one call with different constant arguments. Those wrappers recreate `if`/`elif` branching at the module surface and split one shared reader into ten separate doors in the four-column diagram. Instead, callers knowing the grammar name call `parse(source, language)`, and callers holding a file path call `parse_source(source, path)`.

## What the declaration must say

`honest-parse.hd` declares this module's architecture and must resolve against the Python implementation (`HC-REF005`). In particular, you must maintain three items in it:

- **Explicit call declarations:** The three doors name their respective orchestrators, each orchestrator names `read_tree` and its helpers, and `first_error_node` names `walk`. Because `HC-R002` reads declared calls to verify arrow direction, omitting calls lets the rule pass without checking any edges.
- **Explicit empty `outputs`:** Because `honest-parse` reads input and writes nothing, `honest-parse.hd` writes an empty `outputs` block explicitly. If you omit the block, `honest-design` treats the output surface as undeclared rather than empty.
- **Accurate return types:** `line_col` returns a one-based `Position` (line and column). `first_error_node` returns either the first error node or an absence value, so `honest-parse.hd` declares that union explicitly.

## Grammars

Every language the framework inspects must have a registered grammar in `honest-parse` before `honest-check` can verify it or resolve cross-artifact references within it. We register template and stylesheet grammars here too so `honest-check` can resolve `hx-get` attributes against routes and CSS classes against stylesheets.

## Verification

Because we build `honest-check` on top of `honest-parse`, we hand-check `honest-parse` first against its parser invariants:

- `node_text` returns the exact byte slice covered by the node and decodes UTF-8 reliably.
- `walk` visits every node in pre-order (parents before children).
- `line_col` reports one-based line and column coordinates.
- `honest-parse` reports syntax errors if and only if the tree contains an `ERROR` or `MISSING` node.
- The parser is deterministic: identical inputs produce identical trees and faults.
- `honest-parse` accepts only registered languages.

Once `honest-check` exists, `honest-parse` passes through the same automated verification gate as every other module.

### Fault shape

The inner record of `unknown_grammar`, `unplaceable_extension`, and `syntax_error` uses the six-field `Fault` record defined in `honest-type` §13.2 with an empty `results` list, while the surrounding `err` envelope stays unchanged.
