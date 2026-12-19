"""The whole-package cores: the declaration-crossing rules (§2.1), the cross-file
reference rules (§HC-REF002/§HC-REF003), the orphan-function rule (§HC-R001) and
the identity rules (§HC-A001/§HC-A002). Each takes the whole package at once,
because its reference resolves across files; each returns Diagnostics as data."""

import builtins
import codecs
import inspect
import re
from pathlib import Path

from honest_parse import walk

from ._util import choose, pick, read_or
from .context import advance_parse, assemble_context, grammar_for_path, read_parsed_tree, root_of
from .decorators import decorator_target, decorators_of
from .diagnostics import diagnostic
from ._export_syntax import _exported_names, _read_all, export_inputs, normalize_exports, parsed_exception_names
from .nodes import _field, _text, called_name
from .role_graph import _module_level_assignments, _own_body_nodes, _owned_role_graph
from .thin_doors import thin_door_findings

_CROSSING_RULES = {"HC-R002", "HC-R003", "HC-R004", "HC-R005", "HC-REF005"}
_ROLE_DECORATORS = {"link", "recognizer", "boundary", "helper", "orchestrator"}
_CALL_TYPES = {"call", "call_expression"}
_CODE_SUFFIXES = (".py", ".js", ".mjs", ".cjs", ".rb", ".go")

# The three-valued reading of a function's absence behaviour (§HC-R004).
_RETURNS_NOTHING = "RETURNS_NOTHING"
_RETURNS_VALUE = "RETURNS_VALUE"
_INDETERMINATE = "INDETERMINATE"
# Return-value node types the source shows cannot be None: literals and constructors.
_VALUE_TYPES = {
    "integer", "float", "string", "concatenated_string", "true", "false",
    "list", "dictionary", "set", "tuple", "list_comprehension",
    "dictionary_comprehension", "set_comprehension", "lambda",
}


def _top_level_function_defs(ctx):
    top = ctx["root"].named_children
    direct = list(filter(lambda n: n.type == "function_definition", top))
    decorated = filter(lambda n: n.type == "decorated_definition", top)
    inner = map(
        lambda d: next(filter(lambda c: c.type == "function_definition", d.named_children), None),
        decorated,
    )
    return direct + list(filter(lambda f: f is not None, inner))


def _function_name(fdef):
    return _field(fdef, "name").text.decode("utf-8")


# ---- the declaration-crossing core (§2.1) -----------------------------------


# inherits: hd=python/honest-check/honest-check.hd::empty_rule_config -> feature=specs/features/honest-check.feature::empty_rule_config -> test=python/honest-check/conformance/probe_empty_rule_config.py::probe_empty_rule_config
# hd: empty_rule_config
def empty_rule_config() -> dict[str, dict[str, int]]:
    return {}


# inherits: hd=python/honest-check/honest-check.hd::_code_functions -> feature=specs/features/honest-check.feature::_code_functions -> test=python/honest-check/conformance/probe__code_functions.py::probe__code_functions
# hd: _code_functions
def _code_functions(contexts):
    out = {}
    for ctx in contexts:
        for fdef in filter(lambda n: n.type == "function_definition", ctx["nodes"]):
            out[_function_name(fdef)] = {"fdef": fdef, "ctx": ctx}
    return out


def _is_async_def(fdef):
    return any(c.type == "async" for c in fdef.children)


def _declares_absence(function):
    absence = {"NOTHING", "Absent", "None"}
    return any(part["name"] in absence for part in read_or(function, "ret", []))


def _return_value_node(return_node):
    return next(filter(lambda c: c.type != "return", return_node.children), None)


def _return_is_none(return_node):
    value = _return_value_node(return_node)
    return bool(value is None or value.type == "none")


def _all_returns_value(returns):
    return all(_return_value_node(r).type in _VALUE_TYPES for r in returns)


