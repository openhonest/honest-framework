# scenario: check_parsed_references resolves raw references using recovered route evidence
# inherits: hd=python/honest-check/honest-check.hd::check_parsed_references -> feature=specs/features/honest-check.feature::check_parsed_references resolves raw references using recovered route evidence
"""Check ordered raw-template findings against a recovered route context."""

from honest_check import crossing
from honest_check.context import assemble_context, read_parsed_tree, root_of


def probe_check_parsed_references() -> list[str]:
    """Resolve the GET action and CSS class while reporting the POST and format errors."""
    check = vars(crossing).get("check_parsed_references")
    match check:
        case None:
            return ["cannot import name 'check_parsed_references' from 'honest_check.crossing'"]

    route_source = b'def route_table():\n    return [{"method": "GET", "path": "/items/{id}"}]\nbroken =\n'
    parsed = read_parsed_tree(route_source, "python")
    match parsed:
        case {"err": failure}:
            return [f"routes.ts: expected a recovered Python tree, got {failure!r}"]
    root = root_of(parsed)
    match root.has_error:
        case False:
            return ["routes.ts: expected a recovered Python root with has_error=True"]

    route_context = assemble_context(root, route_source, "routes.ts", crossing.empty_rule_config())
    sources = [
        {
            "path": "pages/item.htm",
            "text": (
                b'<a class="card" hx-get="/items/{{item.id}}">Item</a>'
                b'<button hx-post="/items/{{item.id}}" hf-format="bogus">Save</button>\n'
            ),
        },
        {"path": "assets/card.css", "text": b".card { color: black; }\n"},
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
    observed = check(sources, [route_context], {"hf-format": ["currency"]})
    match observed == expected:
        case True:
            return []
    return [f"check_parsed_references: expected {expected!r}, got {observed!r}"]
