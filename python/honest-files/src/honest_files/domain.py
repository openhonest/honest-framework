import hashlib
import hmac
from collections.abc import Mapping, Sequence
from honest_type import is_fault

scan_verdicts = frozenset(('clean', 'infected', 'scan_error'))

_is_mapping = lambda value: isinstance(value, Mapping)
_is_str = lambda value: isinstance(value, str)
_is_nonempty_str = lambda value: isinstance(value, str) and len(value.strip()) > 0
_is_int = lambda value: isinstance(value, int) and not isinstance(value, bool)
_is_list_like = lambda value: isinstance(value, Sequence) and not isinstance(value, (str, bytes, bytearray))

def _fault(code: str, message: str) -> dict:
    return {"is_err": True, "code": code, "message": message}

def _no_match_scan_verdict(verdict: any) -> dict:
    return _fault("scan_verdict_invalid", f"evaluate_scan_transition: expected verdict in {sorted(scan_verdicts)!r}, received {verdict!r}")

def _no_match_mime_type(mime_type: any) -> dict:
    return _fault("mime_type_unsupported", f"validate_upload_intake: mime_type {mime_type!r} not in allowed_mimes")

def _is_safe_filename(filename: any) -> bool:
    return (
        _is_nonempty_str(filename)
        and len(filename.strip()) <= 255
        and ".." not in filename
        and "/" not in filename
        and "\\" not in filename
        and all(map(lambda ch: ord(ch) >= 32, filename))
    )

def sniff_magic_bytes(header_hex: any) -> dict:
    checks = (
        (not _is_str(header_hex), lambda: _fault("header_invalid", f"sniff_magic_bytes: expected str header_hex, received {header_hex!r}")),
    )
    failed = next(filter(lambda p: p[0], checks), None)
    hx = str(header_hex or "").lower().strip()
    TABLE = (
        ("255044462d", "application/pdf"),
        ("89504e470d0a1a0a", "image/png"),
        ("ffd8ff", "image/jpeg"),
        ("504b0304", "application/zip"),
    )
    found = next(filter(lambda p: hx.startswith(p[0]), TABLE), None)
    return {
        True: lambda: failed[1](),
        False: lambda: {
            True: lambda: _fault("file_type_invalid", f"sniff_magic_bytes: unrecognized magic bytes {hx!r}"),
            False: lambda: {"mime_type": found[1], "detected": True},
        }[found is None](),
    }[failed is not None]()

def validate_upload_intake(request: any) -> dict:
    checked = _is_mapping(request)
    failed = next(filter(lambda p: p[0], ((not checked, lambda: _fault("request_invalid", "validate_upload_intake: expected mapping request")), (checked and is_fault(request), lambda: request))), None)
    d = {True: lambda: request, False: lambda: {}}[checked]()
    filename = d.get("filename")
    size_bytes = d.get("size_bytes")
    max_bytes = d.get("max_bytes")
    header_hex = d.get("header_hex")
    allowed_mimes = d.get("allowed_mimes")
    checks = (
        (not checked, lambda: _fault("request_invalid", "validate_upload_intake: expected mapping request")),
        (checked and is_fault(request), lambda: request),
        (not _is_safe_filename(filename), lambda: _fault("filename_invalid", f"validate_upload_intake: invalid filename {filename!r}")),
        (not _is_int(size_bytes) or size_bytes <= 0, lambda: _fault("file_empty", f"validate_upload_intake: expected positive int size_bytes, received {size_bytes!r}")),
        (not _is_int(max_bytes) or max_bytes <= 0, lambda: _fault("max_bytes_missing", f"validate_upload_intake: expected positive int max_bytes, received {max_bytes!r}")),
        ((not _is_int(size_bytes) or not _is_int(max_bytes)) or size_bytes > max_bytes, lambda: _fault("file_too_large", f"validate_upload_intake: size_bytes={size_bytes} exceeds max_bytes={max_bytes}")),
        (not _is_list_like(allowed_mimes) or not all(map(_is_str, allowed_mimes)), lambda: _fault("allowed_mimes_invalid", "validate_upload_intake: expected list of str allowed_mimes")),
    )
    failed = next(filter(lambda p: p[0], checks), None)
    sniffed = {True: lambda: failed[1](), False: lambda: sniff_magic_bytes(header_hex)}[failed is not None]()
    return {
        True: lambda: sniffed,
        False: lambda: {
            True: lambda: _no_match_mime_type(sniffed["mime_type"]),
            False: lambda: {"status": "quarantined", "filename": filename.strip(), "size_bytes": size_bytes, "mime_type": sniffed["mime_type"]},
        }[sniffed["mime_type"] not in allowed_mimes](),
    }[is_fault(sniffed)]()

