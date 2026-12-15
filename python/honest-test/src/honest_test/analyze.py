"""Source analysis: parse, find predicates, classify them, and the source-decidable
generators (length and numeric), plus mutation generation and its verdict (spec
sections 2, 3.3, 3.4, 3.6, 9.6). Every declared function here is pure.

The private AST readers below are module-level lambdas, not column-0 `def`s, so the
module's column-0 functions are exactly the nine the .hd declares; each declared
function keeps its own one gherkin scenario and nothing else does. Function-specific
multi-statement helpers nest inside the one function that uses them.
"""

import math

from honest_parse import parse_root_node, walk

from honest_test._util import _choose, _pick, _read_or
from honest_test.predicate_analysis import (
    classify_predicate,
    enumerate_lengths,
    fibonacci_sequence,
    supplied_cases,
)
from honest_test.removal import digest_source, remove_executable

_CONVERSION_ERRORS = (ValueError, OverflowError)
_SWAP = {"<": "<=", ">": ">=", "==": "!=", "<=": "<", ">=": ">", "!=": "=="}
_CONSTANTS = {"0": "1", "1": "0", "True": "False", "False": "True"}

_location = lambda node: f"{node.start_point}-{node.end_point}"
_mutant = lambda node, change_kind, replacement: {"span": {"start_byte": node.start_byte, "end_byte": node.end_byte}, "location": _location(node), "change_kind": change_kind, "original": node.text.decode("utf-8"), "replacement": replacement}


# inherits: hd=python/honest-test/honest-test.hd::parse_source -> feature=specs/features/honest-test.feature::parse_source returns a recovered Python root for malformed source -> test=python/honest-test/conformance/probe_parse_source_recovery.py::probe_parse_source_recovery
# inherits: hd=python/honest-test/honest-test.hd::parse_source -> feature=specs/features/honest-test.feature::parse_source returns a Python root for UTF-8 source -> test=python/honest-test/conformance/probe_parse_source_utf8.py::probe_parse_source_utf8
# inherits: hd=python/honest-test/honest-test.hd::parse_source -> feature=specs/features/honest-test.feature::parse_source parses one source file with tree-sitter -> test=python/honest-test/conformance/probe_parse_source.py::probe_parse_source
# hd: parse_source
def parse_source(source):
    """Parse one source file's text with tree-sitter and return the root node (sections
    2, 9.6). tree-sitter builds error nodes for malformed input rather than failing, so
    this returns a node, never a fault."""
    return parse_root_node(source.encode("utf-8"), "python")


# inherits: hd=python/honest-test/honest-test.hd::extract_predicates -> feature=specs/features/honest-test.feature::extract_predicates returns the node of each recognizer predicate -> test=python/honest-test/conformance/probe_extract_predicates.py::probe_extract_predicates
# hd: extract_predicates
def extract_predicates(tree):
    """Return the function_definition node of each @recognizer-marked predicate (section
    2). A plain function and a @link are not recognizers and are excluded; a file with no
    recognizer yields the empty list."""
    # inherits: hd=python/honest-test/honest-test.hd::_decorator_names -> feature=specs/features/honest-test.feature::_decorator_names extracts the names of parsed predicate decorators -> test=python/honest-test/conformance/probe_extract_predicates.py::probe_extract_predicates
    # hd: _decorator_names
    def _decorator_names(decorated):
        decorators = filter(lambda c: c.type == "decorator", decorated.children)
        targets = map(lambda d: next(filter(lambda n: n.type == "identifier", d.children), None), decorators)
        return set(n.text.decode("utf-8") for n in filter(lambda n: n is not None, targets))

    decorated = filter(lambda n: n.type == "decorated_definition", walk(tree))
    recognizers = filter(lambda d: "recognizer" in _decorator_names(d), decorated)
    bodies = map(lambda d: next(filter(lambda c: c.type == "function_definition", d.children), None), recognizers)
    return list(filter(lambda n: n is not None, bodies))


