from honest_notices.domain import _fault, _no_match_notice_severity, _no_match_closure_reason, _classify_window_status, _build_notice_result, evaluate_notice_window, dismiss_notice, _select_active_visible, filter_visible_notices, record_exception_closure


def test__fault():
    assert _fault('c', 'm') == {'is_err': True, 'code': 'c', 'message': 'm'}


def test__no_match_notice_severity():
    res = _no_match_notice_severity('urgent')
    assert res['is_err'] is True and res['code'] == 'notice_severity_invalid'


def test__no_match_closure_reason():
    res = _no_match_closure_reason('other')
    assert res['is_err'] is True and res['code'] == 'closure_reason_invalid'


def test__classify_window_status():
    assert _classify_window_status(99, 100, 200) == 'scheduled'
    assert _classify_window_status(100, 100, 200) == 'active'
    assert _classify_window_status(201, 100, 200) == 'expired'


def test__build_notice_result():
    assert _build_notice_result('n1', 'critical', 100, 200, 150) == {'notice_id': 'n1', 'severity': 'critical', 'priority': 0, 'status': 'active', 'start_epoch': 100, 'end_epoch': 200}


def test_evaluate_notice_window():
    n = {'notice_id': 'n1', 'severity': 'critical', 'start_epoch': 100, 'end_epoch': 200}
    assert evaluate_notice_window(n, 100) == {'notice_id': 'n1', 'severity': 'critical', 'priority': 0, 'status': 'active', 'start_epoch': 100, 'end_epoch': 200}
    assert evaluate_notice_window(n, 99)['status'] == 'scheduled'
    assert evaluate_notice_window(n, 201)['status'] == 'expired'
    assert evaluate_notice_window(None, 100)['code'] == 'notice_invalid'
    assert evaluate_notice_window({'is_err': True, 'code': 'up', 'message': 'm'}, 100)['code'] == 'up'
    assert evaluate_notice_window(n, '100')['code'] == 'invalid_clock'
    assert evaluate_notice_window({**n, 'notice_id': None}, 100)['code'] == 'notice_id_missing'
    assert evaluate_notice_window({**n, 'severity': 'bad'}, 100)['code'] == 'notice_severity_invalid'
    assert evaluate_notice_window({**n, 'start_epoch': '100'}, 100)['code'] == 'invalid_window'
    assert evaluate_notice_window({**n, 'start_epoch': 300}, 100)['code'] == 'invalid_window'


def test_dismiss_notice():
    assert dismiss_notice(['n1'], 'n1') == {'dismissed_ids': ['n1'], 'count': 1}
    assert dismiss_notice(['a', 'a'], 'b') == {'dismissed_ids': ['a', 'b'], 'count': 2}
    assert dismiss_notice([], None)['code'] == 'notice_id_missing'
    assert dismiss_notice([], '')['code'] == 'notice_id_missing'
    assert dismiss_notice(None, 'n1')['code'] == 'dismissed_ids_invalid'


def test__select_active_visible():
    ev = [{'notice_id': 'n1', 'priority': 0, 'start_epoch': 100, 'status': 'active'}, {'notice_id': 'n2', 'priority': 1, 'start_epoch': 100, 'status': 'expired'}]
    assert _select_active_visible(ev, []) == {'visible': [ev[0]], 'count': 1}


def test_filter_visible_notices():
    ns = [
        {'notice_id': 'n2', 'severity': 'info', 'start_epoch': 100, 'end_epoch': 200},
        {'notice_id': 'n1', 'severity': 'critical', 'start_epoch': 100, 'end_epoch': 200},
    ]
    res = filter_visible_notices(ns, ['n2'], 150)
    assert res['count'] == 1 and res['visible'][0]['notice_id'] == 'n1'
    assert filter_visible_notices(None, [], 150)['code'] == 'invalid_input'
    assert filter_visible_notices([{'notice_id': ''}], [], 150)['code'] == 'notice_id_missing'


def test_record_exception_closure():
    req = {'reason': 'remediated', 'justification': 'Fixed', 'actor_id': 'u1'}
    assert record_exception_closure('i1', req) == {'item_id': 'i1', 'status': 'closed', 'reason': 'remediated', 'justification': 'Fixed', 'actor_id': 'u1'}
    assert record_exception_closure(None, req)['code'] == 'item_id_missing'
    assert record_exception_closure('i1', None)['code'] == 'request_invalid'
    assert record_exception_closure('i1', {'is_err': True, 'code': 'up', 'message': 'm'})['code'] == 'up'
    assert record_exception_closure('i1', {**req, 'reason': 'bad'})['code'] == 'closure_reason_invalid'
    assert record_exception_closure('i1', {**req, 'justification': ''})['code'] == 'justification_missing'
    assert record_exception_closure('i1', {**req, 'actor_id': ''})['code'] == 'actor_missing'

