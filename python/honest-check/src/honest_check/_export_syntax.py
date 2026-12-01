"""Read literal Python exports and verify exception bindings from parsed syntax."""

import builtins
import codecs
import inspect
import re
from pathlib import Path

from honest_parse import walk

from ._util import choose, pick, read_or
from .nodes import _field, _text


# inherits: hd=python/honest-check/honest-check.hd::normalize_exports -> feature=specs/features/honest-check.feature::normalize_exports separates normalized export-list bytes from binding evidence -> test=python/honest-check/conformance/probe_normalize_exports.py::probe_normalize_exports
# hd: normalize_exports
def normalize_exports(export_source: bytes) -> bytes:
    return export_source.replace(b"\r\n", b"\n").replace(b"\r", b"\n")


# inherits: hd=python/honest-check/honest-check.hd::export_inputs -> feature=specs/features/honest-check.feature::export_inputs pairs independently prepared initializer contexts -> test=python/honest-check/conformance/probe_export_inputs.py::probe_export_inputs
# hd: export_inputs
def export_inputs(original, normalized, invalid_list_location: str | None):
    return {
        "original": original,
        "normalized": normalized,
        "invalid_list_location": invalid_list_location,
    }


# inherits: hd=python/honest-check/honest-check.hd::_exported_names -> feature=specs/features/honest-check.feature::_exported_names returns an empty set when export source is omitted -> test=python/honest-check/conformance/probe__exported_names_omitted.py::probe__exported_names_omitted
# inherits: hd=python/honest-check/honest-check.hd::_exported_names -> feature=specs/features/honest-check.feature::_exported_names preserves the supplied initializer result -> test=python/honest-check/conformance/probe__exported_names_supplied.py::probe__exported_names_supplied
# hd: _exported_names
def _exported_names(export_context):
    return pick(export_context is None, set, lambda: _read_all(export_context))


