# scenario: check_parsed_references ignores CSS-like text outside stylesheets
# inherits: hd=python/honest-check/honest-check.hd::check_parsed_references -> feature=specs/features/honest-check.feature::check_parsed_references ignores CSS-like text outside stylesheets
from honest_check.crossing import check_parsed_references


def probe_check_parsed_references_ignores_css() -> list[str]:
    """Report the unresolved class when its only definition is outside a stylesheet."""
    cases = [
        {
            "given": {
                "sources": [
                    {"path": "pages/item.htm", "text": b'<div class="ghost"></div>\n'},
                    {"path": "assets/ghost.txt", "text": b".ghost { color: black; }\n"},
                ],
                "contexts": [],
                "format_vocabulary": None,
            },
            "expect": [
                {
                    "rule_id": "HC-REF003",
                    "severity": "error",
                    "source_location": "pages/item.htm",
                    "message": "class 'ghost' resolves to no defined rule",
                    "context": "",
                    "fixable": False,
                },
            ],
        },
    ]
    failures = []
    for case in cases:
        observed = check_parsed_references(**case["given"])
        match observed != case["expect"]:
            case True:
                failures.append(f"check_parsed_references: expected {case['expect']!r}, got {observed!r}")
    return failures
