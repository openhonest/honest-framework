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


# Re-export the names moved to the split files, so honest_check.crossing keeps its import
# surface: every caller, __init__, and conformance probe still resolves them here.
from .references import (
    _literal_object_fields,
    _node_ancestors,
    _reference_diagnostic,
    _route_intake_vocabularies,
    _route_map,
    check_parsed_references,
    check_references,
)
from .roles import (
    _call_graph,
    _dispatch_tables,
    _emit_orphans,
    _role_entries,
    check_owned_roles,
    check_parsed_roles,
    check_roles,
    role_names,
)
from .auth import (
    _authorizing_links,
    _references_actor,
    check_auth,
    check_parsed_auth,
)
