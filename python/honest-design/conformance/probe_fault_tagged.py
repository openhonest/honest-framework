# scenario: fault tags the record it builds as a fault
# inherits: hd=python/honest-design/honest-design-result.hd::fault -> feature=python/honest-design/features/honest-design.feature::fault tags the record it builds as a fault
from honest_design import fault
from honest_design.result import Fault

_EXPECTED = {"is_err": True, "code": "c", "message": "m", "category": "client", "results": [], "detail": {"k": "v"}}


def probe_fault_tagged():
    actual = fault("c", "m", "client", {"k": "v"})
    failures = [f"got {actual!r}" for _ in filter(None, [actual != _EXPECTED])]
    if Fault.__required_keys__ != set(_EXPECTED):
        failures.append(f"declared Fault fields differ from the published record: {Fault.__required_keys__!r}")
    return failures
