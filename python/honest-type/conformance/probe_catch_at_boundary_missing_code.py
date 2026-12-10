# scenario: catch_at_boundary sends a fault with no code to the server default
# inherits: hd=python/honest-type/honest-type.hd::catch_at_boundary -> feature=specs/features/honest-type.feature::catch_at_boundary sends a fault with no code to the server default
from honest_type import catch_at_boundary

# The category field of each record: none, the two valid words, three legacy words.
_CATEGORY_FIELDS = ({},) + tuple(
    {"category": word} for word in ("client", "server", "unauthenticated", "refused", "conflict")
)

# Stand-ins an implementation might invent for the absent code; none may be looked up.
_TABLE = {key: lambda f: ("listed", f) for key in ("", None, "unknown", "c")}


def _record(fields):
    return {"is_err": True, "message": "m", **fields}


def _failures(fields):
    record = _record(fields)
    wrapped = catch_at_boundary(
        lambda _: record,
        _TABLE,
        lambda r: ("success", r),
        lambda f: ("server_default", f),
        lambda f: ("client_default", f),
    )
    route, received = wrapped(None)
    checks = (
        ("route " + route, route == "server_default"),
        ("same record", received is record),
        ("record unchanged", record == _record(fields)),
    )
    return [f"{fields}: {label}" for label, _ in filter(lambda check: not check[1], checks)]


def probe_catch_at_boundary_missing_code():
    return [failure for fields in _CATEGORY_FIELDS for failure in _failures(fields)]
