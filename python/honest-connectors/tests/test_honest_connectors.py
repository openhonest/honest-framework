from honest_connectors.domain import _fault, _no_match_feed_origin, _no_match_quarantine_reason, _build_freshness_result, evaluate_feed_freshness, classify_field_presence, route_uncovered_records, _route_snapshot_after_freshness, process_feed_snapshot


def test__fault():
    assert _fault('c', 'm') == {'is_err': True, 'code': 'c', 'message': 'm'}


def test__no_match_feed_origin():
    res = _no_match_feed_origin('ftp')
    assert res['is_err'] is True and res['code'] == 'feed_origin_invalid'


def test__no_match_quarantine_reason():
    res = _no_match_quarantine_reason('bad')
    assert res['is_err'] is True and res['code'] == 'quarantine_reason_invalid'


def test__build_freshness_result():
    assert _build_freshness_result('master', 100, 60, 150) == {'origin': 'master', 'age_seconds': 50, 'status': 'fresh'}
    assert _build_freshness_result('master', 100, 60, 161)['status'] == 'stale'


def test_evaluate_feed_freshness():
    assert evaluate_feed_freshness({'origin': 'master', 'as_of_epoch': 100, 'max_age_seconds': 60}, 150) == {'origin': 'master', 'age_seconds': 50, 'status': 'fresh'}
    assert evaluate_feed_freshness({'origin': 'master', 'as_of_epoch': 100, 'max_age_seconds': 60}, 161)['status'] == 'stale'
    assert evaluate_feed_freshness({'origin': 'master', 'max_age_seconds': 60}, 150)['code'] == 'as_of_epoch_missing'
    assert evaluate_feed_freshness({'origin': 'bad', 'as_of_epoch': 100, 'max_age_seconds': 60}, 150)['code'] == 'feed_origin_invalid'
    assert evaluate_feed_freshness({'origin': 'master', 'as_of_epoch': 100, 'max_age_seconds': 0}, 150)['code'] == 'max_age_invalid'
    assert evaluate_feed_freshness({'origin': 'master', 'as_of_epoch': 200, 'max_age_seconds': 60}, 150)['code'] == 'future_timestamp'
    assert evaluate_feed_freshness(None, 150)['code'] == 'feed_meta_invalid'
    assert evaluate_feed_freshness({'is_err': True, 'code': 'up', 'message': 'm'}, 150)['code'] == 'up'
    assert evaluate_feed_freshness({'origin': 'master', 'as_of_epoch': 100, 'max_age_seconds': 60}, None)['code'] == 'invalid_clock'


def test_classify_field_presence():
    assert classify_field_presence({'a': 1}, ['a', 'a', 'b']) == {'present': ['a'], 'missing': ['b'], 'missing_count': 1, 'complete': False}
    assert classify_field_presence({'a': 1}, ['a'])['complete'] is True
    assert classify_field_presence(None, ['a'])['code'] == 'record_invalid'
    assert classify_field_presence({'is_err': True, 'code': 'up', 'message': 'm'}, ['a'])['code'] == 'up'
    assert classify_field_presence({'a': 1}, [])['code'] == 'required_fields_empty'


def test_route_uncovered_records():
    assert route_uncovered_records([{'id': '456'}, {'id': '999'}], [456], 'missing_from_master') == {'matched': [{'id': '456'}], 'quarantined': [{'id': '999', 'quarantine_reason': 'missing_from_master'}], 'matched_count': 1, 'quarantined_count': 1}
    assert route_uncovered_records(None, [1], 'missing_from_master')['code'] == 'records_invalid'
    assert route_uncovered_records([], None, 'missing_from_master')['code'] == 'master_ids_invalid'
    assert route_uncovered_records([], [], 'bad')['code'] == 'quarantine_reason_invalid'


def test__route_snapshot_after_freshness():
    fr = {'origin': 'master', 'status': 'fresh', 'age_seconds': 20}
    assert _route_snapshot_after_freshness(fr, {'records': [{'id': '1'}], 'master_ids': [1], 'default_reason': 'missing_from_master'})['matched_count'] == 1
    assert _route_snapshot_after_freshness(fr, {'records': [], 'master_ids': [], 'default_reason': 'bad'})['code'] == 'quarantine_reason_invalid'


def test_process_feed_snapshot():
    req = {'feed_meta': {'origin': 'master', 'as_of_epoch': 100, 'max_age_seconds': 60}, 'now_epoch': 120, 'records': [{'id': '1'}], 'master_ids': [1], 'default_reason': 'missing_from_master'}
    assert process_feed_snapshot(req)['matched_count'] == 1
    assert process_feed_snapshot(None)['code'] == 'request_invalid'
    assert process_feed_snapshot({'is_err': True, 'code': 'up', 'message': 'm'})['code'] == 'up'
    assert process_feed_snapshot({**req, 'now_epoch': None})['code'] == 'invalid_clock'
    assert process_feed_snapshot({**req, 'default_reason': 'bad'})['code'] == 'quarantine_reason_invalid'