# inherits: hd=python/honest-check/honest-check.hd::_read_all -> feature=specs/features/honest-check.feature::_read_all reads literal export names including an empty list -> test=python/honest-check/conformance/probe__read_all_literal.py::probe__read_all_literal
# inherits: hd=python/honest-check/honest-check.hd::_read_all -> feature=specs/features/honest-check.feature::_read_all returns NOTHING when no unique literal export list is present -> test=python/honest-check/conformance/probe__read_all_invalid.py::probe__read_all_invalid
# inherits: hd=python/honest-check/honest-check.hd::_read_all -> feature=specs/features/honest-check.feature::_read_all distinguishes direct export list writes from ordinary reads -> test=python/honest-check/conformance/probe__read_all_direct_writes.py::probe__read_all_direct_writes
# inherits: hd=python/honest-check/honest-check.hd::_read_all -> feature=specs/features/honest-check.feature::_read_all returns an intact export list despite unrelated syntax damage -> test=python/honest-check/conformance/probe_read_all_recovers_intact_exports.py::probe_read_all_recovers_intact_exports
# inherits: hd=python/honest-check/honest-check.hd::_read_all -> feature=specs/features/honest-check.feature::_read_all returns NOTHING when recovery leaves damaged export evidence -> test=python/honest-check/conformance/probe_damaged_exports.py::probe_damaged_exports
# inherits: hd=python/honest-check/honest-check.hd::_read_all -> feature=specs/features/honest-check.feature::_read_all returns NOTHING when recovery retains competing export evidence -> test=python/honest-check/conformance/probe_competing_exports.py::probe_competing_exports
# inherits: hd=python/honest-check/honest-check.hd::_read_all -> feature=specs/features/honest-check.feature::_read_all returns NOTHING when recovery separates an unfinished export write -> test=python/honest-check/conformance/probe_read_all_unfinished_export_write.py::probe_read_all_unfinished_export_write
# inherits: hd=python/honest-check/honest-check.hd::_read_all -> feature=specs/features/honest-check.feature::_read_all preserves raw backslashes and decodes ordinary escapes -> test=python/honest-check/conformance/probe_read_all_string_escapes.py::probe_read_all_string_escapes
# inherits: hd=python/honest-check/honest-check.hd::_read_all -> feature=specs/features/honest-check.feature::_read_all keeps a literal list when an import comment mentions its name -> test=python/honest-check/conformance/probe_read_all_import_comment.py::probe_read_all_import_comment
# inherits: hd=python/honest-check/honest-check.hd::_read_all -> feature=specs/features/honest-check.feature::_read_all rejects nonliteral string expressions and bytes -> test=python/honest-check/conformance/probe_read_all_nonliteral_strings.py::probe_read_all_nonliteral_strings
# inherits: hd=python/honest-check/honest-check.hd::_read_all -> feature=specs/features/honest-check.feature::_read_all rejects a malformed escape in a listed string -> test=python/honest-check/conformance/probe_read_all_malformed_escape.py::probe_read_all_malformed_escape
# inherits: hd=python/honest-check/honest-check.hd::_read_all -> feature=specs/features/honest-check.feature::_read_all rejects a non-UTF-8 byte inside a listed string -> test=python/honest-check/conformance/probe_read_all_non_utf8.py::probe_read_all_non_utf8
# inherits: hd=python/honest-check/honest-check.hd::_read_all -> feature=specs/features/honest-check.feature::_read_all rejects a literal list with a competing import binding -> test=python/honest-check/conformance/probe_read_all_competing_import.py::probe_read_all_competing_import
# hd: _read_all
def _read_all(export_context):
    """Read an unambiguous literal export list from normalized initializer syntax."""
    source = export_context["source"]
    root = export_context["root"]
    assignments = [
        child
        for statement in filter(lambda node: node.type == "expression_statement", root.named_children)
        for child in filter(lambda node: node.type == "assignment", statement.named_children)
    ]
    all_assigns = list(filter(lambda node: _text(_field(node, "left")) == "__all__", assignments))
    assigned = pick(len(all_assigns) == 1, lambda: _field(all_assigns[0], "right"), lambda: None)
    binding_fields = {
        "assignment": "left", "augmented_assignment": "left", "for_statement": "left",
        "named_expression": "name", "as_pattern": "alias",
        "class_definition": "name", "function_definition": "name",
    }
    scope_kinds = {"class_definition", "function_definition", "lambda"}
    pattern_kinds = {"pattern_list", "list_pattern", "tuple_pattern", "list_splat_pattern", "expression_list"}
    mutations = {
        "__all__.append", "__all__.extend", "__all__.insert", "__all__.remove", "__all__.pop",
        "__all__.clear", "__all__.sort", "__all__.reverse", "__all__.__setitem__", "__all__.__delitem__",
    }
    pending = list(root.named_children)
    writes = 0
    damaged = False
    while pending:
        node = pending.pop()
        scope_body = pick(node.type in scope_kinds, lambda: _field(node, "body"), lambda: None)
        pending.extend(filter(lambda child: child != scope_body, node.named_children))
        damaged = damaged or (
            node.type == "ERROR"
            and any(child.type == "identifier" and child.text == b"__all__" for child in walk(node))
        )
        field = read_or(binding_fields, node.type, "")
        target = pick(node.type == "delete_statement", lambda: node, lambda: _field(node, field))
        target_nodes = pick(target is None, tuple, lambda: walk(target))
        names_on_target = filter(lambda child: child.type == "identifier" and child.text == b"__all__", target_nodes)
        bound = any(
            child == target or child.parent.type in pattern_kinds
            or (child.parent.type in {"subscript", "attribute"} and child == child.parent.named_children[0])
            or child.parent.type in {"as_pattern_target", "delete_statement"}
            for child in names_on_target
        )
        imported = filter(
            lambda child: node.type in {"import_statement", "import_from_statement"}
            and child != _field(node, "module_name") and child.type != "comment",
            node.named_children,
        )
        rebound = any(_text(_field(child, "alias") or child).split(".", 1)[0] == "__all__" for child in imported)
        mutated = node.type == "call" and _text(_field(node, "function")) in mutations
        writes += bool(bound or rebound or mutated)
    literal = (
        not damaged and assigned is not None and assigned.type == "list"
        and not all_assigns[0].has_error
    )
    match literal and writes == 1:
        case False:
            return None

    names = set()
    valid = True
    for entry in filter(lambda node: node.type != "comment", assigned.named_children):
        valid = valid and entry.type in {"string", "concatenated_string"}
        tokens = pick(entry.type == "concatenated_string", lambda: entry.named_children, lambda: (entry,))
        parts = []
        for token in filter(lambda node: node.type == "string", tokens):
            opening, *_, closing = token.named_children
            prefix = opening.text.lower().rstrip(b"\"'")
            valid = valid and prefix in {b"", b"r", b"u"}
            escapes = list(filter(lambda node: prefix != b"r" and node.type == "escape_sequence", walk(token)))
            bounds = [opening.end_byte, *(point for escape in escapes for point in (escape.start_byte, escape.end_byte)), closing.start_byte]
            raw = [source[start:end] for start, end in zip(bounds[::2], bounds[1::2], strict=True)]
            decoded = [codecs.decode(escape.text, "unicode_escape", "ignore") for escape in escapes]
            valid = valid and all(value or escape.text == b"\\\n" for escape, value in zip(escapes, decoded, strict=True))
            valid = valid and (prefix == b"r" or not any(re.search(rb"\\[xuUN]", chunk) for chunk in raw))
            literals = [chunk.decode("utf-8", "surrogateescape") for chunk in raw]
            valid = valid and not any(0xDC80 <= ord(character) <= 0xDCFF for chunk in literals for character in chunk)
            parts.append("".join(literal + value for literal, value in zip(literals, [*decoded, ""], strict=True)))
        names.add("".join(parts))
    return choose(valid, names, None)


