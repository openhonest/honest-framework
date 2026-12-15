# scenario: cross_declaration reports transformations within a declared door
# inherits: hd=python/honest-check/honest-check.hd::cross_declaration -> feature=specs/features/honest-check.feature::cross_declaration reports transformations within a declared door
"""Exercise HC-R006 through the public declaration crossing."""

from honest_check.crossing import cross_declaration
from honest_design import read_hd

CASES = (
    ("reader constructs a record", "reader", b'def target(value):\n    raw = read(value)\n    return {"one": raw}\n', True),
    ("reader returns the world value", "reader", b'def target(value):\n    return read(value)\n', False),
    ("reader mechanically decodes JSON", "reader", b'def target(value):\n    return json.loads(read(value))\n', False),
    ("reader reads the fresh handle", "reader", b'def target(value):\n    handle = open(value)\n    return handle.read()\n', False),
    ("output encodes its input record", "boundary_out", b'def target(value):\n    return write(json.dumps(value))\n', False),
    ("input passes unchanged to its orchestrator", "boundary_in", b'def target(value):\n    return run(value)\n', False),
    ("input constructs a record before handoff", "boundary_in", b'def target(value):\n    return run({"one": value})\n', True),
    ("output renders a new representation", "boundary_out", b'def target(value):\n    return write(f"result {value}")\n', True),
    ("output constructs a record before encoding it", "boundary_out", b'def target(value):\n    return write(json.dumps({"one": value}))\n', True),
    ("pure function constructs a record", "", b'def target(value):\n    return {"one": value}\n', False),
)

def probe_cross_declaration_thin_door():
    failures = []
    for label, role, source, expected in CASES:
        side = {"reader": 'side_effect reads "file"', "boundary_out": 'side_effect writes "file"',
                "boundary_in": "invokes run", "": ""}[role]
        declaration = read_hd(
            f'module demo\n  layer correctness\n  {role} fn target : (value: str) -> any {side}\n'
            '  orchestrator fn run : (value: str) -> any\n'
        )["ok"]["modules"][0]
        diagnostics = cross_declaration(
            sources=[{"path": "demo.py", "text": source}], declaration=declaration,
            export_source=b"", rule_ids=["HC-R006"],
        )
        relevant = [finding for finding in diagnostics if finding["rule_id"] == "HC-R006"]
        if len(relevant) != int(expected) or any(f["severity"] != "error" for f in relevant):
            failures.append(f"{label}: got {relevant!r}")
    return failures
