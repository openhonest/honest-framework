"""honest-errors generative laws — the error-cadence pure core (spec §2-§5).

suite.json pins exact values at representative points that live cleanly as JSON. These laws assert
the properties that hold across a whole vocabulary or a sequence of calls, and the behaviour that
carries honest-errors' own `Absent` encoding, which JSON cannot express: the preset Cadences,
resolve_cadence's pass-through, the three build_response outcomes, every required payload key, the
case-insensitive severity marker, the no-mutation guarantee of the cadence-state steps, the
once-not-twice rule, and the advance composition.

The representation contract these laws fix, which honest_errors implements:
  NOTHING          the absent sentinel; an optional field holds a value or NOTHING, which is `None`, the framework's idiomatic null (honest-type-architecture.md §5.6).
  ResponseSpec     {"mode": "returned" | "acknowledged"}
  Duration         {"kind": "once" | "period", "period": {"seconds": int} | NOTHING}
  Timing           {"kind": "immediate" | "scheduled", "scheduled": {"at": str} | NOTHING}
  DisplaySpec      {"duration": Duration, "timing": Timing}
  Cadence          {"respond": ResponseSpec | NOTHING, "display": DisplaySpec | NOTHING}
  Acknowledgement  {"captured": True}
  DedupKey         {"exception_type": str, "file": str, "line": int}
  LiveDisplay      {"key": DedupKey, "status": "showing" | "pending", "until": str | NOTHING, "due": str | NOTHING}
  CadenceState     {"live": [LiveDisplay]}
  DisplayAction    {"key": DedupKey, "report": ExceptionReport, "kind": "show" | "hide" | "send"}
  AdvanceResult    {"state": CadenceState, "actions": [DisplayAction]}

A fault arm is a dict carrying a `code`; a success arm is the value itself. No ok/err envelope.
"""

import copy
from types import MappingProxyType

import honest_errors
from probe_add_display import probe_add_display
from probe_capture import probe_capture, probe_commit_cadence, probe_handle_failure
from probe_release_due import probe_dispatch, probe_release_due
from honest_errors import (
    NOTHING,
    PRESET_NAMES,
    SEVERITIES,
    add_display,
    advance_cadence,
    build_response,
    classify_js_payload,
    classify_py_payload,
    dedup_key,
    expire_elapsed,
    js_severity,
    preset_acknowledge,
    preset_notify,
    preset_report_back,
    preset_silent,
    release_due,
    resolve_cadence,
)

_PRESET_FN = {
    "silent": preset_silent,
    "acknowledge": preset_acknowledge,
    "report_back": preset_report_back,
    "notify": preset_notify,
}


def _is_fault(value):
    return isinstance(value, dict) and "code" in value


def _report(exc="ValueError", message="bad literal", severity="error",
            environment="development", file="svc.py", line=88, function="parse"):
    return {
        "exception_type": exc, "message": message, "severity": severity,
        "environment": environment, "file": file, "line": line, "function": function,
        "traceback": "Traceback ...", "context": {}, "timestamp": "2026-11-15T12:00:00Z",
    }


def _js_payload():
    return {
        "message": "render went critical", "source": "app.js", "lineno": 42, "colno": 7,
        "stack": "at render (app.js:42:7)", "url": "https://example.test/app",
        "user_agent": "UA/1.0", "timestamp": "2026-11-15T11:59:00Z", "context": {},
    }


def _py_payload():
    return {
        "exception_type": "ValueError", "message": "bad literal", "tb_file": "svc.py",
        "tb_line": 88, "tb_function": "parse", "traceback": "Traceback ...", "context": {},
    }


# ---- laws -------------------------------------------------------------------

def law_preset_cadences():
    """Each preset returns exactly its declared Cadence (§4.1), carrying NOTHING for an absent arm."""
    once_immediate = {
        "duration": {"kind": "once", "period": NOTHING},
        "timing": {"kind": "immediate", "scheduled": NOTHING},
    }
    expect = {
        "silent": {"respond": NOTHING, "display": NOTHING},
        "acknowledge": {"respond": {"mode": "acknowledged"}, "display": NOTHING},
        "report_back": {"respond": {"mode": "returned"}, "display": NOTHING},
        "notify": {"respond": {"mode": "acknowledged"}, "display": once_immediate},
    }
    bad = []
    for name, fn in _PRESET_FN.items():
        got = fn()
        if got != expect[name]:
            bad.append(f"preset_{name}() = {got!r}, expected {expect[name]!r}")
    return bad


