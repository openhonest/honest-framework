from honest_notices.domain import _no_match_notice_severity, _no_match_closure_reason, evaluate_notice_window, dismiss_notice, filter_visible_notices, record_exception_closure


def test_no_match_notice_severity_invalid_tag():
    bad = 'mystery'
    res = _no_match_notice_severity(bad)
    assert res['code'] == 'notice_severity_invalid'
    assert 'evaluate_notice_window' in res['message']
    assert bad in res['message']

def test_no_match_notice_severity_empty():
    res = _no_match_notice_severity('')
    assert res['code'] == 'notice_severity_invalid'
    assert 'evaluate_notice_window' in res['message']
    assert '' in res['message']

def test_no_match_closure_reason_unknown_tag():
    bad = 'mystery_tag'
    res = _no_match_closure_reason(bad)
    assert res['code'] == 'closure_reason_invalid'
    assert 'record_exception_closure' in res['message']
    assert bad in res['message']

def test_evaluate_notice_window_happy():
    notice = {'notice_id': "N-1", 'severity': 'critical', 'start_epoch': 39_000_000, 'end_epoch': 41_000_000}
    assert evaluate_notice_window(notice, 39_000_000)['status'] == 'active'
    assert evaluate_notice_window(notice, 38_000_000)['status'] == 'scheduled'
    assert evaluate_notice_window(notice, 42_000_000)['status'] == 'expired'
    assert evaluate_notice_window({'notice_id': "N-2", 'severity': 'info', 'start_epoch': 38_000_000, 'end_epoch': 41_000_000}, 41_000_000)['priority'] == 2

def test_evaluate_notice_window_fault():
    assert evaluate_notice_window({'notice_id': "", 'severity': 'critical', 'start_epoch': 39_000_000, 'end_epoch': 41_000_000}, 39_000_000)['code'] == 'notice_id_missing'
    bad = evaluate_notice_window({'notice_id': "N-3", 'severity': "mystery", 'start_epoch': 39_000_000, 'end_epoch': 41_000_000}, 39_000_000)
    assert bad['code'] == 'notice_severity_invalid'
    assert 'evaluate_notice_window' in bad['message']
    assert "mystery" in bad['message']
    assert evaluate_notice_window({'notice_id': "N-4", 'severity': 'critical', 'start_epoch': 41_000_000, 'end_epoch': 39_000_000}, 39_000_000)['code'] == 'invalid_window'

def test_dismiss_notice_happy():
    res = dismiss_notice(['n-2'], ' n-1 ')
    assert res['dismissed_ids'] == ['n-1', 'n-2']
    assert res['count'] == 2

def test_dismiss_notice_fault():
    res = dismiss_notice([], '')
    assert res['code'] == 'notice_id_missing'
    assert 'notice_id' in res['message']

def test_filter_visible_notices_happy():
    notices = [
        {'notice_id': 'n-1', 'severity': 'critical', 'start_epoch': 1, 'end_epoch': 3},
        {'notice_id': 'n-2', 'severity': 'warning', 'start_epoch': 2, 'end_epoch': 4},
        {'notice_id': 'n-3', 'severity': 'info', 'start_epoch': 3, 'end_epoch': 5},
    ]
    dismissed = ['n-2']
    res = filter_visible_notices(notices, dismissed, 2)
    assert res['visible'] == [{'notice_id': 'n-1', 'severity': 'critical', 'priority': 0, 'status': 'active', 'start_epoch': 1, 'end_epoch': 3}]
    assert res['count'] == 1

def test_filter_visible_notices_fault():
    res = filter_visible_notices([{'notice_id': '', 'severity': 'critical', 'start_epoch': 2, 'end_epoch': 3}], [], 2)
    assert res['code'] == 'notice_id_missing'
    assert 'message' in res and bool(res['message'])

def test_record_exception_closure_happy():
    ok = record_exception_closure('I-1', {'reason': 'approved_exception', 'justification': "user reported", 'actor_id': "u-7"})
    assert ok['status'] == 'closed'
    assert record_exception_closure('', {'reason': 'approved_exception', 'justification': "user reported", 'actor_id': "u-7"})['code'] == 'item_id_missing'

def test_record_exception_closure_fault():
    bad = record_exception_closure('I-1', {'reason': "mystery", 'justification': "user reported", 'actor_id': "u-7"})
    assert bad['code'] == 'closure_reason_invalid'
    assert 'record_exception_closure' in bad['message']
    assert "mystery" in bad['message']

def test_record_exception_closure_mut_r1_invalid_reason_and_faults():
    ok = record_exception_closure("I-1", {"reason": "mystery", "justification": "bad", "actor_id": "U-9"})
    assert ok["code"] == "closure_reason_invalid"
    assert "mystery" in ok["message"]
    assert record_exception_closure("", {"reason": 'approved_exception', "justification": "bad", "actor_id": "U-9"})["code"] == "item_id_missing"
    assert record_exception_closure("I-1", {"reason": 'approved_exception', "justification": "", "actor_id": "U-9"})["code"] == "justification_missing"
    assert record_exception_closure("I-1", {"reason": 'approved_exception', "justification": "bad", "actor_id": ""})["code"] == "actor_missing"

def test_record_exception_closure_mut_r1_boundaries():
    res = record_exception_closure(" I-1 ", {"reason": 'approved_exception', "justification": "valid", "actor_id": " U-9 "})
    assert res["item_id"] == "I-1"
    assert res["reason"] == 'approved_exception'
    assert res["justification"] == "valid"
    assert res["actor_id"] == "U-9"
