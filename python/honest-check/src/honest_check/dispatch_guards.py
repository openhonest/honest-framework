"""Prove that a dispatch-table key is present on every path to the read."""

from honest_parse import walk

from ._util import choose, pick
from .bindings import module_dict_literals
from .diagnostics import diagnostic
from .nodes import _field, _text


def _subscript_key(sub):
    value = _field(sub, "value")
    others = list(filter(lambda c: c != value, sub.named_children))
    return pick(len(others) == 0, lambda: None, lambda: others[0])


def _is_open_dispatch(sub, dict_names):
    value = _field(sub, "value")
    key = _subscript_key(sub)
    return bool(
        value is not None
        and value.type == "identifier"
        and value.text.decode("utf-8") in dict_names
        and key is not None
        and key.type == "identifier"
    )


# A proof state is the set of answers, over the paths that reach a point, to "is this key proved a
# member of this table?". An empty set is a point no path reaches. A read is safe only on {True}.
_UNPROVED = frozenset({False})
_UNREACHED = frozenset()
# A node of one of these types can run other code or rebind a name, so no proof survives it.
_EFFECT_TYPES = {"call", "await", "yield", "delete_statement", "import_statement", "import_from_statement", "decorated_definition", "class_definition"}
# The field that names what each of these node types binds.
_BINDING_TYPES = {"assignment", "augmented_assignment", "named_expression", "as_pattern", "case_pattern", "function_definition"}
_SCOPE_TYPES = {"function_definition", "lambda", "class_definition", "list_comprehension", "set_comprehension", "dictionary_comprehension", "generator_expression"}


def _lost(state):
    return pick(len(state) == 0, lambda: _UNREACHED, lambda: _UNPROVED)


def _contains(node, other):
    return node.start_byte <= other.start_byte and other.end_byte <= node.end_byte


def _bound_part(node):
    match node.type:
        case "assignment" | "augmented_assignment":
            return _field(node, "left")
        case "named_expression" | "function_definition":
            return _field(node, "name")
        case "as_pattern":
            return _field(node, "alias")
        case _:
            return node


def _binds(node, names):
    match node.type in _BINDING_TYPES:
        case False:
            return False
    return any(part.type == "identifier" and _text(part) in names for part in walk(_bound_part(node)))


def _disturbs(node, names, read):
    """True when evaluating node can change the answer before read is evaluated. A node that
    encloses the read runs after it, so it does not count."""
    parts = filter(lambda part: part.is_named and (read is None or not _contains(part, read)), walk(node))
    return any(part.type in _EFFECT_TYPES or _binds(part, names) for part in parts)


def _after(node, state, names):
    return pick(_disturbs(node, names, None), lambda: _lost(state), lambda: state)


def _seen_in(node, state, names, read):
    """The state the read sees when it sits in the expression or simple statement node."""
    match node is not None and _contains(node, read):
        case False:
            return _UNREACHED
    return pick(_disturbs(node, names, read), lambda: _lost(state), lambda: state)


def _member_sense(condition, key, table):
    """For the exact test `key in table` the truth value that means member; for `key not in
    table` the other one; None for any other expression."""
    match condition.type == "comparison_operator":
        case False:
            return None
    operands = [(part.type, _text(part)) for part in condition.named_children]
    match operands == [("identifier", key), ("identifier", table)]:
        case False:
            return None
    operators = tuple(part.type for part in filter(lambda part: not part.is_named, condition.children))
    match operators:
        case ("in",):
            return True
        case ("not in",):
            return False
        case _:
            return None


def _flow_block(block, state, key, table, read):
    """(state on leaving block, states the read saw inside it)."""
    seen = _UNREACHED
    for statement in filter(lambda part: part.type != "comment", block.named_children):
        state, found = _flow_statement(statement, state, key, table, read)
        seen = seen | found
    return state, seen


def _flow_branches(clauses, state, key, table, read):
    """An if, its elif clauses and its else, as (condition, body) pairs; a condition of None
    is the else."""
    match clauses:
        case []:
            return state, _UNREACHED
    condition, body = clauses[0]
    match condition:
        case None:
            return _flow_block(body, state, key, table, read)
    sense = _member_sense(condition, key, table)
    match sense:
        case None:
            taken = other = _after(condition, state, {key, table})
        case _:
            member = pick(len(state) == 0, lambda: _UNREACHED, lambda: frozenset({True}))
            taken, other = choose(sense, (member, _lost(state)), (_lost(state), member))
    here = _seen_in(condition, state, {key, table}, read)
    taken_exit, taken_seen = _flow_block(body, taken, key, table, read)
    rest_exit, rest_seen = _flow_branches(clauses[1:], other, key, table, read)
    return taken_exit | rest_exit, here | taken_seen | rest_seen


