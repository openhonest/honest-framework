"""The reference rule sub-core: REF001-REF004 over the declaration graph."""

import re
from pathlib import Path
from honest_parse import walk
from ._util import choose, pick, read_or
from .nodes import _field, _text, called_name
from .role_graph import _module_level_assignments, _own_body_nodes, _owned_role_graph
from .crossing import _CLASS_ATTR_RE, _CSS_CLASS_RE, _HF_ATTR_RE, _HX_ACTION_RE, _INCLUDE_RE, _INTERPOLATION_RE, _intake_values, _template_manifest_fields, check_references_from_sources


def _reference_diagnostic(rule_id, source, message):
    return {
        "rule_id": rule_id,
        "severity": "error",
        "message": message,
        "source_location": source["path"],
        "context": "",
        "fixable": False,
    }


def _classes_in(text):
    out = set()
    for attribute in _CLASS_ATTR_RE.findall(text):
        out.update(attribute.split())
    return out


def _ref002(template, text, template_names):
    targets = _INCLUDE_RE.findall(text)
    dead = filter(
        lambda target: Path(target).name not in template_names and target not in template_names,
        targets,
    )
    return [
        _reference_diagnostic("HC-REF002", template, f"include/extends target {d!r} resolves to no template")
        for d in dead
    ]


def _ref003(template, text, defined_classes):
    dead = filter(lambda c: c not in defined_classes, _classes_in(text))
    return [
        _reference_diagnostic("HC-REF003", template, f"class {c!r} resolves to no defined rule")
        for c in dead
    ]


def _normalize_path(path):
    return pick(path is None, lambda: None, lambda: _INTERPOLATION_RE.sub("{}", path))


def _dict_string(dict_node, key):
    pairs = filter(lambda c: c.type == "pair", dict_node.named_children)
    match = next(
        filter(lambda p: _field(p, "key").type == "string" and _field(p, "key").text.decode("utf-8")[1:-1] == key, pairs),
        None,
    )
    value = _field(match, "value")
    return pick(value is not None and value.type == "string", lambda: value.text.decode("utf-8")[1:-1], lambda: None)


def _returned_route_names(fn):
    body = _field(fn, "body")
    names = set()
    returns = filter(lambda node: node.type == "return_statement" and not node.has_error, _own_body_nodes(body))
    for statement in returns:
        match statement.named_children:
            case [expression]:
                match expression.type:
                    case "identifier":
                        names.add(_text(expression))
                    case "call":
                        match _text(_field(expression, "function")), _field(expression, "arguments").named_children:
                            case ("list" | "tuple"), [source]:
                                names.update(pick(source.type == "identifier", lambda: {_text(source)}, set))
                    case "list_comprehension":
                        names.update(_copied_route_names(expression))
    return names


def _copied_route_names(expression):
    match expression.named_children:
        case [item, clause]:
            match item.type, clause.type:
                case "call", "for_in_clause":
                    target = _field(clause, "left")
                    source = _field(clause, "right")
                    match _text(_field(item, "function")), _field(item, "arguments").named_children:
                        case "dict", [argument]:
                            matches = argument.type == "identifier" and _text(argument) == _text(target)
                            return pick(matches and source.type == "identifier", lambda: {_text(source)}, set)
    return set()


def _static_route_rows(ctx, fn):
    names = _returned_route_names(fn)
    assignments = {}
    for assignment in _module_level_assignments(ctx):
        name = _text(_field(assignment, "left"))
        for binding in choose(name in names, (name,), ()):
            assignments.setdefault(binding, []).append(assignment)
    local_assignments = filter(lambda node: node.type == "assignment", _own_body_nodes(_field(fn, "body")))
    local_names = {_text(_field(assignment, "left")) for assignment in local_assignments}
    params = _field(fn, "parameters")
    local_names.update(
        _text(node) for node in filter(lambda node: node.type == "identifier", walk(params))
    )
    rows = []
    for name in names - local_names:
        match read_or(assignments, name, []):
            case [assignment]:
                value = _field(assignment, "right")
                match getattr(value, "type", None):
                    case "list" | "tuple":
                        rows.extend(filter(lambda node: node.type == "dictionary" and not node.has_error, value.named_children))
    return rows