def law_preset_names_match_functions():
    """PRESET_NAMES is exactly the set of presets that have a constructor function (§4.1)."""
    if set(PRESET_NAMES) != set(_PRESET_FN):
        return [f"PRESET_NAMES {set(PRESET_NAMES)!r} != preset functions {set(_PRESET_FN)!r}"]
    return []


def law_resolve_passthrough_and_names():
    """resolve_cadence passes a full Cadence through unchanged, and resolves every PRESET_NAME to the
    Cadence its constructor builds (§4.1)."""
    bad = []
    cadence = {"respond": {"mode": "returned"}, "display": NOTHING}
    got = resolve_cadence(copy.deepcopy(cadence))
    if got != cadence:
        bad.append(f"resolve_cadence(Cadence) = {got!r}, expected it unchanged {cadence!r}")
    timed = MappingProxyType({
        "respond": None,
        "display": {
            "duration": {"kind": "period", "period": {"seconds": 30}},
            "timing": {"kind": "scheduled", "scheduled": {"at": "2026-11-15T12:00:00Z"}},
        },
    })
    if resolve_cadence(timed) is not timed:
        bad.append("resolve_cadence should preserve the valid read-only declaration")
    if resolve_cadence(preset_notify()) != preset_notify():
        bad.append("resolve_cadence should preserve a full immediate Once declaration")
    for name in PRESET_NAMES:
        got = resolve_cadence(name)
        want = _PRESET_FN[name]()
        if got != want:
            bad.append(f"resolve_cadence({name!r}) = {got!r}, expected {want!r}")
    return bad


def law_invalid_cadence_returns_fault():
    """Reject open tags, mismatched union arms, and malformed declaration records."""
    good = preset_notify()
    display = good["display"]
    cases = [
        (None, "cadence"),
        ([], "cadence"),
        (42, "cadence"),
        ({}, "respond"),
        ({"respond": None}, "display"),
        ({**good, "respond": []}, "respond"),
        ({**good, "respond": {}}, "respond.mode"),
        ({**good, "respond": {"mode": "__absent__"}}, "respond.mode"),
        ({**good, "respond": {"mode": []}}, "respond.mode"),
        ({**good, "display": []}, "display"),
        ({**good, "display": {}}, "display.duration"),
    ]
    for duration in (
        None, {}, {"kind": "other", "period": None}, {"kind": [], "period": None},
        {"kind": "once"}, {"kind": "once", "period": {"seconds": 1}},
        {"kind": "period", "period": None}, {"kind": "period", "period": {}},
        {"kind": "period", "period": {"seconds": True}},
        {"kind": "period", "period": {"seconds": "30"}},
    ):
        cases.append(({**good, "display": {**display, "duration": duration}}, "display.duration"))
    for timing in (
        None, {}, {"kind": "other", "scheduled": None}, {"kind": [], "scheduled": None},
        {"kind": "immediate"}, {"kind": "immediate", "scheduled": {"at": "2026-11-15T12:00:00Z"}},
        {"kind": "scheduled", "scheduled": None}, {"kind": "scheduled", "scheduled": {}},
        {"kind": "scheduled", "scheduled": {"at": 42}},

    ):
        cases.append(({**good, "display": {**display, "timing": timing}}, "display.timing"))

    cases.append((
        {**good, "display": {**display, "timing": {"kind": "scheduled", "scheduled": {"at": "tomorrow"}}}},
        "display.timing.scheduled.at",
    ))
    expected_shapes = {
        "cadence": "a preset name or a cadence record",
        "respond": "Absent or a response record",
        "respond.mode": "one of ['acknowledged', 'returned']",
        "display": "Absent or a display record",
        "display.duration": "once with Absent period or period with integer seconds",
        "display.timing": "immediate with Absent scheduled or scheduled with an ISO-8601 string at",
        "display.timing.scheduled.at": "an ISO-8601 timestamp",
    }
    failures = []
    for declaration, field in cases:
        expected = expected_shapes[field]
        if declaration == {}:
            expected = "explicitly present, with a response record or Absent"
        if declaration == {"respond": None}:
            expected = "explicitly present, with a display record or Absent"
        if declaration == {**good, "display": {}}:
            expected = "an explicit duration record"
        try:
            result = resolve_cadence(declaration)
        except (KeyError, TypeError, ValueError) as error:
            failures.append(f"{declaration!r} raised {error!r}")
            continue
        if result != {"code": "invalid_cadence", "message": f"{field} must be {expected}"}:
            failures.append(f"{declaration!r} should return invalid_cadence naming {field}, got {result!r}")
    return failures


