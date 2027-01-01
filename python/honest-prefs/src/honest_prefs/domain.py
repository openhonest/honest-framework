from honest_type import is_fault


def _no_match_appearance(appearance: str) -> dict:
    return {
        'code': 'appearance_invalid',
        'message': f"validate_user_prefs: expected appearance in ('system', 'light', 'dark'), received {appearance!r}",
    }

def _no_match_setting_kind(kind: str) -> dict:
    return {
        'code': 'setting_kind_invalid',
        'message': f"validate_org_setting: expected kind in ('boolean', 'integer', 'enum'), received {kind!r}",
    }

def validate_user_prefs(prefs: dict) -> dict:
    user_id = str(prefs.get('user_id') or '').strip()
    appearance = str(prefs.get('appearance') or '')
    density = str(prefs.get('density') or '')
    checks = (
        (not user_id, lambda: {'code': 'user_id_missing', 'message': 'validate_user_prefs: expected non-empty user_id'}),
        (appearance not in ('system', 'light', 'dark'), lambda: _no_match_appearance(appearance)),
        (density not in ('compact', 'comfortable'), lambda: {'code': 'density_invalid', 'message': f"validate_user_prefs: expected density in ('compact', 'comfortable'), received {density!r}"}),
    )
    failed = next(filter(lambda p: p[0], checks), None)
    return {
        True: lambda: failed[1](),
        False: lambda: {'status': 'valid', 'user_id': user_id, 'appearance': appearance, 'density': density},
    }[failed is not None]()

def validate_org_setting(setting: dict) -> dict:
    key = str(setting.get('key') or '').strip()
    kind = str(setting.get('kind') or '')
    value = setting.get('value')
    checks = (
        (not key, lambda: {'code': 'setting_key_missing', 'message': 'validate_org_setting: expected non-empty key'}),
        (kind not in ('boolean', 'integer', 'enum'), lambda: _no_match_setting_kind(kind)),
        (kind == 'boolean' and value not in (True, False), lambda: {'code': 'setting_value_invalid', 'message': f"validate_org_setting: expected boolean value, received {value!r}"}),
        (kind == 'integer' and (int(setting.get('min_val') or 0) > value or value > int(setting.get('max_val') or 0)), lambda: {'code': 'setting_out_of_range', 'message': f"validate_org_setting: expected value in [{setting.get('min_val') or 0}..{setting.get('max_val') or 0}], received {value!r}"}),
        (kind == 'enum' and value not in list(setting.get('allowed_values') or []), lambda: {'code': 'setting_value_invalid', 'message': f"validate_org_setting: expected value in {list(setting.get('allowed_values') or [])}, received {value!r}"}),
    )
    failed = next(filter(lambda p: p[0], checks), None)
    return {
        True: lambda: failed[1](),
        False: lambda: {'status': 'valid', 'key': key, 'kind': kind, 'value': value},
    }[failed is not None]()

def apply_setting_change(current_settings: dict, change: dict) -> dict:
    actor_id = str(change.get('actor_id') or '').strip()
    checks = (
        (not actor_id, lambda: {'code': 'actor_missing', 'message': "apply_setting_change: expected non-empty actor_id"}),
    )
    failed = next(filter(lambda p: p[0], checks), None)
    validated = validate_org_setting(change)
    return {
        True: lambda: failed[1](),
        False: lambda: {
            True: lambda: validated,
            False: lambda: {
                'settings': {**current_settings, validated['key']: validated['value']},
                'receipt': {'actor_id': actor_id, 'key': validated['key'], 'value': validated['value'], 'kind': validated['kind']},
            },
        }[is_fault(validated)](),
    }[failed is not None]()
