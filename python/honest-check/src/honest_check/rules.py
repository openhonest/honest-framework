"""Evaluate the construction and per-file rules, then apply suppression."""

import itertools

from honest_parse import language_of, walk

from ._util import choose, pick, read_or
from .analysis import (
    body_has_call,
    canonical_body,
    is_empty_default,
    link_is_impure,
    module_mutable_globals,
    predicate_is_risky,
    watched,
)
from .bindings import (
    _module_assignments,
    binding_keys,
    binding_slots,
    construction_maps,
    declared_persist_targets,
    dom_collect_names,
    feature_state_flag,
    features_vocabulary,
    module_dict_literals,
    vocabulary_binding_pairs,
    value_calls_collect,
    vocabulary_types,
)
from .decorators import (
    _keyword_value,
    decorator_expression,
    decorator_target,
    decorators_of,
    has_decorator,
    in_non_boundary_function,
    is_boundary_decorator,
    link_declares_emits,
)
from .diagnostics import diagnostic, file_diagnostic
from .dispatch_guards import _contains, _guarded_read, _hc_p020, _scope_of, _subscript_key
from .nodes import (
    _field,
    _text,
    bare_or_final_name,
    call_arguments,
    called_name,
    canonical_name,
    enclosing_function,
    is_main_guard,
    literal_string,
    mutated_names,
    nonlocal_names,
    own_body,
    param_names,
    string_members,
    underscore_self_name,
    within_class_init,
)

from .io_rules import _IO_WATCH, _call_target_watched, _hc_p004
from .orchestration_rules import _configured_findings, _hc_or001
from .suppression import (
    _diag_line, _directive_record, _directives, _is_directive,
    _matches, _resolve_one, _suppression_findings, apply_suppression,
)
from .rules_ast import _calls_named, _language, _top_level_functions
from .rules_construction import _HC008_WATCH, _at, _dict_pairs, _hc010, _links, _param_identifier, _sm_reachable, _startup_construction, _string_value, _subscript_string_key, _tuple_strings, check_chain_intake, check_construction


_CALL_TYPES = {"call", "call_expression"}


# ---- static per-file rules (§4.2) -------------------------------------------

_IF_TYPES = {"if_statement", "conditional_expression", "if_clause"}


def _hc_p001(ctx):
    candidates = filter(lambda n: n.type in _IF_TYPES, ctx["nodes"])
    firing = filter(lambda n: not is_main_guard(ctx, n), candidates)
    return [
        diagnostic(ctx, "HC-P001", "error", "branch not expressed as a dispatch table", n)
        for n in firing
    ]


def _hc_p002(ctx):
    tries = filter(lambda n: n.type == "try_statement", ctx["nodes"])
    caught = filter(lambda t: any(c.type == "except_clause" for c in t.named_children), tries)
    interior = filter(lambda t: in_non_boundary_function(ctx, t), caught)
    return [
        diagnostic(ctx, "HC-P002", "error", "exception caught in a non-boundary function", t)
        for t in interior
    ]


_APPROVED_BASES = {"TypedDict", "Protocol", "ABC", "Exception", "BaseException"}


def _has_approved_base(cls):
    supers = cls.child_by_field_name("superclasses")
    names = pick(
        supers is None,
        lambda: set(),
        lambda: set(c.text.decode("utf-8") for c in filter(lambda c: c.type == "identifier", supers.named_children)),
    )
    return len(names & _APPROVED_BASES) > 0


