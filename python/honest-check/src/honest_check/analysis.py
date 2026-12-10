"""Purity, mutation and body-shape analysis (§4.2, §5.4, §HC008, §HC-P014). Each
reads structure off a node and answers data; the node kind keys a closed handler
table and every other decision is boolean algebra."""

import re, ast

from honest_parse import language_of, walk

from ._util import choose, pick, read_or
from .nodes import _field, _text, bare_or_final_name, literal_string, param_names

_IMMUTABLE_TYPES = {"integer", "float", "string", "true", "false", "none", "tuple"}


def is_immutable_value(node):
    """True when a value is provably immutable — a number, string, bool, None, a
    tuple literal, a negated immutable, or a frozenset(...) call (§5.4)."""
    return pick(
        node.type in _IMMUTABLE_TYPES,
        lambda: True,
        lambda: pick(
            node.type == "unary_operator",
            lambda: is_immutable_value(node.named_children[-1]),
            lambda: _is_frozenset_call(node),
        ),
    )


def _is_frozenset_call(node):
    return bool(
        node.type == "call"
        and bare_or_final_name(_field(node, "function")) == "frozenset"
    )


def _first_child(node):
    return next(iter(node.named_children), None)


def _left_identifier(assignment):
    left = _field(assignment, "left")
    return choose(left is not None and left.type == "identifier", left, None)

# inherits: hd=python/honest-check/honest-check.hd::module_mutable_globals -> feature=specs/features/honest-check.feature::module_mutable_globals skips a bare annotation and checks a later assignment normally -> test=python/honest-check/conformance/probe_module_mutable_globals_annotation.py::probe_module_mutable_globals_annotation
def module_mutable_globals(ctx):
    """The module-level names bound to a not-provably-immutable value — the impure
    globals (§5.4, §HC008). Imported and def/class names are never assignment
    targets, so they fall out."""
    top = ctx["root"].named_children
    expressions = filter(lambda s: s.type == "expression_statement", top)
    assignments = filter(
        lambda a: a is not None and a.type == "assignment",
        map(_first_child, expressions),
    )
    mutable = filter(
        lambda a: _left_identifier(a) is not None and (right := _field(a, "right")) is not None
        and not is_immutable_value(right),
        assignments,
    )
    return set(map(lambda a: _left_identifier(a).text.decode("utf-8"), mutable))


def _all_param_names(fdef):
    params = _field(fdef, "parameters")
    children = pick(params is None, lambda: [], lambda: list(params.named_children))
    out = []
    for param in children:
        out.extend(param_names(param))
    return out


def _assigned_in(node):
    names = set()
    assignment = choose(node.type == "assignment", node, None)
    left = _field(assignment, "left")
    names.update(
        pick(
            left is not None and left.type == "identifier",
            lambda: {left.text.decode("utf-8")},
            lambda: set(),
        )
    )
    for child in node.named_children:
        names.update(_assigned_in(child))
    return names


def link_locals(fdef, body):
    """The names local to a link — its parameters plus the names it assigns in its
    own body (§5.4)."""
    names = set(_all_param_names(fdef))
    for statement in body:
        names.update(_assigned_in(statement))
    return names


def _entry_matches(entry, text):
    return bool(
        entry == text
        or _prefix_star(entry, text)
        or _segment_match(entry, text)
    )


def _prefix_star(entry, text):
    return bool(
        entry.endswith("*")
        and not entry.endswith(".*")
        and text.startswith(entry[:-1])
    )


def _segment_match(entry, text):
    entry_segments = entry.split(".")
    text_segments = text.split(".")
    return bool(
        "*" in entry_segments
        and len(entry_segments) == len(text_segments)
        and all(
            e == "*" or e == t
            for e, t in zip(entry_segments, text_segments)
        )
    )