def code_absence(fdef):
    # Three-valued reading of whether the function can answer the host nothing
    # (§HC-R004). A none/bare return or an end-fallthrough (zero returns) is
    # RETURNS_NOTHING; returns that are all source-provable values are
    # RETURNS_VALUE; a return whose value the checker cannot resolve (subscript,
    # .get, call, ...) leaves the function INDETERMINATE and the rule skips it.
    returns = list(filter(lambda n: n.type == "return_statement", _own_body_nodes(fdef)))
    nothing = len(returns) == 0 or any(_return_is_none(r) for r in returns)
    return pick(
        nothing,
        lambda: _RETURNS_NOTHING,
        lambda: choose(_all_returns_value(returns), _RETURNS_VALUE, _INDETERMINATE),
    )


def _body_yields(fdef):
    return any(n.type in {"yield", "yield_expression"} for n in _own_body_nodes(fdef))


def _r003_one(function, entry):
    disagree = _is_async_def(entry["fdef"]) != function["awaited"]
    return pick(
        disagree,
        lambda: [diagnostic(entry["ctx"], "HC-R003", "error", "declaration and code disagree about awaiting", entry["fdef"])],
        lambda: [],
    )


def _r004_one(function, entry):
    absence = code_absence(entry["fdef"])
    disagree = (absence == _RETURNS_NOTHING) != _declares_absence(function)
    fire = absence != _INDETERMINATE and disagree
    return pick(
        fire,
        lambda: [diagnostic(entry["ctx"], "HC-R004", "error", "declaration and code disagree about absence", entry["fdef"])],
        lambda: [],
    )


def _r005_one(function, entry):
    fire = _body_yields(entry["fdef"]) and not _declares_absence(function)
    return pick(
        fire,
        lambda: [diagnostic(entry["ctx"], "HC-R005", "error", "a declared function yields while its declaration returns a value", entry["fdef"])],
        lambda: [],
    )


def _per_function_rule(rule_one, declaration, code_functions):
    out = []
    for function in declaration["functions"]:
        entry = read_or(code_functions, function["name"], None)
        out.extend(pick(entry is None, lambda: [], lambda: rule_one(function, entry)))
    return out


def _called_names_in(ctx, fdef):
    calls = filter(lambda n: n.type in _CALL_TYPES, walk(fdef))
    names = map(lambda c: called_name(ctx, c), calls)
    return set(filter(lambda n: n is not None, names))


def _r002(declaration, code_functions):
    inward = set(
        map(
            lambda f: f["name"],
            filter(lambda f: f["role"] in {"orchestrator", "boundary_in"}, declaration["functions"]),
        )
    )
    outputs = filter(lambda f: f["role"] == "boundary_out", declaration["functions"])
    out = []
    for function in outputs:
        entry = read_or(code_functions, function["name"], None)
        out.extend(pick(entry is None, lambda: [], lambda: _r002_one(entry, inward)))
    return out


def _r002_one(entry, inward):
    hits = _called_names_in(entry["ctx"], entry["fdef"]) & inward
    return pick(
        len(hits) > 0,
        lambda: [diagnostic(entry["ctx"], "HC-R002", "error", "output boundary invokes an orchestrator or input boundary", entry["fdef"])],
        lambda: [],
    )


def _undeclared_diag(code_functions, anchor, name):
    entry = read_or(code_functions, name, None)
    return pick(
        entry is not None,
        lambda: diagnostic(entry["ctx"], "HC-REF005", "error", f"{name} is exported by the module and declared in no .hd", entry["fdef"]),
        lambda: _ref005_diag(anchor, name),
    )


# inherits: hd=python/honest-check/honest-check.hd::_first_ctx -> feature=specs/features/honest-check.feature::_first_ctx -> test=python/honest-check/conformance/probe__first_ctx.py::probe__first_ctx
# hd: _first_ctx
def _first_ctx(contexts):
    return next(iter(contexts), None)