def law_build_response_outcomes():
    """build_response gives the three outcomes the respond spec fixes (§4, §6): the report when
    mode is returned, an Acknowledgement when acknowledged, NOTHING when respond is Absent."""
    report = _report()
    cases = [
        ({"respond": NOTHING, "display": NOTHING}, NOTHING),
        ({"respond": {"mode": "returned"}, "display": NOTHING}, report),
        ({"respond": {"mode": "acknowledged"}, "display": NOTHING}, {"captured": True}),
    ]
    bad = []
    for cadence, want in cases:
        got = build_response(report, cadence)
        if got != want:
            bad.append(f"build_response(report, respond={cadence['respond']!r}) = {got!r}, expected {want!r}")
    return bad


def law_js_severity_marker():
    """js_severity returns a SEVERITIES member, and 'critical' is a case-insensitive substring test:
    a message containing 'critical' in any case grades critical, every other message grades error."""
    bad = []
    samples = {
        "the widget went critical": "critical",
        "CRITICAL meltdown": "critical",
        "a CrItIcAl path": "critical",
        "criticality warning": "critical",
        "undefined is not a function": "error",
        "": "error",
        "crit": "error",
    }
    for message, want in samples.items():
        got = js_severity(message)
        if got not in SEVERITIES:
            bad.append(f"js_severity({message!r}) = {got!r}, not a SEVERITIES member")
        elif got != want:
            bad.append(f"js_severity({message!r}) = {got!r}, expected {want!r}")
    return bad


def law_missing_key_is_malformed():
    """Removing any one required key from a payload is reported as a malformed_payload fault (§3).
    `context` is optional (a pass-through bag) and is not in the required set."""
    bad = []
    for label, full, classify in (
        ("js", _js_payload(), classify_js_payload),
        ("py", _py_payload(), classify_py_payload),
    ):
        required = [k for k in full if k != "context"]
        for key in required:
            payload = {k: v for k, v in full.items() if k != key}
            got = classify(payload, "production", "2026-11-15T12:00:00Z")
            if not _is_fault(got) or got.get("code") != "malformed_payload":
                bad.append(f"classify_{label}_payload without {key!r} = {got!r}, expected a malformed_payload fault")
    return bad


def law_advance_steps_do_not_mutate():
    """Every cadence-state step returns a new state and never mutates the one it was given (§5)."""
    bad = []
    report = _report()
    cadence = {
        "respond": NOTHING,
        "display": {"duration": {"kind": "once", "period": NOTHING},
                    "timing": {"kind": "immediate", "scheduled": NOTHING}},
    }
    state = {"live": [
        {"key": {"exception_type": "KeyError", "file": "a.py", "line": 1},
         "status": "showing", "until": "2026-11-15T11:00:00Z", "due": NOTHING},
        {"key": {"exception_type": "IOError", "file": "b.py", "line": 2},
         "status": "pending", "until": NOTHING, "due": "2026-11-15T11:30:00Z"},
    ]}
    now = "2026-11-15T12:00:00Z"
    for label, call in (
        ("expire_elapsed", lambda s: expire_elapsed(s, now)),
        ("release_due", lambda s: release_due(s, now)),
        ("add_display", lambda s: add_display(s, report, cadence, now)),
        ("advance_cadence", lambda s: advance_cadence(s, report, cadence, now)),
    ):
        before = copy.deepcopy(state)
        result = call(state)
        if state != before:
            bad.append(f"{label} mutated its input state: {state!r} != {before!r}")
        if not isinstance(result, dict) or set(result.keys()) != {"state", "actions"}:
            bad.append(f"{label} returned {result!r}, expected an AdvanceResult {{state, actions}}")
    return bad