# inherits: hd=python/honest-check/honest-check.hd::watched -> feature=specs/features/honest-check.feature::watched -> test=python/honest-check/conformance/probe_watched.py::probe_watched
# inherits: hd=python/honest-check/honest-check.hd::watched -> feature=specs/features/honest-check.feature::watched resolves static JavaScript member names independent of spacing -> test=python/honest-check/conformance/probe_watched_javascript_members.py::probe_watched_javascript_members
# inherits: hd=python/honest-check/honest-check.hd::watched -> feature=specs/features/honest-check.feature::watched matches static Ruby methods and Go selectors -> test=python/honest-check/conformance/probe_p004_watched_ruby_go.py::probe_p004_watched_ruby_go
# hd: watched
def watched(target, watch):
    """Match the spelling of a call target or supplied read reference (§5.4)."""
    match target.type:
        case "subscript_expression":
            return False
    parts = []
    node = target
    static = True
    method = _field(target, "method")
    match target.type, method is not None:
        case "call", True:
            receiver = _field(target, "receiver")
            static = receiver is None or receiver.type in {"identifier", "constant"} or (
                receiver.type == "scope_resolution"
                and all(not piece.is_named or piece.type in {"scope_resolution", "constant"} for piece in walk(receiver))
            )
            prefix = "".join((_text(receiver) or "").split())
            parts = list(filter(bool, (_text(method), prefix)))
            node = None
        case "selector_expression", _:
            operand = _field(target, "operand")
            field = _field(target, "field")
            static = operand is not None and operand.type == "identifier" and field is not None
            parts = [_text(field), _text(operand)]
            node = None
        case "member_expression", _:
            node, parts, static = _watched_member_chain(target)
            static = static and node is not None and node.type == "identifier"
    match static:
        case False:
            return False
    text = ".".join(reversed(list(filter(bool, [*parts, _text(node)]))))
    return any(_entry_matches(entry, text) for entry in watch)


# inherits: hd=python/honest-check/honest-check.hd::_watched_member_chain -> feature=specs/features/honest-check.feature::_watched_member_chain follows static JavaScript member receivers -> test=python/honest-check/conformance/probe_watched_javascript_members.py::probe_watched_javascript_members
# hd: _watched_member_chain
def _watched_member_chain(node):
    match getattr(node, "type", None):
        case "member_expression":
            prop = _field(node, "property")
            root, parts, static = _watched_member_chain(_field(node, "object"))
            return root, [_text(prop), *parts], static and getattr(prop, "type", None) == "property_identifier"
        case _:
            return node, [], True


_CALL_TYPES = {"call", "call_expression"}
_PYTHON_WATCHED_READS = {"os.environ", "sys.argv", "sys.version", "sys.path", "__file__", "__name__"}
_JAVASCRIPT_WATCHED_READS = {"process.env", "process.argv", "process.pid", "process.platform", "process.version", "document.cookie"}


def _own_body_nodes(fdef):
    from .nodes import own_body

    return own_body(fdef)