def _ref005_diag(ctx, name):
    return {
        "rule_id": "HC-REF005",
        "severity": "error",
        "message": f"the declaration names {name}, which the code defines nowhere",
        "source_location": ctx["path"],
        "context": "",
        "fixable": False,
    }


# inherits: hd=python/honest-check/honest-check.hd::exported_exception_names -> feature=specs/features/honest-check.feature::exported_exception_names resolves a same-package from-import to its public alias -> test=python/honest-check/conformance/probe_exported_exception_names_alias.py::probe_exported_exception_names_alias
# inherits: hd=python/honest-check/honest-check.hd::exported_exception_names -> feature=specs/features/honest-check.feature::exported_exception_names recognizes explicit and builtin type exception classes -> test=python/honest-check/conformance/probe_exported_exception_names_classes.py::probe_exported_exception_names_classes
# inherits: hd=python/honest-check/honest-check.hd::exported_exception_names -> feature=specs/features/honest-check.feature::exported_exception_names excludes unresolved and non-exception bindings -> test=python/honest-check/conformance/probe_exported_exception_names_unverified.py::probe_exported_exception_names_unverified
# inherits: hd=python/honest-check/honest-check.hd::exported_exception_names -> feature=specs/features/honest-check.feature::exported_exception_names requires one byte-identical Python initializer for from-imports -> test=python/honest-check/conformance/probe_exported_exception_names_verified_origin.py::probe_exported_exception_names_verified_origin
# inherits: hd=python/honest-check/honest-check.hd::exported_exception_names -> feature=specs/features/honest-check.feature::exported_exception_names uses supplied initializer bytes for direct bindings -> test=python/honest-check/conformance/probe_exported_exception_names_authoritative_bytes.py::probe_exported_exception_names_authoritative_bytes
# inherits: hd=python/honest-check/honest-check.hd::exported_exception_names -> feature=specs/features/honest-check.feature::exported_exception_names follows only one same-package import hop -> test=python/honest-check/conformance/probe_exported_exception_names_one_hop.py::probe_exported_exception_names_one_hop
# hd: exported_exception_names
def exported_exception_names(sources, export_source):
    """Verify direct exception bindings and a single same-package from-import."""
    return exported_exception_names_from_sources(sources, export_source)


# inherits: hd=python/honest-check/honest-check.hd::exported_exception_names_from_sources -> feature=specs/features/honest-check.feature::exported_exception_names_from_sources returns only verified advertised exceptions -> test=python/honest-check/conformance/probe_exported_exception_names_from_sources.py::probe_exported_exception_names_from_sources
# inherits: hd=python/honest-check/honest-check.hd::exported_exception_names_from_sources -> feature=specs/features/honest-check.feature::Exception export traversal parses eligible sources once before completion -> test=python/honest-check/conformance/probe_exception_export_completion.py::probe_exception_export_completion
# hd: exported_exception_names_from_sources
def exported_exception_names_from_sources(sources, export_source):
    rule_config = empty_rule_config()
    contexts = []
    python_sources = filter(lambda source: source["path"].endswith(".py"), sources)
    agenda = [choose(bool(export_source), "normalized", "empty")]
    while agenda and agenda[-1] != "complete":
        stage = agenda.pop()
        match stage:
            case "empty":
                return set()
            case "normalized":
                path, raw = "exports.py", normalize_exports(export_source)
                grammar = normalized_grammar = grammar_for_path(path)
                reused_root = None
            case "original":
                path, raw, grammar = original_path, export_source, original_grammar
                reused_root = pick(
                    raw == normalized["source"] and grammar == normalized_grammar,
                    lambda: normalized["root"], lambda: None,
                )
            case _:
                path, raw = {"binding": (binding["path"], binding["text"])}[stage]
                grammar = grammar_for_path(path)
                reused_root = pick(
                    Path(path) == Path(original_path) and raw == export_source and grammar == original_grammar,
                    lambda: original["root"], lambda: None,
                )


        match reused_root:
            case None:
                parsed = read_parsed_tree(raw, grammar)
                progress = advance_parse(parsed, raw, path, rule_config)
                result = progress["value"]
                ready = progress["ready"]
            case _:
                ready = (assemble_context(reused_root, raw, path, rule_config),)

        for context in ready:
            match stage:
                case "normalized":
                    normalized = context
                    match bool(_exported_names(normalized)):
                        case False:
                            return set()
                    candidates = map(
                        lambda source: Path(source["path"]),
                        filter(
                            lambda source: Path(source["path"]).name == "__init__.py"
                            and source["text"] == export_source,
                            sources,
                        ),
                    )
                    first = next(candidates, None)
                    unique = first is not None and all(path == first for path in candidates)
                    original_path = choose(unique, str(first), "__init__.py")
                    original_grammar = grammar_for_path(original_path)
                    agenda = ["original"]
                case _:
                    match stage:
                        case "original":
                            original = context
                        case _:
                            contexts.append(context)
                    binding = next(python_sources, None)
                    agenda = [choose(binding is None, "complete", "binding")]
    match agenda:
        case ["complete"]:
            return parsed_exception_names(contexts, export_inputs(original, normalized, None))
        case _:
            return result