def law_once_display_not_added_twice():
    """A Once display whose key is already live is not added a second time (§5)."""
    report = _report()
    key = {"exception_type": report["exception_type"], "file": report["file"], "line": report["line"]}
    cadence = {
        "respond": NOTHING,
        "display": {"duration": {"kind": "once", "period": NOTHING},
                    "timing": {"kind": "immediate", "scheduled": NOTHING}},
    }
    now = "2026-11-15T12:00:00Z"
    state = {"live": [{"key": key, "status": "showing", "until": NOTHING, "due": NOTHING}]}
    result = add_display(state, report, cadence, now)
    live_for_key = [d for d in result["state"]["live"] if d["key"] == key]
    if len(live_for_key) != 1:
        return [f"a Once display already live was added again: {len(live_for_key)} entries for {key!r}"]
    return []


def law_advance_retires_legacy_immediate_once():
    """Recover old Once markers without disturbing entries still carrying a display."""
    report = _report()
    key = dedup_key(report)
    now = "2026-11-15T12:00:00Z"
    legacy = {"key": key, "status": "showing", "until": None, "due": None}
    dismiss = {"key": key, "report": None, "kind": "hide"}
    show = {"key": key, "report": report, "kind": "show"}
    failures = []
    for marker in (legacy, {**legacy, "report": None}):
        state = {"live": [marker]}
        before = copy.deepcopy(state)
        result = advance_cadence(state, report, preset_notify(), now)
        expected = {"state": {"live": []}, "actions": [dismiss, show]}
        if result != expected or state != before:
            failures.append(f"legacy Once must dismiss before displaying again: {result!r}")
        if advance_cadence(result["state"], report, preset_notify(), now)["actions"] != [show]:
            failures.append("a retired marker must not dismiss again")
    for active in (
        {**legacy, "until": "2026-11-15T12:01:00Z"},
        {**legacy, "due": "2026-11-15T11:00:00Z"},
        {**legacy, "report": report},
        {**legacy, "status": "pending", "due": "2026-11-15T12:01:00Z"},
    ):
        state = {"live": [active]}
        result = advance_cadence(state, report, preset_notify(), now)
        if result != {"state": state, "actions": []}:
            failures.append(f"an active display must still suppress its key: {result!r}")
    pending = {**legacy, "status": "pending", "due": now}
    released = advance_cadence({"live": [pending]}, report, preset_notify(), now)
    later = advance_cadence(released["state"], report, preset_notify(), now)
    if released["actions"] != [{**show, "report": None}] or later != {"state": released["state"], "actions": []}:
        failures.append(f"a released old schedule remains live across advances: {released!r}, {later!r}")
    other_key = {**key, "line": key["line"] + 1}
    result = advance_cadence({"live": [{**legacy, "key": other_key}]}, report, preset_silent(), now)
    if result != {"state": {"live": []}, "actions": [{**dismiss, "key": other_key}]}:
        failures.append(f"advance must also retire an unrelated marker without new display: {result!r}")
    return failures


def law_published_record_fields():
    """The public TypedDicts carry the fields callers use to build and consume records."""
    records = {
        "JSErrorPayload": "message source lineno colno stack url user_agent timestamp context",
        "PythonExceptionPayload": "exception_type message tb_file tb_line tb_function traceback context",
        "ExceptionReport": "exception_type message severity environment file line function traceback context timestamp",
        "Fault": "code message",
        "ResponseSpec": "mode",
        "Period": "seconds",
        "Duration": "kind period",
        "Scheduled": "at",
        "Timing": "kind scheduled",
        "DisplaySpec": "duration timing",
        "Cadence": "respond display",
        "Acknowledgement": "captured",
        "DedupKey": "exception_type file line",
        "LiveDisplay": "key status until due",
        "CadenceState": "live",
        "DisplayAction": "key report kind",
        "AdvanceResult": "state actions",
        "CaptureResult": "report response actions",
        "CaptureUpdate": "state result",
    }
    failures = [
        f"{name} omits fields: {sorted(set(fields.split()) - getattr(honest_errors, name).__required_keys__)}"
        for name, fields in records.items()
        if not set(fields.split()) <= getattr(honest_errors, name).__required_keys__
    ]
    if "released_schedule" not in honest_errors.LiveDisplay.__optional_keys__:
        failures.append("LiveDisplay must declare the optional legacy release marker")
    return failures


