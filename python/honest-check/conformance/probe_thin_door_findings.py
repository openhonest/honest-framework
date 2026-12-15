# scenario: thin_door_findings checks declared doors with definitions
# inherits: hd=python/honest-check/honest-check.hd::thin_door_findings -> feature=specs/features/honest-check.feature::thin_door_findings checks declared doors with definitions
from honest_check.context import build_context
from honest_check.thin_doors import thin_door_findings

_SOURCE = b"""def door(value):
    return shape(value)

def forwards(value):
    def nested():
        return {"value": value}
    return deliver(value)

def shape(value):
    return {"value": value}
"""


def probe_thin_door_findings():
    ctx = build_context(_SOURCE, "definitions.py", {})
    locations = {
        node.child_by_field_name("name").text.decode(): {"ctx": ctx, "fdef": node}
        for node in ctx["nodes"] if node.type == "function_definition"
    }
    declaration = {"functions": [
        {"name": "door", "role": "boundary_in"},
        {"name": "forwards", "role": "boundary_out"},
        {"name": "missing", "role": "reader"},
        {"name": "shape", "role": "fn"},
    ]}
    findings = thin_door_findings(declaration, locations)
    actual = [(item["rule_id"], item["severity"], item["source_location"], item["message"]) for item in findings]
    expected = [(
        "HC-R006", "error", "definitions.py:2:12",
        "Declared boundary_in 'door' transforms a value. Move the transformation into pure preparation.",
    )]
    return [] if actual == expected else [f"{actual!r} != {expected!r}"]