def evaluate_scan_transition(record: any, verdict: any) -> dict:
    checked = _is_mapping(record)
    failed = next(
        filter(
            lambda p: p[0],
            (
                (not checked, lambda: _fault("record_invalid", "evaluate_scan_transition: expected mapping record")),
                (checked and is_fault(record), lambda: record),
                ((checked and not is_fault(record)) and (record.get("status") != "quarantined"), lambda: _fault("invalid_scan_state", f"evaluate_scan_transition: expected quarantined record, received status={record.get('status')!r}")),
                (not _is_str(verdict), lambda: _no_match_scan_verdict(verdict)),
            ),
        ),
        None,
    )
    return {
        True: lambda: failed[1](),
        False: lambda: {
            True: lambda: _no_match_scan_verdict(verdict),
            False: lambda: {
                "clean": lambda: {**record, "status": "active", "scan_verdict": "clean"},
                "infected": lambda: _fault("file_malware_detected", "evaluate_scan_transition: file is infected"),
                "scan_error": lambda: _fault("scan_failed", "evaluate_scan_transition: scan failed"),
            }[verdict](),
        }[verdict not in scan_verdicts](),
    }[failed is not None]()

def _sign_access_token(record: dict, request: dict) -> dict:
    expires_at = request["now_epoch"] + request["ttl_seconds"]
    fname = str(record.get("filename") or "")
    sig = hmac.new(request["signing_key"].encode("utf-8"), (fname + "\x00" + str(expires_at)).encode("utf-8"), hashlib.sha256).hexdigest()
    return {"allowed": True, "filename": fname, "mime_type": str(record.get("mime_type") or ""), "ttl_seconds": request["ttl_seconds"], "expires_at": expires_at, "signed_token": f"v1.{expires_at}.{sig}"}

def issue_signed_access(record: any, request: any) -> dict:
    rec = {True: lambda: record, False: lambda: {}}[_is_mapping(record)]()
    req = {True: lambda: request, False: lambda: {}}[_is_mapping(request)]()
    checks = (
        (_is_mapping(record) and is_fault(record), lambda: rec),
        (not _is_mapping(record) or rec.get("status") != "active", lambda: _fault("file_not_active", f"issue_signed_access: expected active record, received {rec.get('status')!r}")),
        (_is_mapping(request) and is_fault(request), lambda: req),
        (not _is_mapping(request), lambda: _fault("request_invalid", "issue_signed_access: expected mapping request")),
        (req.get("has_reach") is not True, lambda: _fault("access_denied", "issue_signed_access: access denied (has_reach must be True)")),
        (not _is_nonempty_str(req.get("signing_key")), lambda: _fault("signing_key_missing", "issue_signed_access: non-empty str signing_key required")),
        (not _is_int(req.get("now_epoch")) or req.get("now_epoch") < 0, lambda: _fault("clock_missing", "issue_signed_access: non-negative int now_epoch required")),
        (not _is_int(req.get("max_ttl_seconds")) or req.get("max_ttl_seconds") <= 0, lambda: _fault("max_ttl_missing", "issue_signed_access: positive int max_ttl_seconds required")),
        (not _is_int(req.get("ttl_seconds")) or req.get("ttl_seconds") <= 0 or req.get("ttl_seconds") > req.get("max_ttl_seconds"), lambda: _fault("ttl_invalid", "issue_signed_access: ttl_seconds out of range")),
    )
    failed = next(filter(lambda p: p[0], checks), None)
    return {True: lambda: failed[1](), False: lambda: _sign_access_token(rec, req)}[failed is not None]()

def process_file_lifecycle(request: any) -> dict:
    checked = _is_mapping(request)
    failed = next(filter(lambda p: p[0], ((not checked, lambda: _fault("request_invalid", "process_file_lifecycle: expected mapping request")),)), None)
    intake = {True: lambda: failed[1](), False: lambda: validate_upload_intake(request)}[failed is not None]()
    scanned = {True: lambda: intake, False: lambda: evaluate_scan_transition(intake, request.get("verdict"))}[is_fault(intake)]()
    return {True: lambda: scanned, False: lambda: issue_signed_access(scanned, request)}[is_fault(scanned)]()