def _if_clauses(statement):
    first = (_field(statement, "condition"), _field(statement, "consequence"))
    others = filter(lambda part: part.type in {"elif_clause", "else_clause"}, statement.named_children)
    return [first] + [(_field(part, "condition"), _field(part, "consequence") or _field(part, "body")) for part in others]


def _arm(clause):
    patterns = [_text(part) for part in filter(lambda part: part.type == "case_pattern", clause.named_children)]
    return {"pattern": pick(len(patterns) == 1, lambda: patterns[0], lambda: None), "guard": _field(clause, "guard"), "body": _field(clause, "consequence")}


# The truth values of the membership test that each literal arm of a guarding match takes.
_ARM_VALUES = {"True": frozenset({True}), "False": frozenset({False}), "_": frozenset({True, False})}


def _flow_match(statement, state, key, table, read):
    names = {key, table}
    subjects = list(filter(lambda part: part.type not in {"block", "comment"}, statement.named_children))
    arms = [_arm(part) for part in filter(lambda part: part.type == "case_clause", _field(statement, "body").named_children)]
    sense = pick(len(subjects) == 1, lambda: _member_sense(subjects[0], key, table), lambda: None)
    plain = all(arm["guard"] is None and arm["pattern"] in _ARM_VALUES for arm in arms)
    seen = frozenset().union(*(_seen_in(subject, state, names, read) for subject in subjects))
    exits = _UNREACHED
    match sense is not None and plain:
        case True:
            remaining = frozenset({True, False})
            for arm in arms:
                taken = remaining & _ARM_VALUES[arm["pattern"]]
                remaining = remaining - taken
                entry = pick(len(state) == 0, lambda: _UNREACHED, lambda: frozenset(value == sense for value in taken))
                left, found = _flow_block(arm["body"], entry, key, table, read)
                exits, seen = exits | left, seen | found
            unmatched = pick(len(state) == 0, lambda: _UNREACHED, lambda: frozenset(value == sense for value in remaining))
            return exits | unmatched, seen
    for subject in subjects:
        state = _after(subject, state, names)
    for clause in filter(lambda part: part.type == "case_clause", _field(statement, "body").named_children):
        for part in filter(lambda part: part.type not in {"block", "comment"}, clause.named_children):
            seen = seen | _seen_in(part, state, names, read)
            state = _after(part, state, names)
        left, found = _flow_block(_field(clause, "consequence"), state, key, table, read)
        exits, seen = exits | left, seen | found
    covered = any(arm["pattern"] == "_" and arm["guard"] is None for arm in arms)
    return exits | choose(covered, _UNREACHED, state), seen


def _flow_unresolved(statement, state, key, table, read):
    """A loop, try or with statement. A proof survives into a try body only; none survives
    the statement."""
    protected_body = choose(statement.type == "try_statement", _field(statement, "body"), None)
    blocks = filter(lambda part: part.type == "block", walk(statement))
    outer = filter(lambda block: block.parent == statement or block.parent.parent == statement, blocks)
    seen = _UNREACHED
    for block in outer:
        entry = choose(block == protected_body, state, _lost(state))
        _, found = _flow_block(block, entry, key, table, read)
        seen = seen | found
    headers = filter(lambda part: part.type != "block" and not part.type.endswith("_clause"), statement.named_children)
    for header in headers:
        seen = seen | _seen_in(header, _lost(state), {key, table}, read)
    return _lost(state), seen


def _flow_statement(statement, state, key, table, read):
    match statement.type:
        case "if_statement":
            return _flow_branches(_if_clauses(statement), state, key, table, read)
        case "match_statement":
            return _flow_match(statement, state, key, table, read)
        case "for_statement" | "while_statement" | "try_statement" | "with_statement":
            return _flow_unresolved(statement, state, key, table, read)
        case "function_definition":
            # Its body runs later, if at all, so nothing in it proves or disturbs this path.
            return pick(_binds(statement, {key, table}), lambda: _lost(state), lambda: state), _UNREACHED
        case "return_statement" | "raise_statement" | "break_statement" | "continue_statement":
            return _UNREACHED, _seen_in(statement, state, {key, table}, read)
        case _:
            return _after(statement, state, {key, table}), _seen_in(statement, state, {key, table}, read)


