from honest_fingerprint.domain import _fault, _no_match_hash_algo, _no_match_visit_outcome, _is_json_safe, canonicalize_record, compute_fingerprint, verify_fingerprint, _is_utc_timestamp, record_visit_entry


def test__fault():
    assert _fault('c', 'm') == {'is_err': True, 'code': 'c', 'message': 'm'}


def test__no_match_hash_algo():
    res = _no_match_hash_algo('md5')
    assert res['is_err'] is True and res['code'] == 'hash_algo_invalid'


def test__no_match_visit_outcome():
    res = _no_match_visit_outcome('bad')
    assert res['is_err'] is True and res['code'] == 'visit_outcome_invalid'


def test__is_json_safe():
    assert _is_json_safe({'a': [1, 2.5, True, None, 'x']}) is True
    assert _is_json_safe({'x': float('nan')}) is False
    assert _is_json_safe({'s': {1, 2}}) is False
    assert _is_json_safe({1: 'bad_key'}) is False


def test_canonicalize_record():
    assert canonicalize_record({'b': 2, 'a': 1}, ['a']) == {'canonical_json': '{"a":1,"b":2}', 'field_count': 2}
    assert canonicalize_record({}, [])['code'] == 'payload_empty'
    assert canonicalize_record(None, ['a'])['code'] == 'payload_empty'
    assert canonicalize_record({'is_err': True, 'code': 'up', 'message': 'm'}, [])['code'] == 'up'
    assert canonicalize_record({'a': 1}, 'a')['code'] == 'required_keys_invalid'
    assert canonicalize_record({'a': 1}, ['missing'])['code'] == 'missing_required_key'
    assert canonicalize_record({'x': float('nan')}, [])['code'] == 'payload_value_invalid'
    assert canonicalize_record({'s': {1, 2}}, [])['code'] == 'payload_value_invalid'


def test_compute_fingerprint():
    ok = compute_fingerprint({'id': 'rec-1', 'value': 42}, ['id'], 'sha256')
    assert ok['algo'] == 'sha256' and len(ok['digest']) == 64
    ok512 = compute_fingerprint({'id': 'rec-1', 'value': 42}, ['id'], 'sha512')
    assert ok512['algo'] == 'sha512' and len(ok512['digest']) == 128
    assert compute_fingerprint({'a': 1}, [], 'md5')['code'] == 'hash_algo_invalid'
    assert compute_fingerprint({'a': 1}, [], {})['code'] == 'hash_algo_invalid'
    assert compute_fingerprint(None, [], 'sha256')['code'] == 'payload_empty'


def test_verify_fingerprint():
    fp = compute_fingerprint({'id': 'rec-1'}, ['id'], 'sha256')
    assert verify_fingerprint({'id': 'rec-1'}, ['id'], fp['digest'], 'sha256') == {'verified': True, 'algo': 'sha256', 'digest': fp['digest']}
    assert verify_fingerprint({'id': 'rec-1'}, ['id'], '0' * 64, 'sha256')['code'] == 'fingerprint_mismatch'
    assert verify_fingerprint({'id': 'rec-1'}, ['id'], '', 'sha256')['code'] == 'digest_invalid'
    assert verify_fingerprint(None, ['id'], fp['digest'], 'sha256')['code'] == 'payload_empty'


def test__is_utc_timestamp():
    assert _is_utc_timestamp('2027-01-01T12:00:00Z') is True
    assert _is_utc_timestamp('yesterday') is False
    assert _is_utc_timestamp(None) is False


def test_record_visit_entry():
    ok = record_visit_entry([], {'actor_id': 'u1', 'timestamp_utc': '2027-01-01T12:00:00Z', 'outcome': 'success'})
    assert ok == {'count': 1, 'entries': [{'actor_id': 'u1', 'timestamp_utc': '2027-01-01T12:00:00Z', 'outcome': 'success'}]}
    assert record_visit_entry(None, {})['code'] == 'ledger_invalid'
    assert record_visit_entry([], None)['code'] == 'event_invalid'
    assert record_visit_entry([], {'is_err': True, 'code': 'up', 'message': 'm'})['code'] == 'up'
    assert record_visit_entry([], {'actor_id': '', 'timestamp_utc': '2027-01-01T12:00:00Z', 'outcome': 'success'})['code'] == 'actor_missing'
    assert record_visit_entry([], {'actor_id': 'u1', 'timestamp_utc': 'yesterday', 'outcome': 'success'})['code'] == 'timestamp_invalid'
    assert record_visit_entry([], {'actor_id': 'u1', 'timestamp_utc': '2027-01-01T12:00:00Z', 'outcome': 'bad'})['code'] == 'visit_outcome_invalid'

