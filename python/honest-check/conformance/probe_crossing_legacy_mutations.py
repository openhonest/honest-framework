# inherits: hd=python/honest-check/honest-check.hd::cross_declaration -> feature=specs/features/honest-check.feature::cross_declaration
# inherits: hd=python/honest-check/honest-check.hd::check_references -> feature=specs/features/honest-check.feature::check_references
"""Check legacy absence, generator, and dynamic template diagnostics."""

from itertools import compress

from honest_check.crossing import check_references, cross_declaration
from honest_design import read_hd


def probe_crossing_legacy_mutations():
    """A nullable return is valid, a PHP yield is caught, and a dynamic value is skipped."""
    declaration = read_hd(
        'module demo\n'
        '  layer correctness\n'
        '  fn lookup : () -> int | None note "Look up the value."\n'
        '  fn items : () -> int note "Return the items."\n'
    )["ok"]["modules"][0]
    nullable = cross_declaration(
        [{"path": "lookup.py", "text": b"def lookup():\n    return None\n"}],
        declaration, b"", ["HC-R004"],
    )
    generators = cross_declaration(
        [{"path": "items.php", "text": b"<?php function items() { yield from $items; }"}],
        declaration, b"", ["HC-R005"],
    )
    formats = check_references(
        [{"path": "page.html", "text": b'<b hf-format="{{ style }}">x</b><b hf-format="bogus">x</b>'}],
        {"hf-format": ["currency"]},
    )
    expected_yield = [{
        "rule_id": "HC-R005",
        "severity": "error",
        "message": "a declared function yields while its declaration returns a value",
        "source_location": "items.php:1:7",
        "context": "<?php function items() { yield from $items; }",
        "fixable": False,
    }]
    expected_format = [{
        "rule_id": "HC-REF004",
        "severity": "error",
        "message": "attribute hf-format='bogus' names no member of the declared format vocabulary",
        "source_location": "page.html",
        "context": "",
        "fixable": False,
    }]
    observations = (
        (nullable, [], "explicit None return arm"),
        (generators, expected_yield, "PHP generator with a value declaration"),
        (formats, expected_format, "interpolation beside an unrecognized literal format"),
    )
    return list(compress(
        (f"{label}: expected {expected!r}, got {actual!r}" for actual, expected, label in observations),
        (actual != expected for actual, expected, _ in observations),
    ))
