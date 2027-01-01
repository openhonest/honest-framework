from honest_files.domain import _no_match_scan_verdict, _no_match_mime_type, sniff_magic_bytes, validate_upload_intake, evaluate_scan_transition, issue_signed_access, process_file_lifecycle


def test_no_match_scan_verdict_unknown():
    res = _no_match_scan_verdict('mystery')
    assert res['code'] == 'scan_verdict_invalid'
    assert 'evaluate_scan_transition' in res['message']
    assert 'mystery' in res['message']

def test_no_match_scan_verdict_blank():
    res = _no_match_scan_verdict('')
    assert res['code'] == 'scan_verdict_invalid'
    assert 'evaluate_scan_transition' in res['message']
    assert '' in res['message']

def test_no_match_mime_type_unknown():
    bad = 'text/plain'
    res = _no_match_mime_type(bad)
    assert res['code'] == 'mime_type_unsupported'
    assert 'validate_upload_intake' in res['message']
    assert bad in res['message']

def test_no_match_mime_type_empty():
    res = _no_match_mime_type('')
    assert res['code'] == 'mime_type_unsupported'
    assert 'validate_upload_intake' in res['message']
    assert '' in res['message']

def test_sniff_magic_bytes_happy():
    assert sniff_magic_bytes('255044462d')['mime_type'] == 'application/pdf'
    assert sniff_magic_bytes('89504e470d0a1a0a')['mime_type'] == 'image/png'
    assert sniff_magic_bytes('ffd8ff')['mime_type'] == 'image/jpeg'
    assert sniff_magic_bytes('504b0304')['mime_type'] == 'application/zip'

def test_sniff_magic_bytes_fault():
    bad = sniff_magic_bytes('deadbeef')
    assert bad['code'] == 'file_type_invalid'
    assert 'sniff_magic_bytes' in bad['message']
    assert 'deadbeef' in bad['message']

def test_validate_upload_intake_happy():
    req = {
        'filename': 'sample.pdf',
        'size_bytes': 123,
        'max_bytes': 1024,
        'header_hex': '255044462d',
        'allowed_mimes': ['application/pdf'],
    }
    res = validate_upload_intake(req)
    assert res['status'] == 'quarantined'
    assert res['filename'] == 'sample.pdf'
    assert res['size_bytes'] == 123
    assert res['mime_type'] == 'application/pdf'

def test_validate_upload_intake_fault():
    req = {
        'filename': '',
        'size_bytes': -1,
        'max_bytes': 1024,
        'header_hex': 'badhex',
        'allowed_mimes': ['application/pdf'],
    }
    assert validate_upload_intake(req)['code'] == 'filename_missing'
    bad = validate_upload_intake({'filename': 'x', 'size_bytes': 2048, 'max_bytes': 1024, 'header_hex': '255044462d', 'allowed_mimes': ['application/pdf'],})
    assert bad['code'] == 'file_too_large'
    unknown = validate_upload_intake({'filename': 'x', 'size_bytes': 1, 'max_bytes': 1024, 'header_hex': 'deadbeef', 'allowed_mimes': ['application/pdf'],})
    assert unknown['code'] == 'file_type_invalid'
    mime = validate_upload_intake({'filename': 'x', 'size_bytes': 1, 'max_bytes': 1024, 'header_hex': '255044462d', 'allowed_mimes': ['image/png'],})
    assert mime['code'] == 'mime_type_unsupported'

def test_evaluate_scan_transition_happy():
    before = {'status': 'quarantined', 'filename': 'delta-7.pdf', 'size_bytes': 123, 'mime_type': 'application/pdf'}
    assert evaluate_scan_transition(before, 'clean')['status'] == 'active'
    bad = evaluate_scan_transition(before, 'mystery')
    assert bad['code'] == 'scan_verdict_invalid'
    assert 'evaluate_scan_transition' in bad['message']
    assert 'mystery' in bad['message']

def test_evaluate_scan_transition_fault():
    before = {'status': 'quarantined', 'filename': 'delta-7.pdf', 'size_bytes': 123, 'mime_type': 'application/pdf'}
    assert evaluate_scan_transition(before, 'infected')['code'] == 'file_malware_detected'
    assert evaluate_scan_transition(before, 'scan_error')['code'] == 'scan_failed'

def test_issue_signed_access_happy():
    record = {'status': 'active', 'filename': 'delta.pdf', 'mime_type': 'application/pdf'}
    request = {'has_reach': True, 'ttl_seconds': 3600, 'max_ttl_seconds': 86400}
    ok = issue_signed_access(record, request)
    assert ok['allowed'] is True
    assert ok['filename'] == 'delta.pdf'
    assert ok['mime_type'] == 'application/pdf'
    assert ok['ttl_seconds'] == 3600
    assert ok['signed_token'].startswith('signed:delta.pdf:')

