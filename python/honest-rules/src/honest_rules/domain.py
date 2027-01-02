import math
from collections.abc import Mapping, Sequence
from honest_type import is_fault

operators = frozenset(('gt', 'gte', 'lt', 'lte', 'eq'))
severities = frozenset(('sev1', 'sev2', 'sev3'))

_is_mapping = lambda value: isinstance(value, Mapping)
_is_str = lambda value: isinstance(value, str)
_is_nonempty_str = lambda value: isinstance(value, str) and len(value.strip()) > 0
_is_int = lambda value: isinstance(value, int) and not isinstance(value, bool)
_is_number = lambda value: isinstance(value, (int, float)) and not isinstance(value, bool)
_is_list_like = lambda value: isinstance(value, Sequence) and not isinstance(value, (str, bytes, bytearray))

def _fault(code: str, message: str) -> dict:
    return {"is_err": True, "code": code, "message": message}

def _no_match_operator(operator: any) -> dict:
    return _fault("operator_invalid", f"validate_rule_def: expected operator in {sorted(operators)!r}, received {operator!r}")

def _no_match_severity(severity: any) -> dict:
    return _fault("severity_invalid", f"validate_rule_def: expected severity in {sorted(severities)!r}, received {severity!r}")

def validate_rule_def(rule: any, allowed_metrics: any) -> dict:
    checked_rule = _is_mapping(rule) and rule or _fault("rule_invalid", f"validate_rule_def: expected rule mapping, received {rule!r}")
    checked_allowed = _is_list_like(allowed_metrics) and all(map(_is_str, allowed_metrics)) and list(allowed_metrics) or []
    checks = (
        (is_fault(checked_rule), lambda: checked_rule),
        (not checked_allowed, lambda: _fault("allowed_metrics_invalid", f"validate_rule_def: expected allowed_metrics list of str, received {allowed_metrics!r}")),
        (not _is_nonempty_str(checked_rule.get("rule_id")), lambda: _fault("rule_id_missing", "validate_rule_def: rule_id must be non-empty str")),
        (not _is_str(checked_rule.get("metric")) or checked_rule["metric"] not in checked_allowed, lambda: _fault("metric_not_allowed", f"validate_rule_def: expected metric in {sorted(checked_allowed)!r}, received {checked_rule.get('metric')!r}")),
        (not _is_str(checked_rule.get("operator")) or checked_rule["operator"] not in operators, lambda: _no_match_operator(checked_rule.get("operator"))),
        (not _is_str(checked_rule.get("severity")) or checked_rule["severity"] not in severities, lambda: _no_match_severity(checked_rule.get("severity"))),
        (not _is_number(checked_rule.get("threshold")) or not math.isfinite(checked_rule["threshold"]), lambda: _fault("threshold_invalid", f"validate_rule_def: expected finite numeric threshold, received {checked_rule.get('threshold')!r}")),
    )
    failed = next(filter(lambda p: p[0], checks), None)
    return {
        True: lambda: failed[1](),
        False: lambda: {
            "status": "valid",
            "rule_id": checked_rule["rule_id"].strip(),
            "metric": checked_rule["metric"],
            "operator": checked_rule["operator"],
            "severity": checked_rule["severity"],
            "threshold": float(checked_rule["threshold"]),
        },
    }[failed is not None]()

def _apply_operator(operator: str, val: float, threshold: float) -> bool:
    ops = {'gt': lambda v, t: v > t, 'gte': lambda v, t: v >= t, 'lt': lambda v, t: v < t, 'lte': lambda v, t: v <= t, 'eq': lambda v, t: v == t}
    return ops[operator](val, threshold)

def _evaluate_checked_rule(checked: dict, observation: any) -> dict:
    obs = {True: lambda: observation, False: lambda: {}}[_is_mapping(observation)]()
    metric = checked["metric"]
    raw_val = obs.get(metric)
    checks = (
        (is_fault(observation) and _is_mapping(observation), lambda: observation),
        (not _is_mapping(observation), lambda: _fault("observation_invalid", "evaluate_rule: expected mapping observation")),
        (metric not in obs or raw_val is None, lambda: _fault("metric_missing", f"evaluate_rule: metric {metric!r} absent from observation")),
        (not _is_number(raw_val) or not math.isfinite(raw_val), lambda: _fault("metric_value_invalid", f"evaluate_rule: expected finite numeric value for {metric!r}, received {raw_val!r}")),
    )
    failed = next(filter(lambda p: p[0], checks), None)
    return {True: lambda: failed[1](), False: lambda: {"rule_id": checked["rule_id"], "fired": _apply_operator(checked["operator"], float(raw_val), float(checked["threshold"])), "status": "evaluated", "severity": checked["severity"]}}[failed is not None]()

def evaluate_rule(rule: any, allowed_metrics: any, observation: any) -> dict:
    checked = validate_rule_def(rule, allowed_metrics)
    return {True: lambda: checked, False: lambda: _evaluate_checked_rule(checked, observation)}[is_fault(checked)]()

def summarize_firing_window(firings: any, now_epoch: any) -> dict:
    items = {True: lambda: list(firings), False: lambda: []}[_is_list_like(firings)]()
    checks = (
        (not _is_list_like(firings), lambda: _fault("firings_invalid", "summarize_firing_window: expected list firings")),
        (not _is_int(now_epoch) or now_epoch < 0, lambda: _fault("invalid_clock", f"summarize_firing_window: expected non-negative int now_epoch, received {now_epoch!r}")),
        (not all(map(lambda f: _is_mapping(f) and _is_int(f.get("fired_epoch")), items)), lambda: _fault("firing_invalid", "summarize_firing_window: every firing must be a mapping with int fired_epoch")),
    )
    failed = next(filter(lambda p: p[0], checks), None)
    return {
        True: lambda: failed[1](),
        False: lambda: {
            "count_90d": len(list(filter(lambda f: now_epoch - 7776000 <= f["fired_epoch"] <= now_epoch, items))),
            "count_365d": len(list(filter(lambda f: now_epoch - 31536000 <= f["fired_epoch"] <= now_epoch, items))),
            "total": len(items),
        },
    }[failed is not None]()

def _assemble_rule_batch(evals: list[dict], firings: any, now_epoch: any) -> dict:
    rollup = summarize_firing_window(firings, now_epoch)
    return {True: lambda: rollup, False: lambda: {"results": evals, "fired_count": len(list(filter(lambda r: r.get("fired") is True, evals))), "count_90d": rollup["count_90d"], "count_365d": rollup["count_365d"]}}[is_fault(rollup)]()

def run_rule_batch(rules: any, allowed_metrics: any, observation: any, firings: any, now_epoch: any) -> dict:
    safe_rules = {True: lambda: list(rules), False: lambda: []}[_is_list_like(rules)]()
    evals = list(map(lambda r: evaluate_rule(r, allowed_metrics, observation), safe_rules))
    failed = next(filter(is_fault, evals), None)
    return {True: lambda: _fault("rules_invalid", "run_rule_batch: expected list rules"), False: lambda: {True: lambda: failed, False: lambda: _assemble_rule_batch(evals, firings, now_epoch)}[failed is not None]()}[not _is_list_like(rules)]()
