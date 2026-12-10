/// Honest Framework `.hd` architecture-declaration grammar, owned by honest-parse.
///
/// `.hd` states a module's architecture as data (spec:
/// specs/02-code-quality/honest-design-architecture.md). This grammar parses both file kinds:
/// module files (`module <name>` followed by its declarations) and workspace files (`rule` /
/// `actor` / `flow`). Indentation is NOT significant — whitespace and `#` comments are extras —
/// so a declaration is recognised by its leading keyword, not its column, exactly as the real
/// corpus is written. honest-parse exposes this as the `hd` grammar; honest-design's reader folds
/// the resulting tree into the IR.
///
/// No keyword extraction (`word:`) on purpose: the corpus uses keyword-shaped names as ordinary
/// identifiers — a function named `on` (honest-state), `set` as both the set-declaration keyword and
/// the `set<...>` generic type. tree-sitter's context-aware lexer admits a keyword only where the
/// grammar expects it, so these coexist without a reserved-word clash.

const commaSep1 = (rule) => seq(rule, repeat(seq(',', rule)));
const commaSep = (rule) => optional(commaSep1(rule));

module.exports = grammar({
  name: 'honest_hd',

  extras: $ => [/\s+/, $.comment],

  rules: {
    source_file: $ => repeat($._top_decl),

    _top_decl: $ => choice(
      $.module_decl,
      $.rule_decl,
      $.actor_decl,
      $.flow_decl,
    ),

    // --- Module and its body -------------------------------------------------

    module_decl: $ => seq('module', field('name', $.identifier), repeat($._body_decl)),

    _body_decl: $ => choice(
      $.layer_decl,
      $.version_decl,
      $.note,
      $.env_decl,
      $.store_decl,
      $.inputs_decl,
      $.outputs_decl,
      $.type_decl,
      $.set_decl,
      $.surfaces_decl,
      $.vocabulary_decl,
      $.dispatch_decl,
      $.example_decl,
      $.function_decl,
      $.chain_decl,
      $.ordered_path_decl,
      $.expose_decl,
      $.route_decl,
      $.entry_decl,
      $.html_attr_decl,
    ),

    layer_decl: $ => seq('layer', field('name', $.identifier)),

    // The version the architect gives this declaration. It is a claim a person chooses to make,
    // the way a note is, and the format neither parses it nor orders two of them: a reader who
    // sees 1.4.0 against 1.3.0 knows what the architect meant by the difference and nothing here
    // does. No date rides beside it on purpose. A typed date is a claim nothing checks, and the
    // one question a reader asks a date (did the two of us read the same declaration?) is
    // answered by the file's own history, which cannot be forgotten on an edit. Adam set that
    // split on 2026-11-17, after a declaration changed under a session that had already reported
    // its red count and neither side could see that the file had moved.
    version_decl: $ => seq('version', field('value', $.string)),

    // A note is the one comment the parser keeps. It rides on the declaration it explains and is
    // drawn on that card; a `#` comment is for the file's reader and never reaches the map. A note
    // is also a body declaration in its own right (see `_body_decl`): a bare `note` at module scope
    // says what the module is for. Because a trailing `note` on a declaration that allows one reads
    // the same as a fresh module-scope note, every such declaration is `prec.right`, so the note
    // binds to the declaration it follows and a module note is written before the functions.
    note: $ => seq('note', field('text', $.string)),

    // An environment variable the module reads: the name the deployment must supply and its
    // type. A union with Absent says the variable may be missing and the boundary that reads
    // it must handle that case; a bare type means required.
    env_decl: $ => prec.right(seq('env', field('name', $.identifier), ':', field('type', $.type), optional($.note))),

    // The module's I/O surface, closed. inputs names every side of the world the module reads,
    // outputs every side it writes, each a set member with an optional description. A boundary
    // that names a side off the list is a fault, so the surface has one source of truth and a
    // wrong boundary cannot be declared. env: and store: targets are closed by their own
    // declarations and stay outside these lists; the DOM appears in outputs once and a
    // surfaces block enumerates what sits behind it.
    inputs_decl: $ => seq('inputs', '=', '{', commaSep($.set_member), '}'),
    outputs_decl: $ => seq('outputs', '=', '{', commaSep($.set_member), '}'),

    // State the module holds between calls: the answers of one pure function, by its arguments.
    // Holding anything else makes staleness possible, so the function is the whole of what a
    // store may hold, and its signature says what the store is keyed by and what it holds. The
    // string is the reason the store exists; a cache follows a measurement, never precedes it.
    store_decl: $ => seq('store', field('name', $.identifier), '=', field('fn', $.identifier), field('why', $.string)),

    // --- Types ---------------------------------------------------------------

    type_decl: $ => prec.right(seq('type', field('name', $.identifier), '=', field('value', $._type_expr), optional($.note))),

    _type_expr: $ => choice($.foreign_type, $.record_type, $.type),

    // A type the module does not own: it names its source and declares no fields, because
    // describing someone else's object is a copy that drifts. tree-sitter's node is the case.
    foreign_type: $ => seq('foreign', field('source', $.string)),

    record_type: $ => seq('{', repeat($.field), '}'),

    field: $ => seq(field('name', $.identifier), ':', field('type', $.type)),

    // A type is a union of one or more atoms (`Manifest | Fault`). An atom is a name (str, int,
    // Vocabulary, set, ...) with optional generic arguments; generics nest (dict<str, set<str>>).
    // `set` reaches here as an ordinary identifier.
    type: $ => seq($.type_atom, repeat(seq('|', $.type_atom))),

    type_atom: $ => seq(field('name', $.identifier), optional($.generic_args)),

    generic_args: $ => seq('<', commaSep1($.type), '>'),

    // --- Sets and vocabularies ----------------------------------------------

    set_decl: $ => prec.right(seq('set', field('name', $.identifier), '=', '{', commaSep($.set_member), '}', optional($.note))),

    // --- Surfaces ------------------------------------------------------------

    // The surfaces a module renders, in the document order the page requires. Square brackets
    // rather than braces because the order IS the contract: every other block in this grammar
    // (set, vocabulary, dispatch) is unordered, and a reader should see the difference in the
    // syntax rather than have to know it. The order is positional with no index, because a
    // number beside each member could disagree with the sequence.
    surfaces_decl: $ => seq(
      'surfaces', field('name', $.identifier), '=', '[', commaSep($.surface_member), ']',
    ),

    // `as <element>` carries the part of the contract that says which element an id lives in:
    // a header id in a <header>, an alert zone in a <div>.
    surface_member: $ => seq(field('id', $.string), 'as', field('element', $.identifier)),

    set_member: $ => seq(field('value', $.string), optional(seq(':', field('description', $.string)))),

    vocabulary_decl: $ => prec.right(seq('vocabulary', field('name', $.identifier), '=', '{', commaSep($.identifier), '}', optional($.note))),

    // --- Dispatch tables -----------------------------------------------------

    dispatch_decl: $ => prec.right(seq('dispatch', field('name', $.identifier), '=', '{', commaSep($.dispatch_entry), '}', optional($.note))),

    // A dispatch entry may name the slice of its input that the handler is fed. Without it every
    // handler in a table must declare the same wide input, which hides which field each one
    // actually reads. `from` is optional, so every existing declaration stays valid.
    dispatch_entry: $ => seq(
      field('key', $.string),
      '->',
      field('handler', $.identifier),
      optional(seq('from', field('projection', $.identifier))),
    ),

    // --- Examples (living spec) ---------------------------------------------

    example_decl: $ => seq('example', field('name', $.identifier), 'of', field('chain', $.identifier), '=', field('text', $.string)),

    // --- Functions (the four columns) ---------------------------------------

    // A note after a function's signature is its annotation, never a new module-scope note. The
    // two read the same at the token `note`, so prec.right tells the parser to keep extending the
    // function with its annotations rather than end it and start a module note. A module note is
    // written before the functions, beside `layer`, which is where it belongs.
    function_decl: $ => prec.right(seq(
      optional(field('role', $.role)),
      'fn',
      field('name', $.identifier),
      $.signature,
      repeat($._annotation),
    )),

    // Five roles. boundary_in is a door: the world calls in and nothing inside calls it. reader is
    // the program asking the world for something, a clock, a file it chose to open: an orchestrator
    // invokes it, it invokes nothing. Both stand on the input side; they differ in who initiates.
    // edge is a pure function a module with boundaries exposes as an import surface: the world
    // reaches it by import (named by an entry), it may call the core, and nothing inside calls it.
    // A boundary-less pure library needs no edge, since its whole surface is already exempt.
    role: $ => choice('boundary_in', 'reader', 'boundary_out', 'orchestrator', 'edge'),

    signature: $ => seq(':', $.params, '->', field('ret', $.type)),

    params: $ => seq('(', commaSep($.param), ')'),

    param: $ => seq(field('name', $.identifier), ':', field('type', $.type)),

    // A function the caller must await: it hands back a promise of the answer, and a call site
    // written without the word holds a coroutine that is truthy, is not a Fault, and is not the
    // answer. The word states the caller's obligation; how the host waits is the host's business.
    _annotation: $ => choice($.invokes, $.raises, $.side_effect, $.pure_call, $.note, $.awaited),
    awaited: $ => 'awaited',

    invokes: $ => seq('invokes', commaSep1($.identifier)),

    // Fault codes are written bare (no_transition) or quoted ("alert.delivery_failed").
    raises: $ => seq('raises', commaSep1(choice($.identifier, $.string))),

    side_effect: $ => seq('side_effect', field('direction', choice('reads', 'writes', 'reads_writes')), field('target', $.string)),

    pure_call: $ => seq('pure_call', field('target', $.string)),

    // --- Chains --------------------------------------------------------------

    chain_decl: $ => prec.right(seq('chain', field('name', $.identifier), '=', $.chain_body, optional($.note))),

    chain_body: $ => seq($.identifier, repeat(seq('->', $.identifier))),

    ordered_path_decl: $ => seq(
      'ordered_path', field('name', $.identifier), '=', '[', commaSep1($.ordered_path_step), ']',
    ),

    ordered_path_step: $ => seq(
      field('function', $.identifier),
      optional(choice(field('whole', 'whole'), field('bindings', $.path_field_bindings))),
      optional(seq('from', field('parameter', $.identifier), '.', field('field', $.identifier))),
    ),

    path_field_bindings: $ => seq('fills', '{', commaSep1($.identifier), '}'),

    // --- Exposed values ------------------------------------------------------

    // A value the module presents to the honest-test runner for checking: a state machine, schema,
    // component, provider, or gate the module builds and exposes under <name>. A chain already names
    // its links and a link carries its own vocabulary, so expose covers the five kinds the file
    // cannot otherwise name. The runner reads each name and resolves it to the live value the module
    // exposes (honest-test-architecture.md §11.1). An optional trailing note rides on it like any
    // other declaration, so prec.right binds the note to the expose it follows.
    expose_decl: $ => prec.right(seq(
      'expose',
      field('kind', choice('machine', 'schema', 'component', 'provider', 'gate')),
      field('name', $.identifier),
      optional($.note),
    )),

    // --- Routes and declared client attributes -------------------------------

    route_decl: $ => seq('route', field('path', $.string), optional(seq('as', field('label', $.string))), '->', field('target', $.identifier)),

    // An entry point whose call-site shape is described by a string (a decorator, a context
    // manager, a middleware registration), dispatching to a function.
    entry_decl: $ => seq('entry', field('callsite', $.string), '->', field('target', $.identifier)),

    html_attr_decl: $ => seq('html_attr', field('attr', $.string), field('description', $.string)),

    // --- Workspace files -----------------------------------------------------

    rule_decl: $ => seq('rule', field('id', $.identifier), optional(seq('on', field('module', $.identifier))), '=', field('statement', $.string)),

    actor_decl: $ => seq('actor', field('name', $.identifier)),

    flow_decl: $ => seq('flow', field('name', $.identifier), 'in', field('group', $.identifier), '=', $.flow_body),

    flow_body: $ => seq($.identifier, repeat(seq('->', $.identifier))),

    // --- Terminals -----------------------------------------------------------

    // Identifiers admit internal hyphens (honest-page, HC-P001) but never a trailing one, so `->`
    // is always the arrow token, never part of a name.
    identifier: $ => token(/[a-zA-Z_][a-zA-Z0-9_]*(-[a-zA-Z0-9_]+)*/),

    string: $ => token(choice(/"([^"\\]|\\.)*"/, /'([^'\\]|\\.)*'/)),

    comment: $ => token(seq('#', /[^\n]*/)),
  }
});