# inherits: hd=python/honest-check/honest-check.hd::cross_declaration -> feature=specs/features/honest-check.feature::cross_declaration -> test=python/honest-check/conformance/probe_cross_declaration.py::probe_cross_declaration
# inherits: hd=python/honest-check/honest-check.hd::cross_declaration -> feature=specs/features/honest-check.feature::cross_declaration accepts a verified raised exception export without function arity -> test=python/honest-check/conformance/probe_cross_declaration_exception_raised.py::probe_cross_declaration_exception_raised
# inherits: hd=python/honest-check/honest-check.hd::cross_declaration -> feature=specs/features/honest-check.feature::cross_declaration requires a verified exception export to be named in raises -> test=python/honest-check/conformance/probe_cross_declaration_exception_unraised.py::probe_cross_declaration_exception_unraised
# inherits: hd=python/honest-check/honest-check.hd::cross_declaration -> feature=specs/features/honest-check.feature::cross_declaration keeps findings for unresolved exports and ordinary functions despite raises -> test=python/honest-check/conformance/probe_cross_declaration_unverified_raises.py::probe_cross_declaration_unverified_raises
# inherits: hd=python/honest-check/honest-check.hd::cross_declaration -> feature=specs/features/honest-check.feature::cross_declaration reports a supplied initializer with no export list -> test=python/honest-check/conformance/probe_cross_declaration_missing_export_list.py::probe_cross_declaration_missing_export_list
# inherits: hd=python/honest-check/honest-check.hd::cross_declaration -> feature=specs/features/honest-check.feature::cross_declaration reports a supplied initializer with a computed export list -> test=python/honest-check/conformance/probe_cross_declaration_computed_export_list.py::probe_cross_declaration_computed_export_list
# inherits: hd=python/honest-check/honest-check.hd::cross_declaration -> feature=specs/features/honest-check.feature::cross_declaration preserves arity findings when the export list is invalid -> test=python/honest-check/conformance/probe_cross_declaration_invalid_export_arity.py::probe_cross_declaration_invalid_export_arity
# inherits: hd=python/honest-check/honest-check.hd::cross_declaration -> feature=specs/features/honest-check.feature::cross_declaration uses a synthetic label for an invalid initializer without a known path -> test=python/honest-check/conformance/probe_cross_declaration_synthetic_export_location.py::probe_cross_declaration_synthetic_export_location
# hd: cross_declaration
def cross_declaration(sources, declaration, export_source, rule_ids):
    """Cross one module's .hd against the whole package, running only the crossing
    rules named in rule_ids (all five when empty) (§2.1)."""
    return cross_declaration_from_sources(sources, declaration, export_source, rule_ids)