# inherits: hd=python/honest-test/honest-test.hd::resolve_supplied_config -> feature=specs/features/honest-test.feature::resolve_supplied_config reshapes the decoded table into the supplied-values record -> test=python/honest-test/conformance/probe_resolve_supplied_config.py::probe_resolve_supplied_config
# hd: resolve_supplied_config
def resolve_supplied_config(table):
    """Reshape the decoded honest-test.toml table into a SuppliedConfig (sections 3.6, 10):
    a map from each predicate name under [predicates] to its SuppliedEntry. Non-predicate
    sections do not leak in; a table declaring no predicates resolves to the empty map."""
    # inherits: hd=python/honest-test/honest-test.hd::_entry -> feature=specs/features/honest-test.feature::_entry reshapes one supplied predicate configuration -> test=python/honest-test/conformance/probe_resolve_supplied_config.py::probe_resolve_supplied_config
    # hd: _entry
    def _entry(config):
        return {
            "valid": _read_or(config, "valid", []),
            "invalid": _read_or(config, "invalid", []),
            "strategy": _read_or(config, "strategy", "supplied_only"),
            **{key: config[key] for key in filter(config.__contains__, ("limit", "negative", "float"))},
        }

    predicates = _read_or(table, "predicates", {})
    return {name: _entry(config) for name, config in predicates.items()}


# inherits: hd=python/honest-test/honest-test.hd::read_numeric_inventory -> feature=specs/features/honest-test.feature::read_numeric_inventory refuses a host decode or shifted rendering failure -> test=python/honest-test/conformance/probe_numeric_generation_refusal.py::probe_numeric_generation_refusal
# hd: read_numeric_inventory
def read_numeric_inventory(root):
    return _convert_numbers(_numeric_steps(root))


# inherits: hd=python/honest-test/honest-test.hd::_numeric_refusal -> feature=python/honest-test/features/honest-test.feature::_numeric_refusal identifies the refused token -> test=python/honest-test/conformance/probe_numeric_generation_refusal.py::probe_numeric_generation_refusal
# hd: _numeric_refusal
def _numeric_refusal(cause, node, token):
    return {
        "numeric_cause": cause,
        "problem": f"Python {cause} at UTF-8 bytes {node.start_byte}:{node.end_byte} for {token!r}",
        "remedy": "Use a numeric literal whose value and shifts the Python interpreter can convert.",
    }


# inherits: hd=python/honest-test/honest-test.hd::_numeric_steps -> feature=python/honest-test/features/honest-test.feature::_numeric_steps requests decimal shifts in order -> test=python/honest-test/conformance/probe_numeric_generation_refusal.py::probe_numeric_generation_refusal
# hd: _numeric_steps
def _numeric_steps(root):
    inventory = {}
    match root.has_error:
        case True:
            return inventory

    nodes = filter(lambda node: node.type in {"integer", "float"}, walk(root))
    tokens = ((node, node.text.decode("utf-8")) for node in nodes)
    for node, token in filter(lambda pair: not pair[1].endswith(("j", "J")), tokens):
        integer = node.type == "integer"
        base = _choose(token[:2].lower() in ("0x", "0o", "0b"), 0, 10)
        value = yield _choose(integer, (int, (token, base)), (float, (token,)))
        match value:
            case None:
                return _numeric_refusal("numeric_decode_refused", node, token)
        shifts = (value - 1, value + 1)
        eligible = _choose(integer, shifts, filter(lambda shifted: math.isfinite(shifted) and shifted != value, shifts))
        replacements = []
        for shifted in eligible:
            rendered = yield str, (shifted,)
            match rendered:
                case None:
                    return _numeric_refusal("numeric_render_refused", node, token)
            replacements.append(_choose(shifted < 0, f"({rendered})", rendered))
        inventory[node.start_byte] = {"value": value, "replacements": replacements}
    return inventory


# inherits: hd=python/honest-test/honest-test.hd::_convert_numbers -> feature=python/honest-test/features/honest-test.feature::_convert_numbers observes interpreter conversion limits -> test=python/honest-test/conformance/probe_numeric_generation_refusal.py::probe_numeric_generation_refusal
# hd: _convert_numbers
def _convert_numbers(steps):
    result = None
    while True:
        try:
            convert, arguments = steps.send(result)
        except StopIteration as completed:
            return completed.value
        try:
            result = convert(*arguments)
        except _CONVERSION_ERRORS:
            result = None


