from honest_connectors.domain import _no_match_feed_origin, _no_match_quarantine_reason, evaluate_feed_freshness, classify_field_presence, route_uncovered_records, process_feed_snapshot


def test_no_match_feed_origin_invalid_suffix():
    bad = 'analytics-bad-suffix'
    res = _no_match_feed_origin(bad)
    assert res['code'] == 'feed_origin_invalid'
    assert 'evaluate_feed_freshness' in res['message']
    assert bad in res['message']

def test_no_match_feed_origin_empty():
    res = _no_match_feed_origin('')
    assert res['code'] == 'feed_origin_invalid'
    assert 'evaluate_feed_freshness' in res['message']
    assert '' in res['message']

def test_no_match_quarantine_reason_unknown_reason():
    res = _no_match_quarantine_reason("mystery_reason")
    assert res["code"] == "quarantine_reason_invalid"
    assert "route_uncovered_records" in res["message"]
    assert "mystery_reason" in res["message"]

def test_no_match_quarantine_reason_blank():
    res = _no_match_quarantine_reason("")
    assert res["code"] == "quarantine_reason_invalid"
    assert "route_uncovered_records" in res["message"]
    assert "" in res["message"]

def test_evaluate_feed_freshness_happy():
    ok = evaluate_feed_freshness({"origin": 'master', "as_of_epoch": 20, "max_age_seconds": 7}, 20)
    assert ok["status"] in ('fresh', 'stale')
    assert ok["age_seconds"] >= 0

def test_evaluate_feed_freshness_fault():
    bad = evaluate_feed_freshness({"origin": "invalid", "as_of_epoch": 20, "max_age_seconds": 7}, 20)
    assert bad["code"] == "feed_origin_invalid"
    assert "evaluate_feed_freshness" in bad["message"]
    assert "invalid" in bad["message"]

def test_classify_field_presence_happy():
    row = {'id': 'E-1', 'metric': 12, 'note': None}
    by = ['id', 'metric', 'note', 'tag']
    ok = classify_field_presence(row, by)
    assert sorted(ok['present']) == ['id', 'metric']
    assert sorted(ok['missing']) == ['note', 'tag']
    assert ok['missing_count'] == 2
    assert ok['complete'] is False

def test_classify_field_presence_fault():
    bad = classify_field_presence({'id': 'E-1'}, [])
    assert bad['code'] == 'required_fields_empty'
    assert 'required_fields' in bad['message']

def test_route_uncovered_records_happy():
    recs = [{'id': 'a', 'value': 1}, {'id': 'z', 'value': 2}]
    mids = ['a']
    res = route_uncovered_records(recs, mids, 'missing_from_master')
    assert res['matched'] == [{'id': 'a', 'value': 1}]
    assert len(res['quarantined']) == 1
    assert res['quarantined'][0]['id'] == 'z'
    assert res['quarantined'][0]['quarantine_reason'] == 'missing_from_master'
    assert res['matched_count'] == 1
    assert res['quarantined_count'] == 1

def test_route_uncovered_records_fault():
    bad = route_uncovered_records([], [], 'mystery_reason')
    assert bad['code'] == 'quarantine_reason_invalid'
    assert 'route_uncovered_records' in bad['message']
    assert 'mystery_reason' in bad['message']

def test_process_feed_snapshot_happy():
    ok = process_feed_snapshot({
        'feed_meta': {'origin': 'master', 'as_of_epoch': 10, 'max_age_seconds': 5},
        'now_epoch': 15,
        'records': [{'id': "A", 'value': 9}],
        'master_ids': ["A"],
        'default_reason': 'missing_from_master',
    })
    assert ok['origin'] == 'master'
    assert ok['freshness_status'] in ('fresh', 'stale')
    assert ok['matched_count'] == 1
    assert ok['quarantined_count'] >= 0

def test_process_feed_snapshot_fault():
    bad = process_feed_snapshot({'feed_meta': {'origin': "invalid-origin", 'as_of_epoch': 1, 'max_age_seconds': -1}})
    assert bad['code'] in ('feed_origin_invalid', 'max_age_invalid')
    assert 'message' in bad and bool(bad['message'])

def test_classify_field_presence_mut_r1_missing_required():
    rec = {"feed_id": "E-1", "item_tag": "A-1", "origin": "vault"}
    res = classify_field_presence(rec, ["feed_id", "item_tag", "origin", "priority"])
    assert res["present"] == sorted(["feed_id", "item_tag", "origin"])
    assert res["missing"] == sorted(["priority"])
    assert res["missing_count"] == 1
    assert res["complete"] is False

def test_classify_field_presence_mut_r1_all_fields():
    rec = {"feed_id": "E-1", "item_tag": "A-1", "origin": "vault", "priority": 'high'}
    res = classify_field_presence(rec, ["feed_id", "item_tag", "origin", "priority"])
    assert res["present"] == sorted(["feed_id", "item_tag", "origin", "priority"])
    assert res["missing"] == []
    assert res["missing_count"] == 0
    assert res["complete"] is True

def test_route_uncovered_records_mut_r2_1():
    records = [{"id": "1"}, {"id": "2"}]
    master_ids = ["1"]
    default_reason = "unmapped_identifier"
    res = route_uncovered_records(records, master_ids, default_reason)
    assert res == {
        "matched": [{"id": "1"}],
        "quarantined": [{"id": "2", "quarantine_reason": "unmapped_identifier"}],
        "matched_count": 1,
        "quarantined_count": 1,
    }

def test_route_uncovered_records_mut_r2_2():
    records = [{"id": "1"}, {"id": "2"}]
    master_ids = ["1"]
    default_reason = "stale_feed"
    res = route_uncovered_records(records, master_ids, default_reason)
    assert res == {
        "matched": [{"id": "1"}],
        "quarantined": [{"id": "2", "quarantine_reason": "stale_feed"}],
        "matched_count": 1,
        "quarantined_count": 1,
    }

def test_route_uncovered_records_mut_r2_3():
    records = [{"id": "1"}, {"id": "2"}]
    master_ids = ["1", "2"]
    default_reason = "unmapped_identifier"
    res = route_uncovered_records(records, master_ids, default_reason)
    assert res == {
        "matched": [{"id": "1"}, {"id": "2"}],
        "quarantined": [],
        "matched_count": 2,
        "quarantined_count": 0,
    }
