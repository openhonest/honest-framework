# scenario: catch_at_boundary keeps the routes of a fault that carries a category
# inherits: hd=python/honest-type/honest-type.hd::catch_at_boundary -> feature=specs/features/honest-type.feature::catch_at_boundary keeps the routes of a fault that carries a category
from honest_type import catch_at_boundary

# (category, code, expected route)
_ROWS = (
    ("client", "listed", "table"),
    ("server", "listed", "table"),
    ("client", "other", "client_default"),
    ("server", "other", "server_default"),
)


def _route(record):
    wrapped = catch_at_boundary(
        lambda _: record,
        {"listed": lambda f: ("table", f)},
        lambda r: ("success", r),
        lambda f: ("server_default", f),
        lambda f: ("client_default", f),
    )
    return wrapped(None)


def _failures(category, code, expected):
    record = {"is_err": True, "code": code, "message": "m", "category": category}
    route, received = _route(record)
    wrong = (route, received is record) != (expected, True)
    return [f"{category}/{code}: got {route}, expected {expected}" for _ in filter(None, [wrong])]


def probe_catch_at_boundary_categorized_routes():
    return [failure for row in _ROWS for failure in _failures(*row)]
