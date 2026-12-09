"""The import-alias resolver (§3.3, §3.5) and the per-file CheckContext builder
(§3.4). build_context assembles the one shared parse every rule reads; it parses
once, resolves aliases once, and hands the record to check_source."""

from honest_parse import language_of, parse, walk

from ._util import choose, pick
from .nodes import _field, _text

_FRAMEWORK_MODULES = {
    "honest_type", "honest_test", "honest_persist", "honest_dom", "honest_page",
    "honest_format", "honest_check", "honest_design", "honest_parse", "honest_auth",
    "honest_state", "honest_observe", "honest_components", "honest_compose",
}


def _from_one(imported):
    return choose(
        imported.type == "aliased_import",
        {_text(_field(imported, "alias")): _text(_field(imported, "name"))},
        {imported.text.decode("utf-8"): imported.text.decode("utf-8")},
    )


def _from_aliases(statement):
    module = _text(_field(statement, "module_name"))
    return pick(
        module not in _FRAMEWORK_MODULES,
        lambda: {},
        lambda: _collect_from_binds(statement),
    )


def _collect_from_binds(statement):
    module_node = _field(statement, "module_name")
    imports = filter(
        lambda c: c != module_node and c.type in {"aliased_import", "dotted_name"},
        statement.named_children,
    )
    out = {}
    for imported in imports:
        out.update(_from_one(imported))
    return out


def _aliased_module(node):
    name = _text(_field(node, "name"))
    alias = _text(_field(node, "alias"))
    return choose(name in _FRAMEWORK_MODULES, {f"{alias}.*": f"{name}.*"}, {})


def _plain_module(node):
    name = node.text.decode("utf-8")
    return choose(name in _FRAMEWORK_MODULES, {f"{name}.*": f"{name}.*"}, {})


def _import_one(node):
    return choose(node.type == "aliased_import", _aliased_module(node), _plain_module(node))


def _import_aliases(statement):
    out = {}
    for node in filter(
        lambda c: c.type in {"aliased_import", "dotted_name"}, statement.named_children
    ):
        out.update(_import_one(node))
    return out


# inherits: hd=python/honest-check/honest-check.hd::resolve_aliases -> feature=specs/features/honest-check.feature::resolve_aliases -> test=python/honest-check/conformance/probe_resolve_aliases.py::probe_resolve_aliases
# inherits: hd=python/honest-check/honest-check.hd::resolve_aliases -> feature=specs/features/honest-check.feature::resolve_aliases returns the exact map for the closed Python module set -> test=python/honest-check/conformance/probe_resolve_aliases_closed_modules.py::probe_resolve_aliases_closed_modules
# hd: resolve_aliases
def resolve_aliases(root, source):
    """The import-alias map from each local name a framework import bound to that
    import's canonical framework name (§3.3)."""
    nodes = walk(root)
    out = {}
    for statement in filter(lambda n: n.type == "import_from_statement", nodes):
        out.update(_from_aliases(statement))
    for statement in filter(lambda n: n.type == "import_statement", nodes):
        out.update(_import_aliases(statement))
    return out


# inherits: hd=python/honest-check/honest-check.hd::build_context -> feature=specs/features/honest-check.feature::build_context -> test=python/honest-check/conformance/probe_build_context.py::probe_build_context
# inherits: hd=python/honest-check/honest-check.hd::build_context -> feature=specs/features/honest-check.feature::build_context preserves Python fallback and a recovered root -> test=python/honest-check/conformance/probe_build_context_recovered.py::probe_build_context_recovered
# hd: build_context
def build_context(source, path, rule_config):
    return context_from_source(source, path, rule_config)


# inherits: hd=python/honest-check/honest-check.hd::context_from_source -> feature=specs/features/honest-check.feature::context_from_source assembles a recovered context -> test=python/honest-check/conformance/probe_context_from_source_recovered.py::probe_context_from_source_recovered
# hd: context_from_source
def context_from_source(source, path, rule_config):
    grammar = grammar_for_path(path)
    parsed = read_parsed_tree(source, grammar)
    return advance_parse(parsed, source, path, rule_config)["value"]


# inherits: hd=python/honest-check/honest-check.hd::advance_parse -> feature=specs/features/honest-check.feature::advance_parse prepares the context for an intact tree -> test=python/honest-check/conformance/probe_advance_parse.py::probe_advance_parse
# inherits: hd=python/honest-check/honest-check.hd::advance_parse -> feature=specs/features/honest-check.feature::advance_parse prepares the context for a recovered tree -> test=python/honest-check/conformance/probe_advance_parse.py::probe_advance_parse
# inherits: hd=python/honest-check/honest-check.hd::advance_parse -> feature=specs/features/honest-check.feature::advance_parse preserves the failure for an explicit unknown grammar -> test=python/honest-check/conformance/probe_advance_parse.py::probe_advance_parse
# hd: advance_parse
def advance_parse(parsed, source, path, rule_config):
    match parsed:
        case {"err": _}:
            return {"value": parsed, "ready": []}
    context = assemble_context(root_of(parsed), source, path, rule_config)
    return {"value": context, "ready": [context]}


# inherits: hd=python/honest-check/honest-check.hd::read_parsed_tree -> feature=specs/features/honest-check.feature::read_parsed_tree keeps grammar recovery and parser failures distinct -> test=python/honest-check/conformance/probe_read_parsed_tree_contract.py::probe_read_parsed_tree_contract
# hd: read_parsed_tree
def read_parsed_tree(source, grammar):
    return parse(source, grammar)


# inherits: hd=python/honest-check/honest-check.hd::grammar_for_path -> feature=specs/features/honest-check.feature::grammar_for_path -> test=python/honest-check/conformance/probe_grammar_for_path.py::probe_grammar_for_path
# hd: grammar_for_path
def grammar_for_path(path):
    language = language_of(path)
    match language:
        case {"err": _}:
            return "python"
    return language["ok"]


# inherits: hd=python/honest-check/honest-check.hd::root_of -> feature=specs/features/honest-check.feature::root_of -> test=python/honest-check/conformance/probe_root_of.py::probe_root_of
# hd: root_of
def root_of(tree):
    return tree.root_node


# inherits: hd=python/honest-check/honest-check.hd::assemble_context -> feature=specs/features/honest-check.feature::assemble_context preserves byte spans on a recovered tree -> test=python/honest-check/conformance/probe_assemble_context_recovered.py::probe_assemble_context_recovered
# hd: assemble_context
def assemble_context(root, source, path, rule_config):
    min_run = 3
    match rule_config:
        case {"HC-OR003": {"min_run": configured_min_run}}:
            min_run = configured_min_run
    resolved = {**rule_config, "HC-OR003": {"min_run": min_run}}
    return {
        "root": root,
        "nodes": walk(root),
        "aliases": resolve_aliases(root, source),
        "roles": {},
        "source": source,
        "path": path,
        "rule_config": resolved,
    }
