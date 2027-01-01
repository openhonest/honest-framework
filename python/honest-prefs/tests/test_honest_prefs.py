from honest_prefs.domain import _no_match_appearance, _no_match_setting_kind, validate_user_prefs, validate_org_setting, apply_setting_change


def test_no_match_appearance_invalid():
    bad = 'rainbow'
    res = _no_match_appearance(bad)
    assert res['code'] == 'appearance_invalid'
    assert 'validate_user_prefs' in res['message']
    assert bad in res['message']

def test_no_match_appearance_empty():
    res = _no_match_appearance('')
    assert res['code'] == 'appearance_invalid'
    assert 'validate_user_prefs' in res['message']
    assert '' in res['message']

def test_no_match_setting_kind_unknown():
    res = _no_match_setting_kind('slider')
    assert res['code'] == 'setting_kind_invalid'
    assert 'validate_org_setting' in res['message']
    assert 'slider' in res['message']

def test_no_match_setting_kind_empty():
    res = _no_match_setting_kind('')
    assert res['code'] == 'setting_kind_invalid'
    assert 'validate_org_setting' in res['message']
    assert '' in res['message']

def test_validate_user_prefs_happy():
    ok = validate_user_prefs({"user_id": "u-1", "appearance": 'system', "density": 'compact'})
    assert ok["status"] == 'valid'
    assert validate_user_prefs({"user_id": "", "appearance": 'system', "density": 'compact'})["code"] == 'user_id_missing'

def test_validate_user_prefs_fault():
    bad = validate_user_prefs({"user_id": "u-1", "appearance": "mystery", "density": 'compact'})
    assert bad["code"] == 'appearance_invalid'
    assert "validate_user_prefs" in bad["message"]
    assert "mystery" in bad["message"]
    assert validate_user_prefs({"user_id": "u-1", "appearance": 'system', "density": "invalid"})["code"] == 'density_invalid'

def test_validate_org_setting_happy():
    ok = validate_org_setting({'key': 'theme', 'kind': 'enum', 'value': 'system', 'allowed_values': ['system', 'light', 'dark']})
    assert ok['status'] == 'valid'
    assert validate_org_setting({'key': '', 'kind': 'boolean', 'value': True})['code'] == 'setting_key_missing'
    bad = validate_org_setting({'key': "x", 'kind': "mystery", 'value': 9})
    assert bad['code'] == 'setting_kind_invalid'
    assert 'validate_org_setting' in bad['message']
    assert "mystery" in bad['message']

def test_validate_org_setting_fault():
    assert validate_org_setting({'key': "lock", 'kind': 'boolean', 'value': "yes"})['code'] == 'setting_value_invalid'
    range_ok = validate_org_setting({'key': "quota", 'kind': 'integer', 'value': 7, 'min_val': 1, 'max_val': 10})
    assert range_ok['status'] == 'valid'
    assert validate_org_setting({'key': "quota", 'kind': 'integer', 'value': 0, 'min_val': 1, 'max_val': 10})['code'] == 'setting_out_of_range'
    enum_ok = validate_org_setting({'key': "theme", 'kind': 'enum', 'value': 'system', 'allowed_values': ['system', 'light', 'dark']})
    assert enum_ok['status'] == 'valid'
    bad_enum = validate_org_setting({'key': "theme", 'kind': 'enum', 'value': "invalid_opt", 'allowed_values': ['system', 'light', 'dark']})
    assert bad_enum['code'] == 'setting_value_invalid'

def test_apply_setting_change_happy():
    current = {'theme': 'system', 'density': 'compact'}
    change = {'actor_id': 'u-1', 'key': 'theme', 'kind': 'enum', 'value': 'dark', 'allowed_values': ['system', 'light', 'dark']}
    res = apply_setting_change(current, change)
    assert res['settings'] == {'theme': 'dark', 'density': 'compact'}
    assert res['receipt']['actor_id'] == 'u-1'
    assert res['receipt']['key'] == 'theme'
    assert res['receipt']['value'] == 'dark'
    assert res['receipt']['kind'] == 'enum'

def test_apply_setting_change_fault():
    current = {'theme': 'system', 'density': 'compact'}
    bad = {'actor_id': '', 'key': 'theme', 'kind': 'enum', 'value': 'mystery', 'allowed_values': ['system', 'light', 'dark']}
    res = apply_setting_change(current, bad)
    assert res['code'] == 'actor_missing'
    assert 'actor_id' in res['message']
