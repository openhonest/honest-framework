"""HC-R006 on explicit declaration crossings."""

from ._util import pick, read_or
from .decorators import _DOOR_ROLES
from .diagnostics import diagnostic
from .nodes import _field, _text, own_body

_TRANSFORMS = {
    "dictionary", "list", "set", "tuple", "interpolation", "binary_operator",
    "dictionary_comprehension", "list_comprehension", "set_comprehension", "generator_expression",
}


# inherits: hd=python/honest-check/honest-check.hd::_door_transformation -> feature=specs/features/honest-check.feature::_door_transformation distinguishes explicit construction from I/O mechanics -> test=python/honest-check/conformance/probe_door_transformation.py::probe_door_transformation
# hd: _door_transformation
def _door_transformation(node, pure_names):
    match node.type:
        case "call":
            target = _field(node, "function")
            return getattr(target, "type", None) == "identifier" and _text(target) in pure_names
        case kind:
            return kind in _TRANSFORMS


# inherits: hd=python/honest-check/honest-check.hd::thin_door_findings -> feature=specs/features/honest-check.feature::thin_door_findings checks declared doors with definitions -> test=python/honest-check/conformance/probe_thin_door_findings.py::probe_thin_door_findings
# hd: thin_door_findings
def thin_door_findings(declaration, code_functions):
    functions = declaration["functions"]
    pure_names = {function["name"] for function in filter(lambda card: card["role"] == "fn", functions)}
    findings = []
    for function in filter(lambda card: card["role"] in _DOOR_ROLES, functions):
        entry = read_or(code_functions, function["name"], None)
        for located in pick(entry is None, tuple, lambda: (entry,)):
            transformation = next(filter(lambda node: _door_transformation(node, pure_names),
                                         own_body(located["fdef"])), None)
            findings.extend(pick(
                transformation is None, list,
                lambda: [diagnostic(
                    located["ctx"], "HC-R006", "error",
                    f"Declared {function['role']} {function['name']!r} transforms a value. "
                    "Move the transformation into pure preparation.",
                    transformation,
                )],
            ))
    return findings