# inherits: hd=python/honest-check/honest-check.hd::cross_declaration_from_sources -> feature=specs/features/honest-check.feature::cross_declaration_from_sources preserves diagnostic source provenance on recovered Python -> test=python/honest-check/conformance/probe_cross_declaration_from_sources.py::probe_cross_declaration_from_sources
# inherits: hd=python/honest-check/honest-check.hd::cross_declaration_from_sources -> feature=specs/features/honest-check.feature::cross_declaration_from_sources verifies a direct exception in a separate CRLF initializer -> test=python/honest-check/conformance/probe_cross_declaration_separate_crlf_initializer.py::probe_cross_declaration_separate_crlf_initializer
# inherits: hd=python/honest-check/honest-check.hd::cross_declaration_from_sources -> feature=specs/features/honest-check.feature::cross_declaration_from_sources leaves a re-export unverified with two matching initializer paths -> test=python/honest-check/conformance/probe_cross_declaration_ambiguous_initializer.py::probe_cross_declaration_ambiguous_initializer
# inherits: hd=python/honest-check/honest-check.hd::cross_declaration_from_sources -> feature=specs/features/honest-check.feature::Checker source routes stop on the original provider failure -> test=python/honest-check/conformance/probe_source_route_progress.py::probe_source_route_progress
# hd: cross_declaration_from_sources
def cross_declaration_from_sources(sources, declaration, export_source, rule_ids):
    rule_config = empty_rule_config()
    contexts = []
    original = None
    normalized = None
    invalid_list_location = None
    for source in sources:
        path, raw = source["path"], source["text"]
        source_grammar = grammar_for_path(path)
        match source_grammar:
            case {"err": _}:
                parsed = source_grammar
            case _:
                parsed = read_parsed_tree(raw, source_grammar)
        progress = advance_parse(parsed, raw, path, rule_config)
        match progress["ready"]:
            case []:
                return progress["value"]
            case ready:
                contexts.extend(ready)

    first_stage = choose(bool(export_source) and (not rule_ids or "HC-REF005" in rule_ids), "normalized", "complete")
    agenda = [first_stage]
    while agenda:
        stage = agenda.pop()
        match stage:
            case "complete":
                initializer = export_inputs(original, normalized, invalid_list_location)
                return cross_parsed_declaration(contexts, declaration, initializer, rule_ids)
            case "normalized":
                path, raw = "exports.py", normalize_exports(export_source)
                grammar = grammar_for_path(path)
            case _:
                path, raw, grammar = {"original": (original_path, export_source, original_grammar)}[stage]

        parsed = read_parsed_tree(raw, grammar)
        progress = advance_parse(parsed, raw, path, rule_config)
        result = progress["value"]
        for context in progress["ready"]:
            match stage:
                case "normalized":
                    normalized = context
                    advertised = _exported_names(normalized)
                    agenda = ["complete"]
                    match advertised == set():
                        case True:
                            continue

                    candidates = filter(
                        lambda ctx: Path(ctx["path"]).name == "__init__.py" and ctx["source"] == export_source,
                        contexts,
                    )
                    first = next(candidates, None)
                    verified_origin = first is not None and all(
                        Path(ctx["path"]) == Path(first["path"]) for ctx in candidates
                    )
                    original_path = pick(verified_origin, lambda: str(Path(first["path"])), lambda: "__init__.py")
                    match advertised:
                        case None:
                            package_roots = pick(bool(contexts), lambda: Path(contexts[0]["path"]).parents, tuple)
                            shared_roots = filter(
                                lambda root: all(root in Path(ctx["path"]).parents for ctx in contexts),
                                package_roots,
                            )
                            invalid_list_location = pick(
                                verified_origin, lambda: original_path, lambda: str(next(shared_roots, "__init__.py")),
                            )
                        case _:
                            original_grammar = grammar_for_path(original_path)
                            match verified_origin and grammar_for_path(first["path"]) == original_grammar:
                                case True:
                                    original = first
                                case _:
                                    match raw == export_source and grammar == original_grammar:
                                        case True:
                                            original = assemble_context(normalized["root"], export_source, original_path, rule_config)
                                        case _:
                                            agenda = ["original"]
                case _:
                    original = context
                    agenda = ["complete"]
    return result


