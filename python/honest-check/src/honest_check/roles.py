"""The role rule sub-core: R001 role reachability over the declared role graph."""

from honest_parse import walk
from ._util import choose, pick, read_or
from .decorators import decorator_target, decorators_of
from .diagnostics import diagnostic
from .nodes import _field, _text, called_name
from .role_graph import _module_level_assignments, _own_body_nodes, _owned_role_graph
from .crossing import _ROLE_DECORATORS, _called_names_in, _function_name, _top_level_function_defs, check_roles_from_sources


# ---- the whole-program role core (§HC-R001) ---------------------------------


def _has_role_decorator(ctx, fdef):
    return any(decorator_target(d) in _ROLE_DECORATORS for d in decorators_of(ctx, fdef))


# inherits: hd=python/honest-check/honest-check.hd::_role_entries -> feature=specs/features/honest-check.feature::_role_entries retains ordered definitions and their owning contexts -> test=python/honest-check/conformance/probe__role_entries.py::probe__role_entries
# hd: _role_entries
def _role_entries(contexts):
    entries = []
    for ctx in contexts:
        for fdef in _top_level_function_defs(ctx):
            entries.append({"name": _function_name(fdef), "fdef": fdef, "ctx": ctx})
    return entries


def _roled_names(entries, declaration):
    declared = pick(
        declaration is None,
        lambda: set(),
        lambda: set(f["name"] for f in declaration["functions"]),
    )
    decorated = set(e["name"] for e in filter(lambda e: _has_role_decorator(e["ctx"], e["fdef"]), entries))
    return declared | decorated


# A dispatch table is a node in the reach graph, keyed by its own name under this
# prefix. A ':' cannot occur in a Python identifier, so a table node never collides
# with a function node (§HC-R001, P16).
_DISPATCH_NODE = "dispatch:"


def _referenced_names_in(ctx, fdef):
    identifiers = filter(lambda n: n.type == "identifier", walk(fdef))
    return set(n.text.decode("utf-8") for n in identifiers)


def _dict_function_values(dict_node, names):
    # The function-name values a dict literal dispatches to: each pair value that is
    # a bare identifier naming a known top-level function. A lambda or spread value
    # names no function and contributes nothing.
    pairs = filter(lambda c: c.type == "pair", dict_node.named_children)
    values = map(lambda p: _field(p, "value"), pairs)
    idents = filter(lambda v: v is not None and v.type == "identifier", values)
    return set(v.text.decode("utf-8") for v in idents) & names


# inherits: hd=python/honest-check/honest-check.hd::role_names -> feature=specs/features/honest-check.feature::role_names supplies all known function names for dispatch analysis -> test=python/honest-check/conformance/probe_role_names.py::probe_role_names
# hd: role_names
def role_names(entries):
    return {entry["name"] for entry in entries}


# inherits: hd=python/honest-check/honest-check.hd::_dispatch_tables -> feature=specs/features/honest-check.feature::_dispatch_tables unions qualifying targets across colliding table names -> test=python/honest-check/conformance/probe__dispatch_tables.py::probe__dispatch_tables
# inherits: hd=python/honest-check/honest-check.hd::_dispatch_tables -> feature=specs/features/honest-check.feature::_dispatch_tables omits a named dictionary with zero known targets -> test=python/honest-check/conformance/probe__dispatch_tables_omits_empty.py::probe__dispatch_tables_omits_empty
# hd: _dispatch_tables
def _dispatch_tables(contexts, names):
    # Each module-scope name bound to a dict literal, mapped to the subset of its
    # values that name known functions (§HC-R001, P16). The table is reached when a
    # reachable function references its name (see _call_graph); reaching it reaches
    # the function-name values it dispatches to. A dict nothing references never
    # becomes reachable, so its values stay orphans.
    tables = {}
    for ctx in contexts:
        for assignment in _module_level_assignments(ctx):
            left = _field(assignment, "left")
            right = _field(assignment, "right")
            named = bool(
                left is not None and left.type == "identifier"
                and right is not None and right.type == "dictionary"
            )
            name = pick(named, lambda: left.text.decode("utf-8"), lambda: None)
            values = pick(named, lambda: _dict_function_values(right, names), lambda: set())
            tables.update(pick(
                name is not None and len(values) > 0,
                lambda: {name: read_or(tables, name, set()) | values},
                lambda: {},
            ))
    return tables


