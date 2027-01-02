from honest_rules.domain import _fault, _no_match_operator, _no_match_severity, validate_rule_def, _apply_operator, _evaluate_checked_rule, evaluate_rule, summarize_firing_window, _assemble_rule_batch, run_rule_batch


def test__fault():
    assert _fault('c', 'm') == {'is_err': True, 'code': 'c', 'message': 'm'}


def test__no_match_operator():
    res = _no_match_operator('approx')
    assert res['is_err'] is True and res['code'] == 'operator_invalid' and 'approx' in res['message']


def test__no_match_severity():
    res = _no_match_severity('sev9')
    assert res['is_err'] is True and res['code'] == 'severity_invalid' and 'sev9' in res['message']


def test_validate_rule_def():
    r = {'rule_id': 'r1', 'metric': 'score', 'operator': 'lt', 'severity': 'sev1', 'threshold': 50}
    assert validate_rule_def(r, ['score']) == {'status': 'valid', 'rule_id': 'r1', 'metric': 'score', 'operator': 'lt', 'severity': 'sev1', 'threshold': 50.0}
    assert validate_rule_def(None, ['score'])['code'] == 'rule_invalid'
    assert validate_rule_def({'is_err': True, 'code': 'up', 'message': 'm'}, ['score'])['code'] == 'up'
    assert validate_rule_def(r, 'score')['code'] == 'allowed_metrics_invalid'
    assert validate_rule_def({**r, 'rule_id': ''}, ['score'])['code'] == 'rule_id_missing'
    assert validate_rule_def({**r, 'metric': 'other'}, ['score'])['code'] == 'metric_not_allowed'
    assert validate_rule_def({**r, 'operator': 'ne'}, ['score'])['code'] == 'operator_invalid'
    assert validate_rule_def({**r, 'severity': 'sev9'}, ['score'])['code'] == 'severity_invalid'
    assert validate_rule_def({**r, 'threshold': 'high'}, ['score'])['code'] == 'threshold_invalid'
    assert validate_rule_def({**r, 'threshold': float('nan')}, ['score'])['code'] == 'threshold_invalid'


def test__apply_operator():
    assert _apply_operator('gt', 5.0, 3.0) is True
    assert _apply_operator('gte', 3.0, 3.0) is True
    assert _apply_operator('lt', 2.0, 3.0) is True
    assert _apply_operator('lte', 3.0, 3.0) is True
    assert _apply_operator('eq', 3.0, 3.0) is True


def test__evaluate_checked_rule():
    chk = {'rule_id': 'r1', 'metric': 'score', 'operator': 'lt', 'severity': 'sev1', 'threshold': 50.0}
    assert _evaluate_checked_rule(chk, {'score': 40})['fired'] is True
    assert _evaluate_checked_rule(chk, {})['code'] == 'metric_missing'
    assert _evaluate_checked_rule(chk, None)['code'] == 'observation_invalid'


def test_evaluate_rule():
    r = {'rule_id': 'r1', 'metric': 'score', 'operator': 'lt', 'severity': 'sev1', 'threshold': 50}
    assert evaluate_rule(r, ['score'], {'score': 40}) == {'rule_id': 'r1', 'fired': True, 'status': 'evaluated', 'severity': 'sev1'}
    assert evaluate_rule({**r, 'operator': 'gt'}, ['score'], {'score': 40})['fired'] is False
    assert evaluate_rule({**r, 'operator': 'gte'}, ['score'], {'score': 50})['fired'] is True
    assert evaluate_rule({**r, 'operator': 'lte'}, ['score'], {'score': 50})['fired'] is True
    assert evaluate_rule({**r, 'operator': 'eq'}, ['score'], {'score': 50})['fired'] is True
    miss = evaluate_rule(r, ['score'], {})
    assert miss['is_err'] is True and miss['code'] == 'metric_missing'
    miss_none = evaluate_rule(r, ['score'], {'score': None})
    assert miss_none['is_err'] is True and miss_none['code'] == 'metric_missing'
    assert evaluate_rule(r, ['score'], {'score': 'bad'})['code'] == 'metric_value_invalid'
    assert evaluate_rule(r, ['score'], None)['code'] == 'observation_invalid'
    assert evaluate_rule(r, ['score'], {'is_err': True, 'code': 'up', 'message': 'm'})['code'] == 'up'


def test_summarize_firing_window():
    now = 1700000000
    ok = summarize_firing_window([{'fired_epoch': now - 10}, {'fired_epoch': now - 8000000}], now)
    assert ok == {'count_90d': 1, 'count_365d': 2, 'total': 2}
    assert summarize_firing_window(None, now)['code'] == 'firings_invalid'
    assert summarize_firing_window([], -1)['code'] == 'invalid_clock'
    assert summarize_firing_window([], None)['code'] == 'invalid_clock'
    assert summarize_firing_window([{'rule_id': 'r1'}], now)['code'] == 'firing_invalid'


def test__assemble_rule_batch():
    ev = [{'rule_id': 'r1', 'fired': True, 'status': 'evaluated', 'severity': 'sev1'}]
    assert _assemble_rule_batch(ev, [{'fired_epoch': 100}], 100)['fired_count'] == 1
    assert _assemble_rule_batch(ev, [], -1)['code'] == 'invalid_clock'


def test_run_rule_batch():
    r = {'rule_id': 'r1', 'metric': 'score', 'operator': 'lt', 'severity': 'sev1', 'threshold': 50}
    ok = run_rule_batch([r], ['score'], {'score': 40}, [{'fired_epoch': 100}], 100)
    assert ok['fired_count'] == 1 and ok['count_90d'] == 1 and ok['count_365d'] == 1
    assert run_rule_batch(None, ['score'], {'score': 40}, [], 100)['code'] == 'rules_invalid'
    assert run_rule_batch([r], ['score'], {}, [], 100)['code'] == 'metric_missing'
    assert run_rule_batch([r], ['score'], {'score': 40}, [], -1)['code'] == 'invalid_clock'

