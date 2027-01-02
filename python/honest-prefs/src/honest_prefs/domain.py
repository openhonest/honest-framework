from collections.abc import Mapping, Sequence
from honest_type import is_fault

appearances = frozenset(('system', 'light', 'dark'))
densities = frozenset(('compact', 'comfortable'))
setting_kinds = frozenset(('boolean', 'integer', 'enum'))

_is_mapping = lambda value: isinstance(value, Mapping)
_is_str = lambda value: isinstance(value, str)
_is_nonempty_str = lambda value: isinstance(value, str) and len(value.strip()) > 0
_is_bool = lambda value: isinstance(value, bool)
_is_int = lambda value: isinstance(value, int) and not isinstance(value, bool)
_is_list_like = lambda value: isinstance(value, Sequence) and not isinstance(value, (str, bytes, bytearray))

def _fault(code: str, message: str) -> dict:
    return {"is_err": True, "code": code, "message": message}

def _no_match_appearance(appearance: any) -> dict:
    return _fault("appearance_invalid", f"validate_user_prefs: expected appearance in {sorted(appearances)!r}, received {appearance!r}")

def _no_match_setting_kind(kind: any) -> dict:
    return _fault("setting_kind_invalid", f"validate_org_setting: expected kind in {sorted(setting_kinds)!r}, received {kind!r}")

def validate_user_prefs(prefs: any) -> dict:
    checked = {True: lambda: prefs, False: lambda: _fault("prefs_invalid", "validate_user_prefs: expected mapping prefs")}[is_fault(prefs) or _is_mapping(prefs)]()
    d = {True: lambda: checked, False: lambda: {}}[_is_mapping(checked)]()
    user_id = d.get("user_id")
    appearance = d.get("appearance")
    density = d.get("density")
    checks = (
        (not _is_mapping(prefs), lambda: _fault("prefs_invalid", "validate_user_prefs: expected mapping prefs")),
        (is_fault(prefs), lambda: prefs),
        (not _is_nonempty_str(user_id), lambda: _fault("user_id_missing", "validate_user_prefs: expected non-empty str user_id")),
        (not _is_str(appearance) or appearance not in appearances, lambda: _no_match_appearance(appearance)),
        (not _is_str(density) or density not in densities, lambda: _fault("density_invalid", f"validate_user_prefs: expected density in {sorted(densities)!r}, received {density!r}")),
    )
    failed = next(filter(lambda p: p[0], checks), None)
    return {
        True: lambda: failed[1](),
        False: lambda: {"status": "valid", "user_id": user_id.strip(), "appearance": appearance, "density": density},
    }[failed is not None]()

def _validate_integer_setting(key: str, setting: dict) -> dict:
    val = setting.get("value")
    lo = setting.get("min_val")
    hi = setting.get("max_val")
    checks = (
        (not _is_int(val), lambda: _fault("setting_value_invalid", f"_validate_integer_setting: expected int value, received {val!r}")),
        ((not _is_int(lo) or not _is_int(hi)), lambda: _fault("setting_bounds_invalid", f"_validate_integer_setting: expected int min_val/max_val, received min_val={lo!r}, max_val={hi!r}")),
        ((_is_int(val) and _is_int(lo) and _is_int(hi) and (val < lo or val > hi)), lambda: _fault("setting_out_of_range", f"_validate_integer_setting: expected value in range [{lo!r}, {hi!r}], received {val!r}")),
    )
    failed = next(filter(lambda p: p[0], checks), None)
    return {True: lambda: failed[1](), False: lambda: {"status": "valid", "key": key, "kind": "integer", "value": val}}[failed is not None]()

def _validate_kind_value(key: str, kind: str, setting: dict) -> dict:
    val = setting.get("value")
    allowed = setting.get("allowed_values")
    HANDLERS = {
        "boolean": lambda: {True: lambda: {"status": "valid", "key": key, "kind": "boolean", "value": val}, False: lambda: _fault("setting_value_invalid", f"_validate_kind_value: expected boolean value, received {val!r}")}[_is_bool(val)](),
        "integer": lambda: _validate_integer_setting(key, setting),
        "enum": lambda: {True: lambda: {"status": "valid", "key": key, "kind": "enum", "value": val}, False: lambda: _fault("setting_value_invalid", f"_validate_kind_value: expected value in {sorted(allowed)!r}, received {val!r}")}[_is_list_like(allowed) and val in allowed](),
    }
    return HANDLERS[kind]()

def validate_org_setting(setting: any) -> dict:
    d = {True: lambda: setting, False: lambda: {}}[_is_mapping(setting)]()
    key = d.get("key")
    kind = d.get("kind")
    checks = (
        (_is_mapping(setting) and is_fault(setting), lambda: setting),
        (not _is_mapping(setting), lambda: _fault("setting_invalid", "validate_org_setting: expected mapping setting")),
        (not _is_nonempty_str(key), lambda: _fault("setting_key_missing", "validate_org_setting: expected non-empty str key")),
        (not _is_str(kind) or kind not in setting_kinds, lambda: _no_match_setting_kind(kind)),
    )
    failed = next(filter(lambda p: p[0], checks), None)
    return {True: lambda: failed[1](), False: lambda: _validate_kind_value(key.strip(), kind, d)}[failed is not None]()

def apply_setting_change(current_settings: any, change: any) -> dict:
    checked = {True: lambda: current_settings, False: lambda: _fault("settings_invalid", "apply_setting_change: expected mapping current_settings")}[is_fault(current_settings) or _is_mapping(current_settings)]()
    d = {True: lambda: change, False: lambda: {}}[_is_mapping(change)]()
    actor_id = d.get("actor_id")
    checks = (
        (not _is_mapping(current_settings), lambda: _fault("settings_invalid", "apply_setting_change: expected mapping current_settings")),
        (is_fault(change), lambda: change),
        (not _is_mapping(change), lambda: _fault("change_invalid", "apply_setting_change: expected mapping change")),
        (not _is_nonempty_str(actor_id), lambda: _fault("actor_missing", "apply_setting_change: expected non-empty str actor_id")),
    )
    failed = next(filter(lambda p: p[0], checks), None)
    return {
        True: lambda: failed[1](),
        False: lambda: {
            True: lambda: validated,
            False: lambda: {"settings": {**checked, validated["key"]: validated["value"]}, "receipt": {"actor_id": actor_id.strip(), "key": validated["key"], "value": validated["value"], "kind": validated["kind"]}},
        }[is_fault(validated := validate_org_setting(change))](),
    }[failed is not None]()
