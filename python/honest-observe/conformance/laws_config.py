# scenario: load_config follows the configuration contract
# inherits: hd=python/honest-observe/honest-observe-config.hd::load_config -> feature=specs/features/honest-observe.feature::load_config follows the configuration contract
# scenario: _invalid_config_path follows the configuration contract
# inherits: hd=python/honest-observe/honest-observe-config.hd::_invalid_config_path -> feature=specs/features/honest-observe.feature::_invalid_config_path follows the configuration contract
# scenario: _invalid_section_path follows the configuration contract
# inherits: hd=python/honest-observe/honest-observe-config.hd::_invalid_section_path -> feature=specs/features/honest-observe.feature::_invalid_section_path follows the configuration contract
# scenario: framework_event_enabled follows the configuration contract
# inherits: hd=python/honest-observe/honest-observe-config.hd::framework_event_enabled -> feature=specs/features/honest-observe.feature::framework_event_enabled follows the configuration contract
# scenario: include_manifests follows the configuration contract
# inherits: hd=python/honest-observe/honest-observe-config.hd::include_manifests -> feature=specs/features/honest-observe.feature::include_manifests follows the configuration contract
# scenario: include_tracebacks follows the configuration contract
# inherits: hd=python/honest-observe/honest-observe-config.hd::include_tracebacks -> feature=specs/features/honest-observe.feature::include_tracebacks follows the configuration contract
# scenario: auto_tail follows the configuration contract
# inherits: hd=python/honest-observe/honest-observe-config.hd::auto_tail -> feature=specs/features/honest-observe.feature::auto_tail follows the configuration contract

from honest_type import is_fault


def probe_config_contract():
    from honest_observe import (
        auto_tail, framework_event_enabled, include_manifests, include_tracebacks, load_config,
    )

    failures = []
    defaults = {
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
    got = load_config({})
    if got != defaults:
        return [f"default configuration: {got!r}"]
    got["auth"]["fields"].append("must not leak")
    if load_config({}) != defaults:
        failures.append("returned default lists must be independent")
    for raw, expected in (
        (None, "$"), ({"rogue": {}}, "rogue"), ({"auth": ["none"]}, "auth"),
        ({"auth": {"unknown": 1}}, "auth.unknown"),
        ({"auth": {"provider": "other"}}, "auth.provider"),
        ({"auth": {"provider": "custom"}}, "auth.fields"),
        ({"auth": {"fields": "id"}}, "auth.fields"),
        ({"auth": {"fields": ["id", 1]}}, "auth.fields.1"),
        ({"event_log": {"retention_days": False}}, "event_log.retention_days"),
        ({"otel": {"service": False}}, "otel.service"),
        ({"development": {"enabled": 1}}, "development.enabled"),
        ({"snapshots": {"default_interval": "100"}}, "snapshots.default_interval"),
    ):
        found = load_config(raw)
        if not is_fault(found) or found["code"] != "invalid_config" or found["category"] != "client" or found["detail"] != {"path": expected} or expected not in found["message"]:
            failures.append(f"{raw!r}: expected invalid_config at {expected}, got {found!r}")
    if load_config({"auth": {"provider": "none"}, "otel": {}})["auth"] != {"provider": "none", "fields": []}:
        failures.append("none provider and empty known section must be accepted")
    fields = ["user_id"]
    config = load_config({
        "auth": {"provider": "custom", "fields": fields}, "event_log": {"retention_days": 0},
        "otel": {"environment": "development"}, "development": {"manifests": True},
        "framework_events": {"link_events": False, "classify_events": True},
    })
    fields.append("must not leak")
    if config["auth"]["fields"] != ["user_id"] or config["event_log"] != {**defaults["event_log"], "retention_days": 0}:
        failures.append("overrides must preserve explicit values, sibling defaults and an independent fields list")
    if include_manifests(config) or framework_event_enabled(config, "link") or not framework_event_enabled(config, "classify"):
        failures.append("telemetry environment must not activate development or override base toggles")
    for raw, kinds, conveniences in (
        ({}, (True, False), (False, False, False)),
        ({"framework_events": {"classify_events": True}, "development": {"auto_tail": True, "tracebacks": True}},
         (True, True), (False, False, False)),
        ({"development": {"enabled": True, "tracebacks": True}}, (True, True), (False, True, False)),
        ({"development": {"enabled": True, "auto_tail": True, "manifests": True},
          "framework_events": {"link_events": False}}, (False, True), (True, False, True)),
    ):
        config = load_config(raw)
        actual = (
            (framework_event_enabled(config, "link"), framework_event_enabled(config, "classify")),
            (include_manifests(config), include_tracebacks(config), auto_tail(config)),
        )
        if actual != (kinds, conveniences):
            failures.append(f"{raw!r}: expected {(kinds, conveniences)!r}, got {actual!r}")
    return failures


def probe_valid_section_path():
    from honest_observe.config import _invalid_section_path

    found = _invalid_section_path("auth", {"fields": []}, {"fields": []})
    if found != "":
        return [f"a valid section must return the declared empty path, got {found!r}"]
    return []
