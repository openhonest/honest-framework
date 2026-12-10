from copy import deepcopy

from honest_type import fault

from honest_observe._util import _get


_DEFAULTS = {
    "event_log": {"table": "honest_event_log", "db_id": "primary", "retention_days": 365},
    "auth": {"provider": "honest-auth", "fields": []},
    "framework_events": {
        "chain_events": True, "link_events": True, "persist_events": True,
        "migration_events": True, "pool_events": True, "state_events": True,
        "classify_events": False,
    },
    "otel": {"enabled": False, "service": "", "environment": "production"},
    "snapshots": {"enabled": True, "default_interval": 1000, "storage_table": "honest_projection_snapshots"},
    "development": {"enabled": False, "auto_tail": False, "manifests": False, "tracebacks": False},
}


# inherits: hd=python/honest-observe/honest-observe-config.hd::_invalid_section_path -> feature=specs/features/honest-observe.feature::_invalid_section_path follows the configuration contract -> test=python/honest-observe/conformance/laws_config.py::probe_config_contract
# hd: _invalid_section_path
def _invalid_section_path(section, values, defaults):
    match isinstance(values, dict):
        case False:
            return section
    for key, value in values.items():
        path = f"{section}.{key}"
        match key in defaults:
            case False:
                return path
        match type(value) is type(defaults[key]):
            case False:
                return path
        match path:
            case "auth.fields":
                for index, item in enumerate(value):
                    match isinstance(item, str):
                        case False:
                            return f"{path}.{index}"
    return ""


# inherits: hd=python/honest-observe/honest-observe-config.hd::_invalid_config_path -> feature=specs/features/honest-observe.feature::_invalid_config_path follows the configuration contract -> test=python/honest-observe/conformance/laws_config.py::probe_config_contract
# hd: _invalid_config_path
def _invalid_config_path(raw):
    match isinstance(raw, dict):
        case False:
            return "$"
    for section, values in raw.items():
        defaults = _get(_DEFAULTS, section, None)
        match defaults:
            case None:
                return section
        path = _invalid_section_path(section, values, defaults)
        match bool(path):
            case True:
                return path
    auth = _get(raw, "auth", {})
    match _get(auth, "provider", _DEFAULTS["auth"]["provider"]):
        case "custom":
            match bool(_get(auth, "fields", [])):
                case False:
                    return "auth.fields"
        case "honest-auth" | "none":
            pass
        case _:
            return "auth.provider"
    return ""


# inherits: hd=python/honest-observe/honest-observe-config.hd::load_config -> feature=specs/features/honest-observe.feature::load_config follows the configuration contract -> test=python/honest-observe/conformance/laws_config.py::probe_config_contract
# hd: load_config
def load_config(raw):
    path = _invalid_config_path(raw)
    match path:
        case "":
            return deepcopy({
                section: {**defaults, **_get(raw, section, {})}
                for section, defaults in _DEFAULTS.items()
            })
        case _:
            return fault("invalid_config", f"Correct the Observe setting at {path}.", "client", [], {"path": path})


# inherits: hd=python/honest-observe/honest-observe-config.hd::framework_event_enabled -> feature=specs/features/honest-observe.feature::framework_event_enabled follows the configuration contract -> test=python/honest-observe/conformance/laws_config.py::probe_config_contract
# hd: framework_event_enabled
def framework_event_enabled(config, kind):
    return config["framework_events"][f"{kind}_events"] or (
        kind == "classify" and config["development"]["enabled"]
    )


# inherits: hd=python/honest-observe/honest-observe-config.hd::include_manifests -> feature=specs/features/honest-observe.feature::include_manifests follows the configuration contract -> test=python/honest-observe/conformance/laws_config.py::probe_config_contract
# hd: include_manifests
def include_manifests(config):
    return config["development"]["enabled"] and config["development"]["manifests"]


# inherits: hd=python/honest-observe/honest-observe-config.hd::include_tracebacks -> feature=specs/features/honest-observe.feature::include_tracebacks follows the configuration contract -> test=python/honest-observe/conformance/laws_config.py::probe_config_contract
# hd: include_tracebacks
def include_tracebacks(config):
    return config["development"]["enabled"] and config["development"]["tracebacks"]


# inherits: hd=python/honest-observe/honest-observe-config.hd::auto_tail -> feature=specs/features/honest-observe.feature::auto_tail follows the configuration contract -> test=python/honest-observe/conformance/laws_config.py::probe_config_contract
# hd: auto_tail
def auto_tail(config):
    return config["development"]["enabled"] and config["development"]["auto_tail"]
