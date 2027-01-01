from honest_access.domain import _no_match_fault, _access_fault, check_user_status, resolve_start_route, _expand_org_step, expand_org_descendants, _grant_role_keys, _role_permissions, _grant_permissions, resolve_principal_permissions, _subtree_resources, resolve_grant_resources, resolve_reachable_resources, guard_route, guard_mutation, verify_live_grants, filter_records_by_resources


def test_no_match_fault_field_and_received():
    res = _no_match_fault("check_user_status", "status", ["active", "archived", "inactive"], "unknown")
    assert res["code"] == "no_match"
    assert "status" in res["message"].lower()
    assert "unknown" in res["message"]
    assert res["detail"]["field"] == "status"
    assert res["detail"]["received"] == "unknown"

def test_no_match_fault_unlisted_value():
    res = _no_match_fault("resolve_grant_resources", "reach.type", ["assigned", "owned", "root", "subtree", "workspace"], "invalid_reach")
    assert res["code"] == "no_match"
    assert "reach.type" in res["message"].lower()
    assert "invalid_reach" in res["message"]
    assert res["detail"]["field"] == "reach.type"
    assert res["detail"]["received"] == "invalid_reach"

def test_access_fault_happy_and_unknown_code():
    res = _access_fault("_access_fault", "unknown_code", "custom message", {"tag": "value"})
    assert res["is_err"] is True
    assert res["code"] == "unknown_code"
    assert "_access_fault: custom message" in res["message"].lower()
    assert res["detail"] == {"function": "_access_fault", "tag": "value"}

def test_access_fault_detail_merges():
    res = _access_fault("_access_fault", "duplicate_code", "merged detail", {"code": "original"})
    assert res["is_err"] is True
    assert res["code"] == "duplicate_code"
    assert "_access_fault: merged detail" in res["message"].lower()
    assert res["detail"] == {"function": "_access_fault", "code": "original"}

def test_check_user_status_happy():
    assert check_user_status("active")["ok"]
    assert check_user_status("inactive")["code"] == "account_inactive"
    assert check_user_status("archived")["code"] == "account_archived"
    bad = check_user_status("mystery")
    assert bad["code"] == "no_match"
    assert "status" in bad["message"].lower()
    assert "mystery" in bad["message"].lower()

def test_check_user_status_fault():
    bad = check_user_status("mystery")
    assert bad["code"] == "no_match"
    assert "status" in bad["message"].lower()
    assert "mystery" in bad["message"].lower()

def test_resolve_start_route_happy_and_fallback():
    assert resolve_start_route({"startRoute": " /alpha ", "landingRoute": "/beta"}, "/gamma") == "/alpha"
    assert resolve_start_route({"landingRoute": "", "home_route": "delta"}, "/gamma") == "/delta"
    assert resolve_start_route({}, "/omega") == "/omega"
    assert resolve_start_route({"startRoute": ""}, "/fallback") == "/fallback"
    assert resolve_start_route({"startRoute": "invalid"}, "/fallback") == "/invalid"

def test_resolve_start_route_prepends_slash():
    assert resolve_start_route({"startRoute": "raw"}, "/fallback") == "/raw"
    assert resolve_start_route({"landingRoute": "middle"}, "/fallback") == "/middle"
    assert resolve_start_route({"home_route": "end"}, "/fallback") == "/end"

def test_expand_org_step_direct_children():
    nodes = [{"id": "n-1", "parent_id": "root"}, {"id": "n-2", "parent": "n-1"}, {"id": "n-3", "parentId": "root"}]
    assert _expand_org_step(["root"], nodes) == ["n-1", "n-3", "root"]
    assert _expand_org_step(["n-1", "n-3", "root"], nodes) == ["n-1", "n-2", "n-3", "root"]
    assert _expand_org_step([], nodes) == []


def test_expand_org_descendants_happy_and_unions():
    nodes = [{"id": "n-1", "parent_id": "root"}, {"id": "n-2", "parent": "n-1"}, {"id": "n-3", "parent_id": "unknown"}]
    assert sorted(expand_org_descendants(["root", "n-2"], nodes)) == sorted(["root", "n-1", "n-2"])
    assert expand_org_descendants([], nodes) == []

def test_expand_org_descendants_cycles_and_dedups():
    nodes = [{"id": "a", "parent_id": "b"}, {"id": "b", "parent": "a"}, {"id": "c", "parent_id": "a"}]
    assert sorted(expand_org_descendants(["a"], nodes)) == sorted(["a", "b", "c"])

def test_grant_role_keys_list_and_single():
    assert _grant_role_keys({"roles": ["Role-A", "role-b", "role-a"]}) == ["role-a", "role-b"]
    assert _grant_role_keys({"role": "Admin"}) == ["admin"]
    assert _grant_role_keys({"role": "Admin", "roles": ["Editor"]}) == ["admin", "editor"]
    assert _grant_role_keys({}) == []


