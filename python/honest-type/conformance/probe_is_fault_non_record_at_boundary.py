# scenario: is_fault answers no for a value that is not a record
# inherits: hd=python/honest-type/honest-type.hd::is_fault -> feature=specs/features/honest-type.feature::is_fault answers no for a value that is not a record
from honest_type.boundary import catch_at_boundary

_VALUES = (None, 42, "barcode-user", ["code"])


def _answer(value):
    wrapped = catch_at_boundary(
        lambda _: value, {}, lambda v: ("success", v),
        lambda f: "server-default", lambda f: "client-default",
    )
    return wrapped(None)


def probe_is_fault_non_record_at_boundary():
    wrong = filter(lambda value: _answer(value) != ("success", value), _VALUES)
    return [f"{value!r} was not handled as a success value" for value in wrong]
