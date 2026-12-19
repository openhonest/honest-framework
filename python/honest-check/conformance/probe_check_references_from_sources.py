# scenario: check_references_from_sources uses recovered eligible routes and raw references
# inherits: hd=python/honest-check/honest-check.hd::check_references_from_sources -> feature=specs/features/honest-check.feature::check_references_from_sources uses recovered eligible routes and raw references
"""Check the raw reference adapter with recovered Python and raw web assets."""

from honest_check import crossing


def probe_check_references_from_sources() -> list[str]:
    """Compare the complete ordered reference diagnostics."""
    check = vars(crossing).get("check_references_from_sources")
    match check:
        case None:
            return ["cannot import name 'check_references_from_sources' from 'honest_check.crossing'"]

    sources = [
        {
            "path": "routes.py",
            "text": b'def route_table():\n'
            b'    return [{"method": "GET", "path": "/items/{id}"}]\nbroken =\n',
        },
        {
            "path": "pages/item.htm",
            "text": b'<a class="card" hx-get="/items/{{item.id}}">Item</a>'
            b'<button hx-post="/items/{{item.id}}" hf-format="bogus">Save</button>\n',
        },
        {"path": "assets/card.css", "text": b".card { color: black; }\n"},
        # negative control: a .ts route table is present but NOT admitted under
        # fail-closed grammar selection, so its POST route contributes no evidence
        # and the POST template action below stays unmounted.
        {
            "path": "routes.ts",
            "text": b'def route_table(): return [{"method": "POST", "path": "/items/{id}"}]\n',
        },
    ]
    expected = [
        {
            "rule_id": "HC-REF001",
            "severity": "error",
            "source_location": "pages/item.htm",
            "message": "template action targets POST '/items/{{item.id}}', which no route mounts",
            "context": "",
            "fixable": False,
        },
        {
            "rule_id": "HC-REF004",
            "severity": "error",
            "source_location": "pages/item.htm",
            "message": "attribute hf-format='bogus' names no member of the declared format vocabulary",
            "context": "",
            "fixable": False,
        },
    ]
    observed = check(sources, {"hf-format": ["currency"]})
    match observed == expected:
        case True:
            return _static_route_controls(check)
        case False:
            return [f"check_references_from_sources: expected {expected!r}, got {observed!r}"]


def _static_route_controls(check):
    """Use the source-to-reference door for accepted tables and rejected lookalikes."""
    listing = b'ROUTES = [{"method": "GET", "path": "/rows/{id}"}]\n'
    singleton = b'ROUTES = ({"method": "GET", "path": "/rows/{id}"},)\n'
    cases = (
        ("returned literal table", listing, b"return ROUTES", True),
        ("list copy", listing, b"return list(ROUTES)", True),
        ("tuple copy", listing, b"return tuple(ROUTES)", True),
        ("returned tuple table", singleton, b"return ROUTES", True),
        ("copied rows", listing, b"return [dict(row) for row in ROUTES]", True),
        ("ignored expression", listing, b"ROUTES\n    return []", False),
        ("different function", listing, b"return custom(ROUTES)", False),
        ("computed table", listing, b"return list(transform(ROUTES))", False),
        ("wrong comprehension entry", listing, b"return [dict(unrelated) for row in ROUTES]", False),
        ("bare return", listing, b"return", False),
        ("copied rows with filter", listing, b"return [dict(row) for row in ROUTES if row]", False),
        ("identity comprehension", listing, b"return [row for row in ROUTES]", False),
        ("computed route-table binding", b"ROUTES = read_routes()\n", b"return ROUTES", False),
        ("different comprehension function", listing, b"return [copy(row) for row in ROUTES]", False),
        ("shadowed table", listing, b"ROUTES = other\n    return ROUTES", False),
        ("ambiguous tables", listing + listing, b"return ROUTES", False),
        (
            "damaged literal row",
            b'ROUTES = [{"method": "GET", "path": "/rows/{id}", "chain": }]\n',
            b"return ROUTES",
            False,
        ),
        ("inline tuple expression", listing, b"return ROUTES,", False),
    )
    failures = []
    template = {
        "path": "rows.html",
        "text": b'<a hx-get="/rows/{{ row.id }}">Row</a><a hx-get="/missing">Missing</a>',
    }
    for label, declarations, statement, mounted in cases:
        source = declarations + b"def route_table():\n    " + statement + b"\n"
        findings = check([{"path": "routes.py", "text": source}, template], None)
        targets = ("/missing",) if mounted else ("/rows/{{ row.id }}", "/missing")
        actual = [(finding["rule_id"], finding["source_location"], finding["message"]) for finding in findings]
        expected = [
            ("HC-REF001", "rows.html", f"template action targets GET {path!r}, which no route mounts")
            for path in targets
        ]
        if actual != expected:
            failures.append(f"{label}: expected {expected!r}, got {actual!r}")
    for source in (b"def route_table():\n", b"def route_table(:\n    return ROUTES\n"):
        findings = check([{"path": "routes.py", "text": listing + source}, template], None)
        if findings:
            failures.append(f"incomplete route definition armed reference checking: {findings!r}")
    return failures