# inherits: hd=python/honest-check/honest-check.hd::cross_parsed_declaration -> feature=specs/features/honest-check.feature::cross_parsed_declaration uses the defining file for package-wide diagnostics -> test=python/honest-check/conformance/probe_cross_parsed_declaration.py::probe_cross_parsed_declaration
# inherits: hd=python/honest-check/honest-check.hd::cross_parsed_declaration -> feature=specs/features/honest-check.feature::cross_parsed_declaration reports an invalid list at its resolved location without an original context -> test=python/honest-check/conformance/probe_cross_parsed_declaration.py::probe_cross_parsed_declaration
# hd: cross_parsed_declaration
def cross_parsed_declaration(contexts, declaration, initializer, rule_ids):
    active = choose(len(rule_ids) == 0, _CROSSING_RULES, set(rule_ids))
    code_functions = _code_functions(contexts)

    findings = (
        pick("HC-R003" in active, lambda: _per_function_rule(_r003_one, declaration, code_functions), lambda: [])
        + pick("HC-R004" in active, lambda: _per_function_rule(_r004_one, declaration, code_functions), lambda: [])
        + pick("HC-R005" in active, lambda: _per_function_rule(_r005_one, declaration, code_functions), lambda: [])
        + pick("HC-R006" in active, lambda: thin_door_findings(declaration, code_functions), list)
        + pick("HC-R002" in active, lambda: _r002(declaration, code_functions), lambda: [])
    )
    match "HC-REF005" in active:
        case False:
            return findings
    declared = {function["name"]: function for function in declaration["functions"]}
    raised = {name for function in declared.values() for name in read_or(function, "raises", [])}
    exports = _exported_names(initializer["normalized"])
    exceptions = pick(bool(exports), lambda: parsed_exception_names(contexts, initializer), set)
    undeclared = (exports or set()) - exceptions - declared.keys()
    unraised = exceptions - raised
    anchor = _first_ctx(contexts)
    match exports:
        case None:
            location = initializer["invalid_list_location"]
            findings.append(_reference_diagnostic(
                "HC-REF005", {"path": location}, "the package initializer requires one literal export list in __all__",
            ))
    findings.extend(pick(
        anchor is not None,
        lambda: [_undeclared_diag(code_functions, anchor, name) for name in sorted(undeclared)]
        + [
            _reference_diagnostic(
                "HC-REF005", anchor,
                f"{name!r} is an exported exception named in no .hd raises clause",
            )
            for name in sorted(unraised)
        ],
        list,
    ))
    for name in sorted((declared.keys() & code_functions.keys()) - exceptions):
        entry = code_functions[name]
        declared_arity = len(declared[name]["params"])
        parameters = _field(entry["fdef"], "parameters")
        separators = {"comment", "positional_separator", "keyword_separator"}
        actual_arity = sum(node.type not in separators for node in parameters.named_children)
        message = f"{name!r} is declared with {declared_arity} parameters and defined with {actual_arity}"
        findings.extend(pick(
            actual_arity != declared_arity,
            lambda: [diagnostic(entry["ctx"], "HC-REF005", "error", message, entry["fdef"])],
            list,
        ))
    return findings


# ---- the cross-file reference core (§HC-REF002, §HC-REF003) ------------------

