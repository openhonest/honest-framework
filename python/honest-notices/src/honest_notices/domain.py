from collections.abc import Mapping, Sequence
from honest_type import is_fault

notice_severities = frozenset(('info', 'warning', 'critical'))
closure_reasons = frozenset(('approved_exception', 'false_positive', 'remediated', 'superseded'))

_is_mapping = lambda value: isinstance(value, Mapping)
_is_str = lambda value: isinstance(value, str)
_is_nonempty_str = lambda value: isinstance(value, str) and len(value.strip()) > 0
_is_int = lambda value: isinstance(value, int) and not isinstance(value, bool)
_is_list_like = lambda value: isinstance(value, Sequence) and not isinstance(value, (str, bytes, bytearray))

def _fault(code: str, message: str) -> dict:
    return {"is_err": True, "code": code, "message": message}

def _no_match_notice_severity(severity: any) -> dict:
    return _fault("notice_severity_invalid", f"evaluate_notice_window: expected severity in {sorted(notice_severities)!r}, received {severity!r}")

def _no_match_closure_reason(reason: any) -> dict:
    return _fault("closure_reason_invalid", f"record_exception_closure: expected reason in {sorted(closure_reasons)!r}, received {reason!r}")

def _classify_window_status(now_epoch: int, start_epoch: int, end_epoch: int) -> str:
    return next(filter(lambda p: p[0], ((now_epoch < start_epoch, "scheduled"), (now_epoch > end_epoch, "expired"), (True, "active"))))[1]

def _build_notice_result(nid: str, sev: str, start_epoch: int, end_epoch: int, now_epoch: int) -> dict:
    PRIORITIES = {"critical": 0, "warning": 1, "info": 2}
    return {"notice_id": nid.strip(), "severity": sev, "priority": PRIORITIES[sev], "status": _classify_window_status(now_epoch, start_epoch, end_epoch), "start_epoch": start_epoch, "end_epoch": end_epoch}

def evaluate_notice_window(notice: any, now_epoch: any) -> dict:
    d = {True: lambda: notice, False: lambda: {}}[_is_mapping(notice)]()
    nid = d.get("notice_id")
    sev = d.get("severity")
    st = d.get("start_epoch")
    en = d.get("end_epoch")
    checks = (
        (is_fault(d), lambda: d),
        (not _is_mapping(notice), lambda: _fault("notice_invalid", "evaluate_notice_window: expected mapping notice")),
        (not _is_int(now_epoch), lambda: _fault("invalid_clock", f"evaluate_notice_window: expected int now_epoch, received {now_epoch!r}")),
        (not _is_nonempty_str(nid), lambda: _fault("notice_id_missing", "evaluate_notice_window: expected non-empty str notice_id")),
        ((not _is_str(sev) or sev not in notice_severities), lambda: _no_match_notice_severity(sev)),
        ((not _is_int(st) or not _is_int(en) or st > en), lambda: _fault("invalid_window", "evaluate_notice_window: expected int start_epoch and end_epoch")),
    )
    failed = next(filter(lambda p: p[0], checks), None)
    return {True: lambda: failed[1](), False: lambda: _build_notice_result(nid, sev, st, en, now_epoch)}[failed is not None]()

def dismiss_notice(dismissed_ids: any, notice_id: any) -> dict:
    checks = (
        ((not _is_list_like(dismissed_ids) or not all(map(_is_str, dismissed_ids))), lambda: _fault("dismissed_ids_invalid", "dismiss_notice: expected list of str dismissed_ids")),
        ((not _is_nonempty_str(notice_id)), lambda: _fault("notice_id_missing", f"dismiss_notice: expected non-empty str notice_id, received {notice_id!r}")),
    )
    failed = next(filter(lambda p: p[0], checks), None)
    return {True: lambda: failed[1](), False: lambda: {'dismissed_ids': sorted(set(list(dismissed_ids) + [notice_id.strip()])), 'count': len(sorted(set(list(dismissed_ids) + [notice_id.strip()])))}}[failed is not None]()

def _select_active_visible(evaluated: list[dict], dismissed_ids: list[str]) -> dict:
    dset = frozenset(dismissed_ids)
    vis = sorted(filter(lambda r: r["notice_id"] not in dset and r["status"] == "active", evaluated), key=lambda r: (r["priority"], r["start_epoch"], r["notice_id"]))
    return {"visible": vis, "count": len(vis)}

def filter_visible_notices(notices: any, dismissed_ids: any, now_epoch: any) -> dict:
    safe_n = {True: lambda: list(notices), False: lambda: []}[_is_list_like(notices)]()
    safe_d = {True: lambda: list(dismissed_ids), False: lambda: []}[_is_list_like(dismissed_ids)]()
    bad_in = (not _is_list_like(notices)) or (not _is_list_like(dismissed_ids)) or (not all(map(_is_str, safe_d))) or (not _is_int(now_epoch))
    evaluated = {True: lambda: [], False: lambda: list(map(lambda n: evaluate_notice_window(n, now_epoch), safe_n))}[bad_in]()
    failed = next(filter(is_fault, evaluated), None)
    return {True: lambda: _fault("invalid_input", "filter_visible_notices: invalid inputs"), False: lambda: {True: lambda: failed, False: lambda: _select_active_visible(evaluated, safe_d)}[failed is not None]()}[bad_in]()

def record_exception_closure(item_id: any, request: any) -> dict:
    checked_item_id = {True: lambda: item_id.strip(), False: lambda: ''}[_is_nonempty_str(item_id)]()
    d = {True: lambda: request, False: lambda: {}}[_is_mapping(request)]()
    reason = d.get('reason')
    justification = d.get('justification')
    actor_id = d.get('actor_id')
    checks = (
        ((not _is_nonempty_str(item_id)), lambda: _fault("item_id_missing", f"record_exception_closure: expected non-empty str item_id, received {item_id!r}")),
        ((not _is_mapping(request)), lambda: _fault("request_invalid", "record_exception_closure: expected mapping request")),
        (is_fault(d), lambda: d),
        ((not _is_str(reason) or reason not in closure_reasons), lambda: _no_match_closure_reason(reason)),
        ((not _is_nonempty_str(justification)), lambda: _fault("justification_missing", "record_exception_closure: expected non-empty str justification")),
        ((not _is_nonempty_str(actor_id)), lambda: _fault("actor_missing", "record_exception_closure: expected non-empty str actor_id")),
    )
    failed = next(filter(lambda p: p[0], checks), None)
    return {True: lambda: failed[1](), False: lambda: {'item_id': checked_item_id, 'status': 'closed', 'reason': reason, 'justification': justification.strip(), 'actor_id': actor_id.strip()}}[failed is not None]()