def test_role_permissions_by_id_or_name():
    roles = [
        {"id": "role-a", "name": "Role A", "permissions": ["view", "edit"]},
        {"id": "role-b", "name": "Auditor", "permissions": ["audit"]},
    ]
    assert _role_permissions("role-a", roles) == ["edit", "view"]
    assert _role_permissions("auditor", roles) == ["audit"]
    assert _role_permissions("missing", roles) == []


def test_grant_permissions_union():
    roles = [
        {"id": "role-a", "name": "Role A", "permissions": ["view"]},
        {"id": "role-b", "name": "Editor", "permissions": ["edit", "view"]},
    ]
    assert _grant_permissions({"roles": ["role-a", "Editor"]}, roles) == ["edit", "view"]
    assert _grant_permissions({"role": "role-a"}, roles) == ["view"]
    assert _grant_permissions({}, roles) == []


def test_resolve_principal_permissions_boundaries_and_unions():
    rows = [
        {"id": "role-a", "name": "Role A", "permissions": ["view"]},
        {"id": "role-b", "name": "role-b", "permissions": ["edit"]},
    ]
    assert resolve_principal_permissions("u-1", [{"user": "u-1", "roles": ["role-a", "role-b", "nosuch"]}], rows) == ["edit", "view"]
    assert resolve_principal_permissions("u-1", [{"user": "u-1", "role": "Role A"}], rows) == ["view"]
    assert resolve_principal_permissions("u-2", [], rows) == []


def test_subtree_resources_descendants():
    org = [{"id": "o-1", "parent_id": "o-2"}, {"id": "o-2"}]
    resources = [{"id": "r-1", "orgNode": "o-1"}, {"id": "r-2", "org_node": "o-3"}]
    assert _subtree_resources(["o-2"], resources, org) == ["r-1"]
    assert _subtree_resources([], resources, org) == []


def test_resolve_grant_resources_happy():
    user_id = "u-1"
    org_nodes = [{"id": "o-1", "parent_id": "o-2"}, {"id": "o-2"}]
    resources = [
        {"id": "r-1", "orgNode": "o-1", "owners": ["u-1"], "assigned": ["u-2"], "workspace": "w-1"},
        {"id": "r-2", "orgNode": "o-3", "owners": ["u-2"], "assigned": ["u-1"], "workspace": "w-2"},
    ]
    assert resolve_grant_resources(user_id, {"reach": {"type": "root"}}, resources, org_nodes) == sorted(["r-1", "r-2"])
    subtree = resolve_grant_resources(user_id, {"reach": {"type": "subtree", "nodes": ["o-2"]}}, resources, org_nodes)
    assert subtree == sorted(["r-1"]) and "o-3" not in subtree
    owned = resolve_grant_resources(user_id, {"reach": {"type": "owned"}}, resources, org_nodes)
    assert owned == sorted(["r-1"]) and "r-2" not in owned
    assigned = resolve_grant_resources(user_id, {"reach": {"type": "assigned"}}, resources, org_nodes)
    assert assigned == sorted(["r-2"]) and "r-1" not in assigned
    workspace = resolve_grant_resources(user_id, {"reach": {"type": "workspace", "workspaces": ["w-1"]}}, resources, org_nodes)
    assert workspace == sorted(["r-1"]) and "r-2" not in workspace

def test_resolve_grant_resources_fault():
    bad = resolve_grant_resources("u-1", {"reach": {"type": "mystery"}}, [], [])
    assert bad["code"] == "no_match" and "reach.type" in bad["message"].lower() and "mystery" in bad["message"].lower()

def test_resolve_reachable_resources_happy():
    user = {"userId": "u-1", "status": "active", "roles": [{"id": "r-1", "name": "team-member", "permissions": ["view"]}]}

    grants = [
        {"user": "u-1", "roles": ["team-member"], "reach": {"type": "subtree", "nodes": ['o-1']}},
        {"user": "u-1", "roles": ["unknown-role"], "reach": {"type": "owned"}},
    ]

    roles = [{"id": "r-1", "name": "team-member", "permissions": ["view", "edit"]}, {"id": "r-2", "name": "admin", "permissions": ["view", "edit", "manage"]}]
    resources = [
        {"id": "rsc-1", "kind": "record", "orgNode": 'o-1', "owners": ['u-1'], "workspace": "ws-1"},
        {"id": "rsc-2", "kind": "record", "orgNode": 'o-2', "owners": ['u-x'], "workspace": "ws-2"},
    ]
    org_nodes = [{"id": 'o-1', "parent_id": 'o-2'}, {"id": 'o-2'}]

    res = resolve_reachable_resources("u-1", grants, roles, resources, org_nodes, "view")
    assert res["ok"] is True
    assert res["user_id"] == "u-1"
    assert sorted(res["resource_ids"]) == sorted(["rsc-1"])
    assert len(res) == 3

