# scenario: capture returns a committed report, response and due actions
# inherits: hd=python/honest-errors/honest-errors.hd::capture -> feature=python/honest-errors/features/honest-errors.feature::capture returns a committed report, response and due actions
# scenario: handle_failure stops before storage on invalid input and forwards a storage Fault
# inherits: hd=python/honest-errors/honest-errors.hd::handle_failure -> feature=python/honest-errors/features/honest-errors.feature::handle_failure stops before storage on invalid input and forwards a storage Fault
# scenario: commit_cadence invokes the supplied atomic boundary once
# inherits: hd=python/honest-errors/honest-errors.hd::commit_cadence -> feature=python/honest-errors/features/honest-errors.feature::commit_cadence invokes the supplied atomic boundary once
from threading import Lock

from honest_errors import capture, commit_cadence, dedup_key, handle_failure, normalize, resolve_cadence

_NOW = "2026-11-15T12:00:00Z"
_PAYLOAD = {
    "exception_type": "ValueError", "message": "bad literal", "tb_file": "svc.py",
    "tb_line": 88, "tb_function": "parse", "traceback": "Traceback ...", "context": {},
}


def probe_capture():
    report = normalize("py", _PAYLOAD, "test", _NOW)
    key = dedup_key(report)
    lock = Lock()
    commits = []

    def apply(transition):
        with lock:
            state = commits[-1] if commits else {"live": []}
            update = transition(state)
            commits.append(update["state"])
            return update

    cadence = {
        "respond": {"mode": "acknowledged"},
        "display": {
            "duration": {"kind": "period", "period": {"seconds": 30}},
            "timing": {"kind": "immediate", "scheduled": None},
        },
    }
    first = capture("py", _PAYLOAD, "test", _NOW, cadence, _NOW, apply)
    second = capture("py", _PAYLOAD, "test", _NOW, cadence, _NOW, apply)
    elapsed = capture("py", _PAYLOAD, "test", _NOW, "report_back", "2026-11-15T12:00:30Z", apply)
    state = {"live": [{
        "key": key, "report": report, "status": "showing", "due": None,
        "until": "2026-11-15T12:00:30Z",
    }]}
    declaration = {"respond": None, "display": None, "code": "application metadata"}
    with_metadata = capture("py", _PAYLOAD, "test", _NOW, declaration, _NOW, apply)
    expectations = [
        (first, {"report": report, "response": {"captured": True}, "actions": [
            {"key": key, "report": report, "kind": "show"},
        ]}),
        (second, {"report": report, "response": {"captured": True}, "actions": []}),
        (elapsed, {"report": report, "response": report, "actions": [
            {"key": key, "report": report, "kind": "hide"},
        ]}),
        (with_metadata, {"report": report, "response": None, "actions": []}),
        (commits, [state, state, {"live": []}, {"live": []}]),
    ]
    return [f"capture got {actual!r}, expected {expected!r}" for actual, expected in expectations if actual != expected]


def probe_handle_failure():
    calls = []
    storage_fault = {"is_err": True, "code": "state_unavailable", "message": "Restore the cadence store"}

    def unavailable(transition):
        calls.append(transition)
        return storage_fault

    failures = []
    for source, payload, cadence, expected in (
        ("unknown", {}, "silent", normalize("unknown", {}, "test", _NOW)),
        ("py", {}, "silent", normalize("py", {}, "test", _NOW)),
        ("py", _PAYLOAD, "unknown", resolve_cadence("unknown")),
        ("py", _PAYLOAD, [], resolve_cadence([])),
        ("unknown", {}, "unknown", resolve_cadence("unknown")),
    ):
        result = handle_failure(source, payload, "test", _NOW, cadence, _NOW, unavailable)
        if result != expected:
            failures.append(f"handle_failure got {result!r}, expected {expected!r}")
    if calls:
        failures.append(f"invalid inputs called the state boundary {len(calls)} times")
    reached = capture("py", _PAYLOAD, "test", _NOW, "notify", _NOW, unavailable)
    if reached is not storage_fault or len(calls) != 1:
        failures.append(f"capture did not forward the storage failure: {reached!r}")
    return failures


def probe_commit_cadence():
    state = {"live": []}
    report = normalize("py", _PAYLOAD, "test", _NOW)
    receipt = {"state": state, "result": {"report": report, "response": None, "actions": []}}
    calls = []

    def transition(current):
        calls.append(current)
        return receipt

    answer = commit_cadence(lambda apply: apply(state), transition)
    if answer is not receipt or calls != [state]:
        return [f"commit_cadence did not submit the transition once: {answer!r}, {calls!r}"]
    return []
