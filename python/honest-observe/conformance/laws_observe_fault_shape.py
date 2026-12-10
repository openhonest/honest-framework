# scenario: observe_fault builds a six-field server fault
# inherits: hd=python/honest-observe/honest-observe.hd::observe_fault -> feature=specs/features/honest-observe.feature::observe_fault builds a six-field server fault -> test=python/honest-observe/conformance/laws_observe_fault_shape.py::probe_observe_fault_shape
from honest_observe import observe_fault
from honest_observe.types import Event, Fault, Projection, WriteOutcome

def _wrong(label, got, code, category):
    checks = (
        ("six fields", isinstance(got, dict) and set(got) == {"is_err", "code", "message", "category", "results", "detail"}),
        ("code", isinstance(got, dict) and got.get("code") == code),
        ("category", isinstance(got, dict) and got.get("category") == category),
        ("results", isinstance(got, dict) and got.get("results") == []),
    )
    return [f"{label}: {name}" for name, held in checks if not held]


def probe_observe_fault_shape():
    detail = {"k": "v"}
    got = observe_fault("emit_failed", "m", detail)
    kept = [] if (got.get("message"), got.get("detail")) == ("m", detail) else ["message or detail changed"]
    schema_failures = [
        f"{shape.__name__} has the wrong required fields: {shape.__required_keys__!r}"
        for shape, expected in (
            (Event, {"event_id", "event_type", "event_version", "timestamp", "sequence", "aggregate_type",
                     "aggregate_id", "payload", "auth", "meta"}),
            (Fault, {"is_err", "code", "message", "category", "results", "detail"}),
            (Projection, {"projection_id", "event_types"}),
            (WriteOutcome, {"ok", "detail"}),
        )
        if shape.__required_keys__ != expected
    ]
    return _wrong("observe_fault", got, "emit_failed", "server") + kept + schema_failures