# inherits: hd=python/honest-test/honest-test.hd::_number_mutants -> feature=specs/features/honest-test.feature::_number_mutants shifts hexadecimal octal and binary tokens -> test=python/honest-test/conformance/probe_number_mutants_bases.py::run
# inherits: hd=python/honest-test/honest-test.hd::_number_mutants -> feature=specs/features/honest-test.feature::_number_mutants keeps decimal token spans separate from unary signs -> test=python/honest-test/conformance/probe_number_mutants_decimal.py::run
# inherits: hd=python/honest-test/honest-test.hd::_number_mutants -> feature=specs/features/honest-test.feature::_number_mutants skips imaginary tokens and preserves integer order -> test=python/honest-test/conformance/probe_number_mutants_imaginary.py::run
# inherits: hd=python/honest-test/honest-test.hd::_number_mutants -> feature=specs/features/honest-test.feature::_number_mutants preserves precedence and emits both meaningful real shifts -> test=python/honest-test/conformance/probe_operator_families.py::probe_number_directions
# hd: _number_mutants
def _number_mutants(root, numbers):
    """Emit lower and upper neighbors of each finite real numeric token."""
    return [
        _mutant(node, "number_shift", replacement)
        for node in filter(lambda item: item.start_byte in numbers and item.type in {"integer", "float"}, walk(root))
        for replacement in numbers[node.start_byte]["replacements"]
    ]


# inherits: hd=python/honest-test/honest-test.hd::_boolean_mutants -> feature=specs/features/honest-test.feature::_boolean_mutants flips only operator tokens in source order -> test=python/honest-test/conformance/probe_boolean_mutants_operator_tokens.py::probe_boolean_mutants_operator_tokens
# inherits: hd=python/honest-test/honest-test.hd::_boolean_mutants -> feature=specs/features/honest-test.feature::_boolean_mutants returns no flips for operator words in strings and comments -> test=python/honest-test/conformance/probe_boolean_mutants_no_tokens.py::probe_boolean_mutants_no_tokens
# inherits: hd=python/honest-test/honest-test.hd::_boolean_mutants -> feature=specs/features/honest-test.feature::_boolean_mutants removes parsed negation and negates complete condition fields -> test=python/honest-test/conformance/probe_operator_families.py::probe_predicate_negation
# hd: _boolean_mutants
def _boolean_mutants(root):
    """Flip Boolean tokens and negate complete parsed condition fields."""
    flip = {"and": "or", "or": "and", "not": ""}
    mutants = []
    for node in walk(root):
        match node.type in flip and node.parent.type in {"boolean_operator", "not_operator"}:
            case True:
                mutants.append(_mutant(node, "condition_flip", flip[node.type]))
        match node.type:
            case "if_statement" | "elif_clause" | "while_statement":
                condition = node.child_by_field_name("condition")
            case "assert_statement" | "if_clause":
                condition = next(filter(lambda child: child.type != "comment", node.named_children))
            case "conditional_expression":
                children = list(filter(lambda child: child.type != "comment", node.named_children))
                condition = children[1]
            case _:
                condition = None
        match condition is not None and condition.type != "not_operator":
            case True:
                mutants.append(_mutant(condition, "condition_flip", f"not ({condition.text.decode('utf-8')})"))
    return mutants


# inherits: hd=python/honest-test/honest-test.hd::_membership_mutants -> feature=specs/features/honest-test.feature::_membership_mutants flips each chained membership token independently -> test=python/honest-test/conformance/probe_membership_mutants_chain.py::probe_membership_mutants_chain
# inherits: hd=python/honest-test/honest-test.hd::_membership_mutants -> feature=specs/features/honest-test.feature::_membership_mutants preserves the raw span of a spaced not in token -> test=python/honest-test/conformance/probe_membership_mutants_spaced.py::probe_membership_mutants_spaced
# inherits: hd=python/honest-test/honest-test.hd::_membership_mutants -> feature=specs/features/honest-test.feature::_membership_mutants ignores iterator syntax strings and comments -> test=python/honest-test/conformance/probe_membership_mutants_exclusions.py::probe_membership_mutants_exclusions
# hd: _membership_mutants
def _membership_mutants(root):
    """Flip each membership comparison token at its original span."""
    flip = {"in": "not in", "not in": "in"}
    operators = filter(
        lambda node: node.type in flip and node.parent.type == "comparison_operator",
        walk(root),
    )
    return [_mutant(operator, "membership_change", flip[operator.type]) for operator in operators]


