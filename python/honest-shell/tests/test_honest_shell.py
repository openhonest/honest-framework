from honest_shell.domain import _no_match_workspace_side, _no_match_view_state, filter_accessible_routes, evaluate_staleness, resolve_view_shell, is_menu_entry_allowed, filter_single_menu_entry, filter_menu_entries, build_shell_context


def test_no_match_workspace_side():
    res = _no_match_workspace_side("mystery")
    assert res["code"] == "workspace_side_invalid"
    assert "filter_accessible_routes" in res["message"]
    assert "mystery" in res["message"]


def test_no_match_view_state():
    res = _no_match_view_state("mystery")
    assert res["code"] == "view_state_invalid"
    assert "resolve_view_shell" in res["message"]
    assert "mystery" in res["message"]


def test_filter_accessible_routes():
    rows = [{"side": "primary", "required_permission": "read"}, {"side": "admin", "required_permission": "manage"}]
    ok = filter_accessible_routes(rows, ["read"], "primary")
    assert ok == {"active_side": "primary", "routes": [{"side": "primary", "required_permission": "read"}], "count": 1}
    bad = filter_accessible_routes([], [], "bad")
    assert bad["code"] == "workspace_side_invalid"


def test_evaluate_staleness():
    assert evaluate_staleness(2, 3) == {"stale": True, "delta": 1, "banner": "New updates. Refresh to see them."}
    assert evaluate_staleness(4, 4) == {"stale": False, "delta": 0, "banner": ""}
    assert evaluate_staleness(-1, 0)["code"] == "invalid_version"
    assert evaluate_staleness(0, -1)["code"] == "invalid_version"


def test_resolve_view_shell():
    assert resolve_view_shell("loading", "")["show_content"] is False
    assert resolve_view_shell("ready", "")["show_content"] is True
    assert resolve_view_shell("empty", "")["can_retry"] is False
    assert resolve_view_shell("error", "E1") == {"state": "error", "show_content": False, "can_retry": True, "error_code": "E1"}
    assert resolve_view_shell("unknown", "")["code"] == "view_state_invalid"


def test_is_menu_entry_allowed():
    assert is_menu_entry_allowed({"label": "Home", "route": "/home"}, ["read"], {}) is True
    assert is_menu_entry_allowed({"label": "Admin", "route": "/admin", "requires": {"permission": "manage"}}, ["read"], {}) is False
    assert is_menu_entry_allowed({"label": "Admin", "route": "/admin", "requires": {"permission": "manage"}}, ["manage"], {}) is True
    assert is_menu_entry_allowed({"label": "Audit", "route": "/audit"}, ["read"], {"/audit": "audit"}) is False
    assert is_menu_entry_allowed({"label": "Audit", "route": "/audit"}, ["read", "audit"], {"/audit": "audit"}) is True


def test_filter_single_menu_entry():
    leaf = {"label": "Home", "route": "/home", "requires": {"permission": "read"}}
    assert filter_single_menu_entry(leaf, ["read"], {}) == leaf
    assert filter_single_menu_entry(leaf, [], {}) == {}
    grp = {"label": "Settings", "entries": [{"label": "Profile", "route": "/profile"}, {"label": "Roles", "route": "/roles", "requires": {"permission": "admin"}}]}
    res = filter_single_menu_entry(grp, ["read"], {})
    assert len(res["entries"]) == 1 and res["entries"][0]["route"] == "/profile"
    hidden_grp = {"label": "Admin", "entries": [{"label": "Roles", "route": "/roles", "requires": {"permission": "admin"}}]}
    assert filter_single_menu_entry(hidden_grp, ["read"], {}) == {}


def test_filter_menu_entries():
    entries = [
        {"label": "Home", "route": "/home"},
        {"label": "Admin", "route": "/admin", "requires": {"permission": "admin"}},
        {"label": "Group", "entries": [{"label": "Sub", "route": "/sub", "requires": {"permission": "read"}}]},
    ]
    out = filter_menu_entries(entries, ["read"], {})
    assert [e["label"] for e in out] == ["Home", "Group"]
    assert len(out[1]["entries"]) == 1


def test_build_shell_context():
    req = {
        "routes": [{"name": "A", "side": "primary", "required_permission": "read"}],
        "granted_permissions": ["read"],
        "active_side": "primary",
        "client_version": 2,
        "server_version": 2,
        "view_state": "ready",
        "menus": [{"label": "Home", "route": "/home"}, {"label": "Secret", "route": "/secret", "requires": {"permission": "admin"}}],
        "route_permissions": {},
    }
    ok = build_shell_context(req)
    assert ok["active_side"] == "primary" and ok["route_count"] == 1 and ok["stale"] is False
    assert [m["label"] for m in ok["menus"]] == ["Home"]
    bad = build_shell_context({**req, "client_version": -1})
    assert bad["code"] == "invalid_version"
    bad2 = build_shell_context({**req, "active_side": "bad"})
    assert bad2["code"] == "workspace_side_invalid"
    bad3 = build_shell_context({**req, "view_state": "bad"})
    assert bad3["code"] == "view_state_invalid"

