import re

from honest_test._util import _choose, _read_or

_finding = lambda kind, code, message, location: {"kind": kind, "code": code, "message": message, "location": location}

_CLASS_RE = re.compile(r'class\s*=\s*"([^"]*)"')
_DEFAULTS = {"INTEGER": 1, "TEXT": "value", "REAL": 1.0, "BLOB": b"x"}


# inherits: hd=python/honest-test/honest-test-components.hd::extract_css_classes -> feature=specs/features/honest-test.feature::extract_css_classes pulls the CSS class names out of a template -> test=python/honest-test/conformance/probe_extract_css_classes.py::probe_extract_css_classes
# hd: extract_css_classes
def extract_css_classes(template):
    """Pull the CSS class names a component's rendered HTML references out of its template
    (section 7.1), so test_css_isolation can intersect one component's classes against
    another's."""
    out = set()
    for attribute in _CLASS_RE.findall(template):
        out.update(attribute.split())
    return out


# inherits: hd=python/honest-test/honest-test-components.hd::test_css_isolation -> feature=specs/features/honest-test.feature::test_css_isolation checks that two components share no CSS class name -> test=python/honest-test/conformance/probe_test_css_isolation.py::probe_test_css_isolation
# hd: test_css_isolation
def test_css_isolation(component_a, component_b):
    """Fault css_namespace_collision when two components share a CSS class name (section
    7.1): each component must namespace under its own BEM block."""
    shared = extract_css_classes(component_a["template"]) & extract_css_classes(component_b["template"])
    return _choose(
        len(shared) > 0,
        [_finding("failure", "css_namespace_collision", f"components {component_a['name']!r} and {component_b['name']!r} share CSS classes {sorted(shared)}", "")],
        [],
    )


# inherits: hd=python/honest-test/honest-test-components.hd::test_route_isolation -> feature=specs/features/honest-test.feature::test_route_isolation checks that no two components define the same route path -> test=python/honest-test/conformance/probe_test_route_isolation.py::probe_test_route_isolation
# hd: test_route_isolation
def test_route_isolation(components):
    """Fault route_collision when two components define the same route path (section 7.2),
    one failure per collided path."""
    owners = {}
    for component in components:
        for route in component["routes"]:
            owners.setdefault(route["path"], []).append(component["name"])
    collided = filter(lambda item: len(item[1]) > 1, owners.items())
    return [_finding("failure", "route_collision", f"route path {path!r} is defined by components {names}", "") for path, names in collided]


# inherits: hd=python/honest-test/honest-test-components.hd::enumerate_check_constraints -> feature=specs/features/honest-test.feature::enumerate_check_constraints enumerates the CHECK-constraint contract cases -> test=python/honest-test/conformance/probe_enumerate_check_constraints.py::probe_enumerate_check_constraints
# hd: enumerate_check_constraints
def enumerate_check_constraints(schema):
    """Enumerate the CHECK-constraint contract cases for a schema (section 6.2): for each
    CHECK declared on a table, one CheckCase carrying a conforming row the real database
    must accept and a violating row it must reject, both full rows."""
    # inherits: hd=python/honest-test/honest-test-components.hd::_check_values -> feature=python/honest-test/features/honest-test.feature::_check_values chooses values at a CHECK boundary -> test=python/honest-test/conformance/probe_enumerate_check_constraints.py::probe_enumerate_check_constraints
    # hd: _check_values
    def _check_values(expression):
        tokens = expression.split()
        operator = tokens[1]
        bound = int(tokens[2])
        table = {
            ">=": (bound, bound - 1),
            ">": (bound + 1, bound),
            "<=": (bound, bound + 1),
            "<": (bound - 1, bound),
            "==": (bound, bound + 1),
            "!=": (bound + 1, bound),
        }
        return _read_or(table, operator, (bound, bound))

    # inherits: hd=python/honest-test/honest-test-components.hd::_base_row -> feature=python/honest-test/features/honest-test.feature::_base_row fills a row from declared types -> test=python/honest-test/conformance/probe_enumerate_check_constraints.py::probe_enumerate_check_constraints
    # hd: _base_row
    def _base_row(columns):
        return {name: _read_or(_DEFAULTS, column["type"], _DEFAULTS["TEXT"]) for name, column in columns.items()}

    # inherits: hd=python/honest-test/honest-test-components.hd::_table_cases -> feature=python/honest-test/features/honest-test.feature::_table_cases enumerates each checked column -> test=python/honest-test/conformance/probe_enumerate_check_constraints.py::probe_enumerate_check_constraints
    # hd: _table_cases
    def _table_cases(table):
        columns = table["columns"]
        checked = filter(lambda item: "check" in item[1], columns.items())
        base = _base_row(columns)
        out = []
        for column_name, column in checked:
            conforming, violating = _check_values(column["check"])
            out.append({"conforming_row": {**base, column_name: conforming}, "violating_row": {**base, column_name: violating}})
        return out

    return [case for table in schema.values() for case in _table_cases(table)]
