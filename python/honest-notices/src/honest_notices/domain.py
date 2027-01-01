from honest_type import is_fault


def _no_match_notice_severity(severity: str) -> dict:
    return {
        "code": "notice_severity_invalid",
        "message": f"evaluate_notice_window: expected severity in ('info', 'warning', 'critical'), received {severity!r}",
    }

def _no_match_closure_reason(reason: str) -> dict:
    return {
        "code": "closure_reason_invalid",
        "message": f"record_exception_closure: expected reason in ('approved_exception', 'false_positive', 'remediated', 'superseded'), received {reason!r}",
    }

def evaluate_notice_window(notice: dict, now_epoch: int) -> dict:
    notice_id = str(notice.get("notice_id") or "").strip()
    severity = str(notice.get("severity") or "")
    start_epoch = int(notice.get("start_epoch") or 0)
    end_epoch = int(notice.get("end_epoch") or 0)
    checks = (
        (not notice_id, lambda: {"code": "notice_id_missing", "message": "evaluate_notice_window: expected non-empty notice_id"}),
        (severity not in ("info", "warning", "critical"), lambda: _no_match_notice_severity(severity)),
        (start_epoch > end_epoch, lambda: {"code": "invalid_window", "message": "evaluate_notice_window: expected start_epoch <= end_epoch"}),
    )
    failed = next(filter(lambda p: p[0], checks), None)
    return {
        True: lambda: failed[1](),
        False: lambda: {
            "notice_id": notice_id,
            "severity": severity,
            "priority": {"critical": 0, "warning": 1, "info": 2}[severity],
            "status": next(
                filter(
                    lambda p: p[0],
                    (
                        (now_epoch < start_epoch, "scheduled"),
                        (now_epoch > end_epoch, "expired"),
                        (True, "active"),
                    ),
                )
            )[1],
            "start_epoch": start_epoch,
            "end_epoch": end_epoch,
        },
    }[failed is not None]()

def dismiss_notice(dismissed_ids: list, notice_id: str) -> dict:
    clean_id = str(notice_id).strip()
    checks = (
        (not clean_id, lambda: {"code": "notice_id_missing", "message": f"dismiss_notice: expected non-empty notice_id, received {notice_id!r}"}),
    )
    failed = next(filter(lambda p: p[0], checks), None)
    return {
        True: lambda: failed[1](),
        False: lambda: {
            "dismissed_ids": sorted(set(list(dismissed_ids) + [clean_id])),
            "count": len(list(dismissed_ids) + [clean_id]),
        },
    }[failed is not None]()

def filter_visible_notices(notices: list[dict], dismissed_ids: list[str], now_epoch: int) -> dict:
    dismissed_set = set(dismissed_ids)
    evaluated = list(map(lambda n: evaluate_notice_window(n, now_epoch), notices))
    failed = next(filter(lambda r: is_fault(r), evaluated), None)
    return {
        True: lambda: failed,
        False: lambda: {
            "visible": sorted(
                filter(lambda r: str(r.get("notice_id") or "") not in dismissed_set and str(r.get("status") or "") == "active", evaluated),
                key=lambda r: (r.get("priority") or 0, r.get("start_epoch") or 0, str(r.get("notice_id") or "")),
            ),
            "count": len(list(filter(lambda r: str(r.get("notice_id") or "") not in dismissed_set and str(r.get("status") or "") == "active", evaluated))),
        },
    }[failed is not None]()

def record_exception_closure(item_id: str, request: dict) -> dict:
    clean_item = str(item_id).strip()
    reason = str(request.get('reason') or "")
    justification = str(request.get('justification') or "").strip()
    actor_id = str(request.get('actor_id') or "").strip()
    checks = (
        (not clean_item, lambda: {"code": "item_id_missing", "message": "record_exception_closure: expected non-empty item_id"}),
        (reason not in ('approved_exception', 'false_positive', 'remediated', 'superseded'), lambda: _no_match_closure_reason(reason)),
        (not justification, lambda: {"code": "justification_missing", "message": "record_exception_closure: expected non-empty justification"}),
        (not actor_id, lambda: {"code": "actor_missing", "message": "record_exception_closure: expected non-empty actor_id"}),
    )
    failed = next(filter(lambda p: p[0], checks), None)
    return {
        True: lambda: failed[1](),
        False: lambda: {
            "item_id": clean_item,
            "status": "closed",
            "reason": reason,
            "justification": justification,
            "actor_id": actor_id,
        },
    }[failed is not None]()
