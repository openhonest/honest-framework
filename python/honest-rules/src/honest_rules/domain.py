from honest_type import is_fault


def _no_match_operator(operator: str) -> dict:
    return {
        'code': 'operator_invalid',
        'message': f"validate_rule_def: expected operator in ('gt', 'gte', 'lt', 'lte', 'eq'), received {operator!r}",
    }

def _no_match_severity(severity: str) -> dict:
    return {
        'code': 'severity_invalid',
        'message': f"validate_rule_def: expected severity in ('sev1', 'sev2', 'sev3'), received {severity!r}",
    }

def validate_rule_def(rule: dict, allowed_metrics: list[str]) -> dict:
    rule_id = str(rule.get('rule_id') or '').strip()
    metric = str(rule.get('metric') or '')
    operator = str(rule.get('operator') or '')
    severity = str(rule.get('severity') or '')
    threshold = rule.get('threshold')
    checks = (
        (not rule_id, lambda: {'code': 'rule_id_missing', 'message': "validate_rule_def: expected rule_id present and non-empty"}),
        (metric not in allowed_metrics, lambda: {'code': 'metric_not_allowed', 'message': f"validate_rule_def: expected metric in {sorted(allowed_metrics)!r}, received {metric!r}"}),
        (operator not in ('gt', 'gte', 'lt', 'lte', 'eq'), lambda: _no_match_operator(operator)),
        (severity not in ('sev1', 'sev2', 'sev3'), lambda: _no_match_severity(severity)),
        (threshold is None, lambda: {'code': 'threshold_missing', 'message': "validate_rule_def: expected threshold present"}),
    )
    failed = next(filter(lambda p: p[0], checks), None)
    return {True: lambda: failed[1](), False: lambda: {'status': 'valid', 'rule_id': rule_id, 'metric': metric, 'operator': operator, 'severity': severity, 'threshold': threshold}}[failed is not None]()

def evaluate_rule(rule: dict, allowed_metrics: list[str], observation: dict) -> dict:
    checked = validate_rule_def(rule, allowed_metrics)
    metric = checked.get('metric') or ''
    op = checked.get('operator') or ''
    threshold = float(checked.get('threshold') or 0.0)
    val = float(observation.get(metric) or 0.0)
    ops = {
        'gt': (lambda v, t: v > t),
        'gte': (lambda v, t: v >= t),
        'lt': (lambda v, t: v < t),
        'lte': (lambda v, t: v <= t),
        'eq': (lambda v, t: v == t),
    }
    pred = ops.get(op) or (lambda v, t: False)
    fired = pred(val, threshold)
    return {True: lambda: checked, False: lambda: {'rule_id': checked['rule_id'], 'fired': fired, 'status': 'evaluated', 'severity': checked['severity']}}[is_fault(checked)]()

def summarize_firing_window(firings: list[dict], now_epoch: int) -> dict:
    checks = (
        (now_epoch < 0, lambda: {'code': 'invalid_clock', 'message': f"summarize_firing_window: expected now_epoch >= 0, received {now_epoch}"}),
    )
    failed = next(filter(lambda p: p[0], checks), None)
    return {True: lambda: failed[1](), False: lambda: {
        'count_90d': len(list(filter(lambda f: now_epoch - 7776000 <= f['fired_epoch'] <= now_epoch, firings))),
        'count_365d': len(list(filter(lambda f: now_epoch - 31536000 <= f['fired_epoch'] <= now_epoch, firings))),
        'total': len(firings),
    }}[failed is not None]()

def run_rule_batch(rules: list[dict], allowed_metrics: list[str], observation: dict, firings: list[dict], now_epoch: int) -> dict:
    evals = list(map(lambda r: evaluate_rule(r, allowed_metrics, observation), rules))
    failed = next(filter(lambda r: is_fault(r), evals), None)
    fired_only = list(filter(lambda r: bool(r.get('fired')), evals))
    rollup = summarize_firing_window(firings, now_epoch)
    return {True: lambda: failed, False: lambda: {'results': evals, 'fired_count': len(fired_only), 'count_90d': rollup['count_90d'], 'count_365d': rollup['count_365d']}}[failed is not None]()