def law_public_exports():
    """Wildcard imports expose the published functions, records, vocabularies and dispatch maps."""
    exports = {}
    exec("from honest_errors import *", exports)
    expected = """
        NOTHING SEVERITIES ENVIRONMENTS RESPONSE_MODES PAYLOAD_SOURCES PRESET_NAMES
        ACTION_KINDS DISPLAY_STATUSES DURATION_KINDS TIMING_KINDS FAULT_CODES
        JSErrorPayload PythonExceptionPayload ExceptionReport Fault ResponseSpec
        Period Duration Scheduled Timing DisplaySpec Cadence Acknowledgement
        DedupKey LiveDisplay CadenceState DisplayAction AdvanceResult CaptureResult
        js_severity classify_js_payload classify_py_payload normalize
        preset_silent preset_acknowledge preset_report_back preset_notify
        resolve_cadence build_response dedup_key expire_elapsed release_due
        add_display advance_cadence normalize_by_source presets
    """.split()
    return [f"wildcard import omits {name}" for name in expected if name not in exports]


def law_normalizers_keep_supplied_context():
    """Present context remains intact and an absent context produces an empty record."""
    failures = []
    for normalize_payload, original in (
        (classify_js_payload, _js_payload()),
        (classify_py_payload, _py_payload()),
    ):
        context = {"operation": "save"}
        for payload, expected in (
            ({**original, "context": context}, context),
            ({name: value for name, value in original.items() if name != "context"}, {}),
        ):
            report = normalize_payload(payload, "test", "2026-11-15T12:00:00Z")
            if report["context"] != expected:
                failures.append(f"{normalize_payload.__name__} context {report['context']!r} != {expected!r}")
    return failures


def law_faults_name_rejected_input():
    """Faults carry a readable message with the rejected input and applicable vocabulary."""
    now = "2026-11-15T12:00:00Z"
    cases = (
        (classify_js_payload({}, "test", now), "malformed_payload", ("js", "message", "source")),
        (classify_py_payload({}, "test", now), "malformed_payload", ("python", "exception_type", "tb_file")),
        (honest_errors.normalize("foreign", {}, "test", now), "unknown_source", ("foreign", "js", "py")),
        (resolve_cadence("unlisted"), "unknown_preset", ("unlisted", *PRESET_NAMES)),
    )
    return [
        f"{code} must name {facts!r}: {fault!r}"
        for fault, code, facts in cases
        if fault.get("code") != code or not all(fact in fault.get("message", "") for fact in facts)
    ]


_LAWS = [
    law_published_record_fields,
    law_public_exports,
    law_normalizers_keep_supplied_context,
    law_faults_name_rejected_input,
    law_preset_cadences,
    law_preset_names_match_functions,
    law_resolve_passthrough_and_names,
    law_invalid_cadence_returns_fault,
    law_build_response_outcomes,
    law_js_severity_marker,
    law_missing_key_is_malformed,
    law_advance_steps_do_not_mutate,
    law_once_display_not_added_twice,
    law_advance_retires_legacy_immediate_once,
    probe_add_display,
    probe_release_due,
    probe_dispatch,
    probe_capture,
    probe_handle_failure,
    probe_commit_cadence,
]


def run():
    failures = []
    for law in _LAWS:
        failures.extend(f"{law.__name__}: {msg}" for msg in law())
    for msg in failures:
        print(f"LAW FAIL {msg}")
    print(f"laws: {len(_LAWS) - len({m.split(':')[0] for m in failures})} law-functions clean, {len(failures)} failures")
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(run())