# inherits: hd=python/honest-check/honest-check.hd::_hc_p003 -> feature=specs/features/honest-check.feature::_hc_p003 reports implicit object inheritance when no actual Python base is declared -> test=python/honest-check/conformance/probe_p003_implicit_bases.py::probe_p003_implicit_bases
# inherits: hd=python/honest-check/honest-check.hd::_hc_p003 -> feature=specs/features/honest-check.feature::_hc_p003 accepts the five approved direct Python bases -> test=python/honest-check/conformance/probe_p003_approved_bases.py::probe_p003_approved_bases
# inherits: hd=python/honest-check/honest-check.hd::_hc_p003 -> feature=specs/features/honest-check.feature::_hc_p003 reports each disallowed direct Python base in source order -> test=python/honest-check/conformance/probe_p003_unauthorized_bases.py::probe_p003_unauthorized_bases
# inherits: hd=python/honest-check/honest-check.hd::_hc_p003 -> feature=specs/features/honest-check.feature::_hc_p003 preserves class-level fallback for unresolved Python bases -> test=python/honest-check/conformance/probe_p003_disputed_base_fallback.py::probe_p003_disputed_base_fallback
# inherits: hd=python/honest-check/honest-check.hd::_hc_p003 -> feature=specs/features/honest-check.feature::_hc_p003 accepts BaseException as the only direct Python base -> test=python/honest-check/conformance/probe_p003_base_exception_only.py::probe_p003_base_exception_only
# inherits: hd=python/honest-check/honest-check.hd::_hc_p003 -> feature=specs/features/honest-check.feature::_hc_p003 rejects an unrelated base although BaseException is approved -> test=python/honest-check/conformance/probe_p003_unrelated_base_rejected.py::probe_p003_unrelated_base_rejected
# hd: _hc_p003
def _hc_p003(ctx):
    findings = []
    classes = filter(lambda node: node.type == "class_definition", ctx["nodes"])
    for cls in classes:
        supers = cls.child_by_field_name("superclasses")
        bases = pick(
            supers is None,
            list,
            lambda: list(filter(
                lambda base: base.type not in {"keyword_argument", "dictionary_splat", "comment"},
                supers.named_children,
            )),
        )
        match bool(bases):
            case False:
                findings.append(diagnostic(ctx, "HC-P003", "error", "implicit object inheritance: no declared base", cls))
                continue
        identifiers = filter(lambda base: base.type == "identifier", bases)
        names = map(lambda base: base.text.decode("utf-8"), identifiers)
        disallowed = list(filter(lambda name: name not in _APPROVED_BASES, names))
        findings.extend(
            diagnostic(ctx, "HC-P003", "error", f"unauthorized direct base {name!r}", cls)
            for name in disallowed
        )
        match not disallowed and not _has_approved_base(cls):
            case True:
                findings.append(diagnostic(ctx, "HC-P003", "error", "class declaration (inheritance or bare class)", cls))
    return findings


_TYPE_CHECKS = {"isinstance", "type"}


def _hc_p005(ctx):
    calls = filter(lambda n: n.type in _CALL_TYPES, ctx["nodes"])
    firing = filter(
        lambda c: called_name(ctx, c) in _TYPE_CHECKS and in_non_boundary_function(ctx, c),
        calls,
    )
    return [
        diagnostic(ctx, "HC-P005", "warning", "isinstance() or type() in business logic", c)
        for c in firing
    ]


_CACHE_DECORATORS = {"lru_cache", "cache"}


def _hc_p006(ctx):
    decorated = filter(lambda n: n.type == "decorated_definition", ctx["nodes"])
    out = []
    for definition in decorated:
        decorators = filter(lambda c: c.type == "decorator", definition.children)
        cache_decorators = filter(lambda d: decorator_target(d) in _CACHE_DECORATORS, decorators)
        out.extend(
            [
                diagnostic(ctx, "HC-P006", "warning", "cache without a profiling annotation", d)
                for d in cache_decorators
            ]
        )
    return out


def _hc_p007(ctx):
    assignments = filter(lambda n: n.type == "assignment", ctx["nodes"])
    firing = filter(
        lambda a: underscore_self_name(_field(a, "left")) is not None and within_class_init(ctx, a),
        assignments,
    )
    return [
        diagnostic(ctx, "HC-P007", "warning", "instance state in a constructor", a)
        for a in firing
    ]


_LIFECYCLE_HOOKS = {
    "addEventListener", "componentDidMount", "componentWillUnmount", "componentDidUpdate",
    "useEffect", "useLayoutEffect", "ngOnInit", "ngOnDestroy", "connectedCallback",
    "disconnectedCallback",
}