# inherits: hd=python/honest-check/honest-check.hd::_call_graph -> feature=specs/features/honest-check.feature::_call_graph connects direct calls and referenced dispatch tables -> test=python/honest-check/conformance/probe__call_graph.py::probe__call_graph
# hd: _call_graph
def _call_graph(entries, tables):
    names = role_names(entries)
    table_names = set(tables)
    graph = {}
    for entry in entries:
        called = _called_names_in(entry["ctx"], entry["fdef"]) & names
        referenced = _referenced_names_in(entry["ctx"], entry["fdef"]) & table_names
        graph[entry["name"]] = called | set(_DISPATCH_NODE + t for t in referenced)
    for table_name, values in tables.items():
        graph[_DISPATCH_NODE + table_name] = values
    return graph


def _reachable(roots, graph):
    seen = set(roots)
    frontier = list(roots)
    while frontier:
        node = frontier.pop()
        fresh = read_or(graph, node, set()) - seen
        seen |= fresh
        frontier.extend(fresh)
    return seen


# inherits: hd=python/honest-check/honest-check.hd::_emit_orphans -> feature=specs/features/honest-check.feature::_emit_orphans follows cross-file dispatch and anchors the unreachable definition -> test=python/honest-check/conformance/probe__emit_orphans.py::probe__emit_orphans
# hd: _emit_orphans
def _emit_orphans(contexts, entries, roled):
    tables = _dispatch_tables(contexts, role_names(entries))
    reachable = _reachable(roled, _call_graph(entries, tables))
    orphans = filter(lambda e: e["name"] not in reachable, entries)
    return [
        diagnostic(e["ctx"], "HC-R001", "error", "orphan function: no role, not reachable", e["fdef"])
        for e in orphans
    ]


# inherits: hd=python/honest-check/honest-check.hd::check_roles -> feature=specs/features/honest-check.feature::check_roles -> test=python/honest-check/conformance/probe_check_roles.py::probe_check_roles
# hd: check_roles
def check_roles(sources, declaration):
    return check_roles_from_sources(sources, declaration)


# inherits: hd=python/honest-check/honest-check.hd::check_owned_roles -> feature=specs/features/honest-check.feature::check_owned_roles checks adopted and reached packages -> test=python/honest-check/conformance/probe_check_owned_roles.py::probe_check_owned_roles
# hd: check_owned_roles
def check_owned_roles(contexts):
    entries = _role_entries(contexts)
    roots, by_identity, card_roots = set(), {}, {}
    for entry in entries:
        ctx, function = entry["ctx"], entry["fdef"]
        offset = function.start_byte
        key = (ctx["role_source"]["source"], "function", offset)
        by_identity[key] = entry
        match ctx["role_cards"].get(offset):
            case (owner, card):
                card_id = (ctx["role_source"]["package"], owner, card["name"])
                card_roots.setdefault(card_id, []).append(key)
        match _has_role_decorator(ctx, function):
            case True:
                roots.add(key)
    for definitions in card_roots.values():
        match definitions:
            case [key]:
                roots.add(key)
    reachable = _reachable(roots, _owned_role_graph(contexts, entries))
    active = {
        by_identity[key]["ctx"]["role_source"]["package"]
        for key in reachable & by_identity.keys()
    }
    orphans = filter(
        lambda row: row[0] not in reachable and row[1]["ctx"]["role_source"]["package"] in active,
        by_identity.items(),
    )
    return [
        diagnostic(entry["ctx"], "HC-R001", "error", "orphan function: no role, not reachable", entry["fdef"])
        for _, entry in orphans
    ]


# inherits: hd=python/honest-check/honest-check.hd::check_parsed_roles -> feature=specs/features/honest-check.feature::check_parsed_roles reaches a recovered function through a cross-file dispatch table -> test=python/honest-check/conformance/probe_check_parsed_roles.py::probe_check_parsed_roles
# hd: check_parsed_roles
def check_parsed_roles(contexts, declaration):
    """Run the whole-program orphan rule HC-R001: a top-level function neither roled
    nor reachable from the roled set is an orphan; with no roles adopted the rule
    stands down (§HC-R001). Reachability follows a dispatch table: a reachable
    function that references a module-scope dispatch dict by name reaches the
    function-name values that dict dispatches to, so a handler invoked only through
    the table is reached, not orphaned (§HC-R001, P16)."""
    match declaration is None and all("role_source" in context for context in contexts):
        case True:
            return check_owned_roles(contexts)
    entries = _role_entries(contexts)
    roled = _roled_names(entries, declaration)
    return pick(len(roled) == 0, lambda: [], lambda: _emit_orphans(contexts, entries, roled))
