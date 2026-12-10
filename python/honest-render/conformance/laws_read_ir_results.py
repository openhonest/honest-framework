# scenario: read_ir builds not_single_module with an empty results list
# inherits: hd=python/honest-render/honest-render.hd::read_ir -> feature=specs/features/honest-render.feature::read_ir builds not_single_module with an empty results list -> test=python/honest-render/conformance/laws_read_ir_results.py::probe_read_ir_results
from honest_render.render import read_ir

def _wrong(label, got, code, category):
    checks = (
        ("six fields", isinstance(got, dict) and set(got) == {"is_err", "code", "message", "category", "results", "detail"}),
        ("code", isinstance(got, dict) and got.get("code") == code),
        ("category", isinstance(got, dict) and got.get("category") == category),
        ("results", isinstance(got, dict) and got.get("results") == []),
    )
    return [f"{label}: {name}" for name, held in checks if not held]


def probe_read_ir_results():
    two = "module a\n  fn f : (x: str) -> str\nmodule b\n  fn g : (x: str) -> str\n"
    return [f for label, source in (("zero modules", ""), ("two modules", two))
            for f in _wrong(label, read_ir(source), "not_single_module", "client")]