def _hc_p014(ctx):
    callable_functions = filter(lambda f: body_has_call(f), _top_level_functions(ctx))
    groups = {}
    for function in callable_functions:
        groups.setdefault(canonical_body(function), []).append(function)
    out = []
    for members in groups.values():
        out.extend(
            pick(
                len(members) > 2,
                lambda: [
                    diagnostic(ctx, "HC-P014", "error", "recognizer reused across slots", min(members, key=lambda f: f.start_byte))
                ],
                lambda: [],
            )
        )
    return out


def _hc_p015(ctx):
    defaults = filter(lambda n: n.type in {"default_parameter", "typed_default_parameter"}, ctx["nodes"])
    firing = filter(lambda d: not is_empty_default(ctx, _field(d, "value")), defaults)
    return [
        diagnostic(ctx, "HC-P015", "error", "implicit default value absorbs the caller's omission", d)
        for d in firing
    ]


def _mutates_nonlocal(ctx, fdef):
    body = own_body(fdef)
    return len(nonlocal_names(body) & mutated_names(ctx, body)) > 0


def _hc_p016(ctx):
    functions = filter(lambda n: n.type == "function_definition", ctx["nodes"])
    firing = filter(lambda f: _mutates_nonlocal(ctx, f), functions)
    return [
        diagnostic(ctx, "HC-P016", "error", "nonlocal closure over mutable state", f)
        for f in firing
    ]


def _is_get_with_default(ctx, call):
    func = _field(call, "function")
    is_get = bool(
        func is not None and func.type == "attribute" and _text(_field(func, "attribute")) == "get"
    )
    return bool(is_get and len(call_arguments(ctx, call)["positionals"]) >= 2)


def _hc_p019(ctx):
    calls = filter(lambda n: n.type in _CALL_TYPES, ctx["nodes"])
    firing = filter(lambda c: _is_get_with_default(ctx, c), calls)
    return [
        diagnostic(ctx, "HC-P019", "error", "lookup with a fallback default serves an unknown key as a known one", c)
        for c in firing
    ]


def _hc009(ctx):
    out = []
    for vocab in _calls_named(ctx, "vocabulary"):
        base = vocabulary_types(ctx, vocab)["base_types"]
        risky = filter(
            lambda bt: bt["kind"] == "predicate" and predicate_is_risky(bt["recognizer"]),
            base.values(),
        )
        out.extend(
            [
                diagnostic(ctx, "HC009", "warning", "predicate may throw on non-matching input", vocab)
                for _ in risky
            ]
        )
    return out


_SERIALIZABLE_CLASS_BASES = {"TypedDict", "NamedTuple"}


def _class_bases(cls):
    supers = cls.child_by_field_name("superclasses")
    return pick(
        supers is None,
        lambda: set(),
        lambda: set(c.text.decode("utf-8") for c in filter(lambda c: c.type == "identifier", supers.named_children)),
    )


def _nonserializable_class_names(ctx):
    classes = filter(lambda n: n.type == "class_definition", ctx["nodes"])
    out = set()
    for cls in classes:
        name = _field(cls, "name")
        serializable = len(_class_bases(cls) & _SERIALIZABLE_CLASS_BASES) > 0
        out.update(
            pick(name is not None and not serializable, lambda: {name.text.decode("utf-8")}, lambda: set())
        )
    return out


def _returned_expression(return_node):
    return next(filter(lambda c: c.type != "return", return_node.children), None)


def _returns_class_instance(return_node, class_names):
    value = _returned_expression(return_node)
    return bool(
        value is not None
        and value.type == "call"
        and bare_or_final_name(_field(value, "function")) in class_names
    )


def _hc_p010(ctx):
    class_names = _nonserializable_class_names(ctx)
    returns = filter(lambda n: n.type == "return_statement", ctx["nodes"])
    firing = filter(
        lambda r: _returns_class_instance(r, class_names) and in_non_boundary_function(ctx, r),
        returns,
    )
    return [
        diagnostic(ctx, "HC-P010", "error", "pure function returns a non-serializable class instance; use a TypedDict or dict", r)
        for r in firing
    ]


