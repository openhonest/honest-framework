# scenario: _route_map arms on an intact definition and keeps complete recovered routes
# inherits: hd=python/honest-check/honest-check.hd::_route_map -> feature=specs/features/honest-check.feature::_route_map arms on an intact definition and keeps complete recovered routes
"""Exercise the route map with intact definitions in clean and recovered roots."""

from honest_check.context import assemble_context, read_parsed_tree, root_of
from honest_check.crossing import _route_map, empty_rule_config


def probe__route_map() -> list[str]:
    """Arm on an intact route table and retain only complete normalized routes."""
    cases = [
        (
            "referenced module route list beside unrelated recovery",
            (
                b'ROUTES = [{"method": "POST", "path": "/items/{id}"}]\n'
                b'OTHER = [{"method": "GET", "path": "/unmounted"}]\n'
                b'def route_table(): return [dict(entry) for entry in ROUTES]\n'
                b'broken =\n'
            ),
            True,
            {"armed": True, "patterns": {("POST", "/items/{}")}},
        ),
        (
            "a route table parameter shadows the module literal",
            b'ROUTES = [{"method": "POST", "path": "/items"}]\ndef route_table(ROUTES): return list(ROUTES)\n',
            False,
            {"armed": True, "patterns": set()},
        ),
        (
            "recovered root",
            b'def route_table():\n    return [{"method": "GET", "path": "/items/{id}"}]\nbroken =\n',
            True,
            {"armed": True, "patterns": {("GET", "/items/{}")}},
        ),
        (
            "empty route table",
            b"def route_table(): return []\n",
            False,
            {"armed": True, "patterns": set()},
        ),
        (
            "incomplete route between intact routes",
            (
                b'def route_table():\n    return [{"method": "GET", "path": "/items/{id}"}, '
                b'{"method": "DELETE", "path": }, {"method": "POST", "path": "/items/{id}"}]\n'
            ),
            True,
            {"armed": True, "patterns": {("GET", "/items/{}"), ("POST", "/items/{}")}},
        ),
        (
            "definition without body statements",
            b"def route_table():\n",
            False,
            {"armed": False, "patterns": set()},
        ),
        (
            "damaged header with a complete route",
            b'def route_table(:\n    return [{"method":"GET","path":"/items"}]\n',
            True,
            {"armed": False, "patterns": set()},
        ),
    ]
    failures = []
    for label, source, recovered, expected in cases:
        parsed = read_parsed_tree(source, "python")
        match parsed:
            case {"err": failure}:
                failures.append(f"{label}: expected a Python tree, got {failure!r}")
                continue
        root = root_of(parsed)
        match recovered, root.has_error:
            case True, False:
                failures.append(f"{label}: expected a Python root with has_error=True")
                continue
        context = assemble_context(root, source, "routes.ts", empty_rule_config())
        observed = _route_map([context])
        match observed == expected:
            case False:
                failures.append(f"{label}: expected {expected!r}, got {observed!r}")
    return failures
