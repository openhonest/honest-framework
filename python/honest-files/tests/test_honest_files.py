from honest_files.domain import _fault, _no_match_scan_verdict, _no_match_mime_type, _is_safe_filename, sniff_magic_bytes, validate_upload_intake, evaluate_scan_transition, _sign_access_token, issue_signed_access, process_file_lifecycle


def test__fault():
    res = _fault('err_x', 'msg')
    assert res == {'is_err': True, 'code': 'err_x', 'message': 'msg'}


def test__no_match_scan_verdict():
    res = _no_match_scan_verdict('weird')
    assert res['is_err'] is True and res['code'] == 'scan_verdict_invalid' and 'weird' in res['message']


def test__no_match_mime_type():
    res = _no_match_mime_type('image/png')
    assert res['is_err'] is True and res['code'] == 'mime_type_unsupported' and 'image/png' in res['message']


def test__is_safe_filename():
    assert _is_safe_filename('report.pdf') is True
    assert _is_safe_filename('../../etc/passwd.pdf') is False
    assert _is_safe_filename('a/b.pdf') is False
    assert _is_safe_filename('a\\b.pdf') is False
    assert _is_safe_filename('bad\x00.pdf') is False
    assert _is_safe_filename('') is False
    assert _is_safe_filename(None) is False


def test_sniff_magic_bytes():
    assert sniff_magic_bytes('255044462d312e34') == {'mime_type': 'application/pdf', 'detected': True}
    assert sniff_magic_bytes('89504e470d0a1a0a00') == {'mime_type': 'image/png', 'detected': True}
    assert sniff_magic_bytes('ffd8ffe0') == {'mime_type': 'image/jpeg', 'detected': True}
    assert sniff_magic_bytes('504b030414') == {'mime_type': 'application/zip', 'detected': True}
    bad = sniff_magic_bytes('deadbeef')
    assert bad['is_err'] is True and bad['code'] == 'file_type_invalid'
    bad2 = sniff_magic_bytes(None)
    assert bad2['is_err'] is True and bad2['code'] == 'header_invalid'


def test_validate_upload_intake():
    ok = validate_upload_intake({'filename': 'report.pdf', 'size_bytes': 100, 'max_bytes': 100, 'header_hex': '255044462d', 'allowed_mimes': ['application/pdf']})
    assert ok == {'status': 'quarantined', 'filename': 'report.pdf', 'size_bytes': 100, 'mime_type': 'application/pdf'}
    assert validate_upload_intake(None)['code'] == 'request_invalid'
    assert validate_upload_intake({'is_err': True, 'code': 'up', 'message': 'm'})['code'] == 'up'
    assert validate_upload_intake({'filename': '../../etc/passwd.pdf', 'size_bytes': 10, 'max_bytes': 100, 'header_hex': '255044462d', 'allowed_mimes': ['application/pdf']})['code'] == 'filename_invalid'
    assert validate_upload_intake({'filename': 'a.pdf', 'size_bytes': 0, 'max_bytes': 100, 'header_hex': '255044462d', 'allowed_mimes': ['application/pdf']})['code'] == 'file_empty'
    assert validate_upload_intake({'filename': 'a.pdf', 'size_bytes': '1k', 'max_bytes': 100, 'header_hex': '255044462d', 'allowed_mimes': ['application/pdf']})['code'] == 'file_empty'
    assert validate_upload_intake({'filename': 'a.pdf', 'size_bytes': 10, 'header_hex': '255044462d', 'allowed_mimes': ['application/pdf']})['code'] == 'max_bytes_missing'
    assert validate_upload_intake({'filename': 'a.pdf', 'size_bytes': 101, 'max_bytes': 100, 'header_hex': '255044462d', 'allowed_mimes': ['application/pdf']})['code'] == 'file_too_large'
    assert validate_upload_intake({'filename': 'a.pdf', 'size_bytes': 10, 'max_bytes': 100, 'header_hex': '255044462d', 'allowed_mimes': 'application/pdf'})['code'] == 'allowed_mimes_invalid'
    assert validate_upload_intake({'filename': 'a.pdf', 'size_bytes': 10, 'max_bytes': 100, 'header_hex': 'dead', 'allowed_mimes': ['application/pdf']})['code'] == 'file_type_invalid'
    assert validate_upload_intake({'filename': 'a.png', 'size_bytes': 10, 'max_bytes': 100, 'header_hex': '89504e470d0a1a0a', 'allowed_mimes': ['application/pdf']})['code'] == 'mime_type_unsupported'