def _hc_hf002(ctx):
    features = features_vocabulary(ctx)
    tables = module_dict_literals(ctx)
    out = []
    for sub in filter(lambda n: n.type == "subscript", ctx["nodes"]):
        value = _field(sub, "value")
        table_name = pick(getattr(value, "type", None) == "identifier", lambda: value.text.decode("utf-8"), lambda: None)
        key = _subscript_key(sub)
        flag = pick(getattr(key, "type", None) in _CALL_TYPES, lambda: feature_state_flag(ctx, key), lambda: None)
        states = read_or(features, flag, None)
        table_keys = read_or(tables, table_name, None)
        missing = pick(states is None or table_keys is None, lambda: set(), lambda: states - table_keys)
        out.extend(
            pick(
                len(missing) > 0,
                lambda: [diagnostic(ctx, "HC-HF002", "warning", "handler table missing an entry for a declared flag state", sub)],
                lambda: [],
            )
        )
    return out


# The closed set of HTTP response types §HC-P017 reads off a return annotation. A
# function annotated to return one of these produces HTTP output, and must be a @link
# with an emits vocabulary (or compose with a serializer @link) so its output is
# classified and testable.
_HTTP_RESPONSE_TYPES = {
    "Response", "HTMLResponse", "JSONResponse", "TemplateResponse",
    "PlainTextResponse", "RedirectResponse", "StreamingResponse", "FileResponse",
}


def _annotation_identifiers(annotation):
    # walk includes the root, so it finds bare identifiers as well as nested ones.
    identifiers = filter(lambda node: node.type == "identifier", walk(annotation))
    return {_text(node) for node in identifiers}


def _returns_http_response(fdef):
    annotation = _field(fdef, "return_type")
    names = pick(annotation is None, lambda: set(), lambda: _annotation_identifiers(annotation))
    return len(names & _HTTP_RESPONSE_TYPES) > 0


def _hc_p017(ctx):
    functions = filter(lambda n: n.type == "function_definition", ctx["nodes"])
    firing = filter(lambda f: _returns_http_response(f) and not link_declares_emits(ctx, f), functions)
    return [
        diagnostic(ctx, "HC-P017", "error", "function produces an HTTP response without being a declared @link with an emits vocabulary", f)
        for f in firing
    ]