_INCLUDE_RE = re.compile(r"{%\s*(?:extends|include)\s+[\"']([^\"']+)[\"']")
_CLASS_ATTR_RE = re.compile(r'class\s*=\s*"([^"]*)"')
_CSS_CLASS_RE = re.compile(r"\.([A-Za-z_][\w-]*)")
_HX_ACTION_RE = re.compile(r'hx-(get|post|put|patch|delete)\s*=\s*"([^"]*)"')
_HF_ATTR_RE = re.compile(r'(hf-[a-z-]+)\s*=\s*"([^"]*)"')
_ROUTE_METHOD_RE = re.compile(r'"method"\s*:\s*"([^"]*)"')
_ROUTE_PATH_RE = re.compile(r'"path"\s*:\s*"([^"]*)"')
_INTERPOLATION_RE = re.compile(r"\{\{[^}]*\}\}|\{[^}]*\}")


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


def _intake_values(value):
    parsed = read_parsed_tree(f"({value})".encode(), "javascript")
    match parsed:
        case {"err": _}:
            return set(), True
    root = root_of(parsed)
    objects = list(filter(lambda node: node.type == "object", walk(root)))
    match root.has_error, objects:
        case False, [first, *_]:
            return _literal_object_fields(first)
        case _:
            return set(), True


def _template_manifest_fields(templates):
    manifests = {}
    for ctx in templates:
        scripts = filter(lambda node: node.type == "script_element", ctx["nodes"])
        for script in scripts:
            raw = next(filter(lambda child: child.type == "raw_text", script.named_children), None)
            for source in choose(raw is None, (), (raw,)):
                parsed = read_parsed_tree(source.text, "javascript")
                match parsed:
                    case {"err": _}:
                        continue
                for node in filter(lambda item: item.type == "variable_declarator", walk(root_of(parsed))):
                    name = _text(_field(node, "name"))
                    value = _field(node, "value")
                    match getattr(value, "type", None):
                        case "object":
                            fields, dynamic = _literal_object_fields(value)
                            state = manifests.setdefault(name, {"fields": set(), "dynamic": False})
                            state["fields"].update(fields)
                            state["dynamic"] |= dynamic
    return manifests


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


# inherits: hd=python/honest-check/honest-check.hd::check_references_from_sources -> feature=specs/features/honest-check.feature::check_references_from_sources uses recovered eligible routes and raw references -> test=python/honest-check/conformance/probe_check_references_from_sources.py::probe_check_references_from_sources
# hd: check_references_from_sources
def check_references_from_sources(sources, format_vocabulary):
    rule_config = empty_rule_config()
    contexts = []
    eligible = filter(lambda source: source["path"].endswith(_CODE_SUFFIXES), sources)
    for source in eligible:
        path, raw = source["path"], source["text"]
        parsed = read_parsed_tree(raw, grammar_for_path(path))
        progress = advance_parse(parsed, raw, path, rule_config)
        match progress["ready"]:
            case []:
                return progress["value"]
            case ready:
                contexts.extend(ready)
    raw_references = list(filter(lambda source: source["path"].endswith((".html", ".htm", ".css")), sources))
    return check_parsed_references(raw_references, contexts, format_vocabulary)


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


# inherits: hd=python/honest-check/honest-check.hd::check_roles_from_sources -> feature=specs/features/honest-check.feature::check_roles_from_sources reaches a recovered function through a cross-file dispatch table -> test=python/honest-check/conformance/probe_check_roles_from_sources.py::probe_check_roles_from_sources
# hd: check_roles_from_sources
def check_roles_from_sources(sources, declaration):
    rule_config = empty_rule_config()
    contexts = []
    eligible = iter(sources)
    for source in eligible:
        path, raw = source["path"], source["text"]
        source_grammar = grammar_for_path(path)
        match source_grammar:
            case {"err": _}:
                parsed = source_grammar
            case _:
                parsed = read_parsed_tree(raw, source_grammar)
        progress = advance_parse(parsed, raw, path, rule_config)
        match progress["ready"]:
            case []:
                return progress["value"]
            case ready:
                contexts.extend(ready)
    return check_parsed_roles(contexts, declaration)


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