def test_resolve_reachable_resources_fault():
    user = {"userId": "u-1", "status": "active", "roles": [{"id": "r-1", "name": "team-member", "permissions": ["view"]}]}

    grants = [
        {"user": "u-1", "roles": ["team-member"], "reach": {"type": "invalid-type"}},
        {"user": "u-1", "roles": ["unknown-role"], "reach": {"type": "root"}},
    ]

    roles = [{"id": "r-1", "name": "team-member", "permissions": ["view", "edit"]}]
    resources = [{"id": "rsc-1", "kind": "record", "orgNode": 'o-1', "owners": ['u-1']}]
    org_nodes = [{"id": 'o-1'}]

    res = resolve_reachable_resources("u-1", grants, roles, resources, org_nodes, "view")
    assert res["code"] == "no_match"
    assert "reach.type" in res["message"].lower()
    assert "invalid-type" in res["message"].lower()
    assert len(res) == 4

def test_guard_route_happy():
    ok = guard_route({"status": "active", "userId": "u-1"}, ["view_reports"], "view_reports", "redirect_home")
    assert ok["ok"]
    assert ok["allowed"]
    assert ok["action"] == "allow"
    denied = guard_route({"status": "active", "userId": "u-1"}, ["view_reports"], "manage_reports", "deny_403")
    assert denied["ok"]
    assert not denied["allowed"]
    assert denied["action"] == "deny_403"

def test_guard_route_fault():
    bad = guard_route({"status": "unknown"}, [], "", "redirect_home")
    assert bad["code"] == "no_match"
    assert "status" in bad["message"].lower()

def test_guard_mutation_happy():
    principal = {"userId": "u-1", "status": "active"}
    assert guard_mutation(principal, {"reach": {"type": "root"}}, ["read"], "read", "read")["allowed"] is True
    assert guard_mutation(principal, {"reach": {"type": "assigned"}}, ["read"], "read", "read")["allowed"] is True
    assert guard_mutation(principal, {"reach": {"type": "owned"}}, ["edit"], "edit", "mutate_owned")["allowed"] is True
    assert guard_mutation(principal, {"reach": {"type": "subtree"}}, ["edit"], "edit", "mutate_owned")["allowed"] is True
    assert guard_mutation(principal, {"reach": {"type": "root"}}, ["admin"], "admin", "manage_root")["allowed"] is True

def test_guard_mutation_faults_and_reach_denials():
    principal = {"userId": "u-1", "status": "active"}
    assert guard_mutation({"status": "inactive"}, {"reach": {"type": "root"}}, ["read"], "read", "read")["code"] == "account_inactive"
    assert guard_mutation(principal, {"reach": {"type": "root"}}, ["read"], "edit", "mutate_owned")["code"] == "permission_denied"
    assert guard_mutation(principal, {"reach": {"type": "mystery"}}, ["read"], "read", "read")["code"] == "no_match"
    assert guard_mutation(principal, {"reach": {"type": "assigned"}}, ["edit"], "edit", "mutate_owned")["code"] == "reach_insufficient"
    assert guard_mutation(principal, {"reach": {"type": "workspace"}}, ["edit"], "edit", "mutate_owned")["code"] == "reach_insufficient"
    assert guard_mutation(principal, {"reach": {"type": "owned"}}, ["admin"], "admin", "manage_root")["code"] == "reach_insufficient"
    assert guard_mutation(principal, {"reach": {"type": "subtree"}}, ["admin"], "admin", "manage_root")["code"] == "reach_insufficient"
    assert guard_mutation(principal, {"reach": {"type": "root"}}, ["read"], "read", "unknown_mode")["code"] == "no_match"


def test_verify_live_grants_happy():
    ok = verify_live_grants(42, {"status": "active", "grants_version": 42})
    assert ok["valid"] is True
    assert ok["grants_version"] == 42

def test_verify_live_grants_fault():
    bad = verify_live_grants(99, {"status": "active", "grants_version": 42})
    assert bad["code"] == "grants_version_stale"
    assert "expected grants_version 42" in bad["message"].lower()
    assert bad["detail"]["received"] == 99

def test_filter_records_by_resources_backwards_compat():
    recs = [{"id": 1, "name": "Alpha"}, {"id": 2, "name": "Beta"}]
    assert filter_records_by_resources(recs, [], "", "resourceId") == recs

def test_filter_records_by_resources_reach_and_custom_key():
    recs = [
        {"workspaceId": "w1", "name": "Alpha"},
        {"workspaceId": "w2", "name": "Beta"},
        {"workspaceId": "w3", "name": "Gamma"},
    ]
    assert filter_records_by_resources(recs, ["w1", "w2"], "", "workspaceId") == [
        {"workspaceId": "w1", "name": "Alpha"},
        {"workspaceId": "w2", "name": "Beta"},
    ]
    assert filter_records_by_resources(recs, ["w1", "w2"], "w1", "workspaceId") == [
        {"workspaceId": "w1", "name": "Alpha"},
    ]
    assert filter_records_by_resources(recs, ["w1"], "w3", "workspaceId") == [
        {"workspaceId": "w1", "name": "Alpha"},
    ]
    assert filter_records_by_resources(recs, [], "", "workspaceId") == []