# inherits: hd=python/honest-check/honest-check.hd::link_is_impure -> feature=specs/features/honest-check.feature::link_is_impure -> test=python/honest-check/conformance/probe_link_is_impure.py::probe_link_is_impure
# inherits: hd=python/honest-check/honest-check.hd::link_is_impure -> feature=specs/features/honest-check.feature::link_is_impure detects watched JavaScript calls and value reads -> test=python/honest-check/conformance/probe_link_is_impure_javascript.py::probe_link_is_impure_javascript
# hd: link_is_impure
def link_is_impure(ctx, fdef, watch, mutable_globals):
    """Find watched calls and reads or mutable global reads in the link's own body."""
    from .nodes import is_attribute_suffix, is_keyword_name

    body = _own_body_nodes(fdef)
    calls = filter(lambda n: n.type in _CALL_TYPES, body)
    hits_watch = any(_calls_watched(ctx, c, watch) for c in calls)
    reads_global = any(_reads_global(ctx, n, mutable_globals) for n in body)
    language = read_or(language_of(ctx["path"]), "ok", "python")
    read_entries = {"python": _PYTHON_WATCHED_READS, "javascript": _JAVASCRIPT_WATCHED_READS}
    read_nodes = {"python": {"attribute", "identifier"}, "javascript": {"member_expression"}}
    watched_reads = watch & read_or(read_entries, language, set())
    reference_types = read_or(read_nodes, language, set())
    references = filter(
        lambda node: watched_reads and node.type in reference_types
        and not is_attribute_suffix(node) and not is_keyword_name(node)
        and watched(node, watched_reads),
        body,
    )
    target_fields = {
        "assignment": "left",
        "for_statement": "left",
        "for_in_clause": "left",
        "named_expression": "name",
        "as_pattern": "alias",
        "aliased_import": "alias",
        "assignment_expression": "left",
        "for_in_statement": "left",
        "variable_declarator": "name",
    }
    wrappers = {
        "pattern_list", "tuple_pattern", "list_pattern", "list_splat_pattern", "as_pattern_target",
        "array_pattern", "object_pattern", "pair_pattern", "rest_pattern",
    }
    for reference in references:
        target, parent = _watched_read_owner(reference, wrappers)
        field = read_or(target_fields, parent.type, "")
        write_only = (
            parent.type in {"delete_statement", "global_statement", "nonlocal_statement"}
            or target == _field(parent, field)
            or (parent.type == "unary_expression" and _text(_field(parent, "operator")) == "delete")
        )
        match write_only:
            case False:
                return True
    return bool(hits_watch or reads_global or (language == "python" and _hc008_python_conditional(ctx, fdef, watch)))


# inherits: hd=python/honest-check/honest-check.hd::_watched_read_owner -> feature=specs/features/honest-check.feature::_watched_read_owner finds the owner of a wrapped watch reference -> test=python/honest-check/conformance/probe_link_is_impure.py::probe_link_is_impure
# hd: _watched_read_owner
def _watched_read_owner(target, wrappers):
    parent = target.parent
    return pick(parent.type in wrappers, lambda: _watched_read_owner(parent, wrappers), lambda: (target, parent))


def _calls_watched(ctx, call_node, watch):
    func = _field(call_node, "function")
    return pick(func is None, lambda: False, lambda: watched(func, watch))


def _reads_global(ctx, node, mutable_globals):
    from .nodes import is_attribute_suffix, is_keyword_name

    return bool(
        node.type == "identifier"
        and node.text.decode("utf-8") in mutable_globals
        and not is_attribute_suffix(node)
        and not is_keyword_name(node)
    )


def local_function_links(ctx):
    """Each file-local function mapped to whether it carries a @link decorator
    (§4.2, HC001)."""
    from .decorators import has_decorator as _has

    functions = filter(
        lambda n: n.type == "function_definition",
        ctx["root"].named_children
        + _decorated_functions(ctx),
    )
    return {
        _field(fdef, "name").text.decode("utf-8"): _has(ctx, fdef, "link")
        for fdef in functions
    }


def _decorated_functions(ctx):
    decorated = filter(
        lambda n: n.type == "decorated_definition", ctx["root"].named_children
    )
    inner = map(
        lambda d: next(
            filter(lambda c: c.type == "function_definition", d.named_children), None
        ),
        decorated,
    )
    return [f for f in filter(lambda f: f is not None, inner)]


def _signature(node):
    return choose(
        node.type == "identifier",
        (node.type, node.text.decode("utf-8")),
        (node.type, tuple(_signature(c) for c in node.named_children)),
    )


def canonical_body(fdef):
    """A function body's structural signature with every literal blanked; an
    identifier keeps its name (§HC-P014)."""
    block = _field(fdef, "body")
    return pick(block is None, lambda: (), lambda: _signature(block))


def body_has_call(fdef):
    """True when a function's own body contains a call (§HC-P014)."""
    return any(n.type in _CALL_TYPES for n in _own_body_nodes(fdef))


def body_statement_count(fdef):
    """The count of statements in a function's own body, nested scopes counted as
    one and not descended into (§HC-P014)."""
    block = _field(fdef, "body")
    return pick(block is None, lambda: 0, lambda: len(block.named_children))


