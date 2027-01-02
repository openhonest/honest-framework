from honest_prefs.domain import _fault, _no_match_appearance, _no_match_setting_kind, validate_user_prefs, _validate_integer_setting, _validate_kind_value, validate_org_setting, apply_setting_change


def test__fault():
    assert _fault('c', 'm') == {'is_err': True, 'code': 'c', 'message': 'm'}


def test__no_match_appearance():
    res = _no_match_appearance('neon')
    assert res['is_err'] is True and res['code'] == 'appearance_invalid'


def test__no_match_setting_kind():
    res = _no_match_setting_kind('float')
    assert res['is_err'] is True and res['code'] == 'setting_kind_invalid'


def test_validate_user_prefs():
    ok = validate_user_prefs({'user_id': 'u1', 'appearance': 'dark', 'density': 'compact'})
    assert ok == {'status': 'valid', 'user_id': 'u1', 'appearance': 'dark', 'density': 'compact'}
    assert validate_user_prefs(None)['code'] == 'prefs_invalid'
    assert validate_user_prefs({'is_err': True, 'code': 'up', 'message': 'm'})['code'] == 'up'
    assert validate_user_prefs({'user_id': '', 'appearance': 'dark', 'density': 'compact'})['code'] == 'user_id_missing'
    assert validate_user_prefs({'user_id': 'u1', 'appearance': 'neon', 'density': 'compact'})['code'] == 'appearance_invalid'
    assert validate_user_prefs({'user_id': 'u1', 'appearance': 'dark', 'density': 'wide'})['code'] == 'density_invalid'


def test__validate_integer_setting():
    assert _validate_integer_setting('k', {'value': 5, 'min_val': 1, 'max_val': 10})['value'] == 5
    assert _validate_integer_setting('k', {'value': 2.5, 'min_val': 1, 'max_val': 10})['code'] == 'setting_value_invalid'
    assert _validate_integer_setting('k', {'value': None, 'min_val': 1, 'max_val': 10})['code'] == 'setting_value_invalid'
    assert _validate_integer_setting('k', {'value': 11, 'min_val': 1, 'max_val': 10})['code'] == 'setting_out_of_range'


def test__validate_kind_value():
    assert _validate_kind_value('k', 'boolean', {'value': True})['value'] is True
    assert _validate_kind_value('k', 'boolean', {'value': 1})['code'] == 'setting_value_invalid'
    assert _validate_kind_value('k', 'enum', {'value': 'a', 'allowed_values': ['a']})['value'] == 'a'


def test_validate_org_setting():
    assert validate_org_setting({'key': 'k', 'kind': 'boolean', 'value': True}) == {'status': 'valid', 'key': 'k', 'kind': 'boolean', 'value': True}
    assert validate_org_setting({'key': 'k', 'kind': 'boolean', 'value': 1})['code'] == 'setting_value_invalid'
    assert validate_org_setting({'key': 'k', 'kind': 'integer', 'value': 5, 'min_val': 1, 'max_val': 10})['value'] == 5
    assert validate_org_setting({'key': 'k', 'kind': 'integer', 'value': 2.5, 'min_val': 1, 'max_val': 10})['code'] == 'setting_value_invalid'
    assert validate_org_setting({'key': 'k', 'kind': 'integer', 'value': True, 'min_val': 1, 'max_val': 10})['code'] == 'setting_value_invalid'
    assert validate_org_setting({'key': 'k', 'kind': 'integer', 'value': None, 'min_val': 1, 'max_val': 10})['code'] == 'setting_value_invalid'
    assert validate_org_setting({'key': 'k', 'kind': 'integer', 'value': 11, 'min_val': 1, 'max_val': 10})['code'] == 'setting_out_of_range'
    assert validate_org_setting({'key': 'k', 'kind': 'integer', 'value': 5})['code'] == 'setting_bounds_invalid'
    assert validate_org_setting({'key': 'k', 'kind': 'enum', 'value': 'a', 'allowed_values': ['a', 'b']})['value'] == 'a'
    assert validate_org_setting({'key': 'k', 'kind': 'enum', 'value': 'c', 'allowed_values': ['a', 'b']})['code'] == 'setting_value_invalid'
    assert validate_org_setting(None)['code'] == 'setting_invalid'
    assert validate_org_setting({'key': '', 'kind': 'boolean', 'value': True})['code'] == 'setting_key_missing'
    assert validate_org_setting({'key': 'k', 'kind': 'bad', 'value': True})['code'] == 'setting_kind_invalid'


def test_apply_setting_change():
    ok = apply_setting_change({'a': 1}, {'key': 'b', 'kind': 'boolean', 'value': False, 'actor_id': 'u1'})
    assert ok == {'settings': {'a': 1, 'b': False}, 'receipt': {'actor_id': 'u1', 'key': 'b', 'value': False, 'kind': 'boolean'}}
    assert apply_setting_change(None, {})['code'] == 'settings_invalid'
    assert apply_setting_change({}, None)['code'] == 'change_invalid'
    assert apply_setting_change({}, {'is_err': True, 'code': 'up', 'message': 'm'})['code'] == 'up'
    assert apply_setting_change({}, {'key': 'k', 'kind': 'integer', 'value': None})['code'] == 'actor_missing'
    assert apply_setting_change({}, {'key': 'k', 'kind': 'boolean', 'value': 1, 'actor_id': 'u1'})['code'] == 'setting_value_invalid'

