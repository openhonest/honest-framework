"""Resolve owner-qualified roles over the source trees already prepared by the CLI."""

from honest_parse import walk

from ._util import choose, pick, read_or
from .nodes import _field, _text, call_arguments, dotted_target, param_names


def _module_level_assignments(ctx):
    top = ctx["root"].named_children
    statements = filter(lambda s: s.type == "expression_statement", top)
    inner = map(lambda s: next(iter(s.named_children), None), statements)
    return filter(lambda a: a is not None and a.type == "assignment", inner)


def _own_body_nodes(node):
    # A node's descendants within its own body, not crossing into a nested
    # function: a return/yield inside a function defined within the declared one
    # belongs to that inner function (§HC-R004, §HC-R005), so the walk stops at a
    # function_definition the same way both rules draw the bound.
    excluded = {"function_definition", "import_statement", "import_from_statement"}
    kids = list(filter(lambda c: c.type not in excluded, node.children))
    return kids + [deep for kid in kids for deep in _own_body_nodes(kid)]


# inherits: hd=python/honest-check/honest-check.hd::_owned_bindings -> feature=specs/features/honest-check.feature::_owned_bindings preserves explicit module import identities -> test=python/honest-check/conformance/probe_owned_bindings.py::probe_owned_bindings
# hd: _owned_bindings
def _owned_bindings(context):
    source = context["role_source"]
    module_parts = source["module"].split(".")
    package = pick(source["source"].endswith("/__init__.py"), lambda: module_parts, lambda: module_parts[:-1])
    bindings = {}
    for statement in context["root"].named_children:
        match statement.type:
            case "import_statement":
                module_node, prefix = None, ""
            case "import_from_statement":
                module_node = _field(statement, "module_name")
                origin = _text(module_node) or ""
                relative = len(origin) - len(origin.lstrip("."))
                match relative:
                    case 0:
                        prefix = origin
                    case depth:
                        match depth <= len(package):
                            case False:
                                continue
                        prefix = ".".join(package[:len(package) + 1 - depth] + origin.lstrip(".").split(".")).strip(".")
            case "function_definition" | "class_definition" | "decorated_definition":
                definition = pick(
                    statement.type == "decorated_definition",
                    lambda: _field(statement, "definition"), lambda: statement,
                )
                name = _text(_field(definition, "name"))
                bindings[name] = None
                continue
            case "expression_statement":
                for child in statement.named_children:
                    match child.type, _field(child, "left"):
                        case ("assignment" | "augmented_assignment"), left:
                            match getattr(left, "type", None):
                                case "identifier":
                                    bindings[_text(left)] = None
                continue
            case _:
                continue
        for item in statement.named_children:
            match item == module_node, item.type:
                case False, "aliased_import":
                    name = item.child_by_field_name("name").text.decode("utf-8")
                    alias = _text(_field(item, "alias"))
                case False, "dotted_name" | "identifier":
                    name, alias = _text(item), None
                case _:
                    continue
            target = ".".join(filter(None, (prefix, name)))
            match prefix, alias:
                case "", None:
                    top = name.partition(".")[0]
                    bindings[top] = top
                case _:
                    bindings[alias or name] = target
    return bindings