def longest_shared_run(ctx, calls_a, calls_b):
    """The length of the longest run of consecutive equivalent call names two
    sequences share (§HC-OR003)."""
    best = 0
    previous = [0] * (len(calls_b) + 1)
    for i in range(1, len(calls_a) + 1):
        current = [0] * (len(calls_b) + 1)
        for j in range(1, len(calls_b) + 1):
            current[j] = choose(calls_a[i - 1] == calls_b[j - 1], previous[j - 1] + 1, 0)
            best = max(best, current[j])
        previous = current
    return best


_EMPTY_CONSTRUCTORS = {"list", "dict", "set", "tuple", "frozenset"}
_PREFIXED_ZERO = re.compile(rb"0[xXoObB]_?0(?:_?0)*")
_DECIMAL_DIGITS = rb"[0-9](?:_?[0-9])*"
_DECIMAL_NUMBER = re.compile(
    rb"((?:" + _DECIMAL_DIGITS + rb"(?:\.(?:" + _DECIMAL_DIGITS + rb")?)?|\." + _DECIMAL_DIGITS
    + rb")(?:[eE][+-]?" + _DECIMAL_DIGITS + rb")?)[jJ]?"
)


# inherits: hd=python/honest-check/honest-check.hd::_number_is_zero -> feature=specs/features/honest-check.feature::_number_is_zero recognizes zero by literal value and syntax -> test=python/honest-check/conformance/probe_number_is_zero_numeric_zero.py::probe_number_is_zero_numeric_zero
# hd: _number_is_zero
def _number_is_zero(value):
    """Recognize Python zero-valued numeric literals under grouping and signs."""
    match getattr(value, "type", None):
        case "integer" | "float":
            raw = value.text
            decimal = _DECIMAL_NUMBER.fullmatch(raw)
            return _PREFIXED_ZERO.fullmatch(raw) is not None or (
                decimal is not None and float(decimal[1]) == 0.0
            )
        case "parenthesized_expression":
            expressions = list(filter(lambda child: child.type != "comment", value.named_children))
            return len(expressions) == 1 and _number_is_zero(expressions[0])
        case "unary_operator":
            sign = _text(_field(value, "operator"))
            return sign in {"+", "-"} and _number_is_zero(_field(value, "argument"))
        case _:
            return False


def _empty_container(value):
    return len(value.named_children) == 0


def _is_empty_constructor(value):
    name = bare_or_final_name(_field(value, "function"))
    args = _field(value, "arguments")
    count = len(getattr(args, "named_children", ()))
    return bool(name in _EMPTY_CONSTRUCTORS and count == 0)


_EMPTY_DEFAULT_HANDLERS = {
    "none": lambda v: True,
    "false": lambda v: True,
    "integer": _number_is_zero,
    "float": _number_is_zero,
    "string": lambda v: literal_string(v) == "",
    "list": _empty_container,
    "dictionary": _empty_container,
    "tuple": _empty_container,
    "parenthesized_expression": _number_is_zero,
    "unary_operator": _number_is_zero,
    "call": _is_empty_constructor,
}


def _default_false(value):
    return False


# inherits: hd=python/honest-check/honest-check.hd::is_empty_default -> feature=specs/features/honest-check.feature::is_empty_default accepts zero spellings and rejects nonzero defaults -> test=python/honest-check/conformance/probe_is_empty_default_numeric_zero.py::probe_is_empty_default_numeric_zero
# hd: is_empty_default
def is_empty_default(ctx, value):
    """True when a parameter default stands for absence — None, False, a zero
    number, an empty string, an empty container literal or an empty-constructor call
    (§HC-P015)."""
    return read_or(_EMPTY_DEFAULT_HANDLERS, value.type, _default_false)(value)


_NUMERIC_COERCERS = {"int", "float"}
_DIVISION_OPERATORS = {"/", "//"}


def _is_bare_numeric_call(node):
    return bool(
        node.type == "call"
        and bare_or_final_name(_field(node, "function")) in _NUMERIC_COERCERS
    )