def test_evaluate_scan_transition():
    q = {'status': 'quarantined', 'filename': 'a.pdf', 'mime_type': 'application/pdf'}
    assert evaluate_scan_transition(q, 'clean') == {'status': 'active', 'filename': 'a.pdf', 'mime_type': 'application/pdf', 'scan_verdict': 'clean'}
    assert evaluate_scan_transition(q, 'infected')['code'] == 'file_malware_detected'
    assert evaluate_scan_transition(q, 'scan_error')['code'] == 'scan_failed'
    assert evaluate_scan_transition(q, 'unknown')['code'] == 'scan_verdict_invalid'
    assert evaluate_scan_transition(q, None)['code'] == 'scan_verdict_invalid'
    assert evaluate_scan_transition({'status': 'active', 'filename': 'a.pdf'}, 'clean')['code'] == 'invalid_scan_state'
    assert evaluate_scan_transition({'is_err': True, 'code': 'up', 'message': 'm'}, 'clean') == {'is_err': True, 'code': 'up', 'message': 'm'}
    assert evaluate_scan_transition(None, 'clean')['code'] == 'record_invalid'


def test__sign_access_token():
    res = _sign_access_token({'filename': 'a:b.pdf', 'mime_type': 'application/pdf'}, {'ttl_seconds': 300, 'now_epoch': 1700000000, 'signing_key': 'secret-key'})
    assert res['allowed'] is True and res['expires_at'] == 1700000300 and res['signed_token'].startswith('v1.1700000300.') and 'a:b.pdf' not in res['signed_token']


def test_issue_signed_access():
    rec = {'status': 'active', 'filename': 'a:b.pdf', 'mime_type': 'application/pdf'}
    req = {'has_reach': True, 'ttl_seconds': 300, 'max_ttl_seconds': 3600, 'signing_key': 'secret-key', 'now_epoch': 1700000000}
    ok = issue_signed_access(rec, req)
    assert ok['allowed'] is True and ok['expires_at'] == 1700000300 and ok['signed_token'].startswith('v1.1700000300.') and 'a:b.pdf' not in ok['signed_token']
    assert issue_signed_access(rec, {**req, 'has_reach': 'false'})['code'] == 'access_denied'
    assert issue_signed_access(rec, {**req, 'has_reach': 1})['code'] == 'access_denied'
    assert issue_signed_access(rec, {**req, 'signing_key': ''})['code'] == 'signing_key_missing'
    assert issue_signed_access(rec, {**req, 'now_epoch': None})['code'] == 'clock_missing'
    assert issue_signed_access(rec, {**req, 'max_ttl_seconds': 0})['code'] == 'max_ttl_missing'
    assert issue_signed_access(rec, {**req, 'ttl_seconds': 3601})['code'] == 'ttl_invalid'
    assert issue_signed_access(rec, {**req, 'ttl_seconds': 0})['code'] == 'ttl_invalid'
    assert issue_signed_access({'status': 'quarantined'}, req)['code'] == 'file_not_active'
    assert issue_signed_access({'is_err': True, 'code': 'up', 'message': 'm'}, req)['code'] == 'up'
    assert issue_signed_access(None, req)['code'] == 'file_not_active'
    assert issue_signed_access(rec, None)['code'] == 'request_invalid'


def test_process_file_lifecycle():
    req = {'filename': 'report.pdf', 'size_bytes': 128, 'max_bytes': 1024, 'header_hex': '255044462d', 'allowed_mimes': ['application/pdf'], 'verdict': 'clean', 'has_reach': True, 'ttl_seconds': 60, 'max_ttl_seconds': 3600, 'signing_key': 'k', 'now_epoch': 100}
    ok = process_file_lifecycle(req)
    assert ok['allowed'] is True and ok['expires_at'] == 160
    assert process_file_lifecycle(None)['code'] == 'request_invalid'
    assert process_file_lifecycle({**req, 'filename': '../x.pdf'})['code'] == 'filename_invalid'
    assert process_file_lifecycle({**req, 'verdict': 'infected'})['code'] == 'file_malware_detected'
    assert process_file_lifecycle({**req, 'has_reach': 'false'})['code'] == 'access_denied'

