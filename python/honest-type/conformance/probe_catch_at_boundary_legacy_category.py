# scenario: catch_at_boundary keeps the routes of a legacy category until its producer migrates
# inherits: hd=python/honest-type/honest-type.hd::catch_at_boundary -> feature=specs/features/honest-type.feature::catch_at_boundary keeps the routes of a legacy category until its producer migrates
from honest_type import catch_at_boundary

# (category, code, expected route)
_ROWS = (
    ("unauthenticated", "listed", "table"),
    ("unauthenticated", "other", "server_default"),
    ("refused", "listed", "table"),
    ("refused", "other", "server_default"),
    ("conflict", "listed", "table"),
    ("conflict", "other", "server_default"),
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
    wrong = (route, received is record, record["category"]) != (expected, True, category)
    return [f"{category}/{code}: got {route}, expected {expected}" for _ in filter(None, [wrong])]


def probe_catch_at_boundary_legacy_category():
    return [failure for row in _ROWS for failure in _failures(*row)]