# inherits: hd=python/honest-test/honest-test.hd::_result_mutants -> feature=specs/features/honest-test.feature::_result_mutants swaps only verified legacy constructor bindings -> test=python/honest-test/conformance/probe_operator_families.py::probe_result_pair
# hd: _result_mutants
def _result_mutants(root):
    """Swap directly called paired imports only when all occurrences are accounted for."""
    imports = filter(lambda node: node.type == "import_from_statement", root.named_children)
    imports = list(filter(lambda node: node.child_by_field_name("module_name").text == b"honest_type.types", imports))
    names = [(entry, row.end_byte) for row in imports for entry in row.children_by_field_name("name")]
    bindings = {}
    for entry, end in names:
        match entry.type:
            case "aliased_import":
                original = entry.child_by_field_name("name").text
                local = entry.child_by_field_name("alias").text
            case _:
                original = entry.text
                local = original
        match original in {b"ok", b"err"}:
            case True:
                bindings.setdefault(original, []).append((local, entry, end))
    match bindings.get(b"ok"), bindings.get(b"err"):
        case [(ok, ok_entry, ok_end)], [(err, err_entry, err_end)]:
            names = {ok: err, err: ok}
        case _:
            return []

    bound_after = max(ok_end, err_end)
    trusted = (ok_entry, err_entry)
    candidates = []
    for node in walk(root):
        match node.type:
            case "wildcard_import":
                return []
            case "identifier":
                # Includes imports, qualified references and indirect calls.
                match node.text in {b"exec", b"eval", b"globals", b"locals", b"vars"}:
                    case True:
                        return []

                match node.text in names and not any(row.start_byte <= node.start_byte and node.end_byte <= row.end_byte for row in trusted):
                    case True:
                        parent = node.parent
                        match parent.child_by_field_name("function") == node:
                            case True:
                                match node.start_byte >= bound_after:
                                    case True:
                                        candidates.append(_mutant(node, "result_swap", names[node.text].decode("utf-8")))
                            case _:
                                return []
    return candidates


# inherits: hd=python/honest-test/honest-test.hd::_removal_mutants -> feature=specs/features/honest-test.feature::_removal_mutants deletes complete parser-bound statements and arms -> test=python/honest-test/conformance/probe_operator_families.py::probe_clause_deletion
# inherits: hd=python/honest-test/honest-test.hd::_removal_mutants -> feature=specs/features/honest-test.feature::_removal_mutants adopts the executable planner without changing legacy candidates -> test=python/honest-test/conformance/probe_removal_adoption.py::probe_removal_adoption
# hd: _removal_mutants
def _removal_mutants(root):
    """Retain complete executable sites whose replacement still parses."""
    source = root.text
    source_digest = digest_source(source)
    changes = []
    for site in filter(lambda node: node.is_named, walk(root)):
        parent = site.parent
        match parent is None or site.is_extra or site.type == "case_clause":
            case True:
                continue
        match parent.type == "block" or site.type in {"elif_clause", "else_clause"}:
            case False:
                continue
        match site.type == "expression_statement" and any(child.type == "string" for child in site.named_children):
            case True:
                continue
        sole = parent.type == "block" and sum(not node.is_extra for node in parent.named_children) == 1
        start, end = site.start_byte - root.start_byte, site.end_byte - root.start_byte
        adjacent = filter(lambda node: node is not None, (site.prev_sibling, site.next_sibling))
        legacy_arm = site.type == "else_clause" and parent.type != "if_statement"
        match legacy_arm or any(node.type == ";" for node in adjacent):
            case True:
                replacement = _choose(sole, "pass", "")
                changed = source[:start] + replacement.encode("utf-8") + source[end:]
            case _:
                kind = _choose(parent.type == "if_statement", "alternative_arm",
                               _choose(sole, "sole_statement", "statement_with_siblings"))
                removal = remove_executable(source, {
                    "source_digest": source_digest,
                    "start_byte": start,
                    "end_byte": end,
                    "text": site.text.decode("utf-8"),
                    "site": kind,
                })
                match "reason" in removal:
                    case True:
                        continue
                changed = removal["source"]
                replacement = removal["replacement"]
        match parse_root_node(changed, "python").has_error:
            case False:
                changes.append(_mutant(site, "line_removal", replacement))
    return changes