# inherits: hd=python/honest-check/honest-check.hd::check_per_file -> feature=specs/features/honest-check.feature::check_per_file reports an emitted type neither produced nor accepted without a companion declaration -> test=python/honest-check/conformance/probe_check_per_file_hc010_phantom.py::probe_check_per_file_hc010_phantom
# inherits: hd=python/honest-check/honest-check.hd::check_per_file -> feature=specs/features/honest-check.feature::check_per_file allows an emitted type produced by a manifest assignment -> test=python/honest-check/conformance/probe_check_per_file_hc010_produced.py::probe_check_per_file_hc010_produced
# inherits: hd=python/honest-check/honest-check.hd::check_per_file -> feature=specs/features/honest-check.feature::check_per_file allows an emitted type accepted by the link -> test=python/honest-check/conformance/probe_check_per_file_hc010_accepted.py::probe_check_per_file_hc010_accepted
# inherits: hd=python/honest-check/honest-check.hd::check_per_file -> feature=specs/features/honest-check.feature::check_per_file does not warn on a link with no declared emitted types -> test=python/honest-check/conformance/probe_check_per_file_hc010_undeclared.py::probe_check_per_file_hc010_undeclared
# inherits: hd=python/honest-check/honest-check.hd::check_per_file -> feature=specs/features/honest-check.feature::check_per_file skips automatic binding -> test=python/honest-check/conformance/probe_check_per_file_hc005_automatic.py::probe_check_per_file_hc005_automatic
# inherits: hd=python/honest-check/honest-check.hd::check_per_file -> feature=specs/features/honest-check.feature::check_per_file allows an explicit binding for a declared base type -> test=python/honest-check/conformance/probe_check_per_file_hc005_base.py::probe_check_per_file_hc005_base
# inherits: hd=python/honest-check/honest-check.hd::check_per_file -> feature=specs/features/honest-check.feature::check_per_file allows an explicit binding for a declared composed type -> test=python/honest-check/conformance/probe_check_per_file_hc005_composed.py::probe_check_per_file_hc005_composed
# inherits: hd=python/honest-check/honest-check.hd::check_per_file -> feature=specs/features/honest-check.feature::check_per_file warns for an unknown explicit binding key -> test=python/honest-check/conformance/probe_check_per_file_hc005_unknown.py::probe_check_per_file_hc005_unknown
# inherits: hd=python/honest-check/honest-check.hd::check_per_file -> feature=specs/features/honest-check.feature::check_per_file reports an unknown literal flag against an explicitly empty FEATURES vocabulary -> test=python/honest-check/conformance/probe_check_per_file_empty_features.py::probe_check_per_file_empty_features
# inherits: hd=python/honest-check/honest-check.hd::check_per_file -> feature=specs/features/honest-check.feature::check_per_file skips local feature rules when FEATURES is absent or unreadable -> test=python/honest-check/conformance/probe_check_per_file_unreadable_features.py::probe_check_per_file_unreadable_features
# inherits: hd=python/honest-check/honest-check.hd::check_per_file -> feature=specs/features/honest-check.feature::check_per_file reports qualified JavaScript lifecycle calls -> test=python/honest-check/conformance/probe_check_per_file_javascript_lifecycle.py::probe_check_per_file_javascript_lifecycle
# inherits: hd=python/honest-check/honest-check.hd::check_per_file -> feature=specs/features/honest-check.feature::check_per_file reports only real-valued Python numeric defaults -> test=python/honest-check/conformance/probe_check_per_file_numeric_defaults.py::probe_check_per_file_numeric_defaults
# inherits: hd=python/honest-check/honest-check.hd::check_per_file -> feature=specs/features/honest-check.feature::check_per_file reports a disallowed Python base alongside an approved base -> test=python/honest-check/conformance/probe_p003_through_check_per_file.py::probe_p003_through_check_per_file
# inherits: hd=python/honest-check/honest-check.hd::check_per_file -> feature=specs/features/honest-check.feature::check_per_file reports HC-P004 for named JavaScript Ruby and Go functions -> test=python/honest-check/conformance/probe_p004_check_per_file_cross_language_p004.py::probe_p004_check_per_file_cross_language_p004
# hd: check_per_file
def check_per_file(ctx):
    """The static per-file rule sub-core (§4.2): the HC-P purity rules, the predicate
    rules HC005, HC009, and HC010, the non-serializable-return rule
    HC-P010, the undeclared-serializer rule HC-P017 and the feature-flag rules
    HC-HF001/HC-HF002, folded over the declaration
    graph."""
    binding_findings = []
    for vocabs, binding in vocabulary_binding_pairs(ctx):
        known = set()
        for vocab in vocabs:
            surface = vocabulary_types(ctx, vocab)
            known.update(surface["base_names"], surface["composed_type_names"])
        binding_findings.extend(
            diagnostic(ctx, "HC005", "warning", f"binding references undefined vocabulary type {key!r}", binding)
            for key in sorted(binding_keys(ctx, binding) - known)
        )
    calls = list(filter(lambda node: node.type in _CALL_TYPES, ctx["nodes"]))
    named_calls = ((call, called_name(ctx, call)) for call in calls)
    lifecycle_findings = [
        diagnostic(
            ctx, "HC-P011", "error",
            f"Lifecycle hook {name!r}. Use HTMX attributes or server-rendered HTML.",
            call,
        )
        for call, name in filter(lambda entry: entry[1] in _LIFECYCLE_HOOKS, named_calls)
    ]
    tables = module_dict_literals(ctx)
    feature_findings = []
    for call in pick("FEATURES" in tables, lambda: calls, list):
        flag = feature_state_flag(ctx, call)
        fire = flag is not None and flag not in tables["FEATURES"]
        feature_findings.extend(
            pick(
                fire,
                lambda: [diagnostic(ctx, "HC-HF001", "error", f"feature_state references a flag not declared in FEATURES: {flag!r}", call)],
                list,
            )
        )
    return (
        binding_findings
        + _hc010(ctx)
        + _hc_p001(ctx)
        + _hc_p002(ctx)
        + _hc_p003(ctx)
        + _hc_p004(ctx)
        + _hc_p005(ctx)
        + _hc_p006(ctx)
        + _hc_p007(ctx)
        + _hc_p010(ctx)
        + lifecycle_findings
        + _hc_p014(ctx)
        + _hc_p015(ctx)
        + _hc_p016(ctx)
        + _hc_p017(ctx)
        + _hc_p019(ctx)
        + _hc_p020(ctx)
        + _hc009(ctx)
        + feature_findings
        + _hc_hf002(ctx)
        + _hc_or001(ctx)
    )