# ---- the whole-program auth core (§HC-A001, §HC-A002) -----------------------


def _has_provider(ctx):
    calls = filter(lambda n: n.type in _CALL_TYPES, ctx["nodes"])
    return any(called_name(ctx, c) == "register_auth_provider" for c in calls)


def _keyword_true(decorator, name):
    from .decorators import _keyword_value

    return _keyword_value(decorator, name) == "True"


def _is_authorizing_link(ctx, fdef):
    return any(
        decorator_target(d) == "link" and _keyword_true(d, "authorizes")
        for d in decorators_of(ctx, fdef)
    )


def _authorizing_links(ctx):
    links = filter(lambda f: _is_authorizing_link(ctx, f), _top_level_function_defs(ctx))
    return [{"name": _function_name(f), "fdef": f, "ctx": ctx} for f in links]


# inherits: hd=python/honest-check/honest-check.hd::_references_actor -> feature=specs/features/honest-check.feature::_references_actor requires an actor identifier reference in the body -> test=python/honest-check/conformance/probe__references_actor.py::probe__references_actor
# hd: _references_actor
def _references_actor(entry):
    body = _field(entry["fdef"], "body")
    return body is not None and any(
        node.type == "identifier" and node.text == b"actor" for node in walk(body)
    )


def _auth_diagnostic(rule_id, severity, entry, message):
    return diagnostic(entry["ctx"], rule_id, severity, message, entry["fdef"])


def _a001(links):
    return pick(
        len(links) > 0,
        lambda: [_auth_diagnostic("HC-A001", "warning", links[0], "no AuthProvider registered; actor-using operations are unverifiable")],
        lambda: [],
    )


def _a002(links):
    firing = filter(lambda e: not _references_actor(e), links)
    return [
        _auth_diagnostic("HC-A002", "error", e, "actor trusted from request input instead of the boundary")
        for e in firing
    ]


# inherits: hd=python/honest-check/honest-check.hd::check_auth -> feature=specs/features/honest-check.feature::check_auth -> test=python/honest-check/conformance/probe_check_auth.py::probe_check_auth
# hd: check_auth
def check_auth(sources):
    return check_auth_from_sources(sources)


# inherits: hd=python/honest-check/honest-check.hd::check_auth_from_sources -> feature=specs/features/honest-check.feature::check_auth_from_sources uses recovered provider and actor body evidence -> test=python/honest-check/conformance/probe_check_auth_from_sources.py::probe_check_auth_from_sources
# hd: check_auth_from_sources
def check_auth_from_sources(sources):
    rule_config = empty_rule_config()
    contexts = []
    eligible = filter(lambda source: source["path"].endswith(_CODE_SUFFIXES), sources)
    for source in eligible:
        path, raw = source["path"], source["text"]
        parsed = read_parsed_tree(raw, grammar_for_path(path))
        progress = advance_parse(parsed, raw, path, rule_config)
        match progress["ready"]:
            case []:
                return progress["value"]
            case ready:
                contexts.extend(ready)
    return check_parsed_auth(contexts)


# inherits: hd=python/honest-check/honest-check.hd::check_parsed_auth -> feature=specs/features/honest-check.feature::check_parsed_auth uses recovered provider and actor body evidence -> test=python/honest-check/conformance/probe_check_parsed_auth.py::probe_check_parsed_auth
# hd: check_parsed_auth
def check_parsed_auth(contexts):
    """Run the two identity rules over the project's code as one set: HC-A001 warns
    when no provider is registered yet an authorizing link exists; HC-A002 errors on
    an authorizing link that never names the boundary-resolved actor (§HC-A001,
    §HC-A002)."""
    links = []
    registered = False
    for ctx in contexts:
        registered = registered or _has_provider(ctx)
        links.extend(_authorizing_links(ctx))
    return pick(registered, lambda: _a002(links), lambda: _a001(links))