# inherits: hd=python/honest-test/honest-test.hd::_sibling_key_mutants -> feature=specs/features/honest-test.feature::_sibling_key_mutants swaps only unequal keys belonging to the same dictionary -> test=python/honest-test/conformance/probe_operator_families.py::probe_sibling_keys
# hd: _sibling_key_mutants
def _sibling_key_mutants(root, numbers):
    """Swap unequal statically comparable keys without changing their values."""
    changes = []
    for dictionary in filter(lambda node: node.type == "dictionary", walk(root)):
        pairs = filter(lambda child: child.type == "pair", dictionary.named_children)
        nodes = (child.child_by_field_name("key") for child in pairs)
        resolved = ((node, _literal_key(node, numbers)) for node in nodes)
        keys = [(node, value) for node, [value] in filter(lambda pair: bool(pair[1]), resolved)]
        for site, value in keys:
            for sibling, _ in filter(lambda pair: value != pair[1], keys):
                changes.append(_mutant(site, "membership_change", sibling.text.decode("utf-8")))
    return changes


# inherits: hd=python/honest-test/honest-test.hd::_literal_key -> feature=specs/features/honest-test.feature::_literal_key resolves comparable literal key values -> test=python/honest-test/conformance/probe_operator_families.py::probe_sibling_keys
# hd: _literal_key
def _literal_key(node, numbers):
    """Distinguish a recognized literal carrying None from an unknown key."""
    match node.type:
        case "integer" | "float":
            return _pick(
                node.start_byte in numbers,
                lambda: [numbers[node.start_byte]["value"]],
                lambda: [],
            )
        case "true":
            return [True]
        case "false":
            return [False]
        case "none":
            return [None]
        case "string":
            start, *body, _ = node.named_children
            prefix = start.text.rstrip(b"\"'").lower()
            match prefix in {b"", b"r", b"u"} and not any(
                part.type == "escape_sequence" for part in walk(node)
            ):
                case True:
                    return [b"".join(map(lambda part: part.text, body)).decode("utf-8")]
            return []
        case _:
            return []


# inherits: hd=python/honest-test/honest-test.hd::_unique_edits -> feature=specs/features/honest-test.feature::_unique_edits groups byte-identical edits within one parsed source -> test=python/honest-test/conformance/probe_operator_families.py::probe_unique_inventory
# hd: _unique_edits
def _unique_edits(changes):
    """Keep the primary label and the distinct additional kinds for each exact edit."""
    groups = {}
    for change in filter(lambda row: row["original"] != row["replacement"], changes):
        key = change["location"], change["original"], change["replacement"]
        primary = groups.setdefault(key, dict(change))
        kind = change["change_kind"]
        match primary["change_kind"] != kind:
            case True:
                kinds = primary.setdefault("operator_kinds", [primary["change_kind"]])
                match kind not in kinds:
                    case True:
                        kinds.append(kind)
    return list(groups.values())