def _operator_text(node):
    operator = _field(node, "operator")
    return pick(
        operator is None,
        lambda: "",
        lambda: operator.text.decode("utf-8"),
    )


def _is_division(node):
    return bool(node.type == "binary_operator" and _operator_text(node) in _DIVISION_OPERATORS)


def _risky_node(node):
    return bool(
        _is_bare_numeric_call(node)
        or node.type == "subscript"
        or _is_division(node)
    )


def predicate_is_risky(value):
    """True when a predicate's expression holds a node that throws on a non-matching
    input — a bare int()/float() call, a subscript, or a `/`//`//` division
    (§HC009)."""
    return any(_risky_node(n) for n in walk(value))


# HC008 conditional evidence: a value's resolved origin, literal member types,
# nondeterminism, and whether an expression contained a qualifying sink.
_HC008_UNKNOWN = ("", frozenset(), False, False)
_HC008_BUILTINS = {"hash", "id", "set", "frozenset", "str", "bytes"}
_HC008_LITERAL_NODES = {"integer", "float", "true", "false", "none"}
_HC008_VALUE_WRAPPERS = {
    "binary_operator",
    "interpolation", "keyword_argument",
}
_HC008_LOCAL_SCOPES = {
    "lambda",
    "list_comprehension", "set_comprehension", "dictionary_comprehension", "generator_expression",
}
_HC008_DIGESTS = {
    "new", "md5", "sha1", "sha224", "sha256", "sha384", "sha512",
    "sha3_224", "sha3_256", "sha3_384", "sha3_512", "shake_128", "shake_256", "blake2b", "blake2s",
}
_HC008_NONDETERMINISTIC_MODULES = {
    "random", "secrets", "uuid", "time", "datetime", "platform",
    "threading", "multiprocessing", "asyncio",
}
_HC008_NONDETERMINISTIC_CALLS = {
    "builtins.id", "getpass.getuser", "os.urandom", "os.getenv", "os.getlogin",
    "os.getpid", "os.getppid", "os.getcwd", "os.uname", "os.environ.get",
}


# inherits: hd=python/honest-check/honest-check.hd::_hc008_imports -> feature=specs/features/honest-check.feature::_hc008_imports resolves direct Python imports and shadowing -> test=python/honest-check/conformance/probe_hc008_python_provenance.py::probe_hc008_python_provenance
# hd: _hc008_imports
def _hc008_imports(root):
    names = {}
    for statement in root.named_children:
        match statement.type:
            case "import_statement" | "import_from_statement":
                match any(node.type == "wildcard_import" for node in statement.named_children):
                    case True:
                        names.clear()
                        names.update(dict.fromkeys(_HC008_BUILTINS, _HC008_UNKNOWN))
                module = _field(statement, "module_name")
                for node in statement.children_by_field_name("name"):
                    name = _text(_field(node, "name")) or _text(node)
                    alias = _text(_field(node, "alias"))
                    imported = choose(alias is not None, name, name.partition(".")[0])
                    origin = pick(module is None, lambda: imported, lambda: f"{_text(module)}.{name}")
                    names[alias or name.partition(".")[0]] = (origin, frozenset(), False, False)
            case "function_definition" | "class_definition" | "decorated_definition":
                definition = _field(statement, "definition") or statement
                names[_text(_field(definition, "name"))] = _HC008_UNKNOWN
            case _:
                names.update(dict.fromkeys(_assigned_in(statement), _HC008_UNKNOWN))
    return names