# ---- the rule-running core (§3.4) -------------------------------------------


def _hc_st002(ctx):
    match _language(ctx):
        case "javascript":
            pass
        case _:
            return []
    names = dom_collect_names(ctx)
    match bool(names):
        case False:
            return []
    statements = (
        child
        for node in ctx["root"].named_children
        for child in choose(node.type == "export_statement", node.named_children, (node,))
    )
    bindings = (
        binding
        for statement in filter(lambda node: node.type in {"lexical_declaration", "variable_declaration"}, statements)
        for binding in filter(lambda node: node.type == "variable_declarator", statement.named_children)
    )
    return [
        diagnostic(ctx, "HC-ST002", "error", "Module binding caches a DOM collect result. Read user state inside the action that uses it.", binding)
        for binding in filter(
            lambda node: _field(node, "value") is not None
            and value_calls_collect(_field(node, "value"), names),
            bindings,
        )
    ]


def _hc_st001(ctx):
    writers = read_or(ctx, "persist_writers", ())
    match writers:
        case ():
            return []
    targets = declared_persist_targets(ctx, writers)
    calls = filter(lambda node: node.type == "call", ctx["nodes"])
    return [
        diagnostic(ctx, "HC-ST001", "error", "Persisted state write in an interior function. Move it to a declared I/O boundary.", call)
        for call in filter(
            lambda node: _text(_field(node, "function")) in targets and in_non_boundary_function(ctx, node),
            calls,
        )
    ]


def _reflective_call_evidence(ctx, node):
    args = call_arguments(ctx, node)["positionals"]
    match _text(_field(node, "function")), args:
        case "eval" | "exec", [_, *_]:
            return "error"
        case "getattr", [_, key, *_]:
            return _reflection_key_evidence(key)
        case "importlib.import_module" | "__import__", [key, *_]:
            return _reflection_key_evidence(key)
    return None


def _reflection_key_evidence(key):
    match key.type:
        case "string":
            fields = filter(lambda part: part.type == "interpolation", key.named_children)
            evidence = {_reflection_key_evidence(_field(part, "expression")) for part in fields}
            return choose("error" in evidence, "error", choose("info" in evidence, "info", None))
        case "identifier":
            params = _field(enclosing_function(key), "parameters")
            candidates = pick(
                params is None,
                tuple,
                lambda: tuple(filter(lambda param: _text(key) in param_names(param), params.named_children)),
            )
            match candidates:
                case [param]:
                    return choose(_finite_literal_annotation(_field(param, "type")), None, "error")
                case _:
                    return "info"
        case _:
            return "info"


