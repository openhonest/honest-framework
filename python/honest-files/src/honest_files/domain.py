from honest_type import is_fault


def _no_match_scan_verdict(verdict: str) -> dict:
    return {
        'code': 'scan_verdict_invalid',
        'message': f"evaluate_scan_transition: expected clean, infected, or scan_error; received {verdict!r}",
    }

def _no_match_mime_type(mime_type: str) -> dict:
    return {
        'code': 'mime_type_unsupported',
        'message': f"validate_upload_intake: expected allowed_mimes, received {mime_type!r}",
    }

def sniff_magic_bytes(header_hex: str) -> dict:
    header_hex = str(header_hex or '').lower().strip()
    TABLE = {
        '255044462d': 'application/pdf',
        '89504e470d0a1a0a': 'image/png',
        'ffd8ff': 'image/jpeg',
        '504b0304': 'application/zip',
    }
    found = next(filter(lambda p: header_hex.startswith(p[0]), TABLE.items()), None)
    return {
        True: lambda: {'mime_type': found[1], 'detected': True},
        False: lambda: {
            'code': 'file_type_invalid',
            'message': f"sniff_magic_bytes: received header_hex={header_hex!r}",
        },
    }[found is not None]()

def validate_upload_intake(request: dict) -> dict:
    filename = str(request.get('filename') or '').strip()
    size_bytes = int(request.get('size_bytes') or 0)
    max_bytes = int(request.get('max_bytes') or 0)
    header_hex = str(request.get('header_hex') or '')
    allowed_mimes = list(request.get('allowed_mimes') or [])
    
    checks = (
        (not filename, lambda: {'code': 'filename_missing', 'message': 'validate_upload_intake: filename must be non-empty'}),
        (size_bytes <= 0, lambda: {'code': 'file_empty', 'message': 'validate_upload_intake: size_bytes must be positive'}),
        (size_bytes > max_bytes, lambda: {'code': 'file_too_large', 'message': f"validate_upload_intake: size_bytes={size_bytes} exceeds max_bytes={max_bytes}"}),
    )
    failed = next(filter(lambda p: p[0], checks), None)
    
    sniffed = sniff_magic_bytes(header_hex)
    mime_type = sniffed.get('mime_type')
    
    mime_checks = (
        (is_fault(sniffed), lambda: sniffed),
        (mime_type not in allowed_mimes, lambda: _no_match_mime_type(mime_type)),
    )
    mime_failed = next(filter(lambda p: p[0], mime_checks), None)
    
    return {
        True: lambda: failed[1](),
        False: lambda: {
            True: lambda: mime_failed[1](),
            False: lambda: {
                'status': 'quarantined',
                'filename': filename,
                'size_bytes': size_bytes,
                'mime_type': mime_type,
            },
        }[mime_failed is not None](),
    }[failed is not None]()

def evaluate_scan_transition(record: dict, verdict: str) -> dict:
    verdict = str(verdict or '')
    HANDLERS = {
        'clean': lambda: {**record, 'status': 'active', 'scan_verdict': 'clean'},
        'infected': lambda: {'code': 'file_malware_detected', 'message': 'evaluate_scan_transition: file is infected'},
        'scan_error': lambda: {'code': 'scan_failed', 'message': 'evaluate_scan_transition: scan failed'},
    }
    return {True: lambda: HANDLERS[verdict](), False: lambda: _no_match_scan_verdict(verdict)}[verdict in HANDLERS]()

def issue_signed_access(record: dict, request: dict) -> dict:
    status = str(record.get('status') or '')
    has_reach = bool(request.get('has_reach'))
    ttl_seconds = int(request.get('ttl_seconds') or 0)
    max_ttl_seconds = int(request.get('max_ttl_seconds') or 0)
    
    checks = (
        (status != 'active', lambda: {'code': 'file_not_active', 'message': 'issue_signed_access: file must be active'}),
        (not has_reach, lambda: {'code': 'access_denied', 'message': 'issue_signed_access: access denied'}),
        (ttl_seconds <= 0, lambda: {'code': 'ttl_invalid', 'message': 'issue_signed_access: ttl_seconds must be positive'}),
        (ttl_seconds > max_ttl_seconds, lambda: {'code': 'ttl_invalid', 'message': f"issue_signed_access: ttl_seconds={ttl_seconds} exceeds max_ttl_seconds={max_ttl_seconds}"}),
    )
    failed = next(filter(lambda p: p[0], checks), None)
    
    return {
        True: lambda: failed[1](),
        False: lambda: {
            'allowed': True,
            'filename': str(record.get('filename') or ''),
            'mime_type': str(record.get('mime_type') or ''),
            'ttl_seconds': ttl_seconds,
            'signed_token': f"signed:{str(record.get('filename') or '')}:{ttl_seconds}",
        },
    }[failed is not None]()

def process_file_lifecycle(request: dict) -> dict:
    intake = validate_upload_intake(request)
    scanned = {True: lambda: intake, False: lambda: evaluate_scan_transition(intake, request.get('verdict') or '')}[is_fault(intake)]()
    return {True: lambda: scanned, False: lambda: issue_signed_access(scanned, request)}[is_fault(scanned)]()