# inherits: hd=python/honest-check/honest-check.hd::_route_map -> feature=specs/features/honest-check.feature::_route_map arms on an intact definition and keeps complete recovered routes -> test=python/honest-check/conformance/probe__route_map.py::probe__route_map
# hd: _route_map
def _route_map(code_contexts):
    patterns = set()
    armed, routes = _route_declaration_rows(code_contexts)
    pairs = ((_dict_string(route, "method"), _dict_string(route, "path")) for route in routes)
    complete = filter(lambda pair: None not in pair, pairs)
    patterns.update((method, _normalize_path(path)) for method, path in complete)
    return {"armed": armed, "patterns": patterns}


def _route_declaration_rows(code_contexts):
    armed = False
    rows = []
    for ctx in code_contexts:
        route_fns = filter(
            lambda n: n.type == "function_definition" and _text(_field(n, "name")) == "route_table",
            ctx["nodes"],
        )
        definitions = ((fn, _field(fn, "body")) for fn in route_fns)
        # Header recovery disqualifies the definition. Body recovery is inspected per route.
        intact = filter(
            lambda pair: pair[1] is not None and pair[1].child_count
            and not any(child.has_error for child in filter(lambda c: c != pair[1], pair[0].children)),
            definitions,
        )
        for fn, _ in intact:
            armed = True
            rows.extend(filter(lambda node: node.type == "dictionary", walk(fn)))
            rows.extend(_static_route_rows(ctx, fn))
    return armed, rows


def _html_attributes(element):
    tags = filter(lambda node: node.type in {"start_tag", "self_closing_tag"}, element.named_children)
    return {
        _text(attribute.named_children[0]): _text(value)
        for tag in tags
        for attribute in filter(lambda node: node.type == "attribute" and node.named_child_count == 2, tag.named_children)
        for value in filter(lambda node: node.type == "attribute_value", walk(attribute.named_children[1]))
    }


def _literal_object_fields(node):
    fields = set()
    dynamic = False
    for entry in node.named_children:
        match entry.type, _field(entry, "key"):
            case "pair", key:
                match getattr(key, "type", None):
                    case "property_identifier":
                        fields.add(_text(key))
                    case "string":
                        fields.add(_text(key)[1:-1])
                    case _:
                        dynamic = True
            case "comment", _:
                pass
            case _:
                dynamic = True
    return fields, dynamic


def _template_action_fields(action, attributes, manifests):
    fields = set()
    dynamic = False
    for node in filter(lambda child: child.type == "element", walk(action)):
        name = read_or(_html_attributes(node), "name", None)
        match name:
            case str():
                fields.add(name)
                dynamic |= "{{" in name or "{%" in name
    for value in choose("hx-vals" in attributes, (read_or(attributes, "hx-vals", ""),), ()):
        keys, unknown = _intake_values(value)
        fields.update(keys)
        dynamic |= unknown
    scopes = map(_html_attributes, _node_ancestors(action))
    manifest = next(
        (attrs["dx-manifest"] for attrs in filter(lambda attrs: "dx-manifest" in attrs, scopes)),
        "appManifest",
    )
    state = read_or(manifests, manifest, {"fields": set(), "dynamic": False})
    return fields | state["fields"], dynamic or state["dynamic"]


def _node_ancestors(node):
    while node is not None:
        yield node
        node = node.parent


def _query_fields(query):
    return {part.partition("=")[0] for part in filter(None, query.split("&"))}


def _route_intake_vocabularies(code, contexts):
    _, rows = _route_declaration_rows(code)
    routes = {}
    vocabularies = {}
    for row in rows:
        chain, method, path = (_dict_string(row, key) for key in ("chain", "method", "path"))
        match chain, method, path:
            case str(), str(), str():
                route_path, _, query = path.partition("?")
                names = _query_fields(query)
                names.update(re.findall(r"\{([A-Za-z_]\w*)(?::[^}]+)?\}", route_path))
                routes.setdefault((method.upper(), _normalize_path(route_path)), set()).add(chain)
                target = vocabularies.setdefault(chain, {"fields": set(), "dynamic": False})
                target["fields"].update(names)
    templates = list(filter(lambda ctx: ctx["path"].endswith((".html", ".htm")), contexts))
    match bool(routes):
        case False:
            return vocabularies
    manifests = _template_manifest_fields(templates)
    for ctx in templates:
        for action in filter(lambda node: node.type == "element", ctx["nodes"]):
            attributes = _html_attributes(action)
            for method, attr in (("GET", "hx-get"), ("POST", "hx-post")):
                value = read_or(attributes, attr, "")
                path, _, query = value.partition("?")
                for chain in read_or(routes, (method, _normalize_path(path)), ()):
                    fields, dynamic = _template_action_fields(action, attributes, manifests)
                    target = vocabularies[chain]
                    target["fields"].update(fields | _query_fields(query))
                    target["dynamic"] |= dynamic
    return vocabularies


