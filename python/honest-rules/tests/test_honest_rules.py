from honest_rules.domain import _no_match_operator, _no_match_severity, validate_rule_def, evaluate_rule, summarize_firing_window, run_rule_batch


def test_no_match_operator_invalid():
    bad = '_no_match_operator'
    res = _no_match_operator(bad)
    assert res['code'] == 'operator_invalid'
    assert 'validate_rule_def' in res['message']
    assert bad in res['message']

def test_no_match_operator_empty():
    res = _no_match_operator('')
    assert res['code'] == 'operator_invalid'
    assert 'validate_rule_def' in res['message']
    assert '' in res['message']

def test_no_match_severity_invalid():
    bad = 'unknown-severity'
    res = _no_match_severity(bad)
    assert res['code'] == 'severity_invalid'
    assert 'validate_rule_def' in res['message']
    assert bad in res['message']

def test_no_match_severity_empty():
    res = _no_match_severity('')
    assert res['code'] == 'severity_invalid'
    assert 'validate_rule_def' in res['message']
    assert '' in res['message']

def test_validate_rule_def_happy():
    ok = validate_rule_def({"rule_id": "R-1", "metric": 'm1', "operator": 'gt', "severity": 'sev1', "threshold": 12.3, "tag": "A"}, ['m1'])
    assert ok["status"] == 'valid'
    assert ok["rule_id"] == "R-1"
    assert validate_rule_def({"rule_id": "", "metric": 'm1', "operator": 'gt', "severity": 'sev1', "threshold": 12.3}, ['m1'])["code"] == "rule_id_missing"

def test_validate_rule_def_fault():
    bad_metric = validate_rule_def({"rule_id": "R-1", "metric": "unknown-metric", "operator": 'gt', "severity": 'sev1', "threshold": 12.3}, ['m1'])
    assert bad_metric["code"] == "metric_not_allowed"
    assert "unknown-metric" in bad_metric["message"]
    bad_op = validate_rule_def({"rule_id": "R-1", "metric": 'm1', "operator": "bad-op", "severity": 'sev1', "threshold": 12.3}, ['m1'])
    assert bad_op["code"] == "operator_invalid"
    assert "bad-op" in bad_op["message"]
    bad_sev = validate_rule_def({"rule_id": "R-1", "metric": 'm1', "operator": 'gt', "severity": "bad-sev", "threshold": 12.3}, ['m1'])
    assert bad_sev["code"] == "severity_invalid"
    assert "bad-sev" in bad_sev["message"]
    assert validate_rule_def({"rule_id": "R-1", "metric": 'm1', "operator": 'gt', "severity": 'sev1', "threshold": None}, ['m1'])["code"] == "threshold_missing"

def test_evaluate_rule_happy():
    row = {'rule_id': 'R-1', 'metric': 'm1', 'operator': 'gt', 'severity': 'sev1', 'threshold': 12}
    ok = evaluate_rule(row, ['m1'], {'m1': 12, 'm2': 4})
    assert ok['rule_id'] == 'R-1'
    assert ok['fired'] is False
    assert ok['status'] == 'evaluated'
    assert ok['severity'] == 'sev1'

def test_evaluate_rule_fault():
    bad = evaluate_rule({'rule_id': '', 'metric': 'm3', 'operator': 'regex', 'severity': 'custom', 'threshold': 7}, ['m1'], {'m1': 5})
    assert bad['code'] == 'rule_id_missing'
    assert 'message' in bad and bool(bad['message'])

def test_summarize_firing_window_happy():
    now = 40000000
    firings = [
        {'fired_epoch': 39999000, 'rule_id': 'R-1'},
        {'fired_epoch': 30000000, 'rule_id': 'R-1'},
        {'fired_epoch': 0, 'rule_id': 'R-1'}
    ]
    res = summarize_firing_window(firings, now)
    assert res['count_90d'] == 1
    assert res['count_365d'] == 2
    assert res['total'] == 3

def test_summarize_firing_window_fault():
    now = -1
    firings = []
    res = summarize_firing_window(firings, now)
    assert res['code'] == 'invalid_clock'
    assert 'message' in res and bool(res['message'])

def test_run_rule_batch_happy():
    rules = [
        {"rule_id": "r1", "metric": "temp_c", "operator": "gt", "severity": "sev2", "threshold": 20.5},
        {"rule_id": "r2", "metric": "temp_c", "operator": "lt", "severity": "sev1", "threshold": 5.0},
    ]
    allowed = ["temp_c"]
    obs = {"temp_c": 21.0}
    firings = [{"rule_id": "r1", "fired": True, "severity": "sev2", "fired_epoch": 39000000}]
    res = run_rule_batch(rules, allowed, obs, firings, 40000000)
    assert res["fired_count"] == 1
    assert res["count_90d"] == 1
    assert res["count_365d"] == 1

def test_run_rule_batch_fault():
    bad = [{"rule_id": "", "metric": "temp_c", "operator": "gt", "severity": "sev2", "threshold": 20.5}]
    ok = [{"rule_id": "r-ok", "metric": "temp_c", "operator": "lt", "severity": "sev1", "threshold": 5.0}]
    res = run_rule_batch(bad + ok, ["temp_c"], {"temp_c": 21.0}, [], 40000000)
    assert res["code"] == "rule_id_missing"
    assert "validate_rule_def" in res["message"]

def test_summarize_firing_window_mut_r1_boundaries():
    now = 7776000
    assert summarize_firing_window([], now)['count_90d'] == 0
    assert summarize_firing_window([{'fired_epoch': now}], now)['count_90d'] == 1
    assert summarize_firing_window([{'fired_epoch': now - 7776001}], now)['count_90d'] == 0
    assert summarize_firing_window([{'fired_epoch': now - 31536001}], now)['count_365d'] == 0

def test_run_rule_batch_mut_r1_all_fields():
    res = run_rule_batch([], ['m'], {'metric': 'v'}, [], 0)
    assert sorted(res.keys()) == ['count_365d', 'count_90d', 'fired_count', 'results']
