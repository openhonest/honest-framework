from honest_type import is_fault


def _no_match_feed_origin(origin: str) -> dict:
    return {
        "code": "feed_origin_invalid",
        "message": f"evaluate_feed_freshness: expected origin in ('master', 'analytics', 'external', 'app'), received {origin!r}",
    }

def _no_match_quarantine_reason(reason: str) -> dict:
    return {
        "code": "quarantine_reason_invalid",
        "message": f"route_uncovered_records: expected quarantine_reason in ('missing_from_master', 'unmapped_identifier', 'stale_feed'), received {reason!r}",
    }

def evaluate_feed_freshness(feed_meta: dict, now_epoch: int) -> dict:
    origin = str(feed_meta.get("origin") or "").lower()
    allowed_origins = ('master', 'analytics', 'external', 'app')
    as_of_epoch = int(feed_meta.get("as_of_epoch") or 0)
    max_age_seconds = int(feed_meta.get("max_age_seconds") or 0)
    checks = (
        (origin not in allowed_origins, lambda: _no_match_feed_origin(origin)),
        (max_age_seconds <= 0, lambda: {"code": "max_age_invalid", "message": "evaluate_feed_freshness: max_age_seconds must be positive"}),
        (as_of_epoch > now_epoch, lambda: {"code": "future_timestamp", "message": "evaluate_feed_freshness: as_of_epoch exceeds now_epoch"}),
    )
    failed = next(filter(lambda p: p[0], checks), None)
    return {
        True: lambda: failed[1](),
        False: lambda: {
            "origin": origin,
            "age_seconds": now_epoch - as_of_epoch,
            "status": ("fresh", "stale")[now_epoch - as_of_epoch > max_age_seconds],
        },
    }[failed is not None]()

def classify_field_presence(record: dict, required_fields: list[str]) -> dict:
    fields = list(required_fields or [])
    checks = (
        (len(fields) == 0, lambda: {"code": "required_fields_empty", "message": "classify_field_presence: required_fields must be non-empty"}),
    )
    failed = next(filter(lambda p: p[0], checks), None)
    return {
        True: lambda: failed[1](),
        False: lambda: {
            "present": sorted(filter(lambda k: record.get(k) is not None, fields)),
            "missing": sorted(filter(lambda k: record.get(k) is None, fields)),
            "missing_count": len(list(filter(lambda k: record.get(k) is None, fields))),
            "complete": len(list(filter(lambda k: record.get(k) is None, fields))) == 0,
        },
    }[failed is not None]()

def route_uncovered_records(records: list[dict], master_ids: list[str], default_reason: str) -> dict:
    reasons = ('missing_from_master', 'unmapped_identifier', 'stale_feed')
    reason = str(default_reason or "")
    checks = (
        (reason not in reasons, lambda: _no_match_quarantine_reason(reason)),
    )
    failed = next(filter(lambda p: p[0], checks), None)
    return {
        True: lambda: failed[1](),
        False: lambda: {
            "matched": list(filter(lambda r: str(r.get("id") or "") in set(master_ids), records)),
            "quarantined": list(
                map(
                    lambda r: {"id": str(r.get("id") or ""), "quarantine_reason": reason},
                    filter(lambda r: str(r.get("id") or "") not in set(master_ids), records),
                )
            ),
            "matched_count": len(list(filter(lambda r: str(r.get("id") or "") in set(master_ids), records))),
            "quarantined_count": len(list(filter(lambda r: str(r.get("id") or "") not in set(master_ids), records))),
        },
    }[failed is not None]()

def process_feed_snapshot(request: dict) -> dict:
    fresh = evaluate_feed_freshness(request.get('feed_meta') or {}, request.get('now_epoch') or 0)
    routed = route_uncovered_records(request.get('records') or [], request.get('master_ids') or [], request.get('default_reason') or '')
    return {
        True: lambda: fresh,
        False: lambda: {
            True: lambda: routed,
            False: lambda: {
                "origin": fresh['origin'],
                "freshness_status": fresh['status'],
                "age_seconds": fresh['age_seconds'],
                "matched_count": routed['matched_count'],
                "quarantined_count": routed['quarantined_count'],
                "quarantined": routed['quarantined'],
            },
        }[is_fault(routed)](),
    }[is_fault(fresh)]()
