"""Persist the HD View record without deriving its declaration from SQL."""

import json
import math

from honest_persist.types import READINGS, is_fault, refused


REGISTRY_NAME = "_hp_object"
REGISTRY_VIEWS = {
    "text": "SELECT name, definition FROM _hp_object WHERE kind = 'view' ORDER BY name",
    "parameters": {},
}
_CREATE_REGISTRY = {
    "text": "CREATE TABLE IF NOT EXISTS _hp_object (name TEXT PRIMARY KEY, kind TEXT NOT NULL, definition TEXT NOT NULL)",
    "parameters": {},
}
_VIEW_FIELDS = {"name", "declaration", "freshness", "cadence", "attempts_allowed"}
_DECLARATION_TYPES = {
    "model": str, "wanted": str, "columns": list, "condition": dict, "order": dict,
    "grouping": list, "having": dict, "paging": (dict, type(None)), "rows": (list, type(None)),
    "shaping": str, "across": (list, type(None)),
}
_FRESHNESS = (None, "always current", "current when read", "refreshed when asked")
_is_value = lambda value: type(value) in (str, int, float, bool, type(None))
_is_comparison_value = lambda value: _is_value(value) or (isinstance(value, list) and all(map(_is_value, value)))


# inherits: hd=python/honest-persist/honest-persist.hd::_valid_cadence -> feature=specs/features/honest-persist.feature::_valid_cadence rejects a cadence without both declared numeric fields -> test=python/honest-persist/conformance/probe_view_registry.py::probe_view_registry
# hd: _valid_cadence
def _valid_cadence(cadence):
    if cadence is None:
        return True
    if not isinstance(cadence, dict) or cadence.keys() != {"interval_seconds", "deadline_seconds"}:
        return False
    interval, deadline = cadence["interval_seconds"], cadence["deadline_seconds"]
    return (
        type(interval) in (int, float) and math.isfinite(interval)
        and (deadline is None or (type(deadline) in (int, float) and math.isfinite(deadline)))
    )


# inherits: hd=python/honest-persist/honest-persist.hd::_valid_condition -> feature=specs/features/honest-persist.feature::_valid_condition checks that a persisted condition carries its declared comparison structure -> test=python/honest-persist/conformance/probe_view_registry.py::probe_view_registry
# hd: _valid_condition
def _valid_condition(condition):
    if not isinstance(condition, dict) or condition.keys() != {"each", "any_of", "none_of"}:
        return False
    return (
        isinstance(condition["each"], dict)
        and all(isinstance(comparison, dict) and comparison.keys() == {"operator", "value", "ignore_case"}
                and isinstance(comparison["operator"], str) and isinstance(comparison["ignore_case"], bool)
                and _is_comparison_value(comparison["value"])
                for comparison in condition["each"].values())
        and all(isinstance(condition[key], list) and all(map(_valid_condition, condition[key]))
                for key in ("any_of", "none_of"))
    )


# inherits: hd=python/honest-persist/honest-persist.hd::_valid_declaration -> feature=specs/features/honest-persist.feature::_valid_declaration refuses a truncated or malformed query declaration -> test=python/honest-persist/conformance/probe_view_registry.py::probe_view_registry
# hd: _valid_declaration
def _valid_declaration(declaration):
    if not isinstance(declaration, dict) or declaration.keys() != _DECLARATION_TYPES.keys():
        return False
    if not all(isinstance(declaration[name], expected) for name, expected in _DECLARATION_TYPES.items()):
        return False
    paging, rows, joins = (declaration[key] for key in ("paging", "rows", "across"))
    return (
        bool(declaration["model"]) and declaration["wanted"] in READINGS
        and declaration["shaping"] in ("objects", "dictionaries")
        and all(isinstance(column, str) for key in ("columns", "grouping") for column in declaration[key])
        and all(direction in ("ascending", "descending") for direction in declaration["order"].values())
        and _valid_condition(declaration["condition"]) and _valid_condition(declaration["having"])
        and (paging is None or all(type(value) is int for value in paging.values()))
        and (rows is None or all(isinstance(row, dict) and all(map(_is_value, row.values())) for row in rows))
        and (joins is None or all(
            isinstance(join, dict) and join.keys() == {"model", "by_column", "to_column", "condition"}
            and all(isinstance(join[key], str) for key in ("model", "by_column", "to_column"))
            and _valid_condition(join["condition"]) for join in joins
        ))
    )


