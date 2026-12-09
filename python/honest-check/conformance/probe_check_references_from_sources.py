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
            "path": "routes.ts",
            "text": b'def route_table():\n'
            b'    return [{"method": "GET", "path": "/items/{id}"}]\nbroken =\n',
        },
        {
            "path": "pages/item.htm",
            "text": b'<a class="card" hx-get="/items/{{item.id}}">Item</a>'
            b'<button hx-post="/items/{{item.id}}" hf-format="bogus">Save</button>\n',
        },
        {"path": "assets/card.css", "text": b".card { color: black; }\n"},
        {
            "path": "routes",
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
            return []
        case False:
            return [f"check_references_from_sources: expected {expected!r}, got {observed!r}"]