# inherits: hd=python/honest-check/honest-check.hd::parsed_exception_names -> feature=specs/features/honest-check.feature::parsed_exception_names -> test=python/honest-check/conformance/probe_parsed_exception_names.py::probe_parsed_exception_names
# inherits: hd=python/honest-check/honest-check.hd::parsed_exception_names -> feature=specs/features/honest-check.feature::parsed_exception_names returns the empty set when no names are advertised -> test=python/honest-check/conformance/probe_parsed_exception_names_empty_exports.py::probe_parsed_exception_names_empty_exports
# inherits: hd=python/honest-check/honest-check.hd::parsed_exception_names -> feature=specs/features/honest-check.feature::parsed_exception_names verifies a parenthesized import alias with a comment -> test=python/honest-check/conformance/probe_parsed_exception_names_import_comment.py::probe_parsed_exception_names_import_comment
# hd: parsed_exception_names
def parsed_exception_names(contexts, initializer):
    advertised = _exported_names(initializer["normalized"])
    original = initializer["original"]
    match bool(advertised) and original is not None:
        case False:
            return set()

    python_contexts = list(filter(lambda ctx: ctx["path"].endswith(".py"), contexts))
    origins = {
        Path(ctx["path"]) for ctx in filter(
            lambda ctx: Path(ctx["path"]).name == "__init__.py" and ctx["source"] == original["source"],
            python_contexts,
        )
    }
    initializer = Path(original["path"])
    verified_origin = origins == {initializer}
    python_roots = {Path(ctx["path"]): ctx["root"] for ctx in python_contexts}
    python_roots[initializer] = original["root"]
    package = initializer.parent
    builtin_exceptions = {
        name for name, _ in filter(lambda pair: inspect.isclass(pair[1]) and issubclass(pair[1], BaseException), vars(builtins).items())
    }
    package_bindings = {}
    binding_nodes = {
        "class_definition", "assignment", "augmented_assignment", "function_definition",
        "decorated_definition", "import_statement", "import_from_statement",
    }
    for path, root in python_roots.items():
        bindings = {}
        statements = map(
            lambda statement: pick(
                statement.type == "expression_statement",
                lambda: next(iter(statement.named_children), statement),
                lambda: statement,
            ),
            root.named_children,
        )
        for node in filter(lambda item: item.type in binding_nodes, statements):
            candidates = {}
            unshadowed_bases = builtin_exceptions - bindings.keys()
            match node.type:
                case "class_definition":
                    name = _text(_field(node, "name"))
                    bases = _field(node, "superclasses")
                    base_nodes = pick(bases is None, tuple, lambda: bases.named_children)
                    direct_exception = any(_text(base) in unshadowed_bases for base in base_nodes)
                    candidates[name] = choose(direct_exception, "exception", None)
                case "assignment" | "augmented_assignment":
                    target = _field(node, "left")
                    name = _text(target)
                    value = _field(node, "right")
                    direct = node.type == "assignment" and value is not None
                    constructor = direct and value.type == "call" and "type" not in bindings
                    constructor = constructor and _text(_field(value, "function")) == "type"
                    args = pick(constructor, lambda: _field(value, "arguments").named_children, tuple)
                    bases = pick(len(args) == 3 and args[1].type == "tuple", lambda: args[1].named_children, tuple)
                    direct_exception = bool(bases) and all(_text(base) in unshadowed_bases for base in bases)
                    candidates[name] = choose(direct_exception, "exception", None)
                case "function_definition" | "decorated_definition":
                    definition = pick(node.type == "decorated_definition", lambda: _field(node, "definition"), lambda: node)
                    candidates[_text(_field(definition, "name"))] = None
                case _:
                    module_node = _field(node, "module_name")
                    imports = filter(lambda child: child != module_node and child.type != "comment", node.named_children)
                    for imported in imports:
                        aliased = imported.type == "aliased_import"
                        original = _text(pick(aliased, lambda: _field(imported, "name"), lambda: imported))
                        public = pick(aliased, lambda: _text(_field(imported, "alias")), lambda: original.split(".")[0])
                        origin = choose(
                            verified_origin and path == initializer and module_node is not None,
                            (_text(module_node), original),
                            None,
                        )
                        candidates[public] = origin
            for name, conclusion in candidates.items():
                bindings[name] = choose(name in bindings, None, conclusion)
        package_bindings[path] = bindings

    verified = set()
    initializer_bindings = read_or(package_bindings, initializer, {})
    for public in advertised:
        match initializer_bindings.get(public):
            case "exception":
                verified.add(public)
            case (module, original):
                parts = module.split(".")
                within_package = parts[0] in {"", package.name} and all(parts[1:])
                target = package.joinpath(*parts[1:])
                candidates = [
                    path for path in filter(
                        lambda path: within_package and path != initializer and path in package_bindings,
                        (target / "__init__.py", target.parent / f"{target.name}.py"),
                    )
                ]
                evidence = pick(len(candidates) == 1, lambda: package_bindings[candidates[0]].get(original), lambda: None)
                verified.update(choose(evidence == "exception", (public,), ()))
    return verified