def _scope_of(node):
    parent = node.parent
    match parent is None or parent.type in _SCOPE_TYPES:
        case True:
            return parent
    return _scope_of(parent)


# hd: _guarded_read
def _guarded_read(ctx, read):
    scope = _scope_of(read)
    match scope is not None and scope.type == "function_definition":
        case False:
            return False
    key, table = _text(_subscript_key(read)), _text(_field(read, "value"))
    _, seen = _flow_block(_field(scope, "body"), _UNPROVED, key, table, read)
    return seen == frozenset({True})


# inherits: hd=python/honest-check/honest-check.hd::_hc_p020 -> feature=specs/features/honest-check.feature::_hc_p020 accepts a declared miss outcome that names neither the key nor the table -> test=python/honest-check/conformance/probe_hc_p020_declared_miss.py::probe_hc_p020_declared_miss
# inherits: hd=python/honest-check/honest-check.hd::_hc_p020 -> feature=specs/features/honest-check.feature::_hc_p020 rejects a read after the proof is invalidated -> test=python/honest-check/conformance/probe_hc_p020_invalidated.py::probe_hc_p020_invalidated
# inherits: hd=python/honest-check/honest-check.hd::_hc_p020 -> feature=specs/features/honest-check.feature::_hc_p020 accepts a read after a match whose False arm raises -> test=python/honest-check/conformance/probe_hc_p020_match_false_raises.py::probe_hc_p020_match_false_raises
# inherits: hd=python/honest-check/honest-check.hd::_hc_p020 -> feature=specs/features/honest-check.feature::_hc_p020 accepts a read inside the member branch whatever the miss returns -> test=python/honest-check/conformance/probe_hc_p020_member_branch.py::probe_hc_p020_member_branch
# inherits: hd=python/honest-check/honest-check.hd::_hc_p020 -> feature=specs/features/honest-check.feature::_hc_p020 rejects a miss that reaches the read -> test=python/honest-check/conformance/probe_hc_p020_miss_reaches_read.py::probe_hc_p020_miss_reaches_read
# inherits: hd=python/honest-check/honest-check.hd::_hc_p020 -> feature=specs/features/honest-check.feature::_hc_p020 rejects forms that are not guards -> test=python/honest-check/conformance/probe_hc_p020_not_a_guard.py::probe_hc_p020_not_a_guard
# inherits: hd=python/honest-check/honest-check.hd::_hc_p020 -> feature=specs/features/honest-check.feature::_hc_p020 accepts a read after a not-in guard that raises -> test=python/honest-check/conformance/probe_hc_p020_not_in_raises.py::probe_hc_p020_not_in_raises
# inherits: hd=python/honest-check/honest-check.hd::_hc_p020 -> feature=specs/features/honest-check.feature::_hc_p020 exempts only the proved read in a function -> test=python/honest-check/conformance/probe_hc_p020_one_read_only.py::probe_hc_p020_one_read_only
# inherits: hd=python/honest-check/honest-check.hd::_hc_p020 -> feature=specs/features/honest-check.feature::_hc_p020 rejects a guard that does not reach the read -> test=python/honest-check/conformance/probe_hc_p020_unreaching_guard.py::probe_hc_p020_unreaching_guard
# inherits: hd=python/honest-check/honest-check.hd::_hc_p020 -> feature=specs/features/honest-check.feature::_hc_p020 rejects a guard on an unrelated key or table -> test=python/honest-check/conformance/probe_hc_p020_unrelated_guard.py::probe_hc_p020_unrelated_guard
# inherits: hd=python/honest-check/honest-check.hd::_hc_p020 -> feature=specs/features/honest-check.feature::_hc_p020 rejects a read on the wrong branch -> test=python/honest-check/conformance/probe_hc_p020_wrong_branch.py::probe_hc_p020_wrong_branch
def _hc_p020(ctx):
    dict_names = set(module_dict_literals(ctx).keys())
    subscripts = filter(lambda n: n.type == "subscript", ctx["nodes"])
    firing = filter(lambda s: _is_open_dispatch(s, dict_names) and not _guarded_read(ctx, s), subscripts)
    return [
        diagnostic(ctx, "HC-P020", "error", "dispatch-table subscript with a variable key raises a bare KeyError on a miss", s)
        for s in firing
    ]
