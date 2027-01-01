from honest_fingerprint.domain import _no_match_hash_algo, _no_match_visit_outcome, canonicalize_record, compute_fingerprint, verify_fingerprint, record_visit_entry


def test_no_match_hash_algo_unlisted():
    bad = 'md5'
    res = _no_match_hash_algo(bad)
    assert res['code'] == 'hash_algo_invalid'
    assert 'compute_fingerprint' in res['message']
    assert bad in res['message']

def test_no_match_hash_algo_blank():
    bad = ''
    res = _no_match_hash_algo(bad)
    assert res['code'] == 'hash_algo_invalid'
    assert 'compute_fingerprint' in res['message']
    assert bad in res['message']

def test_no_match_visit_outcome_invalid_tag():
    bad = 'mystery'
    res = _no_match_visit_outcome(bad)
    assert res['code'] == 'visit_outcome_invalid'
    assert 'record_visit_entry' in res['message']
    assert bad in res['message']

def test_canonicalize_record_happy():
    payload = {'tag': 'v1', 'series_ref': 'R-1', 'stage': 'receipt'}
    required = ['tag', 'series_ref']
    res = canonicalize_record(payload, required)
    assert res["canonical_json"] == '{"series_ref":"R-1","stage":"receipt","tag":"v1"}'
    assert res["field_count"] == 3

def test_canonicalize_record_fault():
    res = canonicalize_record({}, ['tag'])
    assert res['code'] == 'payload_empty'
    assert 'message' in res and bool(res['message'])
    bad = canonicalize_record({'tag': None, 'series_ref': 'R-1'}, ['tag', 'series_ref'])
    assert bad['code'] == 'missing_required_key'
    assert 'tag' in bad['message']

def test_compute_fingerprint_happy():
    payload = {"tag": "v1", "item": "A-7"}
    required = ["tag", "item"]
    res = compute_fingerprint(payload, required, 'sha256')
    assert res['algo'] == 'sha256'
    assert res['field_count'] == 2
    assert len(res['digest']) == 64

def test_compute_fingerprint_fault():
    bad = compute_fingerprint({}, ["tag"], 'sha256')
    assert bad['code'] == 'payload_empty'
    assert 'message' in bad and bool(bad['message'])

def test_verify_fingerprint_happy():
    payload = {'record_ref': 'A-1', 'status': 'active', 'tag': 'v1'}
    required = ['record_ref', 'status']
    valid = compute_fingerprint(payload, required, 'sha256')['digest']
    ok = verify_fingerprint(payload, required, valid, 'sha256')
    assert ok['verified'] is True
    assert ok['algo'] == 'sha256'
    assert ok['digest'] == valid

def test_verify_fingerprint_fault():
    bad = verify_fingerprint({'record_ref': 'A-1', 'status': None}, ['record_ref', 'status'], 'X', 'sha256')
    assert bad['code'] == 'missing_required_key'
    assert 'status' in bad['message']

def test_record_visit_entry_happy():
    ledger = [{'actor_id': 'u-1', 'timestamp_utc': '2023-09-01T00:00:00Z', 'outcome': 'success'}]
    event = {'actor_id': 'u-2', 'timestamp_utc': '2023-09-02T00:00:00Z', 'outcome': 'denied'}
    res = record_visit_entry(ledger, event)
    assert res['count'] == 2
    assert len(res['entries']) == 2
    assert res['entries'][0]['actor_id'] == 'u-1'
    assert res['entries'][1]['actor_id'] == 'u-2'
    assert res['entries'][1]['outcome'] == 'denied'

def test_record_visit_entry_fault():
    ledger = []
    bad_event = {'actor_id': '', 'timestamp_utc': '2023-09-01T00:00:00Z', 'outcome': 'mystery'}
    res = record_visit_entry(ledger, bad_event)
    assert res['code'] == 'actor_missing'
    assert 'message' in res and bool(res['message'])
