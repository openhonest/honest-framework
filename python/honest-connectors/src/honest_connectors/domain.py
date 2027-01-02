from collections.abc import Mapping, Sequence
from honest_type import is_fault

feed_origins = frozenset(('master', 'analytics', 'external', 'app'))
quarantine_reasons = frozenset(('missing_from_master', 'unmapped_identifier', 'stale_feed'))

_is_mapping = lambda value: isinstance(value, Mapping)
_is_str = lambda value: isinstance(value, str)
_is_int = lambda value: isinstance(value, int) and not isinstance(value, bool)
_is_list_like = lambda value: isinstance(value, Sequence) and not isinstance(value, (str, bytes, bytearray))

def _fault(code: str, message: str) -> dict:
    return {"is_err": True, "code": code, "message": message}

def _no_match_feed_origin(origin: any) -> dict:
    return _fault("feed_origin_invalid", f"evaluate_feed_freshness: expected origin in {sorted(feed_origins)!r}, received {origin!r}")

def _no_match_quarantine_reason(reason: any) -> dict:
    return _fault("quarantine_reason_invalid", f"route_uncovered_records: expected reason in {sorted(quarantine_reasons)!r}, received {reason!r}")

def _build_freshness_result(origin: str, as_of: int, max_age: int, now_epoch: int) -> dict:
    age = now_epoch - as_of
    return {"origin": origin.lower(), "age_seconds": age, "status": ("fresh", "stale")[age > max_age]}

def evaluate_feed_freshness(feed_meta: any, now_epoch: any) -> dict:
    d = {True: lambda: feed_meta, False: lambda: {}}[_is_mapping(feed_meta)]()
    orig = d.get("origin")
    as_of = d.get("as_of_epoch")
    max_age = d.get("max_age_seconds")
    checks = (
        (_is_mapping(feed_meta) and is_fault(feed_meta), lambda: feed_meta),
        (not _is_mapping(feed_meta), lambda: _fault("feed_meta_invalid", "evaluate_feed_freshness: expected mapping feed_meta")),
        (not _is_int(now_epoch) or now_epoch < 0, lambda: _fault("invalid_clock", f"evaluate_feed_freshness: expected non-negative int now_epoch, received {now_epoch!r}")),
        (not _is_str(orig) or orig.lower() not in feed_origins, lambda: _no_match_feed_origin(orig)),
        (_is_int(as_of) and _is_int(now_epoch) and as_of > now_epoch, lambda: _fault("future_timestamp", "evaluate_feed_freshness: as_of_epoch exceeds now_epoch")),
        (not _is_int(as_of) or as_of < 0, lambda: _fault("as_of_epoch_missing", f"evaluate_feed_freshness: expected non-negative int as_of_epoch, received {as_of!r}")),
        (not _is_int(max_age) or max_age <= 0, lambda: _fault("max_age_invalid", f"evaluate_feed_freshness: expected positive int max_age_seconds, received {max_age!r}")),
    )
    failed = next(filter(lambda p: p[0], checks), None)
    return {True: lambda: failed[1](), False: lambda: _build_freshness_result(orig, as_of, max_age, now_epoch)}[failed is not None]()

def classify_field_presence(record: any, required_fields: any) -> dict:
    checks = (
        (not _is_mapping(record), lambda: _fault("record_invalid", "classify_field_presence: expected mapping record")),
        (is_fault(record), lambda: record),
        (not _is_list_like(required_fields) or len(required_fields) == 0 or not all(map(_is_str, required_fields)), lambda: _fault("required_fields_empty", "classify_field_presence: expected non-empty list of str required_fields")),
    )
    failed = next(filter(lambda p: p[0], checks), None)
    return {
        True: lambda: failed[1](),
        False: lambda: {
            "present": list(filter(lambda k: record.get(k) is not None, sorted(set(required_fields)))),
            "missing": list(filter(lambda k: record.get(k) is None, sorted(set(required_fields)))),
            "missing_count": len(list(filter(lambda k: record.get(k) is None, sorted(set(required_fields))))),
            "complete": len(list(filter(lambda k: record.get(k) is None, sorted(set(required_fields))))) == 0,
        },
    }[failed is not None]()

def route_uncovered_records(records: any, master_ids: any, default_reason: any) -> dict:
    checks = (
        (not _is_list_like(records) or not all(map(_is_mapping, records)), lambda: _fault("records_invalid", "route_uncovered_records: expected list of mapping records")),
        (not _is_list_like(master_ids), lambda: _fault("master_ids_invalid", "route_uncovered_records: expected list-like master_ids")),
        (not _is_str(default_reason) or default_reason not in quarantine_reasons, lambda: _no_match_quarantine_reason(default_reason)),
    )
    failed = next(filter(lambda p: p[0], checks), None)
    return {
        True: lambda: failed[1](),
        False: lambda: {
            "matched": list(filter(lambda r: r.get("id") is not None and str(r.get("id")) in frozenset(map(lambda x: str(x), filter(lambda x: x is not None, master_ids))), records)),
            "quarantined": list(map(lambda r: {"id": {True: "", False: str(r.get("id"))}[r.get("id") is None], "quarantine_reason": default_reason}, filter(lambda r: r.get("id") is None or str(r.get("id")) not in frozenset(map(lambda x: str(x), filter(lambda x: x is not None, master_ids))), records))),
            "matched_count": len(list(filter(lambda r: r.get("id") is not None and str(r.get("id")) in frozenset(map(lambda x: str(x), filter(lambda x: x is not None, master_ids))), records))),
            "quarantined_count": len(list(map(lambda r: {"id": {True: "", False: str(r.get("id"))}[r.get("id") is None], "quarantine_reason": default_reason}, filter(lambda r: r.get("id") is None or str(r.get("id")) not in frozenset(map(lambda x: str(x), filter(lambda x: x is not None, master_ids))), records)))),
        },
    }[failed is not None]()

def _route_snapshot_after_freshness(fresh: dict, req: dict) -> dict:
    routed = route_uncovered_records(req.get("records"), req.get("master_ids"), req.get("default_reason"))
    return {True: lambda: routed, False: lambda: {"origin": fresh["origin"], "freshness_status": fresh["status"], "age_seconds": fresh["age_seconds"], "matched_count": routed["matched_count"], "quarantined_count": routed["quarantined_count"], "quarantined": routed["quarantined"]}}[is_fault(routed)]()

def process_feed_snapshot(request: any) -> dict:
    req = {True: lambda: request, False: lambda: {}}[_is_mapping(request)]()
    fresh = {True: lambda: evaluate_feed_freshness(req.get("feed_meta"), req.get("now_epoch")), False: lambda: {}}[_is_mapping(request) and not is_fault(request)]()
    checks = (
        (_is_mapping(request) and is_fault(request), lambda: request),
        (not _is_mapping(request), lambda: _fault("request_invalid", "process_feed_snapshot: expected mapping request")),
        (is_fault(fresh), lambda: fresh),
    )
    failed = next(filter(lambda p: p[0], checks), None)
    return {True: lambda: failed[1](), False: lambda: _route_snapshot_after_freshness(fresh, req)}[failed is not None]()