# inherits: hd=python/honest-persist/honest-persist.hd::_valid_view -> feature=specs/features/honest-persist.feature::_valid_view requires the exact View fields and matching catalogue name -> test=python/honest-persist/conformance/probe_view_registry.py::probe_view_registry
# hd: _valid_view
def _valid_view(view, name):
    return (
        isinstance(view, dict) and view.keys() == _VIEW_FIELDS
        and isinstance(name, str) and bool(name) and view["name"] == name
        and _valid_declaration(view["declaration"]) and view["freshness"] in _FRESHNESS
        and _valid_cadence(view["cadence"])
        and (view["attempts_allowed"] is None or type(view["attempts_allowed"]) is int)
    )


# inherits: hd=python/honest-persist/honest-persist.hd::_invalid_view -> feature=specs/features/honest-persist.feature::_invalid_view identifies the registry view whose definition cannot be read -> test=python/honest-persist/conformance/probe_view_registry.py::probe_view_registry
# hd: _invalid_view
def _invalid_view(name):
    return refused(
        "invalid_view_definition",
        f"the definition for view {name!r} is not a lossless View record",
        {"name": name},
    )


# inherits: hd=python/honest-persist/honest-persist.hd::_unique_fields -> feature=specs/features/honest-persist.feature::_unique_fields rejects ambiguous duplicate JSON object keys -> test=python/honest-persist/conformance/probe_view_registry.py::probe_view_registry
# hd: _unique_fields
def _unique_fields(pairs):
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("duplicate JSON fields")
    return fields


# inherits: hd=python/honest-persist/honest-persist.hd::decode_registered_view -> feature=specs/features/honest-persist.feature::decode_registered_view refuses invalid definitions and restores all valid View fields -> test=python/honest-persist/conformance/probe_view_registry.py::probe_view_registry
# hd: decode_registered_view
def decode_registered_view(name, definition):
    try:
        if not isinstance(definition, str):
            return _invalid_view(name)
        view = json.loads(definition, object_pairs_hook=_unique_fields)
        json.dumps(view, allow_nan=False)
        if _valid_view(view, name):
            return view
    except (ValueError, OverflowError, RecursionError):
        return _invalid_view(name)
    return _invalid_view(name)


# inherits: hd=python/honest-persist/honest-persist.hd::encode_registered_view -> feature=specs/features/honest-persist.feature::encode_registered_view preserves the exact declared View JSON fields -> test=python/honest-persist/conformance/probe_view_registry.py::probe_view_registry
# hd: encode_registered_view
def encode_registered_view(view):
    name = view.get("name") if isinstance(view, dict) else None
    try:
        definition = json.dumps(view, allow_nan=False, ensure_ascii=True, separators=(",", ":"))
        decoded = decode_registered_view(name, definition)
        if not is_fault(decoded) and decoded == view:
            return definition
    except (ValueError, TypeError, RecursionError):
        return _invalid_view(name)
    return _invalid_view(name)


# inherits: hd=python/honest-persist/honest-persist.hd::view_registry_store -> feature=specs/features/honest-persist.feature::view_registry_store binds the name and definition in the atomic create migration -> test=python/honest-persist/conformance/probe_view_registry.py::probe_view_registry
# hd: view_registry_store
def view_registry_store(view, engine):
    definition = encode_registered_view(view)
    if not isinstance(definition, str):
        return definition
    name_parameter, definition_parameter = ("$1", "$2") if engine == "postgresql" else ("?", "?")
    return [
        _CREATE_REGISTRY,
        {"text": f"INSERT INTO _hp_object (name, kind, definition) VALUES ({name_parameter}, 'view', {definition_parameter}) "
                 "ON CONFLICT (name) DO UPDATE SET definition = CASE WHEN _hp_object.kind = 'view' THEN excluded.definition ELSE NULL END",
         "parameters": {"name": view["name"], "definition": definition}},
    ]


# inherits: hd=python/honest-persist/honest-persist.hd::view_registry_remove -> feature=specs/features/honest-persist.feature::view_registry_remove deletes only a View registry row during the drop migration -> test=python/honest-persist/conformance/probe_view_registry.py::probe_view_registry
# hd: view_registry_remove
def view_registry_remove(name, engine):
    parameter = "$1" if engine == "postgresql" else "?"
    return [
        _CREATE_REGISTRY,
        {"text": f"DELETE FROM _hp_object WHERE kind = 'view' AND name = {parameter}", "parameters": {"name": name}},
    ]
