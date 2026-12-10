"""The shared Result / Fault shape, as data.

honest-design sits below honest-type in the build order (design -> parse only), so it cannot import
honest-type's Result. Faults are data, and the {ok}/{err} shape is a convention, not a dependency:
this module emits that same shape directly. A fault carries is_err/code/message/category/detail; category
is "client" (the .hd file is malformed) or "server" (a reader invariant broke).
"""

from typing import TypedDict


class Fault(TypedDict):
    is_err: bool
    code: str
    message: str
    category: str
    results: list
    detail: dict


class Result(TypedDict, total=False):
    ok: object
    err: Fault


# inherits: hd=python/honest-design/honest-design-result.hd::fault -> feature=python/honest-design/features/honest-design.feature::fault tags the record it builds as a fault -> test=python/honest-design/conformance/probe_fault_tagged.py::probe_fault_tagged
# inherits: hd=python/honest-design/honest-design.hd::read_hd -> feature=python/honest-design/features/honest-design.feature::read_hd keeps the err envelope around a tagged fault -> test=python/honest-design/conformance/probe_read_hd_tagged_envelope.py::probe_read_hd_tagged_envelope
# inherits: hd=python/honest-design/honest-design.hd::validate -> feature=python/honest-design/features/honest-design.feature::validate returns tagged bare faults -> test=python/honest-design/conformance/probe_validate_tagged_faults.py::probe_validate_tagged_faults
# hd: fault
def fault(code: str, message: str, category: str, detail: dict) -> Fault:
    """Construct a fault (data, never raised)."""
    return {"is_err": True, "code": code, "message": message, "category": category, "results": [], "detail": detail}


def ok(value: object) -> Result:
    """A successful result carrying a value."""
    return {"ok": value}


def err(failure: Fault) -> Result:
    """A failed result carrying a fault."""
    return {"err": failure}
