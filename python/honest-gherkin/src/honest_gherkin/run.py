"""The execution model (section 6): run a step, fold a scenario, combine into a feature report.

Running a step is match -> (on ok) invoke the handler -> classify the outcome (section 6.1). The
only place an exception legitimately arises is inside the developer's own handler, so run_step is
the single boundary that catches one and converts it to a StepFault immediately, via the section 7.1
exception-classification table. A scenario folds its steps over an empty immutable context, threading
a new context forward on each success and stopping at the first non-ok step (section 6.2). The clock
for duration_ms is supplied by the caller (section 6.2).
"""

from honest_gherkin.ir import step_fault
from honest_gherkin.parse import parse_feature
from honest_gherkin.registry import match_step

# A match fault is already data (no exception); map its code to the step status it reports (section 7.1).
_MATCH_FAULT_STATUS = {"step_unmatched": "unmatched", "ambiguous_step": "ambiguous"}

# The section 7.1 exception table, most-specific first. The catch-all (any other exception) is the
# fallthrough return below, so this table holds only the specific rows.
_EXCEPTION_TABLE = ((AssertionError, "failed", "assertion_failed"),)


# inherits: hd=python/honest-gherkin/honest-gherkin.hd::_classify_exception -> feature=specs/features/honest-gherkin.feature::_classify_exception maps a caught handler exception to its status and fault code -> test=python/honest-gherkin/conformance/laws_hg.py::_probe_run
# hd: _classify_exception
def _classify_exception(exc):
    """Classify a caught handler exception into (step_status, fault_code) via the section 7.1 table,
    most-specific first; any unlisted exception hits the catch-all errored / step_errored."""
    for exc_type, status, code in _EXCEPTION_TABLE:
        match isinstance(exc, exc_type):  # honest: ignore HC-P005: primitive type guard at the exception boundary
            case True:
                return status, code
    return "errored", "step_errored"


# inherits: hd=python/honest-gherkin/honest-gherkin.hd::run_step -> feature=specs/features/honest-gherkin.feature::run_step runs one step and classifies the outcome into a StepResult -> test=python/honest-gherkin/conformance/laws_hg.py::_probe_run
# hd: run_step
def run_step(step, context, registry, scenario_name):
    """Run one step (section 6.1): match it, and on a match invoke the handler and classify the
    outcome. Returns {result: StepResult, context}; the context advances only on success. A handler
    that returns a falsey value is treated as returning the unchanged context."""
    matched = match_step(step, registry)
    match matched:
        case {"err": failure}:
            code = failure["code"]
            fault = step_fault(code, failure["detail"], scenario_name=scenario_name, step_text=step["text"])
            rows = filter(lambda item: item[0] == code, _MATCH_FAULT_STATUS.items())
            status = next((value for _, value in rows), "errored")
            return {"result": {"step": step, "status": status, "fault": fault}, "context": context}
    handler = matched["ok"]["pattern"]["handler"]
    captures = matched["ok"]["captures"]
    # honest: disable HC-P002: the step runner turns a raised exception into a reported fault value, which is what a boundary is for
    try:
        returned = handler(context, **captures)
    except Exception as exc:  # the single exception boundary (section 7.1); converted to data at once
        status, code = _classify_exception(exc)
        detail = str(exc) or type(exc).__name__  # honest: ignore HC-P005: the class name is the fault detail when the exception has no message, not dispatch
        fault = step_fault(code, detail, scenario_name=scenario_name, step_text=step["text"])
        return {"result": {"step": step, "status": status, "fault": fault}, "context": context}
    # honest: enable HC-P002
    match returned:
        case {"is_err": _}:
            return {"result": {"step": step, "status": "errored", "fault": returned}, "context": context}
    return {"result": {"step": step, "status": "ok", "fault": None}, "context": returned or context}


# inherits: hd=python/honest-gherkin/honest-gherkin.hd::run_scenario -> feature=specs/features/honest-gherkin.feature::run_scenario runs one scenario and returns a ScenarioReport -> test=python/honest-gherkin/conformance/laws_hg.py::_probe_run
# hd: run_scenario
def run_scenario(scenario, background, registry, now):
    """Run one scenario (section 6.2): fold the background steps then the scenario's own over an
    empty immutable context, stopping at the first non-ok step. The status is ok iff every executed
    step is ok, else err."""
    start = now()
    context = {}
    step_results = []
    status = "ok"
    for step in [*background, *scenario["steps"]]:
        outcome = run_step(step, context, registry, scenario["name"])
        step_results.append(outcome["result"])
        match outcome["result"]["status"]:
            case "ok":
                context = outcome["context"]
            case _:
                status = "err"
                break
    return {
        "name": scenario["name"],
        "status": status,
        "step_results": step_results,
        "duration_ms": round(now() - start),
    }


# inherits: hd=python/honest-gherkin/honest-gherkin.hd::fold_feature_report -> feature=specs/features/honest-gherkin.feature::fold_feature_report combines per-scenario reports into a FeatureReport -> test=python/honest-gherkin/conformance/laws_hg.py::_probe_run
# hd: fold_feature_report
def fold_feature_report(feature, scenario_reports):
    """Combine scenario reports into a FeatureReport (section 6.3): a pure count of ok scenarios
    against the rest."""
    total_passed = sum(report["status"] == "ok" for report in scenario_reports)
    return {
        "feature_name": feature["name"],
        "source_path": feature["source_path"],
        "scenarios": scenario_reports,
        "total_passed": total_passed,
        "total_failed": len(scenario_reports) - total_passed,
    }


# inherits: hd=python/honest-gherkin/honest-gherkin.hd::_parse_failure_report -> feature=specs/features/honest-gherkin.feature::_parse_failure_report retains the parser Fault in a failed report -> test=python/honest-gherkin/conformance/laws_hg.py::_probe_io
# hd: _parse_failure_report
def _parse_failure_report(fault, source_path):
    """One failing FeatureReport for a parse error: a single errored scenario carrying the
    bad_feature_syntax fault, so the failure is surfaced as a failed run."""
    step = {"kind": "given", "resolved_kind": "given", "text": fault["detail"], "source_line": 0}
    scenario_report = {
        "name": "bad feature syntax",
        "status": "err",
        "step_results": [{"step": step, "status": "errored", "fault": fault}],
        "duration_ms": 0,
    }
    return {
        "feature_name": source_path,
        "source_path": source_path,
        "scenarios": [scenario_report],
        "total_passed": 0,
        "total_failed": 1,
    }

# inherits: hd=python/honest-gherkin/honest-gherkin.hd::run_feature -> feature=specs/features/honest-gherkin.feature::run_feature runs one whole feature and returns a FeatureReport -> test=python/honest-gherkin/conformance/laws_hg.py::_probe_run
# hd: run_feature
def run_feature(source, source_path, registry, now):
    """Parse one feature's source and run it (sections 6, 8). On a parse ok it runs every scenario
    with run_scenario and folds the result with fold_feature_report; on a parse err it returns a
    failing FeatureReport carrying the bad_feature_syntax fault, so a malformed feature is reported
    and never swallowed. Pure: read_feature_source reads the text at the boundary, and this only
    composes the pure parse and run, so it performs no I/O and raises nothing."""
    parsed = parse_feature(source, source_path)
    match parsed:
        case {"err": fault}:
            return _parse_failure_report(fault, source_path)
    feature = parsed["ok"]
    reports = [run_scenario(scenario, feature["background_steps"], registry, now) for scenario in feature["scenarios"]]
    return fold_feature_report(feature, reports)
