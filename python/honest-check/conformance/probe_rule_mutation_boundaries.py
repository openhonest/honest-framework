# scenario: check_source
# inherits: hd=python/honest-check/honest-check.hd::check_source -> feature=specs/features/honest-check.feature::check_source
"""Exercise legacy rule boundaries with real parsed inputs."""

from honest_check import build_context, check_source
from honest_check.rules import (
    _annotation_identifiers, _at, _dict_pairs, _language, _param_identifier, _sm_reachable,
    _string_value, _subscript_string_key, _tuple_strings,
)
from honest_parse import parse


def probe_rule_mutation_boundaries():
    """Check exact diagnostic explanations and empty syntax selections."""
    outcomes = []
    cases = (
        (
            b"v = vocabulary({'format_name': {'currency'}}, composed_types=[composed("
            b"'money', requires={'unknown': 'currency'}, captures='integer')])",
            [
                ("HC006", "Composed type 'money' requires unknown base type 'unknown'"),
                ("HC006", "Composed type 'money' captures unknown base type 'integer'"),
            ],
        ),
        (
            b"class Box(\n    # no bases\n):\n    pass",
            [("HC-P003", "implicit object inheritance: no declared base")],
        ),
        (
            b"v = vocabulary({'db': {'main'}})\nb = binding({'missing': 'db_id'})\nclassify('x', v, bind=b)",
            [
                ("HC004", "vocabulary type defined but never bound or composed"),
                ("HC005", "binding references undefined vocabulary type 'missing'"),
            ],
        ),
        (
            b"class Box(KeyboardInterrupt):\n    pass",  # was BaseException; hcp approves BaseException as a base (HANDOFF conflict 4)
            [("HC-P003", "unauthorized direct base 'KeyboardInterrupt'")],
        ),
    )
    for source, expected in cases:
        findings = check_source(build_context(source, "fixture.py", {}), None)
        actual = [(item["rule_id"], item["message"]) for item in findings]
        outcomes.append((source, actual, expected))

    integer = parse(b"7", "python").root_node.named_children[0].named_children[0]
    dynamic_key = parse(b"manifest[key]", "python").root_node.named_children[0].named_children[0]
    multiple_keys = parse(b'manifest["first", "last"]', "python").root_node.named_children[0].named_children[0]
    reference = parse(b"manifest", "python").root_node.named_children[0].named_children[0]
    function = parse(b"def f() -> list[Response]: pass", "python").root_node.named_children[0]
    two_params = parse(b"def flow(manifest, extra): pass", "python").root_node.named_children[0]
    annotation = function.child_by_field_name("return_type")
    bare_annotation = parse(b"Response", "python").root_node.named_children[0].named_children[0]
    outcomes.extend((
        ("bare annotation", _annotation_identifiers(bare_annotation), {"Response"}),
        ("compound annotation", _annotation_identifiers(annotation), {"list", "Response"}),
        ("unresolved manifest key", _subscript_string_key(dynamic_key), None),
        ("first explicit subscript", _subscript_string_key(multiple_keys), "first"),
        ("no subscript field", _subscript_string_key(reference), None),
        ("parameterless definition", _param_identifier(function), None),
        ("first manifest parameter", _param_identifier(two_params), "manifest"),
        ("two-step state reachability", _sm_reachable("idle", [
            {"from": "idle", "to": "queued"},
            {"from": "queued", "to": "sent"},
            {"from": "sent", "to": "idle"},
        ]), {"idle", "queued", "sent"}),
        ("missing dictionary", _dict_pairs(None), []),
        ("non-dictionary", _dict_pairs(integer), []),
        ("missing tuple", _tuple_strings(None), []),
        ("non-tuple", _tuple_strings(integer), []),
        ("missing string", _string_value(None), None),
        ("non-string", _string_value(integer), None),
        ("index equal to length", _at(["present"], 1), None),
        ("recognized python source", _language(build_context(b"pass", "fixture.py", {})), "python"),
        (
            "extensionless path fails closed",
            build_context(b"pass", "fixture", {}).get("err", {}).get("code"),
            "unplaceable_extension",
        ),
    ))
    return [
        f"{label!r}: got {actual!r}, expected {expected!r}"
        for label, actual, expected in filter(lambda row: row[1] != row[2], outcomes)
    ]
