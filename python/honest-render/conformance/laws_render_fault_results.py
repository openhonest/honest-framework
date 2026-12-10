# scenario: render_fault builds the record with an empty results list
# inherits: hd=python/honest-render/honest-render.hd::render_fault -> feature=specs/features/honest-render.feature::render_fault builds the record with an empty results list -> test=python/honest-render/conformance/laws_render_fault_results.py::probe_render_fault_results
from honest_render.render import render_fault

def _wrong(label, got, code, category):
    checks = (
        ("six fields", isinstance(got, dict) and set(got) == {"is_err", "code", "message", "category", "results", "detail"}),
        ("code", isinstance(got, dict) and got.get("code") == code),
        ("category", isinstance(got, dict) and got.get("category") == category),
        ("results", isinstance(got, dict) and got.get("results") == []),
    )
    return [f"{label}: {name}" for name, held in checks if not held]


def probe_render_fault_results():
    return _wrong("render_fault", render_fault("write_failed", "server", "m", {}), "write_failed", "server")
