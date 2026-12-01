# scenario: check_parsed_references ignores HTML-like text outside templates
# inherits: hd=python/honest-check/honest-check.hd::check_parsed_references -> feature=specs/features/honest-check.feature::check_parsed_references ignores HTML-like text outside templates
from honest_check.crossing import check_parsed_references


def probe_check_parsed_references_ignores_html() -> list[str]:
    """Report the unresolved class only when the source is a template."""
    cases = [
        {
            "path": "notes.txt",
            "text": b'<div class="ghost"></div>\n',
            "contexts": [],
            "format_vocabulary": None,
            "expected": [],
        },
        {
            "path": "notes.html",
            "text": b'<div class="ghost"></div>\n',
            "contexts": [],
            "format_vocabulary": None,
            "expected": [
                {
                    "rule_id": "HC-REF003",
                    "severity": "error",
                    "source_location": "notes.html",
                    "message": "class 'ghost' resolves to no defined rule",
                    "context": "",
                    "fixable": False,
                },
            ],
        },
    ]
    failures = []
    for case in cases:
        observed = check_parsed_references(
            sources=[{"path": case["path"], "text": case["text"]}],
            contexts=case["contexts"],
            format_vocabulary=case["format_vocabulary"],
        )
        match observed != case["expected"]:
            case True:
                failures.append(f"{case['path']}: expected {case['expected']!r}, got {observed!r}")
    return failures