# inherits: hd=python/honest-check/honest-check.hd::_hc008_call_value -> feature=specs/features/honest-check.feature::_hc008_call_value computes the conditional effect of a resolved Python call -> test=python/honest-check/conformance/probe_hc008_python_provenance.py::probe_hc008_python_provenance
# hd: _hc008_call_value
def _hc008_call_value(receiver, args, inputs, watch):
    origin, _, dirty, _ = receiver
    module, _, function = origin.partition(".")
    named = list(filter(lambda arg: arg[0] != "keyword_argument", args))
    first = next(iter(named), _HC008_UNKNOWN)
    match origin:
        case "builtins.hash":
            mixed = first[0] in {"set", "frozenset"} and len(first[1]) >= 2
            return "", frozenset(), mixed, mixed
        case "builtins.set" | "builtins.frozenset":
            members = choose(first[0] in {"set", "frozenset", "sequence"}, first[1], frozenset())
            return function, members, first[2], False
        case "builtins.str" | "builtins.bytes":
            return choose(function == "str", "str", ""), frozenset(), first[2], False
        case "digest.hexdigest":
            return "", frozenset(), dirty, dirty
        case "str.encode":
            return "", frozenset(), dirty, False
    match module == "hashlib" and function in _HC008_DIGESTS:
        case True:
            position = int(function == "new")
            initial = next(iter(named[position:]), _HC008_UNKNOWN)
            keywords = filter(
                lambda item: item[0].type == "keyword_argument"
                and _text(_field(item[0], "name")) in {"data", "string"},
                zip(inputs, args),
            )
            return "digest", frozenset(), initial[2] or any(arg[2] for _, arg in keywords), False
    nondeterministic = (
        module in _HC008_NONDETERMINISTIC_MODULES or origin in _HC008_NONDETERMINISTIC_CALLS
    ) and any(_entry_matches(entry, origin.removeprefix("builtins.")) for entry in watch)
    return "", frozenset(), nondeterministic, False


# inherits: hd=python/honest-check/honest-check.hd::_hc008_expression -> feature=specs/features/honest-check.feature::_hc008_expression tracks Python expression evidence through supported syntax -> test=python/honest-check/conformance/probe_hc008_python_provenance.py::probe_hc008_python_provenance
# hd: _hc008_expression
def _hc008_expression(node, bindings, watch):
    match node.type:
        case "identifier":
            name = _text(node)
            fallback = choose(name in _HC008_BUILTINS, f"builtins.{name}", "")
            return read_or(bindings, name, (fallback, frozenset(), name in _PYTHON_WATCHED_READS, False))
        case "attribute":
            owner, _, dirty, hit = _hc008_expression(_field(node, "object"), bindings, watch)
            name = f"{owner}.{_text(_field(node, 'attribute'))}"
            return name, frozenset(), dirty or name in _PYTHON_WATCHED_READS, hit
        case "call":
            receiver = _hc008_expression(_field(node, "function"), bindings, watch)
            nodes = [n for arglist in node.children_by_field_name("arguments")
                     for n in filter(lambda item: item.type != "comment", arglist.named_children)]
            arguments = [_hc008_expression(child, bindings, watch) for child in nodes]
            value = _hc008_call_value(receiver, arguments, nodes, watch)
            return (*value[:3], value[3] or receiver[3] or any(arg[3] for arg in arguments))
    match node.type in _HC008_LOCAL_SCOPES:
        case True:
            return _HC008_UNKNOWN
    children = filter(lambda child: child.type != "comment", node.named_children)
    values = [_hc008_expression(child, bindings, watch) for child in children]
    tainted = any(value[2] for value in values)
    hit = any(value[3] for value in values)
    match node.type:
        case "set" | "list" | "tuple":
            known = all(value[0] == "literal" for value in values)
            constants = dict.fromkeys(item for value in filter(lambda info: info[0] == "literal", values)
                                      for item in value[1])
            members = choose(known, frozenset(type(item) for item in constants), frozenset())
            return choose(node.type == "set", "set", "sequence"), members, tainted, hit
        case "string":
            prefix = _text(node.named_children[0]).lower()
            match not prefix.startswith(("f", "rf")):
                case True:
                    return _hc008_literal_value(node, tainted, hit)
            return "str", frozenset(), tainted, hit
        case "concatenated_string":
            return "str", frozenset(), tainted, hit
        case "subscript":
            value = next(iter(values), _HC008_UNKNOWN)
            kind = choose(value[0] in {"os.environ", "sys.argv", "sys.path"}, "str", "")
            return kind, frozenset(), tainted, hit
        case "parenthesized_expression":
            return next(iter(values), _HC008_UNKNOWN)
        case "unary_operator":
            argument = _field(node, "argument")
            numeric = argument.type in {"integer", "float"} and _text(_field(node, "operator")) in {"+", "-"}
            return pick(numeric, lambda: _hc008_literal_value(node, False, hit),
                        lambda: ("", frozenset(), tainted, hit))
        case _:
            return pick(
                node.type in _HC008_LITERAL_NODES,
                lambda: _hc008_literal_value(node, False, hit),
                lambda: (node.type, frozenset(), tainted and node.type in _HC008_VALUE_WRAPPERS, hit),
            )


