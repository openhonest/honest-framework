# scenario: catch_at_boundary sends a fault with no category to the server default even when its code is listed
# inherits: hd=python/honest-type/honest-type.hd::catch_at_boundary -> feature=specs/features/honest-type.feature::catch_at_boundary sends a fault with no category to the server default even when its code is listed
from honest_type import catch_at_boundary

# The shape of the three honest-errors codes today: tagged, with code and message only.
_CODES = ("malformed_payload", "unknown_source", "unknown_preset")


def _record(code):
    return {"is_err": True, "code": code, "message": f"diagnostic for {code}"}


def _route(record, table):
    wrapped = catch_at_boundary(
        lambda _: record,
        table,
        lambda r: ("success", r),
        lambda f: ("server_default", f),
        lambda f: ("client_default", f),
    )
    return wrapped(None)


def _failures(code, table):
    record = _record(code)
    route, received = _route(record, table)
    checks = (
        ("route " + route, route == "server_default"),
        ("same record", received is record),
        ("record unchanged", record == _record(code)),
    )
    return [f"{code}: {label}" for label, _ in filter(lambda check: not check[1], checks)]


def probe_catch_at_boundary_uncategorized_listed():
    table = {code: lambda f: ("listed", f) for code in _CODES}
    return [failure for code in _CODES for failure in _failures(code, table)]
