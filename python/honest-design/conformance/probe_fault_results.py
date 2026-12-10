# scenario: fault builds the record with an empty results list
# inherits: hd=python/honest-design/honest-design-result.hd::fault -> feature=python/honest-design/features/honest-design.feature::fault builds the record with an empty results list -> test=python/honest-design/conformance/probe_fault_results.py::probe_fault_results
from honest_design.result import fault

def _wrong(label, got, code, category):
    checks = (
        ("six fields", isinstance(got, dict) and set(got) == {"is_err", "code", "message", "category", "results", "detail"}),
        ("code", isinstance(got, dict) and got.get("code") == code),
        ("category", isinstance(got, dict) and got.get("category") == category),
        ("results", isinstance(got, dict) and got.get("results") == []),
    )
    return [f"{label}: {name}" for name, held in checks if not held]


def probe_fault_results():
    return _wrong("fault", fault("c", "m", "client", {}), "c", "client")