# inherits: hd=python/honest-check/honest-check.hd::_hc008_python_conditional -> feature=specs/features/honest-check.feature::_hc008_python_conditional detects conditional Python hash and digest calls in the link -> test=python/honest-check/conformance/probe_hc008_python_provenance.py::probe_hc008_python_provenance
# hd: _hc008_python_conditional
def _hc008_python_conditional(ctx, fdef, watch):
    body = _field(fdef, "body")
    bindings = _hc008_imports(ctx["root"])
    local = link_locals(fdef, body.named_children)
    for node in _own_body_nodes(fdef):
        match node.type:
            case "import_statement" | "import_from_statement" | "class_definition" | "function_definition" | "decorated_definition":
                local.update(_hc008_imports(node.parent))
            case "augmented_assignment" | "for_statement" | "named_expression" | "as_pattern":
                left = _field(node, "left") or _field(node, "name") or _field(node, "alias")
                local.update(_text(part) for part in filter(lambda item: item.type == "identifier", walk(left)))
    bindings.update(dict.fromkeys(local, _HC008_UNKNOWN))
    for statement in body.named_children:
        expression = _first_child(statement)
        match statement.type, expression is not None:
            case ("comment", _) | ("pass_statement", _):
                continue
            case ("expression_statement" | "return_statement", True):
                match expression.type:
                    case "assignment":
                        left = _left_identifier(expression)
                        value = _field(expression, "right")
                        match left is None or value is None or value.type == "assignment":
                            case True:
                                return False
                        facts = _hc008_expression(value, bindings, watch)
                        _hc008_forget_mutable_collections(value, bindings)
                        bindings[_text(left)] = (*facts[:3], False)
                    case _:
                        facts = _hc008_expression(expression, bindings, watch)
                        _hc008_forget_mutable_collections(expression, bindings)
                match facts[3], statement.type:
                    case True, _:
                        return True
                    case _, "return_statement":
                        return False
            case _:
                return False
    return False



# inherits: hd=python/honest-check/honest-check.hd::_hc008_forget_mutable_collections -> feature=specs/features/honest-check.feature::_hc008_forget_mutable_collections drops mutable set evidence after a call -> test=python/honest-check/conformance/probe_hc008_python_provenance.py::probe_hc008_python_provenance
# hd: _hc008_forget_mutable_collections
def _hc008_forget_mutable_collections(expression, bindings):
    match any(node.type == "call" for node in walk(expression)):
        case True:
            mutable = filter(lambda item: item[1][0] == "set", bindings.items())
            bindings.update({name: _HC008_UNKNOWN for name, _ in mutable})


# inherits: hd=python/honest-check/honest-check.hd::_hc008_literal_value -> feature=specs/features/honest-check.feature::_hc008_literal_value accepts only decodable Python scalar literals -> test=python/honest-check/conformance/probe_hc008_python_provenance.py::probe_hc008_python_provenance
# hd: _hc008_literal_value
def _hc008_literal_value(node, tainted, hit):
    try:  # honest: ignore HC-P002: grammar-recognized spelling can be semantically invalid, so it supplies no literal evidence
        return "literal", frozenset({ast.literal_eval(_text(node))}), tainted, hit
    except (ValueError, SyntaxError):
        return "", frozenset(), tainted, hit