def _finite_literal_annotation(annotation):
    match getattr(annotation, "named_children", ()):
        case [generic]:
            match generic.type, generic.named_children:
                case "generic_type", [constructor, values]:
                    return _text(constructor) == "Literal" and bool(values.named_children) and all(
                        len(item.named_children) == 1 and item.named_children[0].type == "string"
                        for item in values.named_children
                    )
                case "subscript", _:
                    head = _field(generic, "value")
                    members = generic.children_by_field_name("subscript")
                    qualified_name = (_text(_field(head, "object")), _text(_field(head, "attribute")))
                    return qualified_name == ("typing", "Literal") and all(
                        member.type == "string" and not member.text.lower().lstrip(b"r").startswith((b"b", b"f"))
                        for member in members
                    )
    return False


def _dynamic_call_evidence(ctx, call, bindings):
    target = _field(call, "function")
    match _text(target):
        case "eval" | "exec":
            return _reflective_call_evidence(ctx, call)
    owner = pick(getattr(target, "type", None) == "attribute", lambda: _field(target, "object"), lambda: target)
    match getattr(owner, "type", None):
        case "call":
            return _reflective_call_evidence(ctx, owner)
        case "identifier":
            return _assigned_call_evidence(ctx, owner, bindings)
    return None


def _hc_p018(ctx):
    messages = {
        "error": "Call target is unbounded. Use a finite dispatch table.",
        "info": "Call target bounds could not be determined. Declare the finite dispatch targets.",
    }
    calls = filter(lambda node: node.type == "call", ctx["nodes"])
    bindings = {}
    for assignment in filter(lambda node: node.type == "assignment", ctx["nodes"]):
        left = _field(assignment, "left")
        bindings.setdefault(_text(left), []).append(assignment)
    evidence = ((call, _dynamic_call_evidence(ctx, call, bindings)) for call in calls)
    return [
        diagnostic(ctx, "HC-P018", severity, messages[severity], call)
        for call, severity in filter(lambda item: item[1] is not None, evidence)
    ]


def _roles_from(declaration):
    return {fn["name"]: fn["role"] for fn in declaration["functions"]}


# inherits: hd=python/honest-check/honest-check.hd::check_source -> feature=specs/features/honest-check.feature::check_source runs per-file rules with exact definition roles -> test=python/honest-check/conformance/probe_check_source_definition_roles.py::probe_check_source_definition_roles
# hd: check_source
def check_source(context, declaration, *, startup=False):
    """The pure rule-running core (§3.4): the HC-SYN parse gate first, then the two
    rule sub-cores and the suppression pass. A violation returns as a Diagnostic,
    never an exception."""
    syntax = []
    match context["root"].has_error:
        case True:
            syntax.append(file_diagnostic(context["path"], "HC-SYN", "error", "source does not parse"))
            match startup:
                case True:
                    return syntax
            statements = filter(lambda node: not node.has_error, context["root"].named_children)
            context = {**context, "nodes": [node for statement in statements for node in walk(statement)]}

    match declaration:
        case None:
            roles = context["roles"]
        case {"functions": _}:
            roles = _roles_from(declaration)
        case exact_roles:
            roles = exact_roles

    ctx = {**context, "roles": roles}
    combined = pick(
        startup is True,
        lambda: _startup_construction(ctx, True),
        lambda: (
            check_construction(ctx) + check_per_file(ctx) + _hc_st001(ctx)
            + _hc_st002(ctx) + _hc_p018(ctx) + _configured_findings(ctx)
        ),
    )
    return syntax + apply_suppression(ctx, combined)


# hd: _assigned_call_evidence
def _assigned_call_evidence(ctx, owner, bindings):
    candidates = reversed(read_or(bindings, _text(owner), ()))
    earlier = filter(lambda node: node.end_byte <= owner.start_byte, candidates)
    binding = next(filter(lambda node: _scope_of(node) == _scope_of(owner), earlier), None)
    value = _field(binding, "right")
    match _text(_field(value, "function")):
        case "getattr" | "importlib.import_module" | "__import__":
            evidence = _reflective_call_evidence(ctx, value)
        case _:
            return None
    # A binding inside a different branch need not reach this call.
    conditional = not _contains(binding.parent.parent, owner)
    return choose(conditional and evidence == "error", "info", evidence)