def _ref001(template, text, route_map):
    sites = _HX_ACTION_RE.findall(text)
    dead = filter(
        lambda site: (site[0].upper(), _normalize_path(site[1])) not in route_map["patterns"],
        sites,
    )
    return [
        _reference_diagnostic("HC-REF001", template, f"template action targets {s[0].upper()} {s[1]!r}, which no route mounts")
        for s in dead
    ]


def _ref004(template, text, format_vocabulary):
    refs = filter(lambda ref: "{" not in ref[1], _HF_ATTR_RE.findall(text))
    enumerated = filter(lambda ref: read_or(format_vocabulary, ref[0], None) is not None, refs)
    dead = filter(lambda ref: ref[1] not in read_or(format_vocabulary, ref[0], []), enumerated)
    return [
        _reference_diagnostic("HC-REF004", template, f"attribute {a}={v!r} names no member of the declared format vocabulary")
        for a, v in dead
    ]


# inherits: hd=python/honest-check/honest-check.hd::check_references -> feature=specs/features/honest-check.feature::check_references -> test=python/honest-check/conformance/probe_check_references.py::probe_check_references
# hd: check_references
def check_references(sources, format_vocabulary):
    return check_references_from_sources(sources, format_vocabulary)


# inherits: hd=python/honest-check/honest-check.hd::check_parsed_references -> feature=specs/features/honest-check.feature::check_parsed_references resolves raw references using recovered route evidence -> test=python/honest-check/conformance/probe_check_parsed_references.py::probe_check_parsed_references
# inherits: hd=python/honest-check/honest-check.hd::check_parsed_references -> feature=specs/features/honest-check.feature::check_parsed_references ignores HTML-like text outside templates -> test=python/honest-check/conformance/probe_check_parsed_references_ignores_html.py::probe_check_parsed_references_ignores_html
# inherits: hd=python/honest-check/honest-check.hd::check_parsed_references -> feature=specs/features/honest-check.feature::check_parsed_references ignores CSS-like text outside stylesheets -> test=python/honest-check/conformance/probe_check_parsed_references_ignores_css.py::probe_check_parsed_references_ignores_css
# hd: check_parsed_references
def check_parsed_references(sources, contexts, format_vocabulary):
    """Resolve cross-file references over the whole discovered set: a template action
    against the route map the code's route_table() declares (§HC-REF001), an
    include/extends target against the template set (§HC-REF002), an emitted class
    against the union of stylesheet classes (§HC-REF003), and a behavioural hf-* value
    against the supplied format vocabulary (§HC-REF004). A missing route_table stands
    HC-REF001 down; a NOTHING format vocabulary stands HC-REF004 down."""
    templates = list(filter(lambda s: s["path"].endswith((".html", ".htm")), sources))
    stylesheets = filter(lambda s: s["path"].endswith(".css"), sources)
    template_names = set(Path(s["path"]).name for s in templates)
    route_map = _route_map(contexts)
    defined_classes = set()
    for stylesheet in stylesheets:
        defined_classes.update(_CSS_CLASS_RE.findall(stylesheet["text"].decode("utf-8")))
    out = []
    for template in templates:
        text = template["text"].decode("utf-8")
        out.extend(pick(route_map["armed"], lambda: _ref001(template, text, route_map), lambda: []))
        out.extend(_ref002(template, text, template_names))
        out.extend(_ref003(template, text, defined_classes))
        out.extend(pick(format_vocabulary is None, lambda: [], lambda: _ref004(template, text, format_vocabulary)))
    return out
