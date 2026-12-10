"""Check the published rejection policy, Fault boundary and legacy Result arms."""

from honest_type import DEFAULT_REJECTION_POLICY, catch_at_boundary, check_rejections, err, fault, ok
from honest_type.types import Fault, Rejection, Ticket


def _raise_handler_error(_manifest):
    raise ValueError("handler failed")


def probe_fault_boundary_contracts():
    manifest = {"currency": "USD"}
    rejection_policy = {
        "unrecognized": "fault",
        "missing_required": "fault",
        "duplicate_slot": "fault",
        "empty_token": "warn",
        "null_token": "warn",
    }
    warning_rejections = [
        {"reason": reason, "token": None, "detail": None}
        for reason in ("empty_token", "null_token")
    ]
    wrapped = catch_at_boundary(
        _raise_handler_error,
        {},
        lambda answer: ("success", answer),
        lambda failure: ("server", failure),
        lambda failure: ("client", failure),
    )
    failure = fault("unknown", "no matching value", "client", [], {})
    unhandled = {
        "is_err": True,
        "code": "unhandled_exception",
        "message": "handler failed",
        "category": "server",
        "results": [],
        "detail": {},
    }
    distinct_rejections = [
        {"reason": reason, "token": None, "detail": None}
        for reason in ("reserved_word", "missing_required")
    ]
    preferred = check_rejections({**manifest, "_rejections": distinct_rejections})
    expected_observations = (
        ("the first blocking rejection sets the Fault code and category",
         (preferred.get("code"), preferred.get("category")), ("reserved_word", "server")),
        ("Fault declaration", Fault.__required_keys__, {"is_err", "code", "message", "category", "results", "detail"}),
        ("ticket declaration", Ticket.__required_keys__, {"type", "value"}),
        ("rejection declaration", Rejection.__required_keys__, {"token", "reason", "detail"}),
        ("published default rejection policy", DEFAULT_REJECTION_POLICY, rejection_policy),
        ("warnings stripped from the manifest",
         check_rejections({**manifest, "_rejections": warning_rejections}), manifest),
        ("handler exception becomes a complete server Fault", wrapped(manifest), ("server", unhandled)),
        ("legacy success envelope", ok(manifest), {"ok": manifest}),
        ("legacy fault envelope", err(failure), {"err": failure}),
    )
    return [
        f"{label}: expected {expected!r}, got {actual!r}"
        for label, actual, expected in expected_observations
        if actual != expected
    ]