def test_issue_signed_access_fault():
    record = {'status': 'quarantined', 'filename': 'echo.pdf', 'mime_type': 'application/pdf'}
    request = {'has_reach': True, 'ttl_seconds': -1}
    bad_status = issue_signed_access(record, request)
    assert bad_status['code'] == 'file_not_active'
    assert 'message' in bad_status and bool(bad_status['message'])

def test_process_file_lifecycle_happy():
    request = {
        'filename': 'test.pdf',
        'size_bytes': 1024,
        'max_bytes': 10240,
        'header_hex': '255044462d',
        'allowed_mimes': ['application/pdf'],
        'verdict': 'clean',
        'has_reach': True,
        'ttl_seconds': 3600,
        'max_ttl_seconds': 3600
    }
    res = process_file_lifecycle(request)
    assert res == {
        'allowed': True,
        'filename': 'test.pdf',
        'mime_type': 'application/pdf',
        'ttl_seconds': 3600,
        'signed_token': 'signed:test.pdf:3600'
    }

def test_process_file_lifecycle_fault():
    request = {
        'filename': '',
        'size_bytes': 1024,
        'max_bytes': 10240,
        'header_hex': '255044462d',
        'allowed_mimes': ['application/pdf'],
        'verdict': 'clean',
        'has_reach': True,
        'ttl_seconds': 3600,
        'max_ttl_seconds': 3600
    }
    res = process_file_lifecycle(request)
    assert res['code'] == 'filename_missing'
    assert 'message' in res and bool(res['message'])

    request['filename'] = 'test.pdf'
    request['size_bytes'] = 0
    res = process_file_lifecycle(request)
    assert res['code'] == 'file_empty'
    assert 'message' in res and bool(res['message'])

    request['size_bytes'] = 102400
    res = process_file_lifecycle(request)
    assert res['code'] == 'file_too_large'
    assert 'message' in res and bool(res['message'])

    request['size_bytes'] = 1024
    request['header_hex'] = 'invalid'
    res = process_file_lifecycle(request)
    assert res['code'] == 'file_type_invalid'
    assert 'message' in res and bool(res['message'])

    request['header_hex'] = '255044462d'
    request['allowed_mimes'] = ['image/png']
    res = process_file_lifecycle(request)
    assert res['code'] == 'mime_type_unsupported'
    assert 'message' in res and bool(res['message'])

    request['allowed_mimes'] = ['application/pdf']
    request['verdict'] = 'infected'
    res = process_file_lifecycle(request)
    assert res['code'] == 'file_malware_detected'
    assert 'message' in res and bool(res['message'])

    request['verdict'] = 'scan_error'
    res = process_file_lifecycle(request)
    assert res['code'] == 'scan_failed'
    assert 'message' in res and bool(res['message'])

    request['verdict'] = 'unknown'
    res = process_file_lifecycle(request)
    assert res['code'] == 'scan_verdict_invalid'
    assert 'message' in res and bool(res['message'])

    request['verdict'] = 'clean'
    request['has_reach'] = False
    res = process_file_lifecycle(request)
    assert res['code'] == 'access_denied'
    assert 'message' in res and bool(res['message'])

    request['has_reach'] = True
    request['ttl_seconds'] = 0
    res = process_file_lifecycle(request)
    assert res['code'] == 'ttl_invalid'
    assert 'message' in res and bool(res['message'])

    request['ttl_seconds'] = 3601
    res = process_file_lifecycle(request)
    assert res['code'] == 'ttl_invalid'
    assert 'message' in res and bool(res['message'])

def test_issue_signed_access_mut_r1_boundaries_and_faults():
    record = {'status': 'active', 'filename': 'delta.png', 'mime_type': 'image/png'}
    assert issue_signed_access(record, {'has_reach': True, 'ttl_seconds': 0, 'max_ttl_seconds': 3600})['code'] == 'ttl_invalid'
    assert issue_signed_access(record, {'has_reach': True, 'ttl_seconds': 3601, 'max_ttl_seconds': 3600})['code'] == 'ttl_invalid'
    bad = issue_signed_access({'status': '', 'filename': '', 'mime_type': ''}, {'has_reach': False, 'ttl_seconds': -1, 'max_ttl_seconds': -1})
    assert bad['code'] == 'file_not_active'
    assert 'issue_signed_access' in bad['message']