# inherits: hd=python/honest-test/honest-test.hd::source_mutants -> feature=specs/features/honest-test.feature::source_mutants emits separate condition and membership changes in traversal order -> test=python/honest-test/conformance/probe_source_mutants_condition_membership.py::probe_source_mutants_condition_membership
# inherits: hd=python/honest-test/honest-test.hd::source_mutants -> feature=specs/features/honest-test.feature::source_mutants returns a fault for an unparseable root -> test=python/honest-test/conformance/probe_source_mutants_malformed.py::probe_source_mutants_malformed
# inherits: hd=python/honest-test/honest-test.hd::source_mutants -> feature=specs/features/honest-test.feature::source_mutants enumerates the declared mechanical changes -> test=python/honest-test/conformance/probe_source_mutants_mechanical.py::probe_source_mutants_mechanical
# hd: source_mutants
def source_mutants(root, numbers):
    """Generate the mechanical mutants of a parsed Python root, or return its parse fault."""
    # inherits: hd=python/honest-test/honest-test.hd::_comparison_mutants -> feature=specs/features/honest-test.feature::_comparison_mutants swaps parsed comparison tokens at their original spans -> test=python/honest-test/conformance/probe_source_mutants_mechanical.py::probe_source_mutants_mechanical
    # hd: _comparison_mutants
    def _comparison_mutants(root):
        operators = filter(lambda n: n.type in _SWAP, walk(root))
        return [_mutant(op, "comparison_swap", _SWAP[op.type]) for op in operators]

    # inherits: hd=python/honest-test/honest-test.hd::_constant_mutants -> feature=specs/features/honest-test.feature::_constant_mutants replaces parsed constant literals at their original spans -> test=python/honest-test/conformance/probe_mutate_source.py::probe_mutate_source
    # hd: _constant_mutants
    def _constant_mutants(root):
        literals = filter(lambda n: n.type in ("true", "false", "integer"), walk(root))
        replaceable = filter(lambda n: _read_or(_CONSTANTS, n.text.decode("utf-8"), None) is not None, literals)
        strings = filter(lambda n: n.type == "string", walk(root))
        return [_mutant(n, "constant_replace", _CONSTANTS[n.text.decode("utf-8")]) for n in replaceable] + [_mutant(s, "constant_replace", '""') for s in strings]

    # inherits: hd=python/honest-test/honest-test.hd::_all_mutants -> feature=specs/features/honest-test.feature::_all_mutants composes the seven operator families in their defined order -> test=python/honest-test/conformance/probe_mutate_source.py::probe_mutate_source
    # hd: _all_mutants
    def _all_mutants(root, evidence):
        return _unique_edits(
            _comparison_mutants(root) + _number_mutants(root, evidence) + _boolean_mutants(root)
            + _constant_mutants(root) + _result_mutants(root) + _removal_mutants(root)
            + _membership_mutants(root) + _sibling_key_mutants(root, evidence)
        )

    return _pick(
        root.has_error,
        lambda: {
            "problem": "the module source handed to the mutation engine does not parse",
            "remedy": "fix the source so tree-sitter can parse it, then regenerate the mutants",
        },
        lambda: _pick("numeric_cause" in numbers, lambda: numbers, lambda: _all_mutants(root, numbers)),
    )


# inherits: hd=python/honest-test/honest-test.hd::run_source_mutation -> feature=specs/features/honest-test.feature::run_source_mutation returns a fault for malformed source -> test=python/honest-test/conformance/probe_run_source_mutation_malformed.py::probe_run_source_mutation_malformed
# inherits: hd=python/honest-test/honest-test.hd::run_source_mutation -> feature=specs/features/honest-test.feature::run_source_mutation returns mutants for parseable source -> test=python/honest-test/conformance/probe_run_source_mutation_parseable.py::probe_run_source_mutation_parseable
# hd: run_source_mutation
def run_source_mutation(source):
    """Read the Python root and return its mutation findings."""
    root = parse_source(source)
    return source_mutants(root, _convert_numbers(_numeric_steps(root)))


# inherits: hd=python/honest-test/honest-test.hd::mutate_source -> feature=specs/features/honest-test.feature::mutate_source generates every mechanical mutant of the source -> test=python/honest-test/conformance/probe_mutate_source.py::probe_mutate_source
# hd: mutate_source
def mutate_source(source):
    """Return the mutations generated for the supplied source text."""
    return run_source_mutation(source)


# inherits: hd=python/honest-test/honest-test.hd::classify_mutant_result -> feature=specs/features/honest-test.feature::classify_mutant_result judges one mutant run against the baseline -> test=python/honest-test/conformance/probe_classify_mutant_result.py::probe_classify_mutant_result
# hd: classify_mutant_result
def classify_mutant_result(baseline_output, mutant_output, completed):
    """Judge one mutant run against the baseline (section 9.6): undecided when the run did
    not complete within its bound (and undecided dominates), survived when the output is
    identical to the baseline, caught when it differs."""
    return _pick(
        not completed,
        lambda: {"verdict": "undecided", "reason": "the mutant run hit its time or memory bound and produced no verdict"},
        lambda: _pick(
            mutant_output == baseline_output,
            lambda: {"verdict": "survived", "reason": "the completed observation matches the baseline"},
            lambda: {"verdict": "caught", "reason": ""},
        ),
    )
