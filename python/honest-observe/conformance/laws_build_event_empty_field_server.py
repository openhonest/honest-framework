# scenario: build_event answers a server fault for an empty required field
# inherits: hd=python/honest-observe/honest-observe.hd::build_event -> feature=specs/features/honest-observe.feature::build_event answers a server fault for an empty required field -> test=python/honest-observe/conformance/laws_build_event_empty_field_server.py::probe_build_event_empty_field_server
from honest_observe.events import build_event

def _wrong(label, got, code, category):
    checks = (
        ("six fields", isinstance(got, dict) and set(got) == {"is_err", "code", "message", "category", "results", "detail"}),
        ("code", isinstance(got, dict) and got.get("code") == code),
        ("category", isinstance(got, dict) and got.get("category") == category),
        ("results", isinstance(got, dict) and got.get("results") == []),
    )
    return [f"{label}: {name}" for name, held in checks if not held]


def probe_build_event_empty_field_server():
    got = build_event("", "1", "a", "id-1", {}, {}, {}, "e", "2026-01-01T00:00:00Z", 1)
    return _wrong("build_event", got, "empty_required_field", "server")