# inherits: hd=python/honest-check/honest-check.hd::_owned_role_graph -> feature=specs/features/honest-check.feature::_owned_role_graph names definitions and tables by module -> test=python/honest-check/conformance/probe_owned_role_graph.py::probe_owned_role_graph
# hd: _owned_role_graph
def _owned_role_graph(contexts, entries):
    modules, functions, recovered, declarations, tables, imports = {}, {}, {}, {}, {}, {}
    called_parameters = {}
    for ctx in contexts:
        source = ctx["role_source"]
        path, package, module = source["source"], source["package"], source["module"]
        modules.setdefault(module, []).append(path)
        imports[path] = _owned_bindings(ctx)
        for assignment in _module_level_assignments(ctx):
            left, right = _field(assignment, "left"), _field(assignment, "right")
            match getattr(left, "type", None), getattr(right, "type", None):
                case "identifier", "dictionary":
                    table = (path, "table", _text(left))
                    pairs = filter(lambda node: node.type == "pair", right.named_children)
                    tables[table] = tuple(filter(None, map(lambda pair: _field(pair, "value"), pairs)))
                    recovered.setdefault((package, "table", table[2]), set()).add(table)
    for entry in entries:
        source = entry["ctx"]["role_source"]
        path, package = source["source"], source["package"]
        name, offset = entry["name"], entry["fdef"].start_byte
        key = (path, "function", offset)
        functions.setdefault((path, name), set()).add(key)
        declaration_parameters = getattr(_field(entry["fdef"], "parameters"), "named_children", ())
        names = [name for param in declaration_parameters for name in param_names(param)]
        calls = filter(lambda node: node.type == "call", _own_body_nodes(entry["fdef"]))
        called_names = {dotted_target(entry["ctx"], node) for node in calls}
        called_parameters[key] = tuple(index for index, parameter in filter(
            lambda pair: pair[1] in called_names, enumerate(names),
        ))
        recovered.setdefault((package, "function", name), set()).add(key)
        match entry["ctx"]["role_cards"].get(offset):
            case (owner, card):
                declarations.setdefault((owner, card["name"]), set()).add(key)

    def local(path, name, kind):
        table = (path, "table", name)
        return pick(kind == "table", lambda: {table} & tables.keys(), lambda: read_or(functions, (path, name), set()))

    def qualified(target, kind, seen):
        module, _, name = target.rpartition(".")
        match modules.get(module), target in seen:
            case [path], False:
                matches = local(path, name, kind)
                match bool(matches), imports[path].get(name):
                    case False, str() as forwarded:
                        return qualified(forwarded, kind, seen | {target})
                return matches
        return set()

    def resolve(source, spelling, kind, visible):
        path, package = source["source"], source["package"]
        base, dot, suffix = spelling.partition(".")
        match visible.get(base):
            case str() as target:
                return qualified(target + dot + suffix, kind, set())
        match dot:
            case ".":
                return set()
        matches = local(path, base, kind)
        candidates = read_or(recovered, (package, kind, base), set())
        return matches or choose(len(candidates) == 1, candidates, set())

    def fallback(ctx, call, visible):
        name = dotted_target(ctx, call)
        match visible.get(name):
            case "honest_check._util.read_or":
                match call_arguments(ctx, call)["positionals"]:
                    case [_, _, argument]:
                        return argument
        return None

    graph = {}
    for entry in entries:
        ctx, function = entry["ctx"], entry["fdef"]
        source = ctx["role_source"]
        offset = function.start_byte
        key = (source["source"], "function", offset)
        targets = set()
        body = _field(function, "body")
        params = _field(function, "parameters")
        parameter_names = {name for param in getattr(params, "named_children", ()) for name in param_names(param)}
        scoped = pick(body is None, dict, lambda: _owned_bindings({**ctx, "root": body}))
        bindings = {**imports[source["source"]], **scoped}
        assigned = {}
        nodes = _own_body_nodes(function)
        for node in filter(lambda child: child.type == "assignment", nodes):
            left, right = _field(node, "left"), _field(node, "right")
            match getattr(left, "type", None):
                case "identifier":
                    assigned.setdefault(_text(left), []).append(right)

        def visible_targets(spelling, kind):
            match spelling:
                case str():
                    base = spelling.partition(".")[0]
                    match base in parameter_names or (base in scoped and scoped[base] is None):
                        case False:
                            return resolve(source, spelling, kind, bindings)
            return set()

        for node in nodes:
            match node.type:
                case "call" | "call_expression":
                    spelling = dotted_target(ctx, node)
                    callees = visible_targets(spelling, "function")
                    targets.update(callees)
                    arguments = call_arguments(ctx, node)["positionals"]
                    positions = set().union(*(called_parameters[callee] for callee in callees))
                    match spelling in {"map", "filter"} and spelling not in bindings and spelling not in parameter_names:
                        case True:
                            positions.add(0)
                    callbacks = list(map(
                        lambda index: arguments[index],
                        filter(lambda index: index < len(arguments), positions),
                    ))
                    match getattr(_field(node, "function"), "type", None), assigned.get(spelling):
                        case "call", _:
                            callbacks.append(fallback(ctx, _field(node, "function"), bindings))
                        case _, [value]:
                            match getattr(value, "type", None):
                                case "call":
                                    callbacks.append(fallback(ctx, value, bindings))
                    for callback in filter(lambda item: getattr(item, "type", None) in {"identifier", "attribute"}, callbacks):
                        targets.update(visible_targets(_text(callback), "function"))
                case "identifier" | "attribute":
                    match node.parent.type, _field(node.parent, "attribute") == node:
                        case "attribute", True:
                            continue
                    targets.update(visible_targets(_text(node), "table"))
        match ctx["role_cards"].get(offset):
            case (owner, card):
                declared = [(owner, name) for name in read_or(card, "invokes", ())]
                declared.extend(tuple(target.split(".", 1)) for target in read_or(card, "pure_calls", ()))
                for target in declared:
                    admitted = read_or(declarations, target, set())
                    match len(admitted):
                        case 1:
                            targets.update(admitted)
        graph[key] = targets
    by_path = {ctx["role_source"]["source"]: ctx for ctx in contexts}
    for table, values in tables.items():
        path = table[0]
        ctx = by_path[path]
        names = set()
        for value in values:
            match value.type:
                case "identifier":
                    names.add(_text(value))
                case _:
                    calls = filter(lambda node: node.type == "call", walk(value))
                    names.update(filter(None, map(lambda node: dotted_target(ctx, node), calls)))
        graph[table] = set().union(*(resolve(ctx["role_source"], name, "function", imports[path]) for name in names))
    return graph
