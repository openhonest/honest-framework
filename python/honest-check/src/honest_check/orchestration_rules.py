"""Configured checks of declared orchestrator bodies."""

from itertools import combinations

from ._util import choose, read_or
from .analysis import longest_shared_run
from .decorators import has_decorator
from .diagnostics import diagnostic
from .nodes import _field, _function_name, _text, called_name, own_body


# inherits: hd=python/honest-check/honest-check.hd::_orchestrator_sequences -> feature=specs/features/honest-check.feature::_orchestrator_sequences uses exact roles and a definition's own calls -> test=python/honest-check/conformance/probe_orchestrator_sequences.py::probe_orchestrator_sequences
# hd: _orchestrator_sequences
def _orchestrator_sequences(ctx):
    roles = ctx["roles"]
    match next(iter(roles), None):
        case str():
            role_key = _function_name
        case _:
            role_key = lambda node: node.start_byte

    sequences = []
    for node in filter(lambda item: item.type == "function_definition", ctx["nodes"]):
        role = read_or(roles, role_key(node), None)
        declared = role == "orchestrator" or (role is None and has_decorator(ctx, node, "orchestrator"))
        for definition in choose(declared, (node,), ()):
            calls = [
                called_name(ctx, call) or f"<unknown call at byte {call.start_byte}>"
                for call in filter(lambda item: item.type == "call", own_body(definition))
            ]
            sequences.append({"definition": definition, "name": _function_name(definition), "calls": calls})
    return sequences


# inherits: hd=python/honest-check/honest-check.hd::check_orchestrator_duplication -> feature=specs/features/honest-check.feature::check_orchestrator_duplication warns once for an eligible pair -> test=python/honest-check/conformance/probe_check_orchestrator_duplication.py::probe_check_orchestrator_duplication
# hd: check_orchestrator_duplication
def check_orchestrator_duplication(ctx, min_run):
    findings = []
    for left, right in combinations(_orchestrator_sequences(ctx), 2):
        length = longest_shared_run(ctx, left["calls"], right["calls"])
        for shared in choose(length >= min_run, (length,), ()):
            findings.append(diagnostic(
                ctx,
                "HC-OR003",
                "warning",
                f"Orchestrators {left['name']!r} and {right['name']!r} share {shared} consecutive "
                "operations. Consider a pure helper or a chain if the shared behavior involves I/O.",
                right["definition"],
            ))
    return findings


def _hc_or001(ctx):
    orchestrators = _orchestrator_sequences(ctx)
    top_level = {
        _function_name(node): node
        for node in filter(
            lambda node: node.type == "function_definition"
            and node.parent is not None and (
                node.parent.type == "module"
                or (node.parent.type == "decorated_definition" and node.parent.parent.type == "module")
            ),
            ctx["nodes"],
        )
    }
    names = {
        entry["name"]
        for entry in filter(lambda entry: read_or(top_level, entry["name"], None) == entry["definition"], orchestrators)
    }
    findings = []
    for caller in orchestrators:
        calls = filter(lambda node: node.type == "call", own_body(caller["definition"]))
        for call in calls:
            target = _field(call, "function")
            for name in choose(target.type == "identifier" and _text(target) in names, (_text(target),), ()):
                findings.append(diagnostic(
                    ctx, "HC-OR001", "error",
                    f"Orchestrator {caller['name']!r} calls orchestrator {name!r}. Extract shared behavior into a pure helper or a chain.",
                    call,
                ))
    return findings


_CONFIGURABLE_RULES = {"HC-OR003": ("min_run", check_orchestrator_duplication)}


# inherits: hd=python/honest-check/honest-check.hd::_configured_findings -> feature=specs/features/honest-check.feature::_configured_findings binds only explicitly configured callbacks -> test=python/honest-check/conformance/probe_configured_findings.py::probe_configured_findings
# hd: _configured_findings
def _configured_findings(ctx):
    findings = []
    for rule_id, (setting, callback) in _CONFIGURABLE_RULES.items():
        settings = read_or(ctx["rule_config"], rule_id, {})
        minimum = read_or(settings, setting, None)
        for threshold in choose(minimum is not None, (minimum,), ()):
            findings.extend(callback(ctx, threshold))
    return findings
